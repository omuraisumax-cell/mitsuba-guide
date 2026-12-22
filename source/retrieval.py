"""Local retrieval over published articles. No network, DB from other apps, or gold data."""
import hashlib, json, math, os, re, unicodedata
from collections import Counter
from pathlib import Path
import numpy as np
from title_search import TitleIndex, concepts, component_query, key as title_key, surface_forms, DOMAIN, NON_TAX_MEDICAL

ROOT=Path(__file__).resolve().parent
NTA="https://www.nta.go.jp/taxes/shiraberu/taxanswer/"
STOP=set("です ます こと もの ある いる する した これ その また ない どの どう について 教えて ください なり なる 場合".split())
ALIASES={"年収":"給与収入","パート":"給与 配偶者 扶養","嫁":"配偶者","妻":"配偶者","夫":"配偶者","ふるさと納税":"寄附金控除 ワンストップ特例","フリーランス":"個人事業 事業所得","バイト":"給与所得","マイホーム":"住宅 居住用財産","確定申告しない":"確定申告不要","雑所得":"副収入 副業","兄":"親族","葬式":"葬式費用","マンション":"住宅 居住用財産"}
YEAR=re.compile(r"(?<![0-9])((?:19|20)\d{2})\s*年|(?:令和|平成|昭和)\s*(?:元|\d{1,2})\s*年")
RANGES=re.compile(r"(令和|平成|昭和)\s*(元|\d{1,2})\s*年|(?<!\d)((?:19|20)\d{2})\s*年")
ARCHIVE=re.compile(r"過去分|過年度|旧制度|archives?",re.I)

def norm(s): return unicodedata.normalize("NFKC", s).lower()
def tokens(s):
    words=re.findall(r"[0-9a-z]+|[一-龯々ヶヵぁ-ゖァ-ヺー]+",norm(s))
    result=[]
    for word in words:
        if re.fullmatch(r"[a-z0-9]+",word):
            result.append(word)
            continue
        for size in (2,3):
            result.extend(t for i in range(len(word)-size+1) if (t:=word[i:i+size]) not in STOP)
    return result

def years(value):
    return {int(c) if c else {"令和":2018,"平成":1988,"昭和":1925}[a]+(1 if b=="元" else int(b)) for a,b,c in RANGES.findall(norm(value or ""))}

