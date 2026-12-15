import hashlib
import unittest
from parse import parse, PAGE, BASE
class TestOfficialParser(unittest.TestCase):
    base="/taxes/shiraberu/taxanswer/shotoku/1120.htm"
    def get(self, body, enc="utf-8", code=None):
        path=code or self.base
        b=(f'<meta charset="{enc}">'+body).encode(enc)
        return parse(b,{"path":path,"url":BASE+path,"fetched_at":"2026-12-14T00:00Z","sha256":hashlib.sha256(b).hexdigest()})
    def html(self):
        return """<div id="contents"><nav>隠す</nav><ol class="breadcrumb"><li>パンくず</li></ol><h1>No.1120　試験のページ</h1><p>［令和８年４月１日現在法令等］</p>
<h2>対象税目</h2><p>所得税</p><h2>概要</h2><p>一般条件と例外を同じ節に置く（甲の場合は除く）。</p>
<table><tr><th>条件</th><th>数値</th></tr><tr><td>乙</td><td rowspan="2">100</td></tr></table>
<img src="logo.svg" alt="画像を掲載しない"><script>悪いスクリプト</script><h2>根拠法令等</h2><p>合成法1条</p>
<h2>関連コード</h2><a href="../shotoku/1122.htm">次の項目</a><a href="https://outside.example">外部</a>
<h2>お問い合わせ先</h2><p>お問い合わせ以後を除外</p></div><footer>削除</footer>"""
    def test_date_and_exceptions_and_table(self):
        r=self.get(self.html())
        self.assertEqual(r["law_as_of"],"2026-04-01")
        self.assertEqual(r["law_as_of_display"],"令和8年4月1日現在法令等")
        self.assertIn("甲の場合は除く",r["body"])
        self.assertIn("乙 | 100",r["body"])
        self.assertEqual(r["tables"][0]["rows"][1][1],{"kind":"data","text":"100","rowspan":2,"colspan":1})
        self.assertEqual(r["laws"],["合成法1条"])
        self.assertEqual(r["related"][0]["code"],"1122")
        for s in ("パンくず","悪い","削除","お問い合わせ以後","画像を掲載しない"):
            self.assertNotIn(s,r["body"])
        self.assertEqual(len(r["related"]),1)
        self.assertNotIn("applies_year",r)
    def test_missing_dates_visible(self):
        r=self.get(self.html().replace("［令和８年４月１日現在法令等］","適用時点不明"))
        self.assertIsNone(r["law_as_of"])
        self.assertIn("law_as_of_missing",r["warnings"])
    def test_title_code_mismatch(self):
        with self.assertRaises(ValueError):
            self.get(self.html().replace("No.1120","No.1122"))
    def test_code_suffix_canonical(self):
        self.assertEqual(PAGE.fullmatch("/taxes/shiraberu/taxanswer/shotoku/1211-1.htm")[2],"1211-1")
        self.assertIsNone(PAGE.fullmatch("/taxes/shiraberu/taxanswer/shotoku/1211-1.htm?query"))
    def test_shift_jis(self):
        r=self.get(self.html().replace("令和８年４月１日","平成３１年４月１日"),enc="shift_jis")
        self.assertEqual(r["law_as_of"],"2019-04-01")
    def test_invalid_date(self):
        r=self.get(self.html().replace("４月１日","２月３０日"))
        self.assertIn("invalid_law_as_of",r["warnings"])

class TestCatalog(unittest.TestCase):
    def test_active_anchors_exclude_comments_templates_foreign_hosts(self):
        from fetch import catalog_paths
        c=(f'<meta charset="utf-8"><a href="{TestOfficialParser.base}">現行</a>'
           '<!-- <a href="/taxes/shiraberu/taxanswer/shotoku/1990.htm">削除</a> -->'
           '<template><a href="/taxes/shiraberu/taxanswer/shotoku/1991.htm">旧</a></template>'
           '<a href="https://outside.example/taxes/shiraberu/taxanswer/shotoku/1992.htm">外</a>'
           '<a href="/taxes/shiraberu/taxanswer/shotoku/1993.htm" hidden>隠し</a>')
        self.assertEqual(catalog_paths(c.encode("utf-8")),[TestOfficialParser.base])