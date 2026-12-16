"""Local SQLite passage retrieval. Results are reading aids, never applicability judgments."""
import re
import sqlite3
import threading
from collections import defaultdict
from retrieval import norm, source_sections, years, ARCHIVE, tax_categories

# Common browsing language, not rules or source IDs. Bridges vernacular to words
# an official source might use. Other subjects use the exact same SQL pipeline.
BRIDGES={
 "薬局":("医薬品","風邪薬"),"ドラッグストア":("医薬品",),"風邪薬":("医薬品",),"市販薬":("一般用医薬品","医薬品"),
 "お坊さん":("読経料","葬式費用"),"お布施":("読経料","葬式費用"),"葬式":("葬式費用",),
 "実家":("被相続人の居住用家屋","空き家"),"家が壊れ":("住宅","損害","雑損控除"),
 "ふるさと納税":("寄附金控除","ワンストップ特例"),"フリーランス":("個人事業","事業所得","必要経費"),
}
FRAME=re.compile(r"税金(?:が|は)?(?:安く|高く|減|かか|戻).*$|(?:教えて(?:ください)?|について|制度とは|って何|とは何|どうなる(?:の)?|ですか|になりますか|できますか|知りたい)$")
PAT=re.compile(r"[一-龯々ヶぁ-ゖァ-ヺーa-z0-9]+")
JUNK={"税金","税額","控除","申告","所得","必要","購入","関係","適用","いくら","どう","だった","どうなる","安く","なる","買っ","質問","でき","ない"}
TAX=re.compile(r"税|控除|所得|申告|扶養|年末調整|相続|贈与|源泉徴収|還付|認定|免税|帳簿")
LINK_HEADING=re.compile(r"関連(?:コード|リンク|情報)|QAリンク|お問い合わせ|根拠法令")
ARCHIVE_BODY=re.compile(r"^\s*\[?(?:過年度|過去分|廃止済み)")

def phrase_parts(q):
    s=norm(q).rstrip("。！？?! ")
    s=FRAME.sub("",s)
    s=re.sub(r"(?:令和|平成|昭和)\s*(?:元|\d{1,2})年(?:分|度)?|(?:19|20)\d{2}年(?:分|度)?"," ",s)
    # Split particles only after written words; do not split an entire kanji compound.
    s=re.sub(r"(?<=[一-龯々ヶァ-ヺー])(?:から|まで|では|には|への|について|で|に|を|が|は|と|の)(?=[一-龯々ヶぁ-ゖァ-ヺー]|$)"," ",s)
    phrases=[]
    for w in PAT.findall(s):
        w=re.sub(r"[ぁ-ゖ]+$","",w) if re.search(r"[一-龯々ヶァ-ヺー]",w) else w
        if 2<=len(w)<=30 and w not in JUNK and not w.isdigit() and re.search(r"[一-龯々ヶァ-ヺーa-z]",w):
            phrases.append(w)
    return list(dict.fromkeys(phrases))[:10]

def grams(w):
    return [w] if len(w)<=3 else list(dict.fromkeys(w[i:i+3] for i in range(len(w)-2)))

def body_windows(s):
    # Preserve exact original substrings, including footnotes and table text.
    for m in re.finditer(r"[^。\n]+[。]?",s):
        sentence=m[0].strip()
        if not sentence:continue
        for start in range(0,len(sentence),220):
            chunk=sentence[start:start+300].strip()
            if chunk:yield chunk
            if start+300>=len(sentence):break

