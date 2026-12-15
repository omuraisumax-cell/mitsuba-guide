import contextlib
import hashlib
import io
import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
import fetch
INDEX_DATA=("".join(f'<a href="/taxes/shiraberu/taxanswer/shotoku/{i}.htm">No.{i}</a>' for i in range(2000,2500))).encode("utf-8")
ROBOTS=b'User-agent: *\r\nDisallow: /forbidden/'
ENTITY=b"example HTML revision A"
class TestFetchPolicy(unittest.TestCase):
    def test_checkpoint_and_conditional_refresh(self):
        requests=[]
        def fake(path,headers=None):
            requests.append((path,headers))
            if path=="/robots.txt":return ROBOTS,{}
            if path==fetch.INDEX:return INDEX_DATA,{}
            if headers:
                self.assertEqual(headers,{"If-None-Match":"tag-a","If-Modified-Since":"Mon, 01 Jun 2026 00:00:00 GMT"})
                raise HTTPError(fetch.BASE+path,304,"not modified",{},None)
            return ENTITY,{"ETag":"tag-a","Last-Modified":"Mon, 01 Jun 2026 00:00:00 GMT"}
        with tempfile.TemporaryDirectory() as tmp:
            tmp=pathlib.Path(tmp)
            with patch.object(fetch,"ROOT",tmp),patch.object(fetch,"get",side_effect=fake),contextlib.redirect_stdout(io.StringIO()):
                fetch.run(limit=1)
                fetch.run(limit=1)
                fetch.run(refresh=True,limit=1)
            pages=[r for r in requests if r[0] not in {"/robots.txt",fetch.INDEX}]
            self.assertEqual(len(pages),2)
            meta=json.loads(next((tmp/"raw").glob("*.json")).read_text(encoding="utf-8"))
            self.assertEqual(meta["sha256"],hashlib.sha256(ENTITY).hexdigest())
            self.assertTrue((tmp/"raw"/meta["file"]).is_file())
            self.assertGreaterEqual(meta["checked_at"],meta["fetched_at"])
    def test_throttle_stops_instead_of_retry(self):
        hits=[]
        def fake(path,headers=None):
            if path=="/robots.txt":return ROBOTS,{}
            if path==fetch.INDEX:return INDEX_DATA,{}
            hits.append(path)
            raise HTTPError(fetch.BASE+path,429,"throttled",{},None)
        with tempfile.TemporaryDirectory() as tmp:
            tmp=pathlib.Path(tmp)
            with patch.object(fetch,"ROOT",tmp),patch.object(fetch,"get",side_effect=fake):
                with self.assertRaisesRegex(RuntimeError,"stopped on HTTP 429"):
                    fetch.run(limit=2)
            self.assertEqual(len(hits),1)
            event=json.loads((tmp/"fetch_failures.jsonl").read_text(encoding="utf-8"))
            self.assertEqual(event["reason"],"http_429")
    def test_forbidden_robots_stops_before_index(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(fetch,"ROOT",pathlib.Path(tmp)),patch.object(fetch,"get",return_value=(b"User-agent: *\r\nDisallow: /",{})) as get:
            with self.assertRaisesRegex(RuntimeError,"robots policy"):
                fetch.run(limit=1)
            get.assert_called_once_with("/robots.txt")
