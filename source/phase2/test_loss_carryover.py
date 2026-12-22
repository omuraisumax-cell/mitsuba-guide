from pathlib import Path
import unittest
from mitsuba_core import MitsubaCore
from phase2.concept_overview import LOSS_OPTIONS, reference
from retrieval import source_sections

class LossCarryoverTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core=MitsubaCore(Path("collector/data/pages.json"))

    def test_choices(self):
        for q in ("損益繰越教えて","損失の繰り越しって何？","赤字繰越を教えて","繰越控除について知りたい"):
            with self.subTest(q=q):
                r=self.core.chat({"question":q})
                self.assertEqual(r["decision"],"CLARIFY")
                self.assertEqual(r["overview_options"],list(LOSS_OPTIONS))
                self.assertFalse(r["sources"])
                self.assertFalse(r["model_attempted"])

    def test_verified_selection(self):
        for label,code in zip(LOSS_OPTIONS,("2070","1474","3203"),strict=True):
            with self.subTest(label=label):
                r=self.core.select_overview({"base":{"question":"損益繰越教えて"},"label":label})
                self.assertEqual(r["decision"],"ANSWER")
                a=r["sources"][0]
                self.assertEqual(a["code"],code)
                self.assertTrue(any(h==a["heading"] and a["quote"] in t for h,t in source_sections(self.core._service.corpus.pages_by_code[code])))

    def test_specific_and_personal_boundaries(self):
        for q,c in (("純損失の繰越し教えて","2070"),("上場株式の損失繰越って何？","1474"),("自宅売却の赤字繰越について教えて","3203")):
            self.assertEqual(self.core.chat({"question":q})["sources"][0]["code"],c)
        for q in ("損益繰越で50万円控除できる？","私の損失に繰越控除を適用できる？"):
            self.assertFalse(self.core.chat({"question":q}).get("overview_options"))
        pages=self.core._service.corpus.pages_by_code.copy()
        pages.pop("2070")
        self.assertIsNone(reference(LOSS_OPTIONS[0],pages))
