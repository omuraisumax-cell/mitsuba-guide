import unittest
from phase2 import dialog
from phase2.rules import evaluate

class DialogTest(unittest.TestCase):
    def ask(self,q,year=None,h=()):
        return dialog.decide(q,year,list(h),evaluate)
    def test_no1199_boundary(self):
        for year,n,w in [(2024,"130万円",480000),(2025,"130万円",950000),(2026,"130万円",1040000),
                         (2025,"132万1円",880000),(2026,"132万1円",1040000),(2026,"489万1円",670000)]:
            x=self.ask(f"{year}年分、国内居住者。基礎控除、合計所得金額 {n}。",year)
            self.assertEqual((x["decision"],x["rule_values"]["deduction_yen"]),("ANSWER",w))
            self.assertIn("https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1199.htm",{s["url"] for s in x["sources"]})
    def test_follow_up_and_year_change(self):
        h=["令和7年分の基礎控除を知りたい。国内居住者です。"]
        self.assertEqual(self.ask(h[0])["missing"],["total_income_yen"])
        y=self.ask("合計所得金額は132万1円です。",h=h)
        self.assertEqual(y["rule_values"]["deduction_yen"],880000)
        z=self.ask("では令和8年分は？",h=h+["合計所得金額は132万1円です。"])
        self.assertEqual(z["rule_values"]["deduction_yen"],1040000)
    def test_income_ambiguity(self):
        self.assertEqual(self.ask("基礎控除、令和8年分。収入170万円。")["decision"],"CLARIFY")
        self.assertEqual(self.ask("基礎控除、合計所得金額100万円。")["missing"],["year"])
        self.assertEqual(self.ask("令和9年分の基礎控除は？")["decision"],"ABSTAIN")
    def test_cross_scope(self):
        self.assertEqual(self.ask("令和8年分の基礎控除。非居住者で合計所得金額130万円。",2026)["decision"],"ABSTAIN")
        self.assertEqual(self.ask("令和8年分の基礎控除。出国に伴う準確定申告。",2026)["decision"],"ABSTAIN")
        self.assertNotIn("rule_values",self.ask("令和8年分の住民税の基礎控除。合計所得金額130万円。",2026))
    def test_missing_source_denied(self):
        def fake(t,y,f): return {"status":"answered","result":{"deduction_yen":1},"sources":[{"url":"https://www.nta.go.jp.evil.test/taxes/"}]}
        v=dialog.decide("令和8年分、基礎控除。合計所得金額 130万円。",2026,[],fake)
        self.assertEqual(v["decision"],"ABSTAIN")
    def test_conditional_scope_is_visible(self):
        v=self.ask("令和8年分、基礎控除。合計所得金額 130万円。",2026)
        self.assertEqual(v["decision"],"CONDITIONAL")
        self.assertIn("前提",v["conclusion"])
    def test_missing_fact_no_threshold_as_input(self):
        v=self.ask("令和8年分、国内居住者の基礎控除。合計所得金額133万円以下と聞いた。",2026)
        self.assertEqual(v["decision"],"CLARIFY")
    def test_own_age_is_not_dependent_age(self):
        v=self.ask("令和8年分、国内居住者の扶養控除。私は30歳。",2026)
        self.assertIn("age_years",v["missing"])

if __name__=="__main__": unittest.main()