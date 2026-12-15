"""Normalize public NTA Tax Answer snapshots. No network."""
import argparse, hashlib, json, pathlib, re, sqlite3, unicodedata
from contextlib import closing
from datetime import date
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit
from fetch import ROOT, BASE, PAGE, decode, jsonwrite, now
VOID=set("area base br col embed hr img input link meta param source track wbr".split())
BLOCK=set("address blockquote caption dd div dl dt h1 h2 h3 h4 h5 h6 hr li ol p section table tr ul".split())
SKIP=set("script style noscript template nav footer button svg".split())
SKIP_CLASS=set("breadcrumb feedback page-top-link page-top info-btn".split())
STOP=("お問い合わせ先","お問合せ先","この情報はお役に立ちましたか")
CODE_PATTERN=re.compile(r"No[\s.．]*\s*(\d{4}(?:-\d+)*)",re.I)
DATE_PATTERN=re.compile(r"(令和|平成|昭和)\s*(元|\d{1,2})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日\s*(?:現在)?\s*(?:の)?\s*法令等?")
ERA_START={"令和":2018,"平成":1988,"昭和":1925}
def clean(s):
    return re.sub(r"[ \t\u3000]+"," ",s).strip()
def lines(s):
    return "\n".join(clean(x) for x in s.splitlines() if clean(x))
class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack=[]
        self.body_at=None
        self.skip_at=None
        self.title=""
        self.groups=[{"heading":"","parts":[]}]
        self.links=[]
        self.heading=None
        self.h1=False
        self.a=None
        self.done=False
        self.tables=[]
        self.table_stack=[]
    def add(self,x):
        self.groups[-1]["parts"].append(x)
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag not in VOID:self.stack.append(tag)
        if self.body_at is None and attrs.get("id") in {"contents","main-contents"}:
            self.body_at=len(self.stack)
        if self.body_at is None or self.done:return
        if self.skip_at is not None:return
        if tag in SKIP or attrs.get("aria-hidden")=="true" or (SKIP_CLASS | {"panel-title"}) & set(attrs.get("class","").split()):
            if tag not in VOID:self.skip_at=len(self.stack)
            return
        if tag=="table":
            table={"heading":self.groups[-1]["heading"],"rows":[]}
            self.tables.append(table)
            self.table_stack.append([table,None,None])
        if self.table_stack:
            table=self.table_stack[-1]
            if tag=="tr":
                row=[]
                table[0]["rows"].append(row)
                table[1]=row; table[2]=None
            if tag in ("td","th") and table[1] is not None:
                try:
                    span={k:max(1,min(256,int(attrs.get(k,1)))) for k in ("rowspan","colspan")}
                except (ValueError,TypeError):
                    span={"rowspan":1,"colspan":1}
                cell={"kind":"header" if tag=="th" else "data","text":"",**span}
                table[1].append(cell)
                table[2]=cell
            elif tag in BLOCK | {"br"} and table[2] is not None:
                table[2]["text"]+="\n"
        if tag=="h1":
            self.h1=True
        elif tag=="h2":
            self.heading=[]
        elif tag=="a":
            self.a=[attrs.get("href",""),[]]
        elif tag in BLOCK or tag=="br":
            self.add("\n")
        elif tag in ("td","th"):
            self.add(" | ")
        # Images/assets are excluded; the text parser does no OCR.
    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        if tag not in VOID:self.handle_endtag(tag)
    def handle_endtag(self,tag):
        if tag not in self.stack:return
        i=max(i for i,x in enumerate(self.stack) if x==tag)
        if self.body_at is not None and not self.done:
            if self.skip_at is not None:
                if i<self.skip_at:self.skip_at=None
            elif i>=self.body_at:
                if self.table_stack:
                    table=self.table_stack[-1]
                    if tag in ("td","th") and table[2] is not None:
                        table[2]["text"]=lines(table[2]["text"])
                        table[2]=None
                    elif tag=="tr":
                        table[1]=None
                    elif tag=="table":
                        self.table_stack.pop()
                    elif tag in BLOCK and table[2] is not None:
                        table[2]["text"]+="\n"
                if tag=="h1":
                    self.h1=False
                elif tag=="h2" and self.heading is not None:
                    h=clean("".join(self.heading))
                    self.heading=None
                    if any(x in h for x in STOP):
                        self.done=True
                    else:
                        self.groups.append({"heading":h,"parts":[]})
                elif tag=="a" and self.a:
                    self.links.append((self.a[0],clean("".join(self.a[1])),self.groups[-1]["heading"]))
                    self.a=None
                elif tag in BLOCK:
                    self.add("\n")
            else:
                self.done=True
        del self.stack[i:]
    def handle_data(self,s):
        if self.body_at is None or self.done or self.skip_at is not None:return
        s=re.sub(r"\s+"," ",s)
        if self.table_stack and self.table_stack[-1][2] is not None:
            self.table_stack[-1][2]["text"]+=s
        if self.h1:self.title+=s
        elif self.heading is not None:self.heading.append(s)
        else:
            self.add(s)
            if self.a:self.a[1].append(s)
