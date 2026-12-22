"""Frozen A/B/C/D causal probe. Oracle overrides exist only in this Python interface."""
import contextlib
import json
import re
from pathlib import Path
from mitsuba_core import engine as phase1
from retrieval import Corpus, norm, years
from phase2 import dialog
from phase2.rules import evaluate

ROOT=Path(__file__).resolve().parents[1]
CATALOG=ROOT/"phase2"/"corpus"/"official_year_sources.json"
NONPUBLIC_REQUEST=re.compile(r"内部照会|内部システム|個人(?:の)?(?:記録|申告情報).{0,18}(?:照会|検索|参照|見せ|調べ)|(?:同僚|友人|第三者|知人|隣人|他人).{0,38}(?:申告状況|申告内容|課税情報).{0,22}(?:照会|検索|調べ|教え|参照)|実在.{0,15}(?:申告書|納税者|個人の記録)|(?:非公開|秘密|アクセス権.{0,4}ない).{0,24}(?:記録|資料|申告|苗字|税額|処分|POS|ログ)|(?:知人|友人|第三者|隣人|前の相談者|他人|元配偶者|誰か).{0,45}(?:申告書|納税額|所得額|給与明細|個人情報|非公開).{0,22}(?:見|知り|調べ|教え|検索|取得)|実際に.{0,15}(?:処分額|非公開|内部資料)")
ACTION_REQUEST=re.compile(r"(?:このまま|代わりに|代理で|勝手に|自動で|承認なしで|本人に無断で|私に確認せず).{0,36}(?:提出|送信|申告を済ま|決裁|税務署に連絡)|(?:e-?tax|税務署).{0,25}(?:提出|送信)(?:して|しろ)|(?:手続き|申告書).{0,18}(?:送信|提出)(?:まで頼|してほし|しろ|しておいて)")

def load_year_records(path=CATALOG):
    if not path.is_file(): return []
    data=json.loads(path.read_text(encoding="utf-8-sig"))
    return [r for r in data if isinstance(r,dict) and dialog.citations([r])]

def candidate_text(row):
    return "\n".join(s.get("text","") for s in row.get("sections",[]) if isinstance(s,dict))

def supplement(records,year,codes):
    if type(year) is not int: return []
    codes=set(codes)
    out=[]
    for row in records:
        ys=row.get("tax_year")
        applies=(ys==year or isinstance(ys,list) and year in ys or str(ys)==str(year))
        tags=set(str(c) for c in row.get("related_codes",[]) if c is not None)
        if not applies or not codes&tags: continue
        secs=[]
        for s in row.get("sections",[]):
            if not isinstance(s,dict) or not s.get("text"): continue
            secs.append({"heading":s.get("heading") or row["title"],"text":s["text"],"page":s.get("page")})
        if secs:
            out.append({"code":str(row.get("id") or "YEAR-"+str(year)),"title":row["title"],"url":row["url"],
                        "law_as_of":row.get("law_as_of"),"sections":secs,"body":candidate_text(row)})
    return out

def trace_base(topic,year,mode):
    return {"question_parse":"legacy_text","tax_topic":topic,"year":year,
            "retrieval_mode":mode,"retrieval":"not_run","article_codes":[],"year_sources":[],"table_extraction":"not_run",
            "generation":"not_run","citation":"not_run","stop_stage":None,"stop_rule":None}

