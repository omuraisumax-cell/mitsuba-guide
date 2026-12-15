import argparse, hashlib, json, os, pathlib, re, sqlite3, time, urllib.error, urllib.parse, urllib.request, urllib.robotparser
from contextlib import closing
from datetime import datetime, timezone
from html.parser import HTMLParser
ROOT=pathlib.Path(__file__).parent/"data"
BASE="https://www.nta.go.jp"
INDEX="/taxes/shiraberu/taxanswer/code/index.htm"
PAGE=re.compile(r"/taxes/shiraberu/taxanswer/([a-z0-9_]+)/([0-9]{4}(?:-[0-9]+)*)\.htm$")
UA="PonkunTaxAnswerResearch/1.0"
class IndexParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.paths=set()
        self.skip=[]
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag in {"script","style","template","noscript"}:
            self.skip.append(tag)
            return
        if self.skip or tag!="a" or "hidden" in attrs or attrs.get("aria-hidden")=="true":return
        u=urllib.parse.urlsplit(urllib.parse.urljoin(BASE+INDEX,attrs.get("href") or ""))
        if u.scheme in {"http","https"} and u.netloc=="www.nta.go.jp" and PAGE.fullmatch(u.path):
            self.paths.add(u.path)
    def handle_endtag(self,tag):
        if self.skip and tag==self.skip[-1]: self.skip.pop()
def catalog_paths(index):
    parser=IndexParser()
    parser.feed(decode(index))
    return sorted(parser.paths)
PRIORITY="1120 1122 1124 1180 1191 1195 1199 1410 1900 2260 3302 1211-1 4152 4402 6501 1520 1500 1350 2020 2030 2031 1190 1800 1170 1150 1140 1155 2070 3252 3305 4132 4155 4161 4408 4452 6101 6125 6201 6375 6505 6601".split()
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**k):
        return None
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
last=0.0
def now():
    return datetime.now(timezone.utc).isoformat()
def decode(data):
    m=re.search(rb"\bcharset\s*=\s*[\"']?\s*([a-z0-9_-]+)",data[:8192],re.I)
    enc=(m.group(1).decode("ascii") if m else "utf-8").lower()
    return data.decode("cp932" if enc in ("shift_jis","shift-jis","windows-31j") else enc)
def get(path, headers=None):
    global last
    if path not in {"/robots.txt", INDEX,"/english/notice/index.htm","/chuijiko/copy.htm"} and not PAGE.fullmatch(path):
        raise ValueError("path not in NTA allowlist")
    time.sleep(max(0.0,last+1.10-time.monotonic()))
    last=time.monotonic()
    req=urllib.request.Request(BASE+path,headers={"User-Agent":UA,"Accept":"text/html,text/plain;q=0.9",**(headers or {})})
    with opener.open(req,timeout=15) as r:
        if r.geturl()!=BASE+path:
            raise ValueError("URL changed")
        if r.headers.get_content_type() not in {"text/html","text/plain","application/xhtml+xml"}:
            raise ValueError("unexpected response media type")
        data=r.read(4_000_001)
        if len(data)>4_000_000:
            raise ValueError("response size limit exceeded")
        return data,dict(r.headers)
def jsonwrite(path,obj):
    tmp=path.with_name(path.name+f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf-8")
    for i in range(4):
        try:
            tmp.replace(path)
            break
        except PermissionError:
            if i==3: raise
            time.sleep(.1)
def append(path,obj):
    with path.open("a",encoding="utf-8") as f:
        f.write(json.dumps(obj,ensure_ascii=False)+"\n")
def _collect(refresh=False, limit=None):
    raw=ROOT/"raw"
    raw.mkdir(exist_ok=True,parents=True)
    robots_bytes,_=get("/robots.txt")
    rp=urllib.robotparser.RobotFileParser(BASE+"/robots.txt")
    rp.parse(decode(robots_bytes).splitlines())
    if not rp.can_fetch(UA,BASE+INDEX) or (rp.crawl_delay(UA) or 0)>1.10:
        raise RuntimeError("robots policy blocks study parameters")
    (ROOT/"robots.txt").write_bytes(robots_bytes)
    index,_=get(INDEX)
    paths=catalog_paths(index)
    (ROOT/"index.htm").write_bytes(index)
    if len(paths)<500:
        raise RuntimeError(f"index structure changed: {len(paths)}")
    ranks={c:i for i,c in enumerate(PRIORITY)}
    paths.sort(key=lambda p:(ranks.get(PAGE.fullmatch(p)[2],1000),p))
    jsonwrite(ROOT/"index.json",{"url":BASE+INDEX,"collected_at":now(),"sha256":hashlib.sha256(index).hexdigest(),"paths":paths})
    if limit is not None: paths=paths[:limit]
    fail=ROOT/"fetch_failures.jsonl"
    sid=now()
    successes=0
    for path in paths:
        if not rp.can_fetch(UA,BASE+path):
            append(fail,{"run":sid,"url":BASE+path,"reason":"robots_denied"})
            continue
        m=PAGE.fullmatch(path)
        name=m[1]+"__"+m[2]
        meta=raw/(name+".json")
        old=json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else {}
        f=raw/(name+"__"+old.get("sha256","")+".htm")
        good_cache=f.exists() and old.get("sha256")==hashlib.sha256(f.read_bytes()).hexdigest()
        if not refresh and good_cache:
            continue
        hdr={k:v for k,v in {"If-None-Match":old.get("etag"),"If-Modified-Since":old.get("modified")}.items() if v} if good_cache else {}
        try:
            content,heads=get(path,hdr)
            heads={k.lower():v for k,v in heads.items()}
            sha=hashlib.sha256(content).hexdigest()
            f=raw/(name+"__"+sha+".htm")
            if not f.exists():f.write_bytes(content)
            jsonwrite(meta,{"path":path,"url":BASE+path,"fetched_at":now(),"checked_at":now(),"sha256":sha,"file":f.name,"etag":heads.get("etag"),"modified":heads.get("last-modified")})
            successes+=1
            if successes%10==0: print(f"fetched {successes}/{len(paths)}",flush=True)
        except urllib.error.HTTPError as e:
            if e.code==304 and good_cache:
                jsonwrite(meta,old|{"checked_at":now()})
                continue
            append(fail,{"run":sid,"url":BASE+path,"reason":"http_"+str(e.code)})
            if e.code in {401,403,429,503}:
                raise RuntimeError(f"stopped on HTTP {e.code}; inspect conditions before retry") from None
        except (TimeoutError,urllib.error.URLError,ValueError) as e:
            append(fail,{"run":sid,"url":BASE+path,"reason":type(e).__name__})
            if isinstance(e,(TimeoutError,urllib.error.URLError)): time.sleep(10)
    print(f"indexed={len(paths)} newly_fetched={successes}",flush=True)
def run(refresh=False, limit=None):
    ROOT.mkdir(exist_ok=True,parents=True)
    with closing(sqlite3.connect(ROOT/"collection_lock.sqlite3",timeout=0)) as lock, lock:
        lock.execute("BEGIN IMMEDIATE")
        _collect(refresh,limit)
if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("--refresh",action="store_true")
    a.add_argument("--limit",type=int)
    x=a.parse_args()
    run(x.refresh,x.limit)
    from parse import sync
    sync()
