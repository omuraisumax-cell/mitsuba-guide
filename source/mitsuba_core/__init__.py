"""Mitsuba Core v1. In-process API: read-only public knowledge, explicit facts, no session store."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from threading import RLock
from urllib.parse import urlsplit

from . import engine
from retrieval import Corpus, norm, source_sections, years

API_VERSION = "mitsuba-core/v1"

def revision(value):
    return sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()

def official(url):
    if type(url) is not str:
        return False
    u=urlsplit(url)
    return u.scheme=="https" and u.netloc=="www.nta.go.jp" and u.path.startswith(("/taxes/","/users/","/publication/"))

def _envelope(result):
    return {"api_version":API_VERSION,**result}

class MitsubaCore:
    """A caller-owned object. Keep a separate object and history per app/security context.

    The structured methods never start an LLM, session, web server, download or outbound request.
    A trusted browser adapter may pass a separately configured local model to the chat pipeline.
    This Python API does not elevate OS permissions or provide process isolation.
    """
    def __init__(self, corpus_path=engine.CORPUS, *, embedding=False):
        ctx=Corpus(Path(corpus_path))
        if embedding:
            from embedding_e5 import Dense
            ctx.embedding=Dense(ctx.pages)
        self._initialize(engine.Answerer(ctx,answer_mode="e5_hybrid" if embedding else "bm25"))

    def _initialize(self, service):
        from phase2.oracle import Oracle
        from phase2.rules import REQ,CODE
        self._service=service
        self._dialogue=Oracle(service)
        self._schema=dict(REQ)
        self._primary=dict(CODE)
        self._sync=RLock()
        from phase2.corpus.core_expansion_salary import source_record
        self._salary_tables={y:source_record(y) for y in (2024,2025,2026)}
        self._articles={p["code"]:{"source_revision":revision(p),
                      "law_as_of":p.get("law_as_of"),"code":p["code"],
                      "title":p["title"],"url":p["url"]} for p in service.corpus.pages}
        self._metadata={"api_version":API_VERSION,
                         "corpus_sha256":service.corpus.fingerprint,
                         "year_catalog_revision":revision(self._dialogue.records),
                         "rule_revision":sha256((engine.ROOT/"phase2/rules/__init__.py").read_bytes()).hexdigest(),
                         "article_count":len(self._articles),
                         "year_source_count":len({x["id"] for x in self._dialogue.records}|{x["id"] for x in self._salary_tables.values()}),
                         "structured_salary_tables_revision":revision(self._salary_tables)}

    @classmethod
    def _from_browser(cls, service):
        instance=cls.__new__(cls)
        instance._initialize(service)
        return instance

    def metadata(self):
        return deepcopy(self._metadata)

    def search(self, query, *, tax_year=None, category=None, limit=5):
        if type(limit) is not int or not 1<=limit<=20:
            raise ValueError("limit")
        q,y,c,_=engine.clean_input({"question":query,"year":tax_year,"category":category})
        from phase2.oracle import NONPUBLIC_REQUEST,ACTION_REQUEST
        if engine.PRIVATE.search(norm(q)) or NONPUBLIC_REQUEST.search(norm(q)) or ACTION_REQUEST.search(norm(q)):
            return _envelope({"status":"ABSTAIN","reason":"out_of_scope","sources":[]})
        if c and c not in self._service.corpus.cats:
            return _envelope({"status":"ABSTAIN","reason":"unknown_category","sources":[]})
        with self._sync:
            ranked=self._service.corpus.rank(q,y,c,limit=limit,mode=self._service.answer_mode,
                                             reranker=self._service.reranker)
        hits=[{**self._articles[p["code"]],"candidate_only":True} for p in ranked]
        title_hits=[{**self._articles[self._service.corpus.pages[i]["code"]],"candidate_only":True,"tax_category":self._service.corpus.pages[i].get("tax_category")} for i in self._service.corpus.title_index.exact(q)]
        return _envelope({"status":"CANDIDATES","requested_year":y,"sources":hits,"title_matches":title_hits,"title_match_count":len(title_hits)})

    def resolve_applicability(self, text, *, tax_year=None):
        """Resolve the requested year, not whether any particular rule applies."""
        q,y,_,_=engine.clean_input({"question":text,"year":tax_year})
        # The year of an event is not by itself a selected income-tax year.
        explicit=set(years(" ".join(engine.EXPLICIT_YEAR.findall(norm(q)))))
        if len(explicit)>1 or (y is not None and explicit and y not in explicit):
            return _envelope({"status":"CLARIFY","reason":"conflicting_year","tax_year":None})
        if y is None and len(explicit)==1:
            y=next(iter(explicit))
        if y is None:
            return _envelope({"status":"CLARIFY","reason":"year_required","tax_year":None})
        if y not in (2024,2025,2026):
            return _envelope({"status":"ABSTAIN","reason":"year_not_supported","tax_year":y})
        return _envelope({"status":"YEAR_SELECTED","tax_year":y,"applicability_verified":False})

    def evaluate_rule(self, topic, *, tax_year, facts):
        from phase2.rules import evaluate
        if type(topic) is not str or topic not in self._schema:
            return _envelope({"status":"ABSTAIN","reason":"unsupported_topic"})
        allowed=set(self._schema[topic])|{"resident_ordinary"}
        if topic=="dependent": allowed.add("co_resident_parent")
        if type(facts) is not dict or set(facts)-allowed:
            raise ValueError("only named rule input fields are accepted")
        for k,value in facts.items():
            if k=="expenses":
                if type(value) is not list or len(value)>100:
                    raise ValueError("expenses")
                if not all(type(row) is dict and set(row)=={"paid","reimbursed"} and all(type(v) is int for v in row.values()) for row in value):
                    raise ValueError("use numeric paid/reimbursed pairs")
            elif type(value) not in (bool,int):
                raise ValueError("rule input must be boolean or integer")
        out=evaluate(topic,tax_year,deepcopy(facts))
        if out.get("status")!="answered":
            return _envelope({"status":"CLARIFY" if out.get("required") else "ABSTAIN",
                "reason":out.get("reason"),"missing":list(out.get("required",[])),"tax_year":tax_year})
        primary=self._articles.get(self._primary[topic])
        supplied=out.get("sources",[])
        if not primary or not official(primary["url"]) or not any(s.get("code")==primary["code"] and s.get("url")==primary["url"] for s in supplied):
            return _envelope({"status":"ABSTAIN","reason":"primary_source_unverified","tax_year":tax_year})
        # Sources that are not pinned in either catalogue are not represented as verified.
        refs=[deepcopy(primary)]
        for s in supplied:
            p=self._articles.get(s.get("code"))
            if p and p!=primary and p["url"]==s.get("url") and official(p["url"]):
                refs.append(deepcopy(p))
                continue
            table=self._salary_tables.get(tax_year)
            if topic=="salary" and table and s.get("source_sha256")==table["sha256"] and s.get("url")==table["url"] and official(table["url"]):
                refs.append({"url":table["url"],"title":s.get("title"),"tax_year":tax_year,
                             "page":table["physical_page"],"source_revision":revision(table),"source_sha256":table["sha256"]})
                continue
            match=next((d for d in self._dialogue.records if d.get("url")==s.get("url") and d.get("tax_year")==tax_year and official(d["url"])),None)
            if match:
                refs.append({"url":match["url"],"title":match["title"],"tax_year":tax_year,
                             "law_as_of":match.get("law_as_of"),"effective_from":match.get("effective_from"),
                             "source_revision":revision(match)})
        return _envelope({"status":"ANSWER","tax_year":tax_year,"topic":topic,
                          "result":deepcopy(out["result"]),"sources":refs,
                          "rule_revision":self._metadata["rule_revision"]})

    def verify_quote(self, code, quote, *, source_revision, tax_year=None):
        """Check provenance/exact quote. This never certifies a legal conclusion."""
        if type(code) is not str or type(quote) is not str or not 12<=len(quote)<=650:
            raise ValueError("quote input")
        if tax_year is not None and (type(tax_year) is not int or not 2024<=tax_year<=2026):
            raise ValueError("year outside checked range")
        base={"claim_entailment_verified":False}
        page=self._service.corpus.pages_by_code.get(code)
        meta=self._articles.get(code)
        if page is None or source_revision!=meta["source_revision"] or not official(meta["url"]):
            return _envelope({"status":"ABSTAIN","reason":"source_unknown_or_changed",**base})
        matches=[s for _,s in source_sections(page) if quote in s]
        if not matches:
            return _envelope({"status":"ABSTAIN","reason":"no_exact_quote",**base})
        if any(engine.touches_flat_table(s,quote) for s in matches):
            return _envelope({"status":"ABSTAIN","reason":"ambiguous_table",**base})
        if tax_year is not None and not engine.checks_year(quote,tax_year):
            return _envelope({"status":"ABSTAIN","reason":"year_not_bound_to_quote",**base})
        return _envelope({"status":"QUOTE_VERIFIED","source":deepcopy(meta),"explicit_year_in_quote":tax_year,**base})

    def chat(self, payload):
        """Browser facade. Caller passes only its own bounded transient dialogue.
        The Core creates no conversation, tenant, case or user record."""
        with self._sync:
            return self._dialogue.ask(payload)

    def select_overview(self,payload):
        """Validate a selected topic against the offered official overview candidates."""
        with self._sync:
            return self._dialogue.select_overview(payload)