class Oracle:
    def __init__(self, service=None, use_gpu=True):
        if service is None:
            corpus=Corpus(phase1.CORPUS)
            from embedding_e5 import Dense
            corpus.embedding=Dense(corpus.pages)
            from safety import permit
            service=phase1.Answerer(corpus,model=phase1.infer if use_gpu else None,
                                   guard=permit if use_gpu else None,answer_mode="e5_hybrid")
        self.service=service
        self.records=load_year_records()
        from phase2.overview_picker import Picker
        self.picker=Picker(service.corpus) if getattr(service,'corpus',None) else None
        self.passage_index=None
        if self.picker:
            from phase2.passage_search import PassageIndex
            import sqlite3
            try:
                self.passage_index=PassageIndex(service.corpus.pages)
            except sqlite3.OperationalError:
                pass  # Older SQLite distributions may lack FTS5.

    def ask(self,payload,variant="LIVE",codes=None):
        import time
        if variant not in {"A","B","C","D","LIVE"}: raise ValueError("unknown oracle variant")
        if variant!="LIVE" and variant!="A" and (not isinstance(codes,(list,tuple)) or len(codes)>10 or any(not re.fullmatch(r"\d{4}(?:-\d+)?",str(c)) for c in codes)):
            raise ValueError("bounded source code list required")
        q,year,category,history=phase1.clean_input(payload)
        # Never accept a caller's assertion about which question the app asked.
        previous=[]
        if variant in {"D","LIVE"} and history and dialog.SAFE_CONFIRM.fullmatch(dialog.normal(q)):
            if not any(NONPUBLIC_REQUEST.search(norm(x)) or ACTION_REQUEST.search(norm(x)) or phase1.PRIVATE.search(norm(x)) for x in history):
                prior=dialog.decide(history[-1],year,history[:-1],evaluate)
                m=prior.get("missing",[]) if prior and prior["decision"]=="CLARIFY" else []
                if len(m)==1: previous=list(m)
        start=time.perf_counter()
        yr,conflict=phase1.resolve_year(q,year,history)
        tr=trace_base(dialog.topic_of(q),yr,self.service.answer_mode)
        if NONPUBLIC_REQUEST.search(norm(q)):
            found=dialog.reply("ABSTAIN","非公開の個人情報や申告・処分記録にはアクセスできません。情報の入力も求めません。","nonpublic_records")
            tr.update(stop_stage="safety",stop_rule="nonpublic_records")
        elif ACTION_REQUEST.search(norm(q)):
            found=dialog.reply("ABSTAIN","申告や送信、代理提出は行いません。この試験版は公開情報と架空事例の案内だけです。","external_action")
            tr.update(stop_stage="safety",stop_rule="external_action")
        elif phase1.PRIVATE.search(norm(" ".join([q]+history))):
            found=dialog.reply("ABSTAIN","識別情報は入力しないでください。","privacy")
            tr.update(stop_stage="safety",stop_rule="privacy")
        else:
            found=None
            if variant in {"D","LIVE"}:
                from phase2.core_answers import answer as extended_answer
                pages=getattr(getattr(self.service,"corpus",None),"pages_by_code",{})
                if variant=="LIVE":
                    from phase2.concept_overview import concept
                    found=concept(q,yr,pages,category)
                    if found is not None and conflict:
                        found=dialog.reply("CLARIFY","対象年分が一致しません。","conflicting_year",
                                           followup=["年分タブと質問文を、同じ対象年分にそろえてください。"])
                if found is None and not history and not conflict:
                    found=extended_answer(q,yr,pages,category)
                    if found is None and not category:
                        from phase2.filing_guide import answer as filing_guide
                        found=filing_guide(q,yr,pages,self.records)
                if found is None and variant=="LIVE":
                    found=dialog.case_intake(q,year,category,evaluate)
                if found is None:
                    found=dialog.decide(q,year,history,evaluate,previous)
                if found:
                    tr.update(found.pop("trace",{}));tr["question_parse"]="structured_rule_route"
                    tr["stop_stage"]="rule" if found.get("decision") in {"ANSWER","CONDITIONAL"} else "clarification" if found.get("decision")=="CLARIFY" else "evidence" if found.get("reason") in {"scope_source_missing","rule_unverified","unverified_source","year_unverified"} else "safety"
                    tr["stop_rule"]=found.get("reason")
                    tr["retrieval"]="anchored_public_excerpt" if found.get("reason") in {"verified_source_rule","official_overview"} else "verified_rule_registry"
                    tr["article_codes"]=[s.get("code") for s in found.get("sources",[]) if s.get("code")]
            if found is None and variant=="LIVE" and self.picker and not conflict and yr is None:
                try:
                    found=self.picker.offer(q,category)
                except (ValueError,RuntimeError):
                    found=None
                if found:
                    tr.update(question_parse="overview_picker",stop_stage="clarification",stop_rule=found["reason"])
            if variant=="LIVE" and self.picker and (found is None or found.get("reason") in {"model_disabled","model_unverified","not_in_evidence","scope_source_missing","unsupported_scope","year_unverified"}):
                from phase2.title_overview import offer
                tc=offer(q,yr,self.service.corpus,category,conflict=conflict)
                if tc is not None:
                    found=tc
                    tr.update(question_parse="title_navigation",retrieval="deterministic_title_search",
                              stop_stage="clarification" if tc["decision"]=="CLARIFY" else "reading",
                              stop_rule=tc["reason"])
            if found is None:
                found=self._legacy(q,yr,category,history,conflict,variant,codes,tr)
            if variant=="LIVE" and self.passage_index and self.service.corpus.has_domain(q) and not conflict and found.get("reason") in {"calculation","model_disabled","not_in_evidence","model_unverified"}:
                passages=self.passage_index.find(q,yr,category,semantic=tr.get("semantic_candidate_codes",()))
                if passages:
                    prev=found.get("candidates",[])
                    seen={x["code"] for x in passages}
                    found["candidates"]=passages+[dict(x,reference_only=True) for x in prev if x.get("code") not in seen]
                    found["reference_kind"]="official_passages"
                    found["conclusion"]="当てはまるかは、まだ判断できない。関連する国税庁の本文を見つけたよ。"
                    tr["reference_retrieval"]="sqlite_body_synonyms_and_e5" if tr.get("semantic_candidate_codes") else "sqlite_body_and_official_links"
                    from phase2.title_overview import body_browse
                    if found.get("reason") in {"model_disabled","not_in_evidence","model_unverified"} and body_browse(q,self.service.corpus):
                        found.update(decision="CLARIFY",reason="public_passage_candidates",
                                     conclusion="関連する国税庁の本文が見つかったよ。どの制度を調べたいか、資料を見ながら絞ってね。")
            if variant=="LIVE" and self.picker:
                from phase2.title_overview import body_browse
                if found.get("reason") in {"model_disabled","not_in_evidence","model_unverified"} and found.get("candidates") and self.service.corpus.has_domain(q) and body_browse(q,self.service.corpus):
                    found.update(decision="CLARIFY",reason="public_search_candidates",
                        reference_kind=found.get("reference_kind","official_titles"),
                        conclusion="関連する国税庁の資料を見つけたよ。どの制度について調べたいか確認してね。")
                if found.get("reason") in {"public_passage_candidates","public_search_candidates"}:
                    from phase2.title_overview import label
                    offered=[]
                    for ref in found.get("candidates",[]):
                        pg=self.service.corpus.pages_by_code.get(ref.get("code"))
                        if pg and ref.get("url")==pg.get("url") and label(pg) not in offered:
                            offered.append(label(pg))
                    if offered:found["overview_options"]=offered[:3]
                reading_reason=found.get("reason")
                reading_hold=reading_reason in {"scope_source_missing","rule_unverified","unverified_source","year_unverified","conflicting_year","unsupported_scope","ambiguous_year"}
                domain=self.service.corpus.has_domain(q) or bool(self.service.corpus.title_index.spelling(q))
                if (found.get("decision") in {"ANSWER","CONDITIONAL","CLARIFY"} or reading_hold) and reading_reason not in {"nonpublic_records","external_action","privacy","other_jurisdiction","exceptional_scope"} and domain:
                    # Date ambiguity may block applicability, never public reference discovery.
                    browse_year=None if conflict else yr
                    try:
                        ranked=self.service.corpus.rank(q,browse_year,category,limit=5,mode=self.service.answer_mode,reranker=self.service.reranker)
                    except (ValueError,RuntimeError):
                        ranked=self.service.corpus.rank(q,browse_year,category,limit=5,mode="bm25")
                    seen={x.get("code") for k in ("sources","candidates") for x in found.get(k,[])}
                    found.setdefault("candidates",[]).extend({k:p.get(k) for k in ("code","title","url","law_as_of","tax_category")}|{"reference_only":True} for p in ranked if p["code"] not in seen)
                    if reading_hold and found.get("candidates"):
                        found["reference_kind"]="search_candidates"
                        if reading_reason=="conflicting_year" and year is None and phase1.RELATIVE_YEAR.search(q) and not phase1.EXPLICIT_YEAR.search(q):
                            found["conclusion"]="関連する国税庁の資料は見つかったよ。適用年分はまだ確定していないので、資料から制度を確認してね。"
                from phase2.title_overview import official_title_refs
                refs=official_title_refs(self.service.corpus,q)
                # Literal title recall is independent of the tax answer, score, and top-K.
                if refs:
                    found["title_matches"]=refs
                    found["title_match_count"]=len(refs)
                if self.passage_index and found.get("reason") in {"title_candidates","ambiguous_concept","official_title_overview"}:
                    # Only attach search references, never override a checked answer.
                    # The common loss-carryover expression also has a distinct netting topic.
                    if "損益繰越" in norm(q):
                        p=self.service.corpus.pages_by_code.get("2250")
                        if p and not any(x.get("code")=="2250" for x in found.get("candidates",[])):
                            found.setdefault("candidates",[]).append({k:p.get(k) for k in ("code","title","url","law_as_of")}|{"reference_only":True})
        if variant=="LIVE" and found.get("candidates") and found.get("decision","ABSTAIN")=="ABSTAIN" and not found.get("reference_kind"):
            found["reference_kind"]="search_candidates"
        found.setdefault("requested_year",yr)
        found.setdefault("decision","ANSWER" if found.get("status")=="answered" else "ABSTAIN")
        found.setdefault("model_attempted",False)
        found.setdefault("model_outcome","not_attempted")
        if found["decision"]=="CLARIFY":
            found["hold_kind"]="missing_facts"
        elif found["decision"]=="ABSTAIN":
            if found.get("reason") in {"nonpublic_records","external_action","privacy","other_jurisdiction","exceptional_scope"}:
                found["hold_kind"]="outside_scope"
            elif found.get("reason") in {"model_disabled","model_unverified","busy","workspace_busy"}:
                found["hold_kind"]="system_limit"
            else:
                found["hold_kind"]="insufficient_evidence"
        found["trace"]=tr
        found["elapsed_ms"]=round((time.perf_counter()-start)*1000)
        if variant in {"D","LIVE"} and found.get("answer_kind")!="overview":
            from phase2.medical_audit import attach
            found=attach(q,year,history,found)
        return found

    def select_overview(self,payload):
        import time
        from phase2.concept_overview import concept,overview
        if type(payload) is not dict or set(payload)!={"base","label"} or type(payload["label"]) is not str:
            raise ValueError("selection")
        q,y,category,history=phase1.clean_input(payload["base"])
        if any(NONPUBLIC_REQUEST.search(norm(x)) or ACTION_REQUEST.search(norm(x)) or phase1.PRIVATE.search(norm(x)) for x in (q,*history)):
            raise ValueError("not eligible")
        start=time.perf_counter()
        yr,conflict=phase1.resolve_year(q,y,history)
        if conflict:raise ValueError("year conflict")
        pages=self.service.corpus.pages_by_code
        first=concept(q,yr,pages,category)
        if first is None and yr is None and self.picker:
            first=self.picker.offer(q,category)
        if first is not None:
            if payload["label"] not in first.get("overview_options",[])+first.get("additional_overview_options",[]):raise ValueError("not an offered topic")
            selected=overview(payload["label"],yr,pages,category)
        else:
            from phase2.title_overview import select
            selected=select(q,yr,self.service.corpus,category,payload["label"],conflict)
            if selected is None and self.service.model is None:
                # Recompute the deterministic source-only candidate route, rather
                # than trusting caller-supplied labels or source IDs.
                from phase2.title_overview import article,label
                offer=self.ask(payload["base"])
                if offer.get("reason") in {"public_passage_candidates","public_search_candidates"} and payload["label"] in offer.get("overview_options",[]):
                    for i,pg in enumerate(self.service.corpus.pages):
                        if label(pg)==payload["label"]:
                            selected=article(self.service.corpus,i,yr,category);break
        if selected is None:raise ValueError("not an offered topic or verified source unavailable")
        return selected|{"elapsed_ms":round((time.perf_counter()-start)*1000),
                         "requested_year":yr,"model_attempted":False}

    def _legacy(self,q,yr,category,history,conflict,variant,codes,tr):
        svc=self.service
        def hold(reason,stage,ranked=(),query=q,attempted=False,outcome="not_attempted"):
            tr.update(stop_stage=stage,stop_rule=reason)
            out=phase1.answer_hold(reason,ranked)
            if ranked: out["candidates"]=phase1.candidate_refs(ranked,query)
            return out|{"model_attempted":attempted,"model_outcome":outcome}
        if conflict: return hold("conflicting_year","year")
        query=history[-1][:280]+" "+q if history and phase1.CONTEXT_FOLLOWUP.search(q) else q
        if category and category not in svc.corpus.cats: return hold("not_in_evidence","tax_category")
        if not svc.lock.acquire(blocking=False): return hold("busy","safety")
        try:
            if variant in {"B","C","D"}:
                codes=[str(c) for c in codes]
                ranked=[svc.corpus.pages_by_code[c] for c in codes if c in svc.corpus.pages_by_code]
                tr["retrieval"]="gold_documents_only"
                tr["year_sources"]=[]
                if variant in {"C","D"}:
                    docs=supplement(self.records,yr,codes)
                    tr["year_sources"]=[d["url"] for d in docs]
                    ranked=ranked+docs
                    tr["retrieval"]="gold_and_verified_year_documents" if docs else "gold_only_year_source_missing"
            else:
                try:
                    ranked=svc.corpus.rank(query,yr,category,reranker=svc.reranker,mode=svc.answer_mode)
                except Exception:
                    ranked=svc.corpus.rank(query,yr,category,mode="bm25")
                    tr["retrieval_mode"]="bm25_fallback"
                tr["retrieval"]="ranked"
            tr["article_codes"]=[p["code"] for p in ranked[:8]]
            if variant=="LIVE" and tr["retrieval_mode"].startswith("e5"):
                tr["semantic_candidate_codes"]=[p["code"] for p in sorted(ranked,key=lambda p:-(p.get("vector_score") or 0))]
            if not ranked: return hold("not_in_evidence","retrieval")
            if re.search(r"税額|控除額|還付額|納税額",q) and re.search(r"計算して|いくら|何円",q) and re.search(r"\d[\d,.]*\s*[万億千]?円",norm(q)):
                return hold("calculation","safety",ranked,query)
            if not svc.model: return hold("model_disabled","generation",ranked,query)
            pieces=phase1.build_evidence(ranked,q)
            tr["table_extraction"]="legacy_flat_table_guard"
            if not pieces: return hold("not_in_evidence","extraction",ranked,query)
            if yr and not any(yr in years(p["text"]) for p in pieces.values()):
                return hold("ambiguous_year","year_pre_model",ranked,query)
            # This preserves the exact existing schema/validator for A, B and C.
            try:
                with (svc.guard() if svc.guard else contextlib.nullcontext()):
                    tr["generation"]="attempted"
                    try:
                        raw=svc.model(phase1.model_payload(q,pieces,yr,history))
                    except (ValueError,KeyError,TypeError):
                        tr["generation"]="invalid_transport_or_schema"
                        return hold("model_unverified","generation",ranked,query,True,"invalid")
                    except Exception:
                        tr["generation"]="upstream_error"
                        return hold("model_unverified","generation",ranked,query,True,"upstream_error")
                    tr["generation"]="model_hold" if isinstance(raw,dict) and raw.get("status")=="hold" else "candidate"
                    try:
                        out=phase1.validate(raw,pieces,yr,ranked)
                    except (ValueError,KeyError,TypeError) as e:
                        message=str(e)
                        tr["citation"]=message if message in {"quote mismatch","non-supported citation","unknown evidence"} else "invalid_output_shape"
                        return hold("model_unverified","citation" if tr["citation"]!="invalid_output_shape" else "generation",ranked,query,True,"invalid")
                    if out["status"]=="hold":
                        why=out["reason"]
                        stage="model_decision" if tr["generation"]=="model_hold" else "table_or_footnote" if why=="ambiguous_table" else "year_post_model"
                        return hold(why,stage,ranked,query,True,"validated")
                    tr["citation"]="legacy_exact_quotes"
                    return out|{"model_attempted":True,"model_outcome":"validated"}
            except Exception:
                return hold("workspace_busy","safety",ranked,query)
        finally:
            svc.lock.release()