def read_catalog(path):
    rows=json.loads(path.decode("utf-8-sig") if isinstance(path,bytes) else Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(rows,list): raise ValueError("catalog shape")
    res=[]
    for page in rows:
        if not isinstance(page,dict): continue
        c=str(page.get("code",""))
        url=page.get("url","")
        if not re.fullmatch(r"\d{4}(?:-\d+)?",c) or not isinstance(url,str) or not re.fullmatch(re.escape(NTA)+r"[\w/-]+/"+re.escape(c)+r"\.htm",url): continue
        if not page.get("body") or not page.get("title"): continue
        res.append(dict(page,code=c))
    if not res: raise ValueError("no valid NTA articles")
    return res

def hash_id(token): return int.from_bytes(hashlib.blake2s(token.encode(),digest_size=4).digest(),"little")
def vector(counts,idf,dims=512):
    arr=np.zeros(dims,dtype=np.float32)
    for t,count in counts.items():
        if t in idf:
            h=hash_id(t)
            arr[h%dims]+=((h>>31)*2-1)*(1+math.log(count))*idf[t]
    n=np.linalg.norm(arr)
    return arr/n if n else arr

def source_sections(page):
    sections=page.get("sections") or [{"heading":"概要","text":page["body"]}]
    return [(str(sec.get("heading") or ""),str(sec.get("text") or "").strip()) for sec in sections if isinstance(sec,dict) and isinstance(sec.get("text"),str) and sec["text"].strip() and not (str(sec.get("heading") or "").strip() in {"対象税目",""} and re.search(r"^ホーム\s|現在法令等|^所得税$|^消費税$|^相続税$|^贈与税$",sec["text"]))]

def tax_categories(raw):
    """Normalize official compound labels while preserving the source text."""
    raw = re.sub(r"（[^）]*）|\([^)]*\)", "", str(raw or ""))
    return frozenset("所得税" if item == "譲渡所得" else item
                     for item in re.split(r"[、，,/／・\s]+", raw) if item)


class Corpus:
    def __init__(self,path):
        source=Path(path).read_bytes()
        self.pages=read_catalog(source)
        self.fingerprint=hashlib.sha256(source).hexdigest()
        self.cats=sorted({c for p in self.pages for c in tax_categories(p.get("tax_category"))})
        self.pages_by_code={p["code"]:p for p in self.pages}
        self.title_index=TitleIndex(self.pages)
        self._body_keys=[title_key(p.get("body","")) for p in self.pages]
        self.posts={}
        self.pack=[]
        self.terms=[]
        for i,p in enumerate(self.pages):
            text=" ".join([p["code"],str(p.get("tax_category") or ""),str(p["title"])*4]+[h+" "+s for h,s in source_sections(p)])
            counts=Counter(tokens(text)); self.terms.append(counts)
            for term,n in counts.items(): self.posts.setdefault(term,[]).append((i,n))
            self.pack.append({"years":years(str(p.get("body",""))),"archive":bool(ARCHIVE.search(p["title"]+" "+p["url"]))})
        self.lengths=np.array([max(1,sum(c.values())) for c in self.terms])
        self.avg=float(self.lengths.mean())
        self.idf={term:math.log(1+(len(self.pages)-len(post)+.5)/(len(post)+.5)) for term,post in self.posts.items()}
        self.matrix=np.array([vector(c,self.idf) for c in self.terms])
        # Each posting has a unique page index. Precompute its exact BM25 contribution.
        norm_by_page=1.2*(.28+.72*self.lengths/self.avg)
        self.bm_weights={}
        for term,post in self.posts.items():
            indices,tf=np.asarray(post,dtype=np.intp).T
            self.bm_weights[term]=(indices,self.idf[term]*(tf*2.2)/(tf+norm_by_page[indices]))
        self.embedding=None
    def has_domain(self,query):
        if self.title_index.exact(query):return True
        if NON_TAX_MEDICAL.search(norm(query)) and not DOMAIN.search(norm(query)):return False
        if DOMAIN.search(norm(query)) or concepts(query) or component_query(query)[1]:return True
        forms=surface_forms(query)
        k=title_key(forms[-1]) if forms else ""
        return bool(len(k)>=3 and any(k in body for body in self._body_keys))
    def rank(self,query,year=None,category=None,limit=8,reranker=None,mode="hybrid"):
        rewritten,cues=component_query(query)
        # Domain gate leaves literal title/code retrieval untouched and avoids
        # arbitrary nearest-neighbour documents for unrelated questions.
        if not self.has_domain(query) and not self.title_index.spelling(query):return []
        query_exp=query+" "+ " ".join(v for k,v in ALIASES.items() if k in query)+" "+" ".join(concepts(query))+" "+rewritten+" "+" ".join(cues)
        literal=self.title_index.exact(query)
        suggested=self.title_index.aliases(query) or self.title_index.spelling(query)
        title_order={i:r for r,i in enumerate(dict.fromkeys(literal+suggested))}
        qt=Counter(tokens(query_exp))
        original_qt=Counter(tokens(query+" "+" ".join(v for k,v in ALIASES.items() if k in query)))
        bm=np.zeros(len(self.pages),dtype=float)
        raw_bm=np.zeros(len(self.pages),dtype=float)
        for term in original_qt:
            posting=self.bm_weights.get(term)
            if posting is not None:
                indices,weights=posting
                raw_bm[indices]+=weights
        for term in qt:
            posting=self.bm_weights.get(term)
            if posting is not None:
                indices,weights=posting
                bm[indices]+=weights

        eligible=[i for i,p in enumerate(self.pages) if (not category or category in tax_categories(p.get("tax_category"))) and (not self.pack[i]["archive"] or year in self.pack[i]["years"])]
        semantic=mode in {"e5","e5_hybrid","e5_rerank"}
        if semantic and self.embedding is None:
            raise ValueError("embedding model unavailable")
        if not eligible: return []
        v=self.embedding.scores(query) if semantic else (self.matrix*vector(qt,self.idf)).sum(axis=1)
        raw_v=v.copy()
        if semantic and cues:
            v=(v+self.embedding.scores(rewritten+" "+" ".join(cues)))/2
        matches=[i for i in eligible if bm[i]>0 or semantic or i in title_order]
        if not matches: return []
        bmorder=sorted((i for i in matches if bm[i]>0),key=lambda i:(-bm[i],i))
        dense=sorted(matches,key=lambda i:(-v[i],i))
        br={i:r for r,i in enumerate(bmorder[:100],1)}
        vr={i:r for r,i in enumerate(dense[:100],1)}
        base={i:(2/(25+br[i]) if i in br else 0)+(2/(25+vr[i]) if i in vr else 0) for i in set(br)|set(vr)}
        title_cues={title_key(x) for x in cues if len(title_key(x))>=3}
        # Independent original-query leg protects accurate lexical/semantic hits
        # from a noisy synonym expansion. Explicit tax names boost, not filter,
        # compatible articles; exact title recall remains independent.
        rb={i:r for r,i in enumerate(sorted((i for i in matches if raw_bm[i]>0),key=lambda i:(-raw_bm[i],i))[:100],1)}
        rv={i:r for r,i in enumerate(sorted(matches,key=lambda i:(-raw_v[i],i))[:100],1)}
        tax_scope={c for c in ("消費税","相続税","贈与税","法人税","印紙税","所得税","源泉所得税") if c in norm(query)}
        if "源泉所得税" in tax_scope:tax_scope.discard("所得税")
        cue_bonus={}
        for i in matches:
            title=self.title_index.titles[i]
            # Specific, verified official title phrases supplement BM25/E5; generic
            # words and the typo path never outrank an actual literal match.
            bonus=sum(min(12,len(c)) for c in title_cues if c in title)
            cue_bonus[i]=min(.12,.009*bonus)
            original=(2/(25+rb[i]) if i in rb else 0)+(1/(25+rv[i]) if i in rv else 0)
            category_bonus=.035 if tax_scope and tax_scope&tax_categories(self.pages[i].get("tax_category")) else 0
            base[i]=.72*(base.get(i,0)+cue_bonus[i])+.28*original+category_bonus
        direct=set(re.findall(r"(?<!\d)\d{4}(?:-\d+)?(?![\d-])",norm(query)))-{str(y) for y in years(query)}
        def key(i):
            score=((2/(25+br[i]) if i in br else 0)+cue_bonus.get(i,0)) if mode=="bm25" and title_cues else bm[i] if mode=="bm25" else v[i] if mode=="e5" else base.get(i,0)
            return (self.pages[i]["code"] not in direct,i not in title_order,title_order.get(i,0),-score,i)
        order=sorted(matches,key=key)
        scores={}
        if reranker and mode in {"rerank","e5_rerank"}:
            pool=order[:max(limit,8)]
            s=reranker.score(query,[self._passage(i,qt) for i in pool])
            scores=dict(zip(pool,s,strict=True))
            # Fuse rather than let the cross-encoder demote exact code matches.
            rr={i:r for r,i in enumerate(sorted(pool,key=lambda i:-scores[i]),1)}
            old={i:r for r,i in enumerate(pool,1)}
            pool.sort(key=lambda i:(self.pages[i]["code"] not in direct,i not in title_order,title_order.get(i,0),-(1/(15+rr[i])+1/(15+old[i]))))
            order=pool+order[len(pool):]
        return [dict(self.pages[i],lexical_score=round(float(bm[i]),5),vector_score=round(float(v[i]),5),reranker_score=round(float(scores[i]),5) if i in scores else None) for i in order[:limit]]
    def _passage(self,i,qt):
        p=self.pages[i]
        secs=sorted(source_sections(p),key=lambda hs:-sum(self.idf.get(t,0) for t in set(tokens(" ".join(hs))) & qt.keys()))
        return str(p["title"])+"\n"+"\n".join(h+"\n"+s for h,s in secs[:2])[:1800]

class LocalReranker:
    """Survey pair-encoding adapted to CPU-only, safetensors, pinned offline snapshot."""
    def __init__(self,path):
        os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1",HF_HUB_DISABLE_IMPLICIT_TOKEN="1",DO_NOT_TRACK="1")
        import torch
        from transformers import AutoTokenizer,AutoModelForSequenceClassification
        self.torch=torch
        torch.set_num_threads(4)
        kw={"local_files_only":True,"trust_remote_code":False}
        self.tokenizer=AutoTokenizer.from_pretrained(str(path),**kw)
        self.model=AutoModelForSequenceClassification.from_pretrained(str(path),use_safetensors=True,**kw).to("cpu").eval()
    def score(self,q,passages):
        vals=[]
        with self.torch.inference_mode():
            for start in range(0,len(passages),2):
                qs=passages[start:start+2]
                fields=self.tokenizer([q]*len(qs),qs,padding=True,truncation=True,max_length=384,return_tensors="pt")
                vals.extend(self.model(**fields).logits.flatten().float().tolist())
        if not all(math.isfinite(s) for s in vals): raise ValueError("non-finite reranker")
        return vals
