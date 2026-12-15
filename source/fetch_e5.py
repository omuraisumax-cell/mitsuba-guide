"""Explicit public model acquisition command. Never called by the server."""
from hashlib import sha1,sha256
from pathlib import Path
from shutil import disk_usage
from urllib.parse import urlsplit
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler, Request

REPO="intfloat/multilingual-e5-small"
REV="614241f622f53c4eeff9890bdc4f31cfecc418b3"
MODEL_DIR=Path(__file__).resolve().parent/".models"/REV
FILES={
 "README.md":(497538,"git","e56327af55e9742caf76bff9ba83b6904cd2003d"),
 "config.json":(655,"git","60a2a84020f1d74cc53ea9e8c4e91cf4af6c2b68"),
 "model.safetensors":(470641600,"sha256","1a55775f53449dac10a2bcbc312469fac40b96d53198c407081a831f81c98477"),
 "sentencepiece.bpe.model":(5069051,"sha256","cfc8146abe2a0488e9e2a0c56de7952f7c11ab059eca145a0a727afce0db2865"),
 "special_tokens_map.json":(167,"git","e0b1d18ecd0ae4ff1d47bd297d910c0cf83e504b"),
 "tokenizer.json":(17082730,"sha256","0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39"),
 "tokenizer_config.json":(443,"git","059214673d9d6d2ee319411e2ffec8c024b816d5"),
}
HOSTS={"huggingface.co","us.aws.cdn.hf.co","cas-bridge.xethub.hf.co"}

def verify(path,key):
    size,kind,digest=FILES[key]
    if not path.is_file() or path.stat().st_size!=size: return False
    if kind=="git":
        h=sha1(f"blob {size}\0".encode())
    else:
        h=sha256()
    with path.open("rb") as f:
        while block:=f.read(4*2**20):
            h.update(block)
    return h.hexdigest()==digest

class Redirects(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        u=urlsplit(newurl)
        if u.scheme!="https" or u.hostname not in HOSTS or u.username or u.password or u.port not in {None,443}:
            raise RuntimeError("download redirect outside official hosts")
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def download():
    if disk_usage(MODEL_DIR.parent.parent).free<5_000_000_000:
        raise RuntimeError("less than 5 GB available")
    MODEL_DIR.mkdir(parents=True,exist_ok=True)
    op=build_opener(ProxyHandler({}),Redirects())
    for key,(size,_,_) in FILES.items():
        path=MODEL_DIR/key
        if verify(path,key):
            print(key,size,"cached-verified",flush=True)
            continue
        if path.exists(): raise RuntimeError("invalid existing asset; untouched")
        tmp=path.with_suffix(path.suffix+".partial")
        if tmp.exists(): raise RuntimeError("prior partial asset; untouched")
        with op.open(Request(f"https://huggingface.co/{REPO}/resolve/{REV}/{key}",headers={"User-Agent":"Ponkun-Local-Model-Setup/1.0","Accept-Encoding":"identity"}),timeout=60) as r:
            if r.status!=200: raise RuntimeError("unexpected status")
            total=0
            with tmp.open("xb") as out:
                while chunk:=r.read(2**20):
                    total+=len(chunk)
                    if total>size: raise RuntimeError("oversized asset")
                    out.write(chunk)
        if not verify(tmp,key): raise RuntimeError("hash or size mismatch")
        tmp.rename(path)
        print(key,size,"download-verified",flush=True)
if __name__=="__main__":
    download()
