from copy import deepcopy
from pathlib import Path
import unittest
from mitsuba_core import MitsubaCore
from .followup import answer, fields

class TypedFollowupTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core=MitsubaCore(Path("collector/data/pages.json"))
        cls.pages=cls.core._service.corpus.pages_by_code
    def base(self,q="医療費控除を教えて。所得が400万、医療費は20万だったよ",y=2024):
        return {"question":q,"year":y,"category":None,"history":[]}
    def step(self,base,*steps,pages=None):
        return answer({"base":base,"steps":list(steps)},self.pages if pages is None else pages)
    def medical(self):
        return {"total_income_yen":4_000_000,"expenses":[{"paid":200_000,"reimbursed":0}],"eligible_and_no_special_scheme":True}

    def test_screenshot_question_to_calculation(self):
        base=self.base()
        self.assertEqual(set(f["id"] for f in fields(self.core.chat(base))),set(self.medical()))
        data=self.step(base,self.medical())
        self.assertEqual(data["requested_year"],2024)
        self.assertEqual(data["rule_values"]["deduction_yen"],100_000)
        self.assertEqual(data["sources"][0]["code"],"1120")
        self.assertTrue(data["sources"][0]["quote"])
        self.assertFalse(data["model_attempted"])

    def test_year_then_precisely_missing_facts(self):
        base=self.base("給与所得控除はいくら？",None)
        out=self.step(base,{"year":2025})
        self.assertEqual([f["id"] for f in out["qa_fields"]],["gross_salary_yen"])
        out=self.step(base,{"year":2025},{"gross_salary_yen":1_500_000})
        self.assertEqual(out["rule_values"]["salary_deduction_yen"],650_000)

    def test_unknown_or_denied_eligibility_cannot_calculate(self):
        for value in (None,False):
            data=self.step(self.base(),self.medical()|{"eligible_and_no_special_scheme":value})
            self.assertEqual(data["reason"],"conditions_not_confirmed")
            self.assertNotIn("rule_values",data)
        data=self.step(self.base(),self.medical()|{"expenses":None})
        self.assertNotIn("rule_values",data)

    def test_reject_incorrect_unknown_and_injected_fields(self):
        for replacement in ({"year":2025},{"total_income_yen":"4000000"},{"total_income_yen":True},
                            {"expenses":[{"paid":200_000,"reimbursed":-1}]},{"expenses":[]},{"expenses":[{"paid":200_000}]}):
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                self.step(self.base(),self.medical()|replacement)
        with self.assertRaises(ValueError):
            self.step(self.base(),{"total_income_yen":4_000_000})

    def test_grouped_reimbursement_and_retained_known_boundaries(self):
        data=self.step(self.base("2024年分の医療費控除。総所得金額等は400万円です。"),
                       {"expenses":[{"paid":100_000,"reimbursed":140_000},{"paid":220_000,"reimbursed":20_000}],
                        "eligible_and_no_special_scheme":True})
        self.assertEqual(data["rule_values"]["net_expenses_yen"],200_000)
        self.assertEqual(data["rule_values"]["deduction_yen"],100_000)
        self.assertEqual(data["requested_year"],2024)

    def test_malformed_history_year_and_sources_fail_closed(self):
        data=self.step(self.base("医療費控除で非公開の申告資料を調べて"),self.medical())
        self.assertEqual(data["reason"],"outside_scope")
        data=self.step(self.base("令和7年分の医療費控除額は？",2024),self.medical())
        self.assertEqual(data["reason"],"year_unverified")
        pages=dict(self.pages);pages["1120"]=deepcopy(pages["1120"]);pages["1120"]["sections"]=[];pages["1120"]["body"]="根拠なし"
        data=self.step(self.base(),self.medical(),pages=pages)
        self.assertEqual(data["reason"],"unverified_source")
        self.assertNotIn("rule_values",data)

    def test_colloquial_case_asks_only_for_typed_facts(self):
        from unittest.mock import patch
        from . import dialog
        q="病院に20万円払って保険から5万円出た。所得から引ける額はいくら？"
        base=self.base(q,None)
        with patch.object(dialog,"case_intake",return_value=None):
            self.assertEqual(self.core.chat(base)["decision"],"ABSTAIN")
        active=self.core.chat(base)
        self.assertEqual([f["id"] for f in fields(active)],["year"])
        self.assertFalse(active["model_attempted"])
        next_=self.step(base,{"year":2025})
        self.assertEqual(set(f["id"] for f in fields(next_)),set(self.medical()))
        typed={"expenses":[{"paid":250000,"reimbursed":30000}]}
        result=self.step(base,{"year":2025},self.medical()|typed)
        self.assertEqual(result["decision"],"CONDITIONAL")
        self.assertEqual(result["rule_values"]["deduction_yen"],120000)
        self.assertEqual(result["sources"][0]["code"],"1120")
        self.assertTrue(result["sources"][0]["quote"])
        self.assertFalse(result["model_attempted"])

    def test_new_salary_case_does_not_inherit_other_year_or_amount(self):
        base=self.base("バイト代を所得に直すといくら？",None)
        base["history"]=["令和6年分。年間給与収入900万円の給与所得控除はいくら？"]
        self.assertEqual([f["id"] for f in fields(self.core.chat(base))],["year"])
        x=self.step(base,{"year":2025},{"gross_salary_yen":1500000})
        self.assertEqual(x["decision"],"CONDITIONAL")
        self.assertEqual(x["rule_values"]["salary_income_before_adjustments_yen"],850000)
        self.assertEqual(x["requested_year"],2025)
        self.assertTrue(any(a.get("code")=="salary_table" and a["year"]==2025 for a in x["sources"]))

    def test_colloquial_case_no_guessing_on_mismatch(self):
        from . import dialog
        for q in ("病院に20万円払った。還付で戻る税金はいくら？","入院費は20万円。住民税で引ける額はいくら？",
                  "病院で美容の治療に払った金額は控除できる？","バイト代の給与明細から手取りを計算して",
                  "給料と年金を合わせて所得に直すといくら？"):
            with self.subTest(q=q):
                self.assertIsNone(dialog.case_topic(q))
        out=self.core.chat(self.base("令和5年分に病院に20万円払った。所得から引ける額はいくら？",None))
        self.assertEqual(out["reason"],"year_unverified")
        self.assertNotIn("rule_values",out)
        q="病院に20万円払った。所得から引ける額はいくら？"
        with self.assertRaises(ValueError):
            self.step(self.base(q,None),self.medical())
        p=self.step(self.base(q,None),{"year":2025},self.medical()|{"expenses":None})
        self.assertEqual(p["reason"],"conditions_not_confirmed")
        self.assertNotIn("rule_values",p)

    def test_false_co_resident_is_a_valid_fact(self):
        base=self.base("扶養控除。72歳、合計所得金額25万円、親族要件は確認済みです。")
        out=self.step(base,{"co_resident_parent":False})
        self.assertEqual(out["rule_values"]["deduction_yen"],480_000)
