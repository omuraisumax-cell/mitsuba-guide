import unittest
from copy import deepcopy
from pathlib import Path
from mitsuba_core import MitsubaCore
from phase2.concept_overview import ARTICLES, concept
from retrieval import source_sections

class ConceptOverviewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core=MitsubaCore(Path("collector/data/pages.json"))

    def ask(self,q,y=None,h=None):
        return self.core.chat({"question":q,"year":y,"history":h or []})

    def test_all_curated_concepts_answer_without_personal_questions(self):
        for topic,(_,code,_,_) in ARTICLES.items():
            with self.subTest(topic):
                r=self.ask(topic+"ってなに？")
                self.assertEqual((r["decision"],r["reason"],r["answer_kind"]),("ANSWER","official_overview","overview"))
                self.assertFalse(r["followup"])
                self.assertFalse(r.get("rule_values"))
                self.assertFalse(r.get("model_attempted"))
                s=r["sources"][0]
                self.assertEqual(s["code"],code)
                self.assertTrue(any(s["quote"] in text and h==s["heading"] for h,text in source_sections(self.core._service.corpus.pages_by_code[code])))

    def test_personal_amount_requires_missing_inputs(self):
        for q in ("医療費控除はいくら？","医療費控除ってなに？ 医療費は24万円です。","医療費控除の金額を計算してください"):
            with self.subTest(q):
                r=self.ask(q,2025)
                self.assertEqual(r["decision"],"CLARIFY")
                self.assertTrue(r["followup"])
                self.assertFalse(r.get("rule_values"))

    def test_explicit_inputs_do_not_prompt_for_same_amount(self):
        r=self.ask("令和7年分。通常の医療費控除です。対象医療費は24万円、同じ支出の補填額は5万円、総所得金額等は300万円です。医療費控除額はいくらですか。",2025)
        self.assertEqual(r["rule_values"]["deduction_yen"],90000)
        self.assertFalse(r["followup"])

    def test_followup_amount_after_overview(self):
        r=self.ask("ではいくらですか？",2025,["医療費控除ってなに？"])
        self.assertEqual(r["decision"],"CLARIFY")
        self.assertTrue(r["followup"])

    def test_selected_year_does_not_make_current_overview_historical_evidence(self):
        r=self.ask("医療費控除とは？",2024)
        self.assertEqual(r["requested_year"],2024)
        self.assertEqual(r["sources"][0]["law_as_of"],"2026-04-01")
        self.assertTrue(any("判定していません" in n for n in r["exceptions"]))
        conflicting=self.ask("令和7年分の医療費控除ってなに？",2026)
        self.assertEqual(conflicting["decision"],"CLARIFY")
        self.assertFalse(conflicting.get("sources"))

    def test_modified_source_and_sensitive_inputs(self):
        page=deepcopy(self.core._service.corpus.pages_by_code["1120"])
        page["url"]="https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1199.htm"
        self.assertEqual(concept("医療費控除ってなに？",None,{"1120":page})["decision"],"ABSTAIN")
        page=deepcopy(self.core._service.corpus.pages_by_code["1120"])
        page["sections"]=[]
        page["body"]="変更済み"
        self.assertEqual(concept("医療費控除ってなに？",None,{"1120":page})["decision"],"ABSTAIN")
        self.assertEqual(self.ask("医療費控除ってなに？ 090-1000-2000")["reason"],"privacy")

    def test_every_alias_keeps_same_official_code(self):
        from phase2.concept_overview import ALIASES
        for topic, aliases in ALIASES.items():
            for alias in aliases:
                with self.subTest(alias=alias):
                    r=self.ask(alias+"ってなんですか？")
                    self.assertEqual(r["reason"],"official_overview")
                    self.assertEqual(r["sources"][0]["code"],ARTICLES[topic][1])
                    self.assertFalse(r["followup"])

    def test_housing_natural_wording(self):
        for q in ("住宅控除","住宅控除ってなに？","住宅 控除 とは？","家のローンの控除について教えて","ざっくり、住宅ローン減税の仕組みが知りたい"):
            with self.subTest(q=q):
                r=self.ask(q)
                self.assertEqual(r["reason"],"official_overview")
                self.assertEqual(r["sources"][0]["code"],"1211-1")

    def test_ambiguity_and_mixed_requests_not_assumed(self):
        for q in ("家の控除って何？","保険料控除とは"):
            r=self.ask(q)
            self.assertEqual((r["decision"],r["reason"]),("CLARIFY","ambiguous_concept"))
            self.assertTrue(r["followup"])
            self.assertFalse(r["sources"])
        for q in ("住宅控除はいくら？","住宅控除とは？ 年収400万円","住宅控除と医療費控除とは？","配偶者特別控除って何？","住宅改修控除って何？","住宅控除は使える？"):
            with self.subTest(q=q):
                self.assertNotEqual(self.ask(q)["reason"],"official_overview")

    def test_fuzzy_wording_keeps_privacy_and_year_gates(self):
        self.assertEqual(self.ask("住宅控除ってなに？ 090-1000-2000")["reason"],"privacy")
        x=self.ask("令和7年分の住宅控除って何？",2026)
        self.assertEqual(x["reason"],"conflicting_year")
        self.assertFalse(x["sources"])

    def test_forest_income_definition_has_exceptions_but_not_personal_calculation(self):
        r=self.ask("山林所得について教えて")
        self.assertEqual((r["reason"],r["sources"][0]["code"]),("official_overview","1480"))
        self.assertFalse(r["requested_year"])
        self.assertFalse(r["followup"])
        self.assertFalse(r.get("model_attempted"))
        for part in ("5年以内","事業所得か雑所得","土地の部分"):
            self.assertIn(part,r["conclusion"])
            self.assertIn(part,r["sources"][0]["quote"])
        for q in ("山林所得の税額はいくら？","山林所得について教えて。4年前に取得し100万円で譲渡した。"):
            x=self.ask(q)
            self.assertNotEqual(x["reason"],"official_overview")
            self.assertFalse(x.get("rule_values"))