def parse(source,meta):
    m=PAGE.fullmatch(meta["path"])
    if m is None or meta["url"]!=BASE+meta["path"]:
        raise ValueError("noncanonical metadata URL")
    code=m[2]
    parser=PageParser()
    parser.feed(decode(source))
    title=clean(parser.title)
    match=CODE_PATTERN.search(unicodedata.normalize("NFKC",title))
    warnings=[]
    if match is None or match[1]!=code:
        raise ValueError("page h1 code mismatch/missing")
    sections=[]
    for g in parser.groups:
        s=lines("".join(g["parts"]))
        if s:sections.append({"heading":g["heading"],"text":s})
    body="\n\n".join((g["heading"]+"\n" if g["heading"] else "")+g["text"] for g in sections)
    if len(body)<40:
        raise ValueError("page body missing")
    dt=DATE_PATTERN.search(unicodedata.normalize("NFKC",body))
    asof=None
    if dt:
        try:asof=date(ERA_START[dt[1]]+(1 if dt[2]=="元" else int(dt[2])),int(dt[3]),int(dt[4])).isoformat()
        except ValueError:warnings.append("invalid_law_as_of")
    else:warnings.append("law_as_of_missing")
    tax=next((g["text"] for g in sections if g["heading"]=="対象税目"),"")
    if not tax:warnings.append("tax_category_missing")
    laws=[p for g in sections if g["heading"].startswith("根拠法令") for p in g["text"].splitlines()]
    if not laws:warnings.append("laws_missing")
    related={}
    for href,label,heading in parser.links:
        if not href or not label or href.startswith(("#","javascript:","mailto:","tel:")):continue
        u=urlsplit(urljoin(meta["url"],href))
        if u.scheme not in {"https","http"} or u.netloc.lower()!="www.nta.go.jp":continue
        target=PAGE.fullmatch(u.path)
        if not target and not heading.startswith(("関連","QA","根拠法令")):continue
        url=urlunsplit(("https","www.nta.go.jp",u.path,"",u.fragment))
        if url==meta["url"]:continue
        related.setdefault(url,{"code":target[2] if target else None,"title":label,"url":url})
    return {k:meta[k] for k in ("url","fetched_at","sha256")}|{"code":code,"title":title,"tax_category":tax or m[1],"tax_category_slug":m[1],"law_as_of":asof,"law_as_of_display":dt[0] if dt else None,"body":body,"sections":sections,"tables":parser.tables,"laws":laws,"related":list(related.values()),"warnings":warnings,"source":"国税庁 タックスアンサー","variant":"historical_archive" if m[1].startswith(("archive","past")) else "published_current"}
