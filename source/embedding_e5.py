"""CPU-only multilingual-E5-small. Caches only validated public passage vectors."""
from contextlib import closing
import hashlib, json, os, re, sqlite3
from pathlib import Path
import numpy as np
from fetch_e5 import FILES,MODEL_DIR,REPO,REV,verify
from retrieval import ROOT,source_sections

DIMS=384
PROFILE="tax-e5-section-v1-max256-single-passage"
CACHE=ROOT/".vector-cache"/"e5.sqlite3"

def doc_passages(page):
    title=f"{page['title']} / {page.get('tax_category') or ''}"
    sect=[(h,s) for h,s in source_sections(page) if h not in {"対象税目","根拠法令等","関連リンク","関連コード"}]
    if not sect: return [title]
    result=[title]
    # Keep representative overview/eligibility and caveat sections distinct; not used as quotes.
    representatives=[]
    for pos,(h,s) in enumerate(sect):
        rank=2+pos
        if re.search("概要|対象者|適用要件|対象と",h): rank=pos/100
        elif re.search("注意|例外|特例|計算|控除額",h): rank=1+pos/100
        representatives.append((rank,h,s))
    for _,h,s in sorted(representatives)[:3]:
        result.append(title+"\n"+h+"\n"+s[:750])
    return result

def cache_id(passages):
    return hashlib.sha256((REV+"\n"+PROFILE+"\n"+json.dumps(passages,ensure_ascii=False)).encode("utf-8")).hexdigest()

class Encoder:
    def __init__(self,path=MODEL_DIR):
        if not all(verify(path/name,name) for name in FILES):
            raise FileNotFoundError("verified local E5 assets required")
        if {f.name for f in path.iterdir() if f.is_file()}!=set(FILES):
            raise ValueError("unexpected E5 asset")
        os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1",HF_HUB_DISABLE_IMPLICIT_TOKEN="1",DO_NOT_TRACK="1")
        import torch
        from transformers import AutoModel,AutoTokenizer
        self.torch=torch
        torch.set_num_threads(min(4,os.cpu_count() or 1))
        kw={"local_files_only":True,"trust_remote_code":False}
        self.tokenizer=AutoTokenizer.from_pretrained(str(path),**kw)
        self.model=AutoModel.from_pretrained(str(path),use_safetensors=True,**kw).to("cpu").eval()
    def encode(self,strings,kind):
        if kind not in {"query","passage"}: raise ValueError("invalid prefix")
        strings=[kind+": "+x for x in strings]
        with self.torch.inference_mode():
            fields=self.tokenizer(strings,padding=True,truncation=True,max_length=256,return_tensors="pt")
            hidden=self.model(**fields).last_hidden_state
            mask=fields["attention_mask"].unsqueeze(-1)
            vecs=(hidden*mask).sum(dim=1)/mask.sum(dim=1)
            out=self.torch.nn.functional.normalize(vecs,p=2,dim=1).float().numpy()
        if not np.isfinite(out).all() or out.shape!=(len(strings),DIMS): raise ValueError("invalid embedding")
        return out

class Dense:
    def __init__(self,pages,cache=CACHE,encoder=None):
        self.encoder=encoder or Encoder()
        cache=Path(cache)
        cache.parent.mkdir(parents=True,exist_ok=True)
        self.spans=[]; groups=[]; length=0
        todo=[]
        with closing(sqlite3.connect(cache,timeout=30)) as db:
            db.execute("CREATE TABLE IF NOT EXISTS vectors(cache_key TEXT PRIMARY KEY, payload BLOB NOT NULL)")
            for idx,page in enumerate(pages):
                passages=doc_passages(page)
                n=len(passages)
                key=cache_id(passages)
                self.spans.append(length)
                length+=n
                row=db.execute("SELECT payload FROM vectors WHERE cache_key=?",(key,)).fetchone()
                if row and len(row[0])==n*DIMS*4:
                    arr=np.frombuffer(row[0],dtype="<f4").reshape(n,DIMS)
                    if np.isfinite(arr).all() and np.allclose(np.linalg.norm(arr,axis=1),1,atol=.002):
                        groups.append(arr)
                        continue
                groups.append(None)
                todo.append((idx,key,passages))
            self.cache_hits=len(groups)-len(todo)
            self.cache_misses=len(todo)
            while todo:
                subset,todo=todo[:8],todo[8:]
                encoded=self.encoder.encode([x for _,_,txt in subset for x in txt],"passage")
                off=0
                for idx,key,txt in subset:
                    n=len(txt)
                    arr=encoded[off:off+n]
                    off+=n
                    groups[idx]=arr
                    db.execute("INSERT OR REPLACE INTO vectors VALUES(?,?)",(key,arr.astype("<f4").tobytes()))
                db.commit()
        self.matrix=np.concatenate(groups).astype(np.float32)
    def scores(self,q):
        v=self.encoder.encode([q],"query")[0]
        cs=(self.matrix*v).sum(axis=1)
        return np.maximum.reduceat(cs,self.spans)
