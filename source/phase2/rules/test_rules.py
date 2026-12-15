import unittest
from phase2.rules import evaluate

def ask(topic,year,**facts): return evaluate(topic,year,{"resident_ordinary":True,**facts})
class TestModel(unittest.TestCase):
    def test_basic_columns(self):
        grid=[(1_320_000,480000,950000,1040000),(1_320_001,480000,880000,1040000),
              (3_360_001,480000,680000,1040000),(4_890_001,480000,630000,670000),
              (6_550_001,480000,580000,620000),(23_500_001,480000,480000,480000),
              (24_000_001,320000,320000,320000),(24_500_001,160000,160000,160000),(25_000_001,0,0,0)]
        for n,*want in grid:
            for y,v in zip((2024,2025,2026),want,strict=True):
                with self.subTest(year=y,income=n): self.assertEqual(ask("basic",y,total_income_yen=n)["result"]["deduction_yen"],v)
    def test_salary_edge(self):
        for y,n,w in [(2025,650999,0),(2025,651000,1000),(2025,1920500,1264000),(2025,6600001,4840000),
                      (2024,551000,1000),(2026,740999,0),(2026,741000,1000),(2026,2191000,1451000),
                      (2026,2193000,1453000),(2026,2196000,1456000)]:
            with self.subTest(year=y,n=n): self.assertEqual(ask("salary",y,gross_salary_yen=n)["result"]["salary_income_before_adjustments_yen"],w)
        # Newly supported by the pinned R8 physical-page table, not by relaxing the gate.
        exact=ask("salary",2026,gross_salary_yen=2200001)
        self.assertEqual(exact["result"]["salary_income_before_adjustments_yen"],1460000)
        self.assertEqual(exact["result"]["salary_deduction_yen"],740001)
        self.assertEqual(ask("salary",2026,gross_salary_yen=6600001)["status"],"hold")
    def test_dependent(self):
        for y,lim in [(2024,480000),(2025,580000),(2026,620000)]:
            common=dict(age_years=19,qualifying_relative_confirmed=True)
            self.assertEqual(ask("dependent",y,total_income_yen=lim,**common)["result"]["deduction_yen"],630000)
            self.assertEqual(ask("dependent",y,total_income_yen=lim+1,**common)["result"]["deduction_yen"],0)
        self.assertEqual(ask("dependent",2026,age_years=70,total_income_yen=0,qualifying_relative_confirmed=True)["required"],["co_resident_parent"])
    def test_spouse(self):
        a=dict(taxpayer_total_income_yen=9_500_001,spouse_age_years=70,qualifying_spouse_confirmed=True)
        for y,lim in [(2024,480000),(2025,580000),(2026,620000)]:
            self.assertEqual(ask("spouse",y,spouse_total_income_yen=lim,**a)["result"],{"deduction_yen":160000,"kind":"ordinary"})
            self.assertEqual(ask("spouse",y,spouse_total_income_yen=lim+1,**a)["result"],{"deduction_yen":130000,"kind":"special"})
    def test_special_relative(self):
        a=dict(age_years=22,qualifying_relative_confirmed=True)
        self.assertEqual(ask("special_relative",2024)["result"]["kind"],"not_enacted")
        self.assertEqual(ask("special_relative",2025,total_income_yen=580001,**a)["result"]["deduction_yen"],630000)
        self.assertEqual(ask("special_relative",2026,total_income_yen=580001,**a)["result"]["deduction_yen"],0)
        self.assertEqual(ask("special_relative",2026,total_income_yen=1230000,**a)["result"]["deduction_yen"],30000)
    def test_medical(self):
        a=dict(total_income_yen=1_500_000,eligible_and_no_special_scheme=True,expenses=[{"paid":50000,"reimbursed":80000},{"paid":95000,"reimbursed":0}])
        self.assertEqual(ask("medical",2026,**a)["result"]["deduction_yen"],20000)
    def test_rate_rounds(self):
        self.assertEqual(ask("rate",2026,taxable_income_yen=1949999)["result"]["marginal_rate_percent"],5)
        self.assertEqual(ask("rate",2026,taxable_income_yen=1950000)["result"]["regular_tax_before_credits_yen"],97500)
    def test_filing(self):
        a=dict(single_employer_withholding_confirmed=True,no_other_filing_trigger_confirmed=True,gross_salary_yen=20000000)
        self.assertFalse(ask("filing",2026,other_income_yen=200000,**a)["result"]["filing_trigger_applies"])
        self.assertTrue(ask("filing",2026,other_income_yen=200001,**a)["result"]["filing_trigger_applies"])
    def test_hold(self):
        self.assertEqual(ask("basic",2027,total_income_yen=1)["status"],"hold")
        self.assertEqual(ask("basic",2026)["required"],["total_income_yen"])
        self.assertEqual(ask("rate",2026,taxable_income_yen=True)["status"],"hold")
if __name__=="__main__": unittest.main()
