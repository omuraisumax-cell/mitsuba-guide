import contextlib,json,tempfile,unittest
from pathlib import Path
from app import Answerer, build_evidence, clean_input, validate, windows, resolve_year, candidate_refs, basic_api
from medical_calc_api import medical_deduction
from retrieval import Corpus, NTA, years

def page(code,title,text,category="所得税"):
    return dict(code=code,title=title,tax_category=category,url=NTA+"shotoku/"+code+".htm",law_as_of="2026-04-01",body=text,sections=[{"heading":"","text":"ホーム\n[令和8年4月1日現在法令等]"},{"heading":"概要","text":text}])

P=page("1120","医療費控除","医療費控除の対象となる医療費には、対象の医療を受けるために支出したものを含みます。")
Q=page("1211-1","住宅ローン控除","令和7年分に適用される住宅ローン控除の要件は、床面積の要件と所得の要件があります。")
D=page("4152","相続税の基礎控除","遺産の総額が一定の控除を超えるときは申告を要する場合があります。","相続税")
def author(piece):
    return {"status":"answered","reason":"","conclusion":[{"id":"S1_1","quote":piece}],"conditions":[],"exceptions":[],"citations":["S1_1"],"followup":[]}

class TestTax(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        path=Path(self.tmp.name)/"p.json"
        path.write_text(json.dumps([P,Q,D]),encoding="utf-8")
        self.c=Corpus(path)
        self.ev=build_evidence([P],"医療費控除")
    def test_bm25(self): self.assertEqual(self.c.rank("医療費控除",mode="bm25")[0]["code"],"1120")
    def test_hybrid(self): self.assertEqual(self.c.rank("医療費控除")[0]["code"],"1120")
    def test_branch(self): self.assertEqual(self.c.rank("No.1211-1の要件")[0]["code"],"1211-1")
    def test_category(self): self.assertTrue(all(x["code"]=="4152" for x in self.c.rank("相続税",category="相続税")))
    def test_valid(self): self.assertEqual(validate(author(P["body"]),self.ev,None,[P])["status"],"answered")
    def test_quote_mismatch(self):
        with self.assertRaises(ValueError):validate(author(P["body"]+"余計な追加"),self.ev,None,[P])
    def test_bad_citation(self):
        bad=author(P["body"]);bad["citations"]=["No.9999"]
        with self.assertRaises(ValueError):validate(bad,self.ev,None,[P])
    def test_no_article_year_substitution(self): self.assertEqual(validate(author(P["body"]),self.ev,2026,[P])["reason"],"ambiguous_year")
    def test_valid_year_quote(self): self.assertEqual(validate(author(Q["body"]),build_evidence([Q],"住宅ローン控除"),2025,[Q])["status"],"answered")
    def test_table_claim_holds(self):
        a=page("1199","基礎控除","| 132万円以下 | 指定年分の控除は95万円が上限となります。 |")
        claim="指定年分の控除は95万円が上限となります。"
        result=validate(author(claim),build_evidence([a],"控除"),None,[a])
        self.assertEqual(result["reason"],"ambiguous_table")
    def test_date_header_not_enough(self):
        a=page("1199","基礎控除","令和7年4月1日現在法令等。適用要件に該当します。")
        result=validate(author(a["body"]),build_evidence([a],"控除"),2025,[a])
        self.assertEqual(result["reason"],"ambiguous_year")
    def test_old_article_date_not_evidence(self): self.assertTrue(all("現在法令等" not in s["text"] for s in self.ev.values()))
    def test_privacy(self): self.assertEqual(Answerer(self.c).ask({"question":"invented@example.invalid が医療費控除"})["reason"],"privacy")
    def test_year_conflict(self): self.assertEqual(Answerer(self.c).ask({"question":"令和7年分の住宅ローン控除","year":2026})["reason"],"conflicting_year")
    def test_names_year_separately_from_event_date(self):
        self.assertEqual(resolve_year("2024年に支払った医療費は2025年分に使える？",2025,[]),(2025,False))
        self.assertEqual(resolve_year("令和5年に支払いました。今年分が対象ですか？",None,[]),(None,True))
        self.assertEqual(resolve_year("2024年に支払った額は2025年の申告に入る？",None,[]),(None,True))
        self.assertEqual(resolve_year("ではその家族は？",None,["2024年分からの控除"]),(2024,False))
    def test_hold_does_not_echo_model_claim_in_followup(self):
        payload=author(P["body"])
        payload.update(status="hold",reason="missing_fact",followup=["同居していないので医療費控除対象外です。"])
        out=validate(payload,self.ev,None,[P])
        self.assertEqual(out["followup"],[])
        self.assertNotIn("同居していないので",out["conclusion"])
    def test_answer_has_no_uncited_model_followup(self):
        payload=author(P["body"]);payload["followup"]=["医療費が一定額ならすべて返金されます。"]
        self.assertEqual(validate(payload,self.ev,None,[P])["followup"],[])
    def test_hold_raw_reference_is_labeled_and_exact(self):
        row=candidate_refs([P],"医療費控除の対象")[0]
        self.assertTrue(row["reference_only"])
        self.assertNotIn("quote",row)
        self.assertIn(row["reference_quote"],P["body"])
    def test_guard_denies(self):
        @contextlib.contextmanager
        def deny(): raise RuntimeError("busy"); yield
        def no(payload): self.fail("model called while busy")
        result=Answerer(self.c,model=no,guard=deny).ask({"question":"医療費控除"})
        self.assertEqual(result["reason"],"workspace_busy")
        self.assertFalse(result["model_attempted"])
    def test_model_attempts_tracked(self):
        result=Answerer(self.c,model=lambda payload:author(P["body"])).ask({"question":"医療費控除"})
        self.assertTrue(result["model_attempted"])
        self.assertEqual(result["model_outcome"],"validated")
        result=Answerer(self.c,model=lambda payload:None).ask({"question":"医療費控除"})
        self.assertTrue(result["model_attempted"])
        self.assertEqual(result["model_outcome"],"invalid")
    def test_basic_api_unavailable_has_no_guessed_value(self):
        with self.assertRaises(ValueError):
            basic_api(dict(year=2025,total_income=6_000_000,ordinary_return_confirmed=True),{})
    def test_invalid_schema(self):
        with self.assertRaises(ValueError):clean_input({"question":"医療費控除","year":True})
    def test_windows_retains_note(self):
        plain="文章です。" * 600+"末尾の注記です。"
        parts=windows(plain)
        self.assertTrue(all(p in plain for p in parts))
        self.assertIn("末尾の注記です。",parts[-1])
    def test_safe_calculation(self):
        self.assertEqual(medical_deduction(dict(year=2025,gross_income=1_500_000,expenses=[{"paid":100_000,"reimbursed":200_000},{"paid":90_000,"reimbursed":0}],eligible_and_no_special_scheme=True))["deduction_yen"],15000)
    def test_calculation_unverified_year(self):
        with self.assertRaises(ValueError):medical_deduction(dict(year=2023,gross_income=1800000,expenses=[{"paid":300000,"reimbursed":0}],eligible_and_no_special_scheme=True))

if __name__=="__main__":unittest.main()
