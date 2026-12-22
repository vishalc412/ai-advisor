#!/usr/bin/env python3
"""Compare a built skill or agent with no skill at all, using Claude Code's own eval runner.

Without --yes it only prints the size of the run. Real runs use the developer's own model quota.
"""
import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import prepare  # noqa: E402
from common import Problem, run, workspace  # noqa: E402


def fisher(a, b, c, d):
    """Two-sided Fisher exact test for a table of passes and fails: with (a, b), without (c, d)."""
    row, col, total = a + b, a + c, a + b + c + d

    def chance(x):
        return math.comb(col, x) * math.comb(total - col, row - x) / math.comb(total, row)

    seen = chance(a)
    return sum(p for p in map(chance, range(max(0, row + col - total), min(row, col) + 1)) if p <= seen * (1 + 1e-9))


def verdict(with_pass, with_total, without_pass, without_total):
    if not with_total or not without_total:
        return "INCONCLUSIVE", 1.0
    p = fisher(with_pass, with_total - with_pass, without_pass, without_total - without_pass)
    if p >= 0.05:
        return "INCONCLUSIVE", p
    return ("HELPED" if with_pass / with_total > without_pass / without_total else "HURT"), p


def tally(result, threshold=0.999):
    """Count clean runs per arm; runs that ended in an error are reported, not counted."""
    counts = {"with": [0, 0], "without": [0, 0]}
    broken = 0
    for case in result.get("cases", []):
        for arm, count in counts.items():
            for one in case.get("arms", {}).get(arm) or []:
                if one.get("error") or one.get("aborted") or one.get("skippedPaidGraders") or one.get("score") is None:
                    broken += 1
                    continue
                count[1] += 1
                count[0] += one["score"] >= threshold
    return counts, broken


def assemble(root, name, target):
    done = prepare(root, name, ["claude"])
    if not done["kinds"] & {"skill", "agent"}:
        raise Problem("only skills and agents can be proved this way")
    if done["errors"]:
        raise Problem("fix the free checks first:\n  " + "\n  ".join(done["errors"]))
    for path, data in done["out"].items():
        if not path.startswith((".claude/skills/", ".claude/agents/")):
            continue
        file = target / path.replace(".claude/", "", 1)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
    manifest = target / ".claude-plugin" / "plugin.json"
    manifest.parent.mkdir()
    manifest.write_text(json.dumps({"name": name, "version": "0.0.0", "description": "Proof run"}), encoding="utf-8")
    cases = workspace(root, name) / "evals"
    found = sorted(p for p in cases.glob("*") if (p / "prompt.md").is_file()) if cases.is_dir() else []
    if not found:
        raise Problem("no cases in %s; write them first (references/testing.md)" % cases)
    shutil.copytree(cases, target / "evals", ignore=shutil.ignore_patterns("results"))
    return found


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("name")
    p.add_argument("--root", default=".")
    p.add_argument("--runs", type=int, default=3, help="runs per case, with and without (default 3)")
    p.add_argument("--model")
    p.add_argument("--allow-tools", help="comma list the cases need beyond reading, for example Write,Edit,Bash")
    p.add_argument("--scaffold", action="store_true", help="run each case's own setup script")
    p.add_argument("--yes", action="store_true", help="the user has seen the size of the run and agreed")
    args = p.parse_args()
    if not 1 <= args.runs <= 50:
        raise Problem("--runs must be 1-50")
    with tempfile.TemporaryDirectory() as temporary:
        target = Path(temporary) / args.name
        target.mkdir()
        cases = assemble(args.root, args.name, target)
        graders = sum(1 for c in cases for g in c.glob("graders/*.md")
                      if "type: llm" in g.read_text(encoding="utf-8"))
        total = len(cases) * args.runs * 2
        print("%d case(s) x %d run(s) x 2 (with and without) = %d agent runs, plus up to %d short judge calls" % (
            len(cases), args.runs, total, graders * args.runs * 2 * 3), flush=True)
        if not args.yes:
            print("Nothing has run. Show the user this size, and add --yes only when they agree.")
            return 0
        if not shutil.which("claude"):
            raise Problem("Claude Code is not installed; run the cases by hand (references/testing.md)")
        output = Path(temporary) / "result.json"
        page = (workspace(args.root, args.name) / "proof.html").resolve()
        command = ["claude", "plugin", "eval", str(target), "--runs", str(args.runs), "--trust-plugin", "--no-publish",
                   "--ablation", "with-without", "-j", "3", "--json", str(output), "--report", str(page)]
        command += ["--model", args.model] if args.model else []
        command += ["--allow-tools", args.allow_tools] if args.allow_tools else []
        command += ["--scaffold"] if args.scaffold else []
        done = subprocess.run(command)
        if not output.is_file():
            raise Problem("the eval runner stopped with exit code %d and no result" % done.returncode)
        result = json.loads(output.read_text(encoding="utf-8"))
        saved = workspace(args.root, args.name) / "proof.json"
        shutil.copy(output, saved)
    counts, broken = tally(result)
    word, chance = verdict(*counts["with"], *counts["without"])
    print("\nwith: %d of %d runs passed    without: %d of %d" % (*counts["with"], *counts["without"]))
    if broken:
        print("%d run(s) ended in an error and were not counted" % broken)
    if result.get("partial"):
        print("The suite did not finish: %s" % result.get("partialReason"))
        word = "INCONCLUSIVE"
    print("%s (p = %.3f; details in %s and proof.html)" % (word, chance, saved))
    if word == "INCONCLUSIVE":
        print("This does not show that it helps or that it does nothing. More cases or more runs are needed.")
    return 0


if __name__ == "__main__":
    run(main)
