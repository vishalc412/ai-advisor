#!/usr/bin/env python3
"""Try the job without help before building (--before), then compare with and without what was built.

Both use Claude Code's own eval runner. Without --yes it only prints the size of the run, because real runs use the
developer's own model quota.
"""
import argparse
import json
import math
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import locks  # noqa: E402
from build import prepare  # noqa: E402
from common import SOURCE_FILE, Problem, as_list, load, run, save, split_frontmatter, workspace  # noqa: E402

FIXTURES = "crib-fixtures.sh"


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


def checks(result, arm):
    """Passes and clean runs per check, leaving out checks that only ask whether the component started."""
    out = {}
    for case in result.get("cases", []):
        starts = {g["name"] for g in case.get("graders", []) if g.get("config", {}).get("tool") in ("Skill", "Agent")}
        for one in case.get("arms", {}).get(arm) or []:
            if one.get("error") or one.get("aborted") or one.get("skippedPaidGraders"):
                continue
            for grader in one.get("graders", []):
                if grader["name"] not in starts and not grader.get("withOnly") and grader.get("scored", True):
                    count = out.setdefault("%s / %s" % (case["name"], grader["name"]), [0, 0])
                    count[0] += bool(grader["passed"])
                    count[1] += 1
    return out


def stage_files(case):
    """Sample files in fixtures/ are copied into the empty folder where the run starts."""
    if not (case / "fixtures").is_dir():
        return False
    if (case / "case.yaml").exists():
        raise Problem("evals/%s has both fixtures/ and case.yaml; keep fixtures/ and drop case.yaml" % case.name)
    if any(p.is_symlink() for p in (case / "fixtures").rglob("*")):
        raise Problem("evals/%s/fixtures holds a link; use a real copy" % case.name)
    (case / FIXTURES).write_text('set -e\ncp -R %s/. .\n' % shlex.quote(str((case / "fixtures").resolve())), encoding="utf-8")
    (case / "case.yaml").write_text('schema_version: "1.1"\nname: %s\ncontext:\n  scaffold_script: %s\n' % (case.name, FIXTURES),
                                    encoding="utf-8")
    return True


def copy_cases(root, name, target, before):
    """Copy the cases, and return (folders, whether any has sample files, whether any has its own setup script)."""
    cases = workspace(root, name) / "evals"
    found = sorted(p for p in cases.glob("*") if (p / "prompt.md").is_file()) if cases.is_dir() else []
    if not found:
        raise Problem("no cases in %s; write them first (references/testing.md)" % cases)
    shutil.copytree(cases, target / "evals", ignore=shutil.ignore_patterns("results"), symlinks=True)
    kept, staged, own = [], False, False
    for case in (target / "evals" / p.name for p in found):
        if before:
            tags = as_list(split_frontmatter((case / "prompt.md").read_text(encoding="utf-8"))[0].get("tags", ""))
            for grader in case.glob("graders/*.md"):  # "did it start?" means nothing while there is nothing to start
                if split_frontmatter(grader.read_text(encoding="utf-8"))[0].get("tool") in ("Skill", "Agent"):
                    grader.unlink()
            if "output" not in tags or not any(case.glob("graders/*.md")):
                shutil.rmtree(case)
                continue
        own = own or (case / "case.yaml").exists()
        staged = stage_files(case) or staged
        kept.append(case)
    if not kept:
        raise Problem("no case tagged [output] with a check on the result; write one first (references/testing.md)")
    return kept, staged, own


def put(target, path, data):
    file = target / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))


def assemble(root, name, target):
    """Pack what was built, and its locks, as a plugin that the runner can load."""
    done, record = prepare(root, name, ["claude"]), load(root, name)
    if not done["kinds"] & {"skill", "agent", "instructions"}:
        raise Problem("only skills, agents and instruction files can be proved this way")
    if done["errors"]:
        raise Problem("fix the free checks first:\n  " + "\n  ".join(done["errors"]))
    for path, data in done["out"].items():
        if path.startswith((".claude/skills/", ".claude/agents/")):
            put(target, path.replace(".claude/", "", 1), data)
    hooks = {}
    texts = [f[SOURCE_FILE["instructions"]].decode("utf-8") for f in done["texts"].values() if SOURCE_FILE["instructions"] in f]
    if texts:  # the runner ignores CLAUDE.md, so the text is handed over when the session starts
        put(target, "instructions.md", "\n\n".join(split_frontmatter(t)[1] for t in texts))
        hooks["SessionStart"] = [{"hooks": [{"type": "command", "command": 'cat "${CLAUDE_PLUGIN_ROOT}/instructions.md"'}]}]
    if locks.guard_path(name) in done["out"]:
        put(target, "guard.py", done["out"][locks.guard_path(name)])
        hooks["PreToolUse"] = [{"hooks": [{"type": "command", "command":
                                           'python3 -I "${CLAUDE_PLUGIN_ROOT}/guard.py" claude "$CLAUDE_PROJECT_DIR" || exit 2'}]}]
    if hooks:
        put(target, "hooks/hooks.json", json.dumps({"hooks": hooks}))
    return record


def execute(args, target, scaffold):
    if not shutil.which("claude"):
        raise Problem("Claude Code is not installed; run the cases by hand (references/testing.md)")
    word = "before" if args.before else "proof"
    folder, output = workspace(args.root, args.name), target.parent / "result.json"
    command = ["claude", "plugin", "eval", str(target), "--runs", str(args.runs), "--trust-plugin", "--no-publish",
               "--ablation", "none" if args.before else "with-without", "-j", "3", "--json", str(output),
               "--report", str((folder / (word + ".html")).resolve())]
    command += ["--model", args.model] if args.model else []
    command += ["--allow-tools", args.allow_tools] if args.allow_tools else []
    command += ["--scaffold"] if scaffold else []
    done = subprocess.run(command, stdin=subprocess.DEVNULL)
    if not output.is_file():
        raise Problem("the eval runner stopped with exit code %d and no result" % done.returncode)
    shutil.copy(output, folder / (word + ".json"))
    return json.loads(output.read_text(encoding="utf-8"))


