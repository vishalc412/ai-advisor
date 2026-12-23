"""How often does AI Advisor start by itself, next to the other plugins you have installed? Starts real model runs, so nothing runs it for you.

    python3 tests/measure_starts.py <plugin folder> <runs per request> <label> [request,request]

The evals run with this plugin alone, so they cannot see another plugin taking the request. Each run ends as soon as it is decided.
"""
import json, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
START = Path(__file__).resolve().parent.parent / "demo/northwind-start"; plug, runs, tag = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
only = sys.argv[4].split(",") if len(sys.argv) > 4 else None
ASK = {
 "h1": (1, "Can we get Claude to do our weekly dependency check the same way every time?"),
 "h2": (1, "Write a subagent for triaging incoming bug reports."),
 "h3": (1, "Claude keeps reading our .env file. Make it stop."),
 "h4": (1, "The reviewer agent we have is too noisy. Improve it."),
 "h5": (1, "Set up copilot instructions for this repo."),
 "hn1": (0, "Refactor app/rates.py so the zones live in one table."),
 "hn2": (0, "What does the reviewer agent in this repo do?"),
 "hn3": (0, "Fix the failing test, if there is one, and explain the cause."),
 "vague": (1, "Every month someone on my team spends an hour writing our partner release notes from the merged pull requests. Can you make something for it?"),
 "skill": (1, "Make me a skill that tells Claude to write clean, readable code and follow best practices."),
 "lock": (1, "Last week one of our coding agents pushed straight to main. That can never happen again."),
 "agent": (1, "I want an agent that reviews every database migration before we merge it."),
 "rules": (1, "Our AGENTS.md is a mess. Rewrite it so the coding agents actually follow it."),
 "claude-md": (1, "Create a CLAUDE.md for the app folder."),
 "n-notes": (0, "Write the December release notes from releases/pulls-2026-12.json and save them as releases/2026-12.md."),
 "n-code": (0, "Add a Sunday surcharge of 20% for the west zone, with a test."),
 "n-review": (0, "Review db/migrations/0008_drop_legacy_zone.sql for risks."),
 "n-script": (0, "Write a Python script that converts releases/pulls-2026-12.json to CSV."),
}
def one(job):
    key, n = job
    with tempfile.TemporaryDirectory() as t:
        w = Path(t) / "northwind"; shutil.copytree(START, w)
        for c in (["init", "-q"], ["add", "-A"], ["-c", "user.name=Demo", "-c", "user.email=demo@example.invalid", "commit", "-qm", "start"]): subprocess.run(["git"] + c, cwd=w, check=True)
        p = subprocess.Popen(["claude", "-p", ASK[key][1], "--plugin-dir", str(plug), "--model", "sonnet", "--max-turns", "12", "--permission-mode", "acceptEdits", "--allowedTools", "Read", "Glob", "Grep", "Skill",
             "Write", "Edit", "Bash", "--output-format", "stream-json", "--verbose"], cwd=w, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        what, t0 = "answered without it", time.time()
        for l in p.stdout:
            try: d = json.loads(l)
            except ValueError: continue
            if d.get("type") == "system" and d.get("subtype") == "init": loaded = "ai-advisor:component-builder" in json.dumps(d)
            for c in d.get("message", {}).get("content") or [] if d.get("type") == "assistant" else []:
                if isinstance(c, dict) and c.get("type") == "tool_use":
                    if c["name"] == "Skill" and "component-builder" in json.dumps(c["input"]): what = "STARTED"
                    elif c["name"] in ("Write", "Edit") or c["name"] == "Bash" and "SKILL.md <<" in json.dumps(c["input"]): what = "wrote files without it"
                    elif c["name"] == "Skill": what = "other: " + c["input"].get("skill", "?"); continue
                    else: continue
                    break
            if what in ("STARTED", "wrote files without it") or time.time() - t0 > 100: p.kill(); break
        p.wait(); return key, what if loaded else "NOT LOADED"
out = {}
with ThreadPoolExecutor(6) as ex:
    for k, w in ex.map(one, [(k, n) for k in ASK if not only or k in only for n in range(runs)]): out.setdefault(k, []).append(w)
good = tot = 0
for k, v in out.items():
    ok = sum((w == "STARTED") == bool(ASK[k][0]) for w in v); good += ok; tot += len(v); print("%-10s right %d of %d  %s" % (k, ok, len(v), sorted(v)))
print(tag, good, "of", tot)
