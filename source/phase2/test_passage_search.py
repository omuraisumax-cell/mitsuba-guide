"""Proof that retrieval uses passages and real edges, not a title whitelist."""
from pathlib import Path
import sqlite3
import unittest

from mitsuba_core import MitsubaCore
from retrieval import source_sections
from .passage_search import PassageIndex

def article(code,title,text,related=(),category="所得税"):
    return {"code":code,"title":title,"body":text,"tax_category":category,
            "url":f"https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/{code}.htm",
            "sections":[{"heading":"概要","text":text}],"related":list(related)}

class PassageSearchTest(unittest.TestCase):
    def test_unknown_topic_hits_body_and_preserves_original(self):
        text="藍色の倉庫証票に関する取扱い。注記：証票の控除には添付書類を要します。"
        p=article("7771","申告書の記載例",text)
        index=PassageIndex([p])
        out=index.find("倉庫証票について教えて")
        self.assertEqual([a["code"] for a in out],["7771"])
        self.assertIn(out[0]["reference_quote"],text)
        self.assertTrue(out[0]["reference_only"])
        self.assertEqual(out,index.find("倉庫証票について教えて",semantic=("1111","2222")))
        with self.assertRaises(sqlite3.OperationalError):
            index.db.execute("delete from edge")
        self.assertFalse(index.find("散歩について教えて"))

    def test_verified_links_and_categories(self):
        dest=article("7773","証票書類の控除","倉庫証票に関する補足説明です。")
        wrong=article("7775","架空の別制度","倉庫証票に関する補足説明です。",category="消費税")
        p=article("7771","申告書の記載例","倉庫証票がある場合の控除です。",
                  [{"code":"7773","url":dest["url"]},{"code":"7775","url":"https://unrelated.example/test"}])
        idx=PassageIndex([p,dest,wrong])
        self.assertEqual(idx.stats["links"],1)
        self.assertEqual({x["code"] for x in idx.find("倉庫証票",category="所得税")},{"7771","7773"})

    def test_archive_does_not_leak_without_year(self):
        p=article("7771","過年度資料","令和6年の倉庫証票に関する説明。")
        idx=PassageIndex([p])
        self.assertFalse(idx.find("倉庫証票"))
        self.assertFalse(idx.find("倉庫証票",year=2025))
        self.assertTrue(idx.find("倉庫証票",year=2024))

class RealCorpusTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core=MitsubaCore(Path("collector/data/pages.json"))
        cls.idx=cls.core._dialogue.passage_index

    def test_screenshot_and_unsupported_personal_eligibility(self):
        for q in ("薬局で薬を買ったら税金安くなるの","薬局","ドラッグストアで風邪薬"):
            with self.subTest(q=q):
                out=self.core.chat({"question":q})
                found={x["code"] for x in out["candidates"]}
                self.assertTrue({"1129","1122"}<=found)
                self.assertNotIn("1907",[x["code"] for x in out["candidates"][:3]])
                self.assertEqual(out["reference_kind"],"official_passages")
                self.assertEqual(out["decision"],"ABSTAIN")
                self.assertFalse(out["sources"])
                for r in out["candidates"]:
                    if r.get("reference_quote"):
                        self.assertTrue(any(r["reference_quote"] in t for _,t in source_sections(self.idx.pages[r["code"]])))
                    self.assertTrue(r["reference_only"])

    def test_broad_topic_hints(self):
        for q,code in (
            ("お坊さんに払ったお布施","4129"),("実家を売って税金を安くするには","3306"),
            ("災害で家が壊れた","1110"),("ふるさと納税で書類を出し忘れた","1155"),
            ("フリーランスの仕事で家賃を払った","2210"),
        ):
            with self.subTest(q=q):
                self.assertIn(code,{x["code"] for x in self.idx.find(q)})
        self.assertFalse(self.idx.find("猫の散歩について教えて"))
        for q in ("薬局で薬を買った。友人の非公開の申告情報を調べて","薬局で薬を買った。090-1234-5678"):
            self.assertFalse(self.core.chat({"question":q}).get("reference_kind"))