def gap(args, result, record):
    """What the model gets wrong by itself is what is worth building."""
    found = checks(result, "with")
    if result.get("partial") or not found:
        raise Problem("the trial did not finish, so it settles nothing: %s" % (result.get("partialReason") or "every run failed"))
    wrong = ["%s (failed %d of %d)" % (k, t - p, t) for k, (p, t) in found.items() if p < t]
    right = [k for k, (p, t) in found.items() if p == t]
    print("\nWITHOUT HELP, the model")
    print("\n".join(["  got wrong:    %s" % w for w in wrong] + ["  already does: %s" % r for r in right]))
    record["trial"] = {"by": "script", "wrong": "; ".join(wrong), "right": "; ".join(right),
                       "source": "%d run(s) per case with %s, details in before.html" % (args.runs, args.model or "the default model")}
    record["review"], record["verdict"] = None, None
    save(args.root, record)
    if wrong:
        print("BUILD ONLY THIS: write rules for what it got wrong, and nothing for what it already does.")
    else:
        print("NOTHING TO FIX: recommend not building it, or write a harder case if these miss the real trouble.")
    if args.runs < 3:
        print("One or two runs can be luck. Treat this as a hint.")
    return 0


def judge(word, before, after):
    """Turn the comparison into advice, and name the checks that pass without help."""
    idle = [k for k, (p, t) in before.items() if p == t and after.get(k, [0, 1])[0] == after.get(k, [0, 1])[1]]
    if word == "HURT":
        return "DO NOT KEEP: it did worse than no help.", idle
    if before and len(idle) == len(before):
        return "DO NOT KEEP: the model passed every check without it. Write a harder case if these miss the real trouble.", idle
    if word == "HELPED":
        return "KEEP: it does what the model alone does not.", idle
    return "NOT SETTLED: these runs do not show that it helps or that it does nothing. Add cases or runs.", idle


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("name")
    p.add_argument("--root", default=".")
    p.add_argument("--before", action="store_true", help="try the cases without help, before anything is built")
    p.add_argument("--runs", type=int, default=3, help="runs per case (default 3)")
    p.add_argument("--model")
    p.add_argument("--allow-tools", help="comma list the cases need beyond reading, for example Write,Edit,Bash")
    p.add_argument("--scaffold", action="store_true", help="also run setup scripts named in a case.yaml; read them first")
    p.add_argument("--yes", action="store_true", help="the user has seen the size of the run and agreed")
    args = p.parse_args()
    if not 1 <= args.runs <= 50:
        raise Problem("--runs must be 1-50")
    with tempfile.TemporaryDirectory() as temporary:
        target = Path(temporary) / args.name
        put(target, ".claude-plugin/plugin.json", json.dumps({"name": args.name, "version": "0.0.0", "description": "Proof run"}))
        record = load(args.root, args.name) if args.before else assemble(args.root, args.name, target)
        cases, staged, own = copy_cases(args.root, args.name, target, args.before)
        if own and not args.scaffold:
            print("NOTE  a case.yaml may name a setup script; it only runs with --scaffold")
        graders = sum(1 for c in cases for g in c.glob("graders/*.md") if "type: llm" in g.read_text(encoding="utf-8"))
        arms = 1 if args.before else 2
        print("%d case(s) x %d run(s)%s = %d agent runs, plus up to %d short judge calls" % (
            len(cases), args.runs, "" if args.before else " x 2 (with and without)", len(cases) * args.runs * arms,
            graders * args.runs * arms * 3), flush=True)
        if not args.yes:
            print("Nothing has run. Show the user this size, and add --yes only when they agree.")
            return 0
        if own and staged and not args.scaffold:
            raise Problem("some cases have fixtures/ and others their own case.yaml; read the setup scripts, then add --scaffold")
        result = execute(args, target, staged or args.scaffold)
    if args.before:
        return gap(args, result, record)
    counts, broken = tally(result)
    word, chance = verdict(*counts["with"], *counts["without"])
    print("\nwith: %d of %d runs passed    without: %d of %d" % (*counts["with"], *counts["without"]))
    if broken:
        print("%d run(s) ended in an error and were not counted" % broken)
    if result.get("partial"):
        print("The suite did not finish: %s" % result.get("partialReason"))
        word = "INCONCLUSIVE"
    print("%s (p = %.3f; details in proof.html)" % (word, chance))
    after, before = checks(result, "with"), checks(result, "without")
    for name in sorted(set(after) | set(before)):
        print("  %-45s with %d of %d, without %d of %d" % (name, *after.get(name, (0, 0)), *before.get(name, (0, 0))))
    advice, idle = judge(word, before, after)
    if result.get("partial"):
        advice, idle = "NOT SETTLED: the runs did not finish.", []
    print(advice)
    if idle and word == "HELPED":
        print("TRIM: the model passes these without it, so a rule that is only there for one of them can go:")
        print("\n".join("  " + name for name in idle))
    record["verdict"] = "%s With it %d of %d runs passed, without it %d of %d (%s)." % (
        advice, *counts["with"], *counts["without"], args.model or "default model")
    save(args.root, record)
    return 0


if __name__ == "__main__":
    run(main)
