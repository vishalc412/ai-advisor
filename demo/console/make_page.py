#!/usr/bin/env python3
"""Make the recorded walkthrough: one self-contained HTML page that replays a real demo run.

    python3 demo/console/make_page.py demo/walkthrough.html [video.mp4]
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import data  # noqa: E402

DEMO = HERE.parent


def main():
    target = Path(sys.argv[1] if len(sys.argv) > 1 else DEMO / "walkthrough.html")
    video = sys.argv[2] if len(sys.argv) > 2 else ""
    work = DEMO / ".workspace" / "recording"
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "t.json"
        subprocess.run([sys.executable, "-I", str(DEMO / "run_demo.py"), "--workspace", str(work), "--json", str(out)],
                       check=True, capture_output=True)
        transcript = json.loads(out.read_text())
    page = data.page_data(transcript, work)
    blob = json.dumps(page).replace("</", "<\\/")
    html = (HERE / "index.html").read_text()
    extra = ("window.DEMO_VIDEO=" + json.dumps(video) + ";") if video else ""
    html = html.replace("<script>\n{", "<script>window.DEMO=" + blob + ";" + extra + "</script>\n<script>\n{", 1)
    target.write_text(html)
    print("wrote %s (%d KB)" % (target, len(html) // 1024))


if __name__ == "__main__":
    main()
