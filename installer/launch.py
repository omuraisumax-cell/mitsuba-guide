"""Start the public app on an available loopback port, verify it, then open the default browser."""
import argparse
import json
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source"
DATA = SOURCE / "collector" / "data"

def run(check=False, expected_count=None):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    if expected_count is None:
        expected_count = json.loads((ROOT / "setup-result.json").read_text(encoding="utf-8"))["pages"]
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    def get(path):
        with opener.open(url + path, timeout=5) as response:
            return json.load(response)
    def ask():
        req = urllib.request.Request(url + "/api/ask",
            data=json.dumps({"question":"医療費控除ってなに？"}, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type":"application/json"})
        with opener.open(req, timeout=20) as response:
            return json.load(response)
    child = subprocess.Popen([sys.executable, str(SOURCE / "app.py"), "--search-only",
                              "--port", str(port)], cwd=SOURCE, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                             env={**__import__("os").environ, "PYTHONUTF8":"1", "PYTHONIOENCODING":"utf-8"})
    try:
        # The child's exact startup announcement confirms that THIS process owns the port.
        import threading
        import queue
        output = queue.Queue()
        def relay():
            for line in child.stdout:
                output.put(line)
        threading.Thread(target=relay, daemon=True).start()
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            if child.poll() is not None:
                raise RuntimeError("Mitsuba startup failed")
            try:
                line = output.get(timeout=0.5)
            except queue.Empty:
                continue
            print(line.rstrip(), flush=True)
            if line.strip() == "Mitsuba: " + url:
                break
        else:
            raise RuntimeError("Mitsuba startup timed out")
        status = get("/api/status")
        if (status["codename"] != "mitsuba" or status["count"] != expected_count
                or status["model"] is not None or status["intent_model"] is not None):
            raise RuntimeError("Unexpected app status")
        query = ask()
        if query.get("decision") != "ANSWER" or not any(
            str(s.get("code")) == "1120" and str(s.get("url","")).startswith(
            "https://www.nta.go.jp/") for s in query.get("sources", [])):
            raise RuntimeError("No.1120 source smoke test failed")
        if check:
            return status
        print("ブラウザでMitsubaを開きます。このウィンドウを閉じると終了します。", flush=True)
        webbrowser.open(url + "/")
        while child.poll() is None:
            time.sleep(0.5)
        raise RuntimeError("Mitsuba stopped unexpectedly")
    except KeyboardInterrupt:
        return None
    finally:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        child.stdout.close()

if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    a=p.parse_args()
    try:
        run(check=a.check)
    except Exception as exc:
        print("起動できませんでした:", exc, file=sys.stderr)
        if not a.check and sys.stdin.isatty():
            input("Enterキーで閉じます。")
        sys.exit(1)
