#!/usr/bin/env python3
"""The AI Advisor demo console: a small local web page that runs each scene live and lets you type at the lock.

    python3 demo/console/server.py            # then open http://127.0.0.1:8765

Standard library only. It listens on this computer only (127.0.0.1), runs the demo in demo/.workspace/console,
and starts no model runs.
"""
import argparse
import json
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import data  # noqa: E402

DEMO = HERE.parent
WORK = DEMO / ".workspace" / "console"
BUSY = threading.Lock()  # every run starts by emptying the project copy, so one thing at a time


def run_demo(phase=None):
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "t.json"
        cmd = [sys.executable, "-I", str(DEMO / "run_demo.py"), "--workspace", str(WORK), "--json", str(out)]
        if phase is not None:
            cmd += ["--phase", str(phase)]
        started = time.time()
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        if r.returncode:
            return {"error": "The demo stopped: " + (r.stderr or r.stdout).strip()[-400:]}
        result = json.loads(out.read_text())
        result["seconds"] = round(time.time() - started, 1)
        return result


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, kind="application/json"):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            return self.send(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
        if self.path == "/api/demo":
            with BUSY:
                transcript = run_demo()
                page = transcript if "error" in transcript else data.page_data(transcript, WORK)
            return self.send(500 if "error" in page else 200, page)
        self.send(404, {"error": "not found"})

    def body(self):
        size = int(self.headers.get("content-length") or 0)
        return json.loads(self.rfile.read(min(size, 10000)) or b"{}")

    def do_POST(self):
        if self.path == "/api/run":
            phase = int(self.body().get("phase", 5))
            with BUSY:
                result = run_demo(max(0, min(phase, 5)))
            return self.send(200, result)
        if self.path == "/api/lock":
            command = str(self.body().get("command", ""))[:2000]
            with BUSY:
                result = data.check(WORK, command)
            return self.send(200, result)
        self.send(404, {"error": "not found"})

    def log_message(self, *args):
        pass


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", type=int, default=8765)
    port = p.parse_args().port
    print("AI Advisor demo console on http://127.0.0.1:%d  (Ctrl+C to stop)" % port)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
