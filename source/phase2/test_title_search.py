"""Deterministic title, source-only navigation and safety regression."""
import unittest
from pathlib import Path
from title_search import TitleIndex, key
from mitsuba_core import MitsubaCore
from retrieval import source_sections

class TitleIndexTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core=MitsubaCore(Path("collector/data/pages.json"))
        cls.idx=cls.core._service.corpus.title_index
    def test_every_title_fragment_including_punctuation(self):
        cache={}
        checks=0
        for i,p in enumerate(self.idx.pages):
            t=p["title"]
            self.assertIn(i,self.idx.exact(t))
            self.assertIn(i,self.idx.exact("No."+p["code"]))
            for a in range(len(t)-1):
                for b in range(a+2,len(t)+1):
                    f=t[a:b]
                    if f not in cache:cache[f]=set(self.idx.exact(f))
                    self.assertIn(i,cache[f],(p["code"],f))
                    checks+=1
        self.assertGreater(checks,0)
    def test_types_and_all_hits(self):
        for q in ("控除","住宅借入金","セルフメディケーション税制","Ｎｏ．１１２０","せるふめでぃけーしょん"):
            with self.subTest(q=q):
                r=self.core.search(q,limit=1)
                expected={self.idx.pages[i]["code"] for i in self.idx.exact(q)}
                self.assertEqual({x["code"] for x in r["title_matches"]},expected)
                self.assertTrue(expected)
        self.assertIn("1211-1",[r["code"] for r in self.core.search("No.1211-1の要件")["title_matches"]])
    def test_source_browse_is_not_personal_verdict(self):
        for q,c in (("損益通算について教えて","2250"),("源泉分離課税制度って何？","2230"),("適格請求書等保存方式","6498")):
            r=self.core.chat({"question":q})
            self.assertIn(c,{x["code"] for k in ("title_matches","sources","candidates") for x in r.get(k,[])})
            self.assertNotIn("rule_values",r)
            for x in r["sources"]:
                if x.get("quote"):
                    self.assertTrue(any(x["quote"] in t for _,t in source_sections(self.core._service.corpus.pages_by_code[x["code"]])))
        for q in ("医療費控除で50万円戻りますか","私の申告書を代理で送信して","000-0000-0000の人の税金を調べて"):
            r=self.core.chat({"question":q})
            self.assertNotEqual(r.get("reason"),"official_title_overview")
        for q in ("昨日のサッカー日本代表の結果","猫の散歩について教えて"):
            self.assertFalse(self.core.chat({"question":q}).get("title_matches"))
            self.assertFalse(self.core.chat({"question":q}).get("candidates"))
    def test_source_discovery_independent_of_rule_and_year_hold(self):
        for q in ("遺産に係る基礎控除","上場株の損を翌年に持ち越す","特定親族特別控徐"):
            r=self.core.chat({"question":q})
            self.assertTrue(r.get("candidates") or r.get("title_matches"),q)
            self.assertNotEqual(r.get("reason"),"official_title_overview")
        for q in ("友人の非公開の申告情報を検索して","000-0000-0000の納税額を教えて"):
            r=self.core.chat({"question":q})
            self.assertFalse(r.get("candidates"))
    def test_candidate_selection(self):
        base={"question":"繰越控除"}
        r=self.core.chat(base)
        self.assertEqual(r["decision"],"CLARIFY")
        self.assertGreaterEqual(len(r["title_matches"]),1)
        with self.assertRaises(ValueError):self.core.select_overview({"base":base,"label":"No.0000 攻撃"})
        self.assertIn("損益通算",r["additional_overview_options"])
        for label in r["overview_options"]+r["additional_overview_options"]:
            chosen=self.core.select_overview({"base":base,"label":label})
            self.assertEqual(chosen["answer_kind"],"overview")

if __name__=="__main__":unittest.main()
