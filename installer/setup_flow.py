"""Collect public NTA pages, validate the generated catalogue, then launch the real HTTP smoke test."""
import argparse
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from datetime import datetime, timezone
import traceback

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source"
DATA = SOURCE / "collector" / "data"
sys.path.insert(0, str(SOURCE))
sys.path.insert(0, str(SOURCE / "collector"))
from collector import fetch
from collector import parse
from launch import run

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, choices=[20])
    args = parser.parse_args()
    print("[2/5] 国税庁の利用条件・robots.txtを確認し、公開資料を取得しています。", flush=True)
    terms, _ = fetch.get("/chuijiko/copy.htm")
    if "利用規約" not in fetch.decode(terms):
        raise RuntimeError("NTA terms page could not be verified")
    fetch.run(limit=args.limit)
    print("[3/5] SQLite・検索用データを構築しています。", flush=True)
    parse.sync()
    report = json.loads((DATA / "collection_report.json").read_text(encoding="utf-8"))
    pages = json.loads((DATA / "pages.json").read_text(encoding="utf-8"))
    expected = args.limit or report["index_codes"]
    if len(pages) < expected or len(pages) != report["exported"]:
        raise RuntimeError(f"取得不完全: {len(pages)}/{expected}。同じセットアップで取得を再開できます。")
    with closing(sqlite3.connect(str(DATA / "tax_answer.sqlite3"))) as db:
        if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise RuntimeError("SQLite integrity check failed")
        if db.execute("SELECT count(*) FROM pages").fetchone()[0] != len(pages):
            raise RuntimeError("SQLite / JSON count mismatch")
    print(f"[4/5] 実際のMitsubaでの検索・回答を確認しています（{len(pages)}件）。", flush=True)
    status = run(check=True, expected_count=len(pages))
    result = {"ok": True, "test_limit": args.limit, "pages": len(pages),
              "index_codes": report["index_codes"], "search": "No.1120",
              "model": status["model"], "python": sys.version.split()[0],
              "checked_at": datetime.now(timezone.utc).isoformat()}
    (ROOT / "setup-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False), flush=True)

if __name__ == "__main__":
    try:
        main()
    except Exception:
        trace = traceback.format_exc()
        (ROOT / "setup-error.txt").write_text(trace, encoding="utf-8")
        print(trace, file=sys.stderr)
        sys.exit(1)
