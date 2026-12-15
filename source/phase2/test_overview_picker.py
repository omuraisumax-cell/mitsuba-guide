from pathlib import Path
import unittest
from mitsuba_core import MitsubaCore
from retrieval import source_sections
from .concept_overview import INCOME
from .overview_picker import Picker

class OverviewPickerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core=MitsubaCore(Path("collector/data/pages.json"))

    def test_all_ten_types_in_both_wordings(self):
        for k in INCOME:
            for suffix in ("って何？","について教えて"):
                with self.subTest(k=k,suffix=suffix):
                    x=self.core.chat({"question":k+suffix})
                    self.assertEqual(x["reason"],"official_overview")
                    self.assertFalse(x["requested_year"])
                    self.assertFalse(x["model_attempted"])
                    self.assertFalse(x.get("rule_values"))
                    src=x["sources"][0]
                    self.assertTrue(src["quote"].startswith(k+"とは、"))
                    self.assertTrue(any(src["quote"] in text for _,text in source_sections(self.core._service.corpus.pages_by_code[src["code"]])))
                    for other in INCOME:
                        if other!=k:self.assertNotIn("\n"+other+"\n",src["quote"])

    def test_three_options_and_selection_only_from_current_offer(self):
        base={"question":"保険料を払ったときの控除について教えて"}
        result=self.core.chat(base)
        self.assertEqual(result["overview_options"],["社会保険料控除","生命保険料控除","地震保険料控除"])
        self.assertFalse(result["sources"])
        self.assertFalse(result.get("rule_values"))
        for label,code in zip(result["overview_options"],("1130","1140","1145"),strict=True):
            chosen=self.core.select_overview({"base":base,"label":label})
            self.assertEqual(chosen["sources"][0]["code"],code)
            self.assertFalse(chosen["model_attempted"])
            self.assertFalse(chosen.get("rule_values"))
        with self.assertRaises(ValueError):
            self.core.select_overview({"base":base,"label":"住宅ローン控除"})

    def test_no_suggestions_for_calculations_or_other_topics(self):
        for q in ("犬の散歩について教えて","山林所得の税額を計算して","家を買ったときの税額を教えて","会社の株でもらうお金が20万円だったときの税金について教えて","医療費控除に私の支払いが該当するか教えて","保険料の控除について教えて。090-1000-2000"):
            with self.subTest(q=q):
                r=self.core.chat({"question":q})
                self.assertFalse(r.get("overview_options"))
                with self.assertRaises(ValueError):
                    self.core.select_overview({"base":{"question":q},"label":"生命保険料控除"})

    def test_loan_shorthand_and_legacy_client_text(self):
        base={"question":"ローン控除教えて"}
        r=self.core.chat(base)
        self.assertEqual(r["overview_options"],["住宅ローン控除"])
        self.assertIn("住宅ローン控除",r["followup"])
        chosen=self.core.select_overview({"base":base,"label":"住宅ローン控除"})
        self.assertEqual(chosen["sources"][0]["code"],"1211-1")

    def test_missing_source_is_not_an_option(self):
        pages=self.core._service.corpus.pages_by_code.copy()
        pages.pop("1140")
        x=type("CorpusStub",(),{"pages_by_code":pages,"embedding":None})()
        self.assertEqual(Picker(x).options("保険料を払ったときの控除について教えて"),["社会保険料控除","地震保険料控除"])