class PassageIndex:
    def __init__(self, pages):
        self.pages={p["code"]:p for p in pages}
        self.db=sqlite3.connect(":memory:",check_same_thread=False)
        self.lock=threading.Lock()
        self.db.execute("create virtual table passage using fts5(code UNINDEXED, heading UNINDEXED, original UNINDEXED, words, tokenize='unicode61')")
        self.db.execute("create table edge(src TEXT, dst TEXT, PRIMARY KEY(src,dst)) WITHOUT ROWID")
        self.db.execute("create index reverse_edge on edge(dst)")
        rows=[]; edges=[]
        for p in self.pages.values():
            code=p["code"]
            for h,s in source_sections(p):
                if LINK_HEADING.search(h):continue
                for quote in body_windows(s):
                    # 2-grams support short Japanese words such as 薬局 without
                    # relying on a whitespace tokenizer or title lookup.
                    normalized=norm(h+" "+quote)
                    terms=[w[i:i+n] for w in PAT.findall(normalized) for n in (2,3) for i in range(len(w)-n+1)]
                    if terms: rows.append((code,h,quote," ".join(terms)))
            for edge in p.get("related",[]):
                if not isinstance(edge,dict):continue
                dst=edge.get("code"); target=self.pages.get(dst)
                if dst!=code and target and edge.get("url")==target["url"]: edges.append((code,dst))
        with self.db:
            self.db.executemany("insert into passage values (?,?,?,?)",rows)
            self.db.executemany("insert or ignore into edge values (?,?)",edges)
        self.db.execute("pragma query_only=1")
        self.stats={"articles":len(self.pages),"passages":len(rows),"links":len(set(edges))}

    def find(self,q,year=None,category=None,limit=6,*,semantic=()):
        s=norm(q)
        raw=phrase_parts(q)
        expansion=list(dict.fromkeys(v for k,values in BRIDGES.items()
                                     if k in s and (k!="実家" or re.search(r"売|譲渡|相続|空き家|税",s))
                                     for v in values))
        if not raw and not expansion:return []
        if not TAX.search(s) and not expansion and (len(raw)!=1 or len(raw[0])<3):return []
        terms=list(dict.fromkeys(g for w in raw+expansion for g in grams(w)))[:70]
        if not terms:return []
        arg=" OR ".join('"'+x+'"' for x in terms)
        def allowed(code):
            p=self.pages[code]
            if category and category not in tax_categories(p.get("tax_category")):return False
            if (p.get("variant")=="historical_archive" or ARCHIVE.search(p["title"]+" "+p["url"]) or ARCHIVE_BODY.search(p["body"])):
                return year is not None and year in years(p["body"])
            return True
        def match(h,quote):
            hay=norm(quote)
            raw_hits=[w for w in raw if w in hay]
            expanded=[w for w in expansion if w in hay and w not in raw_hits]
            if not raw_hits and not expanded:return 0
            if expansion and not expanded and raw_hits and all(w in BRIDGES for w in raw_hits):
                # A venue word alone should not rank a different use above the
                # intended topic (e.g. loyalty points at a drugstore).
                return sum(min(len(w),8) for w in raw_hits)
            return sum(min(len(w),8)*4 for w in raw_hits)+sum(min(len(w),8)*3 for w in expanded)
        with self.lock:
            hits=list(self.db.execute("select code,heading,original,bm25(passage) from passage where passage match ? order by 4, rowid limit 480",(arg,)))
        best={}
        for code,h,quote,bm in hits:
            if not allowed(code): continue
            strength=match(h,quote)
            if not strength:continue
            title=norm(self.pages[code]["title"])
            title_bonus=max((min(len(w),8) for w in raw+expansion if w in title),default=0)
            # Prefer concise substantive passages over navigation / filing metadata.
            penalty=3 if re.search(r"提出書類|手続|手続き",h) else 0
            if year is None and re.search(r"経過措置|令和元年分まで|平成\d+年分まで",quote):penalty+=6
            # A tax category mentioned explicitly must stay in that context.
            # For colloquial individual inquiries, deemphasize corporate-only
            # results without removing legitimate uses from the whole index.
            if self.pages[code].get("tax_category") in {"法人税","印紙税","国際税務"} and not re.search(r"法人|会社|印紙|海外|国際|事業者|消費税",s):penalty+=12
            key=(strength+title_bonus-penalty,-bm)
            if code not in best or key>best[code][0]:best[code]=(key,h,quote)
        if not best:return []
        order=sorted(best,key=lambda c:best[c][0],reverse=True)
        peak=best[order[0]][0][0]
        order=[c for c in order if best[c][0][0]>=max(5,peak*.42)][:max(3,limit)]
        # One hop, never traverse a related-link chain or a foreign URL. Only
        # promote linked documents with independent support in a passage or title.
        rel=defaultdict(int)
        for seed in order[:3]:
            with self.lock:
                linked=list(self.db.execute("select dst from edge where src=? union select src from edge where dst=?",(seed,seed)))
            for (code,) in linked:
                if allowed(code):rel[code]+=1
        chosen=[]
        def add(code):
            if code not in chosen and len(chosen)<limit:chosen.append(code)
        floor=max(5,peak*.42)
        for code in order[:2]:add(code)
        related_order=sorted(rel,key=lambda c:(best.get(c,((0,0),))[0],rel[c],c),reverse=True)
        for code in related_order[:3]:
            if code in best and best[code][0][0]>=floor:add(code)
        for code in order:add(code)
        # A popular generic link alone is not enough to enter results. Include
        # only related documents with a lexical match or corroboration by two seeds.
        for code in sorted(rel,key=lambda c:-rel[c]):
            if rel[code]>=2 and len(chosen)<limit and (not expansion or any(w in norm(self.pages[code]["title"]) for w in expansion) or bool(re.search(r"控除|特例|対象",self.pages[code]["title"]))):
                add(code)
        # Fuse ranks, not incomparable raw scores. Keep the first two independently
        # supported passages, and let semantic retrieval only reorder the verified pool.
        sql_rank={c:i for i,c in enumerate(chosen,1)}
        vector_rank={c:i for i,c in enumerate(semantic,1)}
        tail=sorted(chosen[2:],key=lambda c:-(2/(12+sql_rank[c])+
                                             (1/(12+vector_rank[c]) if c in vector_rank else 0)))
        out=[]
        for code in chosen[:2]+tail:
            p=self.pages[code]
            row={k:p.get(k) for k in ("code","url","title","law_as_of")}
            row["reference_only"]=True
            if code in best:
                _,heading,quote=best[code]
                row.update(reference_quote=quote,heading=heading,reference_match="body")
            else:row["reference_match"]="official_related"
            out.append(row)
        return out
