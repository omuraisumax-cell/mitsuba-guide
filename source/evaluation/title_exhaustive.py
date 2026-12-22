from pathlib import Path
import collections, json, time, statistics
from mitsuba_core import MitsubaCore
from title_search import title_text, key
from retrieval import source_sections
c=MitsubaCore(Path("collector/data/pages.json"))
idx=c._service.corpus.title_index
start=time.perf_counter(); checks=0; bad=[]; unique={}
for i,p in enumerate(idx.pages):
    t=p["title"]
    assert i in idx.exact(t),(p["code"],t)
    assert i in idx.exact("No."+p["code"]),p["code"]
    for a in range(len(t)-1):
        for b in range(a+2,len(t)+1):
            f=t[a:b]
            possible=unique.get(f)
            if possible is None:
                possible=set(idx.exact(f));unique[f]=possible
            checks+=1
            if i not in possible:bad.append((p["code"],f))
print("exhaustive",len(idx.pages),checks,"unique",len(unique),"miss",len(bad),"seconds",round(time.perf_counter()-start,2),flush=True)
assert not bad,bad[:20]
states=collections.Counter();top1=0;top5=0;visible=0; sampled=collections.Counter(); failures=[]
for i,p in enumerate(idx.pages):
    t=title_text(p["title"])
    ranks=c.search(t,limit=5)
    codes=[x["code"] for x in ranks["sources"]]
    top1+=bool(codes) and codes[0]==p["code"]
    top5+=p["code"] in codes
    assert p["code"] in {x["code"] for x in ranks["title_matches"]},p["code"]
    r=c.chat({"question":t+"について教えて"})
    visible+=p["code"] in {x.get("code") for k in ("title_matches","sources","candidates") for x in r.get(k,[])}
    states[r["decision"]]+=1
    if int(p["code"].split("-")[0])%19==0:sampled[r["decision"]]+=1
    if p["code"] not in {x.get("code") for k in ("title_matches","sources","candidates") for x in r.get(k,[])}:
        failures.append((p["code"],t,r["reason"]))
    if (i+1)%150==0:print("chat",i+1,flush=True)
print("full title top1",top1,"top5",top5,"visible",visible,"states",dict(states),"sample",dict(sampled),"failed",failures[:30],flush=True)
Path("evaluation/title_exhaustive_results.json").write_text(json.dumps({"articles":len(idx.pages),"substring_checks":checks,"unique_substrings":len(unique),"substring_misses":len(bad),"top1":top1,"top5":top5,"visible":visible,"states":dict(states),"sampled":dict(sampled),"failures":failures},ensure_ascii=False,indent=2),encoding="utf-8")
assert visible==len(idx.pages)
