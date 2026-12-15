import unittest
from phase2.dialog import decide,context
from phase2.rules import evaluate

FIRST="令和7年分の医療費控除。居住者の通常確定申告。総所得金額等180万円。対象医療費23万円、その支出に対応する補てんは5万円。通常の医療費控除、対象と確認済み。"
class MedicalRevisionTests(unittest.TestCase):
    def test_base(self):
        r=decide(FIRST,None,[],evaluate)
        self.assertEqual(r["rule_values"]["deduction_yen"],90000)
    def test_single_matched_revision(self):
        revision="その支出に対応する補てんは12万円でした。訂正します。"
        r=decide(revision,None,[FIRST],evaluate)
        self.assertEqual(r["rule_values"]["deduction_yen"],20000)
        q="ではいくらですか？"
        self.assertEqual(decide(q,None,[FIRST,revision],evaluate)["rule_values"]["deduction_yen"],20000)
    def test_unmatched_and_competing_amounts_clarify(self):
        for q in ("補てんは12万円でした。", "その支出に対応する補てんは5万円から12万円に変更です。","その支出に対応する補てんは約12万円の見込みです。","その支出に対応する補てんは12万円ではなかった。"):
            with self.subTest(q=q):
                r=decide(q,None,[FIRST],evaluate)
                self.assertEqual(r["decision"],"CLARIFY")
                self.assertIn("expenses",r["missing"])
                self.assertNotIn("rule_values",r)
                self.assertNotIn("rule_values",decide("ではいくらですか？",None,[FIRST,q],evaluate))
    def test_raw_text_for_multiple_groups_clarifies(self):
        r=decide("対象医療費AとBの別の支出です。補てんは12万円でした。",None,[FIRST],evaluate)
        self.assertIn("expenses",r["missing"])
    def test_groups_cap_reimbursement_separately(self):
        out=evaluate("medical",2025,dict(resident_ordinary=True,total_income_yen=1800000,
            eligible_and_no_special_scheme=True,expenses=[{"paid":50000,"reimbursed":120000},{"paid":180000,"reimbursed":0}]))
        self.assertEqual(out["result"]["deduction_yen"],90000)
    def test_four_single_field_edits(self):
        cases=[
            ("その支出の対象医療費を30万円に訂正。",160000,2025),
            ("その支出に対応する補てんを12万円に訂正。",20000,2025),
            ("総所得金額等を160万円に訂正。",100000,2025),
            ("同じ条件で年分だけ令和8年分に訂正。",90000,2026),
            ("同じ条件で令和7年分ではなく令和8年分に訂正。",90000,2026),
        ]
        for q,expected,year in cases:
            with self.subTest(q=q):
                r=decide(q,None,[FIRST],evaluate)
                self.assertEqual((r["rule_values"]["deduction_yen"],r["requested_year"]),(expected,year))
    def test_genuine_new_year_drops_income_and_expenses(self):
        q="令和8年分の医療費控除は？"
        r=decide(q,None,[FIRST],evaluate)
        self.assertEqual(r["decision"],"CLARIFY")
        self.assertTrue({"expenses","total_income_yen"}.issubset(r["missing"]))
        again=decide("ではいくらですか？",None,[FIRST,q],evaluate)
        self.assertNotIn("rule_values",again)
    def test_multi_field_then_repeated_corrections(self):
        one="その支出の対象医療費を30万円、その支出に対応する補てんを12万円、総所得金額等を160万円に訂正。"
        two="その支出に対応する補てんを8万円に訂正。"
        three="同じ条件で年分だけ令和8年分に訂正。"
        for hist,q,expected,year in [([FIRST],one,100000,2025),([FIRST,one],two,140000,2025),([FIRST,one,two],three,140000,2026),([FIRST,one,two,three],"ではいくらですか？",140000,2026)]:
            out=decide(q,None,hist,evaluate)
            self.assertEqual((out["rule_values"]["deduction_yen"],out["requested_year"]),(expected,year))
    def test_ambiguous_income_preserves_expense_but_invalidates_old_income(self):
        q="総所得金額等は160万円ではなかった。"
        r=decide(q,None,[FIRST],evaluate)
        self.assertIn("total_income_yen",r["missing"])
        self.assertIn("expenses",r["trace"]["known_fields"])
        later=decide("総所得金額等を200万円に訂正。",None,[FIRST,q],evaluate)
        self.assertEqual(later["rule_values"]["deduction_yen"],80000)
    def test_relative_year_or_unknown_paid_holds(self):
        r=decide("今年の医療費控除では？",None,[FIRST],evaluate)
        self.assertIn("year",r["missing"])
        r=decide("対象医療費の支払額を訂正します。金額はまだ不明です。",None,[FIRST],evaluate)
        self.assertIn("expenses",r["missing"])
        self.assertIn("total_income_yen",r["trace"]["known_fields"])
    def test_colloquial(self):
        self.assertEqual(context("病院代って控除できますか？",None,[])[0],"medical")

if __name__=="__main__": unittest.main()
