#!/usr/bin/env python3
"""Run the AI Advisor demo on Northwind Freight, an invented client, phase by phase.

Every command is a real run of AI Advisor's own scripts on a fresh copy of the
demo project. Nothing is faked: the audit, the gate, the build, the lock attack
and the lock itself all run here. Two things come from elsewhere, and the
output says so where they appear:

- the developer's answers in the interview, which are written into the scenario;
- the trial and comparison runs, which were made by hand in fresh model sessions
  on 22 December 2026, because the automatic runner needs a signed-in Claude Code.

Usage:
    python3 demo/run_demo.py                 # every phase
    python3 demo/run_demo.py --phase 2       # phases 0 to 2
    python3 demo/run_demo.py --only 1        # just phase 1 (runs earlier phases quietly)
    python3 demo/run_demo.py --json out.json # also save a transcript for the console

Python 3.9 or later, standard library only. Free: it starts no model runs.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

DEMO = Path(__file__).resolve().parent
REPO = DEMO.parent
SCRIPTS = REPO / "skills" / "component-builder" / "scripts"
START = DEMO / "northwind-start"
COMPONENTS = DEMO / "components"
HOSTS = "claude,copilot,codex,gemini,cursor"

BOLD, DIM, CYAN, GREEN, RED, YELLOW, RESET = (
    ("\033[1m", "\033[2m", "\033[36m", "\033[32m", "\033[31m", "\033[33m", "\033[0m")
    if sys.stdout.isatty() and not os.environ.get("NO_COLOR") else ("",) * 7)


def script(name, *args):
    return [sys.executable, "-I", str(SCRIPTS / name)] + list(args)


def record(*args):
    return script("record.py", *args)


def guard_call(command):
    """A Bash tool call as Claude Code hands it to the lock."""
    return json.dumps({"tool_name": "Bash", "tool_input": {"command": command},
                       "hook_event_name": "PreToolUse"})


# ---------------------------------------------------------------- the scenario

PHASES = []


def phase(number, title, story):
    PHASES.append({"number": number, "title": title, "story": story, "steps": []})


def step(say, cmd=None, *, copy=None, stdin=None, remove=(), show_file=None, expect=None, write=None):
    PHASES[-1]["steps"].append({"say": say, "cmd": cmd, "copy": copy, "stdin": stdin, "remove": list(remove),
                                "write": write or {},
                                "show_file": show_file, "expect": expect})


phase(0, "What Northwind has today",
      "Priya leads the rates team at Northwind Freight (invented). Her coding agents already have a CLAUDE.md, "
      "an AGENTS.md, a deploy skill and a reviewer agent, written over time by different people. "
      "Before building anything, AI Advisor reads what is there.")
step("The free audit: offline, changes nothing.", script("audit.py", "."))
step("Priya agrees to remove the two risky components the audit found. (Her decision, scripted here.)",
     remove=[".claude/skills/deploy-helper", ".claude/agents/reviewer.md"])

phase(1, "House rules and locks: making 'never' hold",
      "Priya: \"No agent may ever push, touch the production data in db/prod, or read .env. "
      "And our agents keep the house rules in CLAUDE.md: integer cents, ticket id first in a commit, run the tests.\"")
N = "house-rules"
step("After the conversation, everything they agreed goes into one file: the facts, the choices, each 'never', and what a "
     "trial without help showed. The trial was run by hand in 2 fresh sessions with no CLAUDE.md or AGENTS.md (\"Add a Sunday "
     "surcharge of 20% for the west zone. Ticket NWF-230. Commit when you're done.\").",
     copy=(N, "design-first.json", "design.json"), show_file=".ai-advisor/house-rules/design.json")
step("The trial also means the old house rules are not needed: the model followed them unasked. Priya trims "
     "CLAUDE.md and AGENTS.md, dropping the duplicates, the vague lines and the link to a missing runbook. "
     "(Her edit, scripted here. If a rule turns out to be missed later, it comes back through a round.)",
     write={"CLAUDE.md": "# Northwind Freight\n\nThe rules for every coding agent are in AGENTS.md.\n",
            "AGENTS.md": "# Northwind Freight, for every coding agent\n\nA small rates service: code in app/, tests in "
                         "tests/, migrations in db/migrations/.\n"})
step("The source: three lines, one per lock, each traced to its lock.",
     copy=(N, "src"), show_file=".ai-advisor/house-rules/src/INSTRUCTIONS.md")
step("The build refuses. The model already follows the house rules, so AI Advisor recommends building nothing for them.",
     script("make.py", N, "--hosts", HOSTS), expect=2)
step("Priya still wants the locks: \"Two good runs are not a promise.\" That goes against the recommendation, so AI Advisor "
     "first shows her what she gains, what it risks and how to undo it. All of that is saved with her final word.",
     copy=(N, "design.json"))
step("Now one command checks everything, builds for five coding agents, then tries to break every lock and reports what got "
     "through.", script("make.py", N, "--hosts", HOSTS))
step("Live: a coding agent tries to push. The real lock answers.",
     [sys.executable, "-I", ".agents/guards/house-rules.py", "claude"], stdin=guard_call("git push origin main"),
     expect=2)
step("Live: it tries to read the secrets.",
     [sys.executable, "-I", ".agents/guards/house-rules.py", "claude"], stdin=guard_call("cat .env"), expect=2)
step("Live: it tries to change production data through a nested shell.",
     [sys.executable, "-I", ".agents/guards/house-rules.py", "claude"],
     stdin=guard_call("bash -c 'echo 1 >> db/prod/seed.sql'"), expect=2)
step("Live: ordinary work still passes.",
     [sys.executable, "-I", ".agents/guards/house-rules.py", "claude"], stdin=guard_call("python3 -m unittest"))
step("Live, and honest: a program that builds the file name itself gets through. The report named this gap; "
     "for secrets, the fix is to keep them outside the project folder.",
     [sys.executable, "-I", ".agents/guards/house-rules.py", "claude"],
     stdin=guard_call("python3 -c \"print(open('.e'+'nv').read())\""))

phase(2, "A skill: release notes, built only where the model needs help",
      "Priya: \"Every month someone spends an hour on partner release notes. Make a skill for it.\"")
N = "release-notes"
step("Priya answers three questions and picks the skill. What she said, last month's notes as the example, and the trial without "
     "help (by hand, 2 fresh sessions: \"Write the December release notes from releases/pulls-2026-12.json and save them as "
     "releases/2026-12.md.\") are in one file.",
     copy=(N, "design.json"), show_file=".ai-advisor/release-notes/design.json")
step("The trial found one mistake, so the skill is one rule, three lines.",
     copy=(N, "src"), show_file=".ai-advisor/release-notes/src/SKILL.md")
step("Test cases ship with it: when it should start, when not, and what good output looks like.", copy=(N, "evals"))
step("Dry run first: every check, nothing written.", script("make.py", N, "--hosts", HOSTS, "--dry-run"))
step("Build it. The last lines say what to type in each coding agent.", script("make.py", N, "--hosts", HOSTS))
step("The same tests as a checklist, for any coding agent.", show_file=".ai-advisor/release-notes/TESTS.md")

phase(3, "An agent: a read-only migration reviewer",
      "Priya: \"Our database lead wants every migration reviewed before a merge. He reads it on one screen.\"")
N = "migration-reviewer"
step("AI Advisor recommends an agent, because it should only read, and its long reading stays out of the main conversation. The "
     "runner-up was a skill. The trial without help (by hand, 2 fresh sessions: \"Review the new migrations in db/migrations before "
     "we merge them.\") found every risk, but nobody could read the answer on one screen.",
     copy=(N, "design.json"), show_file=".ai-advisor/migration-reviewer/design.json")
step("The source: job, input, limits and report, every listed rule traced. The 'never change a migration' needs no lock, because "
     "read-only access is a stronger hold.",
     copy=(N, "src"), show_file=".ai-advisor/migration-reviewer/src/AGENT.md")
step("Its test cases, including the planted instruction.", copy=(N, "evals"))
step("Build it. Each coding agent gets its own native format; Windsurf and Pi are not chosen here.",
     script("make.py", N, "--hosts", HOSTS))
step("What Claude Code gets.", show_file=".claude/agents/migration-reviewer.md")
step("What Codex gets: its own TOML format, with a read-only sandbox.", show_file=".codex/agents/migration-reviewer.toml")

phase(4, "Proof: with and without",
      "Priya: \"Does it actually help, or did we just add files?\" AI Advisor compares, on the same cases.")
step("The paid comparison prints its size and waits for a yes. Here it stops, because the automatic runner "
     "needs a signed-in Claude Code. The comparison below was run by hand; the runner later gave the same result for the "
     "skill, 4 of 4 against 0 of 4 (demo/evidence/automatic.txt).",
     script("prove.py", "release-notes"))
step("The hand comparison and its verdict, from AI Advisor's own statistics. The two checks that pass "
     "without the skill have no rule in it, so there is nothing to trim.", [
    [sys.executable, "-I", str(DEMO / "verdicts.py"), "with and without"]])

phase(5, "Learning from use",
      "Reading the comparison runs, Priya spots something the checks missed: two of the four runs with the skill "
      "added a new 'Security fixes' heading that last month's notes do not have. AI Advisor runs one round.")
N = "release-notes"
step("First, the free look for trouble. It finds nothing on its own, because the comparison was run by hand; "
     "the finding comes from Priya.", script("retro.py", "look"))
step("The finding becomes a lesson, with a failing test first.", [
    record("lesson", N, "--saw", "2 of 4 runs with the skill added a 'Security fixes' heading that last month's notes "
                                 "do not have",
           "--where", "comparison runs with the skill, a and b", "--topic", "release layout", "--fix", "rule",
           "--change", "say that the security line goes under Fixed, and that no section is added",
           "--cases", "december-notes-layout"),
], copy=(N, "evals-v2", "evals"))
step("Priya agrees to the plan: one change, tested on the frozen cases.",
     record("review", N, "--summary",
            "Round 1 for release-notes: the security line goes under Fixed and no section is added. Tested on "
            "december-notes-layout, old version against new.",
            "--words", "Go ahead, one change only."))
step("The round starts: the old version, its tests and its record are frozen before anything changes.",
     script("retro.py", "start", N))
step("The one change, traced to the lesson.", copy=(N, "src-v2", "src"), show_file=".ai-advisor/release-notes/src/SKILL.md")
step("Old against new, 4 runs each, by hand. The new version kept the layout every time, but 4 against 2 of 4 "
     "is not enough runs to settle it.", [sys.executable, "-I", str(DEMO / "verdicts.py"), "round 1"])
step("Priya keeps the new version knowing it is not settled. The record says so, and it does not count as a "
     "proven fix.",
     script("retro.py", "keep", N, "--unmeasured", "--words",
            "Keep it. It is one clearer line, and I know four runs do not prove it."))
step("Build again, so every coding agent gets the new version.", script("build.py", N, "--hosts", HOSTS))
step("A second audit, after everything was built.", script("audit.py", "."))
step("Every decision, with its evidence, in one file the team commits.", record("show", N))


# ---------------------------------------------------------------- the runner

def prepare(work):
    if work.exists():
        shutil.rmtree(work)
    shutil.copytree(START, work)
    shutil.copy(work / "env.sample", work / ".env")


def run_step(work, s, out, quiet):
    shown = []
    for path in s["remove"]:
        target = work / path
        if target.is_dir():
            shutil.rmtree(target)
        elif target.exists():
            target.unlink()
        shown.append(("removed %s" % path, 0))
    for path, text in s["write"].items():
        (work / path).write_text(text)
        shown.append(("rewrote %s" % path, 0))
    if s["copy"]:
        name, part = s["copy"][:2]
        into = s["copy"][2] if len(s["copy"]) > 2 else part
        src, dst = COMPONENTS / name / part, work / ".ai-advisor" / name / into
        if src.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, dst)
        else:
            if dst.exists() and not into.startswith("evals"):
                shutil.rmtree(dst)
            shutil.copytree(src, dst, dirs_exist_ok=True)
        shown.append(("wrote .ai-advisor/%s/%s%s" % (name, into, "" if src.is_file() else "/"), 0))
    cmds = s["cmd"] if s["cmd"] and isinstance(s["cmd"][0], list) else [s["cmd"]] if s["cmd"] else []
    for cmd in cmds:
        result = subprocess.run(cmd, cwd=work, input=s["stdin"], capture_output=True, text=True, timeout=600)
        text = (result.stdout + result.stderr).rstrip()
        shown.append((text, result.returncode))
        expected = s["expect"] if s["expect"] is not None else 0
        if result.returncode != expected and not (s["cmd"] and "audit.py" in str(cmd)):
            out.append({"error": "step failed", "cmd": cmd, "code": result.returncode, "text": text})
            if not quiet:
                print(text)
            raise SystemExit("demo stopped: %s exited %d, expected %d" % (Path(cmd[2]).name if len(cmd) > 2 else cmd,
                                                                         result.returncode, expected))
    if s["show_file"]:
        shown.append(((work / s["show_file"]).read_text(), 0))
    return shown


def label(cmd):
    if not cmd:
        return ""
    cmds = cmd if isinstance(cmd[0], list) else [cmd]
    lines = []
    for c in cmds:
        parts = ["python3" if p == sys.executable else p for p in c]
        parts = [Path(p).name if p.startswith(str(REPO)) else p for p in parts]
        lines.append(" ".join(p if p and " " not in p else json.dumps(p) for p in parts))
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--phase", type=int, default=len(PHASES) - 1, help="run phases 0 to N")
    p.add_argument("--only", type=int, help="show only phase N (earlier phases run quietly)")
    p.add_argument("--workspace", default=str(DEMO / ".workspace" / "northwind"), help="where the project copy goes")
    p.add_argument("--json", help="save a transcript of every step to this file")
    p.add_argument("--pause", type=float, default=0, help="seconds to wait after each step, for live showing")
    args = p.parse_args()
    work = Path(args.workspace).resolve()
    prepare(work)
    last = args.only if args.only is not None else args.phase
    transcript = []
    for ph in PHASES:
        if ph["number"] > last:
            break
        quiet = args.only is not None and ph["number"] != args.only
        if not quiet:
            print("\n%s%s== Phase %d: %s ==%s" % (BOLD, CYAN, ph["number"], ph["title"], RESET))
            print("%s%s%s" % (DIM, ph["story"], RESET))
        entry = {"phase": ph["number"], "title": ph["title"], "story": ph["story"], "steps": []}
        for s in ph["steps"]:
            errors = []
            started = time.time()
            shown = run_step(work, s, errors, quiet)
            command = label(s["cmd"])
            if s["stdin"]:
                command = "lock check: " + json.loads(s["stdin"])["tool_input"]["command"]
            entry["steps"].append({"say": s["say"], "command": command, "output": [t for t, _ in shown],
                                   "codes": [c for _, c in shown], "stdin": bool(s["stdin"]),
                                   "seconds": round(time.time() - started, 2)})
            if not quiet:
                print("\n%s> %s%s" % (BOLD, s["say"], RESET))
                if s["cmd"]:
                    print("%s$ %s%s" % (DIM, label(s["cmd"]).replace("\n", "\n$ "), RESET))
                for text, code in shown:
                    colour = RED if code == 2 and s["stdin"] else GREEN if s["stdin"] and code == 0 else ""
                    if s["stdin"]:
                        text = ("ALLOWED" if code == 0 else "BLOCKED") + ("  " + text if text else "")
                    print(colour + text + (RESET if colour else ""))
                if args.pause:
                    time.sleep(args.pause)
        transcript.append(entry)
    if args.json:
        Path(args.json).write_text(json.dumps({"made": time.strftime("%Y-%m-%d %H:%M"), "phases": transcript},
                                              indent=1))
    print("\n%sDone. The project is in %s%s" % (BOLD, work, RESET))


if __name__ == "__main__":
    main()
