"""Mitsuba browser adapter. Public tax logic belongs to Mitsuba Core."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs,urlsplit
import argparse, hashlib, json, sys, time, uuid
from pathlib import Path
from medical_calc_api import medical_deduction
from retrieval import ROOT, Corpus, LocalReranker, norm, years
# Compatibility imports for Phase 2 scripts and regression tests.
from mitsuba_core.engine import (
    MODEL,PORT,QWEN_PORT,MODES,CORPUS,BGE,PRIVATE,Answerer,build_evidence,
    basic_api,clean_input,validate,windows,resolve_year,candidate_refs,request_json,infer
)

def make_server(port=PORT,corpus=CORPUS,rerank=False,model_enabled=True,allowed_hosts=(),answer_mode="bm25",embedding_e5=False,phase2_enabled=False,tail_owner=None,intent_qwen=False):
    service=Answerer(Corpus(corpus),answer_mode=answer_mode)
    from mitsuba_core import MitsubaCore
    phase2_service=MitsubaCore._from_browser(service) if phase2_enabled else None
    if intent_qwen:
        if not phase2_enabled or model_enabled:
            raise ValueError("intent assist requires Core and no answer-generating LLM")
        from phase2.intent_assist import assist
        from safety import permit
        from functools import partial
        intent_guard=partial(permit,queue_timeout=4)
    instance=uuid.uuid4().hex
    fnames=("app.py","retrieval.py","title_search.py","phase2/title_overview.py","embedding_e5.py","fetch_e5.py","safety.py","medical_calc_api.py","dated_table.py","ui.html","ui.js","ui.css","mitsuba_core/engine.py","mitsuba_core/__init__.py","phase2/medical_audit.py","phase2/core_answers.py","phase2/corpus/core_expansion_salary.py","phase2/dialog.py","phase2/oracle.py","phase2/filing_guide.py","phase2/intent_assist.py","phase2/concept_overview.py","phase2/followup.py","phase2/overview_picker.py","phase2/passage_search.py","phase2/rules/__init__.py","pwa.js","sw.js","manifest.webmanifest","offline.html","icon-192.png","icon-512.png")
    build=hashlib.sha256(b"\n".join((ROOT/f).read_bytes() for f in fnames if (ROOT/f).is_file())).hexdigest()
    embedding_state={"status":"disabled"}
    if embedding_e5 or answer_mode.startswith("e5"):
        try:
            from embedding_e5 import Dense, REPO, REV
            service.corpus.embedding=Dense(service.corpus.pages)
            embedding_state={"status":"cpu","name":REPO,"rev":REV,"cached_pages":service.corpus.embedding.cache_hits,"new_pages":service.corpus.embedding.cache_misses}
        except Exception as exc:
            embedding_state={"status":"unavailable","error":type(exc).__name__}
            if answer_mode.startswith("e5"): service.answer_mode="bm25"
    bge_state="disabled"
    if rerank or answer_mode in {"rerank","e5_rerank"}:
        try:
            service.reranker=LocalReranker(BGE)
            bge_state="cpu-cached"
        except Exception as exc:
            bge_state="unavailable:"+type(exc).__name__
            if answer_mode in {"rerank","e5_rerank"}: service.answer_mode="bm25"
    if model_enabled:
        from safety import permit
        service.model,service.guard=infer,permit
    assets={"/":("text/html",ROOT/"ui.html"),"/ui.js":("text/javascript",ROOT/"ui.js"),"/ui.css":("text/css",ROOT/"ui.css")}
    if tail_owner is not None:
        assets.update({
            "/manifest.webmanifest":("application/manifest+json",ROOT/"manifest.webmanifest"),
            "/pwa.js":("text/javascript",ROOT/"pwa.js"),
            "/sw.js":("text/javascript",ROOT/"sw.js"),
            "/offline.html":("text/html",ROOT/"offline.html"),
            "/icon-192.png":("image/png",ROOT/"icon-192.png"),
            "/icon-512.png":("image/png",ROOT/"icon-512.png"),
        })
    local_hosts={"127.0.0.1:"+str(port),"localhost:"+str(port)}
    hosts=local_hosts|set(allowed_hosts)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def send_body(self,status,ct,body):
            self.send_response(status)
            self.send_header("Content-Type",ct if ct=="image/png" else ct+"; charset=utf-8")
            self.send_header("Content-Length",str(len(body)))
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Cache-Control","no-store")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; worker-src 'self'; manifest-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body)
        def send_data(self,status,value):
            self.send_body(status,"application/json",json.dumps(value,ensure_ascii=False).encode())
        def authorized_host(self):
            host=self.headers.get("Host")
            if host not in hosts: return False
            if tail_owner is None: return True
            if host in local_hosts and not self.headers.get("X-Forwarded-Host"): return True
            # Tailscale Serve strips caller-supplied identity headers and adds its own.
            return self.headers.get_all("Tailscale-User-Login")==[tail_owner]
        def do_GET(self):
            if not self.authorized_host(): return self.send_data(403,{"error":"host"})
            route=urlsplit(self.path)
            if route.path in assets:
                ct,path=assets[route.path]
                body=path.read_bytes()
                if route.path=="/" and tail_owner is not None:
                    body=body.replace(b"</head>", b'<link rel="manifest" href="/manifest.webmanifest"><link rel="icon" href="/icon-192.png"><meta name="theme-color" content="#174e39"><script defer src="/pwa.js"></script></head>')
                return self.send_body(200,ct,body)
            if route.path=="/api/status":
                return self.send_data(200,{"codename":"mitsuba","count":len(service.corpus.pages),"categories":service.corpus.cats,"bge":bge_state,"embedding":embedding_state,"instance_id":instance,"build_sha256":build,"answer_mode":service.answer_mode,"model":MODEL if service.model else None,"intent_model":MODEL if intent_qwen else None,"corpus_sha256":service.corpus.fingerprint,"passage_search":(phase2_service._dialogue.passage_index.stats if phase2_service and phase2_service._dialogue.passage_index else None)})
            if route.path=="/api/search":
                if self.headers.get("Sec-Fetch-Site")=="cross-site": return self.send_data(403,{"error":"origin"})
                try:
                    qs=parse_qs(route.query,max_num_fields=8)
                    q=qs.get("q",[""])[0]
                    y=qs.get("year",[None])[0]
                    category=qs.get("category",[None])[0]
                    mode=qs.get("mode",["hybrid"])[0]
                    limit=int(qs.get("k",["8"])[0])
                    if not 1<=limit<=20: raise ValueError("invalid k")
                    q,y,category,_=clean_input({"question":q,"year":int(y) if y else None,"category":category})
                    from phase2.oracle import NONPUBLIC_REQUEST,ACTION_REQUEST
                    if PRIVATE.search(norm(q)) or NONPUBLIC_REQUEST.search(norm(q)) or ACTION_REQUEST.search(norm(q)) or mode not in MODES: raise ValueError("invalid search")
                    if mode.startswith("e5") and service.corpus.embedding is None: return self.send_data(503,{"error":"E5 not available"})
                    if mode in {"rerank","e5_rerank"} and service.reranker is None: return self.send_data(503,{"error":"BGE reranker not available"})
                    t=time.perf_counter()
                    ranked=service.corpus.rank(q,y or next(iter(years(q)),None),category,limit=limit,reranker=service.reranker,mode=mode)
                    title_matches=[{k:service.corpus.pages[i].get(k) for k in ("code","url","title","tax_category","law_as_of")} for i in service.corpus.title_index.exact(q)]
                    return self.send_data(200,{"elapsed_ms":round((time.perf_counter()-t)*1000),"rerank":bool(service.reranker),"sources":[{k:p[k] for k in ("code","url","title","tax_category","law_as_of","lexical_score","vector_score","reranker_score")} for p in ranked],"title_matches":title_matches,"title_match_count":len(title_matches)})
                except Exception:
                    return self.send_data(400,{"error":"invalid search"})
            return self.send_data(404,{"error":"not found"})
        def do_POST(self):
            origin=self.headers.get("Origin")
            if (not self.authorized_host() or (origin and origin not in {"http://"+self.headers["Host"],"https://"+self.headers["Host"]}) or self.headers.get("Sec-Fetch-Site")=="cross-site"):
                return self.send_data(403,{"error":"origin"})
            if self.path in {"/api/followup","/api/overview"} and (phase2_service is None or model_enabled): return self.send_data(404,{"error":"not found"})
            if self.path not in {"/api/ask","/api/followup","/api/overview","/api/calculate/medical","/api/calculate/basic-deduction"}: return self.send_data(404,{"error":"not found"})
            if self.headers.get_content_type()!="application/json" or self.headers.get("Transfer-Encoding"): return self.send_data(415,{"error":"JSON only"})
            try:
                n=int(self.headers.get("Content-Length","0"))
                if not 1<=n<=24576: raise ValueError("request too large")
                self.connection.settimeout(10)
                payload=request_json(self.rfile.read(n).decode("utf-8"))
                if self.path=="/api/ask":
                    body=phase2_service.chat(payload) if phase2_service else service.ask(payload)
                    if intent_qwen:
                        body=assist(payload,body,phase2_service.chat,guard=intent_guard)
                    if phase2_service and not model_enabled:
                        from phase2.followup import decorate
                        body=decorate(body)
                elif self.path=="/api/overview":
                    body=phase2_service.select_overview(payload)
                elif self.path=="/api/followup":
                    from phase2.followup import answer
                    body=answer(payload,service.corpus.pages_by_code)
                elif self.path=="/api/calculate/medical": body=medical_deduction(payload)
                else: body=basic_api(payload,service.corpus.pages_by_code)
                self.connection.settimeout(20)
                return self.send_data(200,body)
            except (ValueError,UnicodeError,TimeoutError): return self.send_data(400,{"error":"質問・年分の入力を確認してください。"})
    server=ThreadingHTTPServer(("127.0.0.1",port),Handler)
    server.app=service
    return server

def enforce_local_process():
    blocked={"socket.sendto","socket.gethostbyname","socket.gethostbyaddr","socket.getnameinfo"}
    def audit(event,args):
        if event in blocked:
            raise PermissionError("non-local socket operation blocked")
        if event=="socket.getaddrinfo" and (args[0] not in {"127.0.0.1",None} or args[1] not in {QWEN_PORT,8188,0,None}):
            raise PermissionError("unapproved DNS or port")
        if event=="socket.connect":
            a=args[1]
            if not isinstance(a,tuple) or len(a)!=2 or a[0]!="127.0.0.1" or a[1] not in {QWEN_PORT,8188}:
                raise PermissionError("outbound network blocked")
        if event=="open" and isinstance(args[0],(str,bytes)):
            name=str(args[0]).replace("\\","/").lower()
            if "/evaluation/" in "/"+name or "/.git/" in "/"+name:
                raise PermissionError("evaluation and repository data not readable from the server")
    sys.addaudithook(audit)

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--port",type=int,default=18850)
    cli.add_argument("--corpus",type=Path,default=CORPUS)
    cli.add_argument("--search-only",action="store_true")
    cli.add_argument("--rerank",action="store_true")
    cli.add_argument("--answer-mode",choices=MODES,default="bm25")
    cli.add_argument("--embedding-e5",action="store_true")
    cli.add_argument("--allow-host",action="append",default=[])
    cli.add_argument("--tail-owner-env",action="store_true")
    cli.add_argument("--intent-qwen",action="store_true")
    args=cli.parse_args()
    if args.intent_qwen: cli.error("The public build does not connect to local or cloud LLMs.")
    from os import environ
    owner=environ.get("MITSUBA_TAIL_OWNER") if args.tail_owner_env else None
    if args.tail_owner_env and not (owner and owner.isascii() and len(owner)<=200 and "@" in owner and args.allow_host):
        cli.error("private PWA requires an exact tailnet owner and host")
    enforce_local_process()
    with make_server(args.port,args.corpus,args.rerank,False,args.allow_host,args.answer_mode,args.embedding_e5,True,owner,args.intent_qwen) as srv:
        print("Mitsuba: http://127.0.0.1:"+str(args.port),flush=True)
        srv.serve_forever()
