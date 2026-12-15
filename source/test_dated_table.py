"""Verify a verified No.1199 public snapshot and reject malformed table cells."""
import json
from pathlib import Path
import unittest
from dated_table import basic_resident, expand

class TestGrid(unittest.TestCase):
    def test_excludes_overlaps(self):
        def c(text,h=1,w=1): return {"text":text,"rowspan":h,"colspan":w}
        with self.assertRaises(ValueError):
            expand([[c("a"),c("b",2),c("c"),c("d"),c("e")],[c("x",1,2),c("y"),c("z")]])
    def test_excludes_missing_cols(self):
        c={"text":"x","rowspan":1,"colspan":1}
        with self.assertRaises(ValueError): expand([[c],[c]])

class TestOfficialGrid(unittest.TestCase):
    def test_snapshot(self):
        f=Path(__file__).parent/"collector/data/pages.json"
        if not f.exists(): self.skipTest("Public official corpus not fetched")
        p=next(x for x in json.loads(f.read_text(encoding="utf-8")) if x["code"]=="1199")
        self.assertEqual([basic_resident(p,y,6_000_000,True)["yen"] for y in (2024,2025,2026)],[480000,630000,670000])
        self.assertEqual([basic_resident(p,y,1_320_000,True)["yen"] for y in (2024,2025,2026)],[480000,950000,1040000])
        self.assertEqual(basic_resident(p,2025,25_000_001,True)["yen"],0)
        self.assertEqual(basic_resident(p,2025,25_000_000,True)["yen"],160000)
        for y,confirmed in [(2023,True),(2027,True),(2026,False),(2026,1)]:
            with self.assertRaises(ValueError): basic_resident(p,y,1_320_001,confirmed)
        with self.assertRaises(ValueError): basic_resident(dict(p,law_as_of="2027-04-01"),2025,1,True)
