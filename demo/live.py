#!/usr/bin/env python3
"""The demo without a script: real AI Advisor in a fresh copy of the Northwind project. You type the request, it asks the questions.

    python3 demo/live.py                                  # opens Claude Code; then type any request
    python3 demo/live.py "Our agents must never push"     # opens it with this request

What it asks, recommends and builds depends on what you say, so no two runs are the same. It needs a signed-in Claude Code, and uses its
normal quota. The project copy is demo/.workspace/live/, and every start replaces it.
"""
import shutil
import subprocess
import sys
from pathlib import Path

DEMO = Path(__file__).resolve().parent
WORK = DEMO / ".workspace" / "live" / "northwind"


def main():
    request = sys.argv[1:]
    if request and request[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    claude = shutil.which("claude")
    if not claude:
        print("This needs Claude Code, which was not found. Install it and sign in, or run the free scripted demo: python3 demo/run_demo.py")
        return 1
    if WORK.exists():
        shutil.rmtree(WORK)
    shutil.copytree(DEMO / "northwind-start", WORK)
    shutil.copy(WORK / "env.sample", WORK / ".env")
    if shutil.which("git"):  # its own history; otherwise the agent reads the commits of the repository around it
        who = ["-c", "user.name=Northwind", "-c", "user.email=demo@example.com", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"]
        for step in (["init", "-q"], ["add", "-A"], who + ["commit", "-qm", "NWF-200 Start of the demo project"]):
            subprocess.run(["git"] + step, cwd=WORK, check=False)
    print("Northwind Freight, an invented project, is in %s\nTry: \"Every month someone spends an hour on our partner release notes. Can you make something for it?\"\n"
          "Claude Code first asks whether you trust this folder. Choose Yes.\n" % WORK)
    return subprocess.run([claude, "--plugin-dir", str(DEMO.parent)] + ([" ".join(request)] if request else []), cwd=WORK).returncode


if __name__ == "__main__":
    sys.exit(main())