def _sync():
    raw=ROOT/"raw"
    catalog=ROOT/"index.json"
    if not catalog.exists():raise ValueError("fetch index first")
    idx=json.loads(catalog.read_text(encoding="utf-8"))
    paths=idx["paths"]
    candidates=[]
    failures=[]
    failed_at={}
    fetch_log=ROOT/"fetch_failures.jsonl"
    if fetch_log.exists():
        for line in fetch_log.read_text(encoding="utf-8").splitlines():
            try:
                event=json.loads(line)
                failed_at[event["url"]]=event
            except (ValueError,KeyError):
                # The live single writer may be committing the last line.
                continue
    with closing(sqlite3.connect(ROOT/"tax_answer.sqlite3")) as db, db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript("""
CREATE TABLE IF NOT EXISTS pages(
code TEXT PRIMARY KEY,title TEXT NOT NULL,tax_category TEXT NOT NULL,
url TEXT UNIQUE NOT NULL,law_as_of TEXT,body TEXT NOT NULL,sha256 TEXT NOT NULL,
variant TEXT NOT NULL,record_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS revisions(
url TEXT NOT NULL,sha256 TEXT NOT NULL,fetched_at TEXT NOT NULL,
law_as_of TEXT,record_json TEXT NOT NULL,PRIMARY KEY(url,sha256));
CREATE TABLE IF NOT EXISTS collection_status(
url TEXT PRIMARY KEY,status TEXT NOT NULL,detail TEXT,checked_at TEXT NOT NULL);
""")
        for p in paths:
            m=PAGE.fullmatch(p)
            name=m[1]+"__"+m[2]
            path=raw/(name+".json")
            if not path.exists():
                problem=failed_at.get(BASE+p)
                failures.append({"url":BASE+p,"code":m[2],"status":"fetch_failed" if problem else "not_cached","detail":problem["reason"] if problem else None})
                continue
            try:
                meta=json.loads(path.read_text(encoding="utf-8"))
                problem=failed_at.get(BASE+p)
                if problem and problem["run"]>meta.get("checked_at",meta.get("fetched_at","")):
                    failures.append({"url":BASE+p,"code":m[2],"status":"current_unverified","detail":problem["reason"]})
                    continue
                if not re.fullmatch(re.escape(name)+r"__[0-9a-f]{64}\.htm",meta["file"]):raise ValueError("invalid raw snapshot name")
                source=(raw/meta["file"]).read_bytes()
                if hashlib.sha256(source).hexdigest()!=meta["sha256"]:raise ValueError("raw checksum mismatch")
                row=parse(source,meta)
                candidates.append(row)
                db.execute("INSERT OR IGNORE INTO revisions VALUES(?,?,?,?,?)",(row["url"],row["sha256"],row["fetched_at"],row["law_as_of"],json.dumps(row,ensure_ascii=False)))
            except (OSError,ValueError,KeyError,LookupError) as e:
                failures.append({"url":BASE+p,"code":m[2],"status":"parse_failed","detail":str(e)[:300]})
        selected={}
        conflicted=set()
        for row in candidates:
            code=row["code"]
            if code in conflicted:
                failures.append({"url":row["url"],"code":code,"status":"duplicate_conflict","detail":"same code points to different official pages"})
            elif code in selected and row["sha256"]!=selected[code]["sha256"]:
                prior=selected.pop(code)
                conflicted.add(code)
                failures.extend({"url":r["url"],"code":code,"status":"duplicate_conflict","detail":"same code points to different official pages"} for r in (prior,row))
            elif code not in selected:
                selected[code]=row
            else:
                failures.append({"url":row["url"],"code":code,"status":"duplicate_exact","detail":"identical content already indexed"})
        rows=list(sorted(selected.values(),key=lambda r:r["code"]))
        db.execute("DELETE FROM pages") # Exported view only; revisions retained.
        db.execute("DELETE FROM collection_status")
        for row in rows:
            db.execute("INSERT INTO pages VALUES(?,?,?,?,?,?,?,?,?)",tuple(row[k] for k in ("code","title","tax_category","url","law_as_of","body","sha256","variant"))+(json.dumps(row,ensure_ascii=False),))
            db.execute("INSERT INTO collection_status VALUES(?,?,?,?)",(row["url"],"collected",None,now()))
        for f in failures:db.execute("INSERT OR REPLACE INTO collection_status VALUES(?,?,?,?)",(f["url"],f["status"],f["detail"],now()))
    jsonwrite(ROOT/"pages.json",rows)
    report={"generated_at":now(),"index_sha256":idx["sha256"],"index_urls":len(paths),"index_codes":len({PAGE.fullmatch(x)[2] for x in paths}),"exported":len(rows),"law_as_of_count":sum(bool(x["law_as_of"]) for x in rows),"laws_count":sum(bool(x["laws"]) for x in rows),"missing":failures}
    jsonwrite(ROOT/"collection_report.json",report)
    print(json.dumps({k:v for k,v in report.items() if k!="missing"}))
def sync():
    ROOT.mkdir(exist_ok=True,parents=True)
    with closing(sqlite3.connect(ROOT/"parser_lock.sqlite3",timeout=15)) as lock, lock:
        lock.execute("BEGIN IMMEDIATE")
        _sync()
if __name__=="__main__":sync()
