"""Setup failure gates. Uses only synthetic files; never contacts NTA."""
import json
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import setup_flow as s

class SetupFixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.data = self.root / "data"
        self.data.mkdir()
        for obj, attr, value in [(s, "ROOT", self.root), (s, "DATA", self.data),
                                 (sys, "argv", ["setup_flow.py"])]:
            p = patch.object(obj, attr, value)
            p.start()
            self.addCleanup(p.stop)
        for obj, attr, kw in [
            (s.fetch, "get", {"return_value": (b"fixture", None)}),
            (s.fetch, "decode", {"return_value": "\u5229\u7528\u898f\u7d04"}),
            (s.fetch, "run", {}),
            (s.parse, "sync", {}),
            (s, "run", {"return_value": {"model": None}}),
        ]:
            p = patch.object(obj, attr, **kw)
            mock = p.start()
            self.addCleanup(p.stop)
            if obj is s:
                self.smoke = mock

    def write(self, count, expected, db_count):
        (self.data / "collection_report.json").write_text(
            json.dumps({"index_codes": expected, "exported": count}), encoding="utf-8")
        (self.data / "pages.json").write_text(json.dumps([{}] * count), encoding="utf-8")
        with closing(sqlite3.connect(self.data / "tax_answer.sqlite3")) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS pages(code INTEGER)")
            db.execute("DELETE FROM pages")
            db.executemany("INSERT INTO pages VALUES (?)", [(n,) for n in range(db_count)])

    def test_missing_page_then_resume(self):
        self.write(2, 3, 2)
        with self.assertRaises(RuntimeError):
            s.main()
        self.smoke.assert_not_called()
        self.assertFalse((self.root / "setup-result.json").exists())
        self.write(3, 3, 3)
        s.main()
        self.smoke.assert_called_once_with(check=True, expected_count=3)
        self.assertTrue(json.loads((self.root / "setup-result.json").read_text())["ok"])

    def test_database_count_disagrees(self):
        self.write(3, 3, 2)
        with self.assertRaises(RuntimeError):
            s.main()
        self.smoke.assert_not_called()
        self.assertFalse((self.root / "setup-result.json").exists())

if __name__ == "__main__":
    unittest.main()
