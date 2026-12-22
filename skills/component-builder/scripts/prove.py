#!/usr/bin/env python3
"""Try the job without help before building (--before), then compare with and without what was built.

With --versions, compare the version being improved with the one before it, on the tests frozen by retro.py start.

Both use Claude Code's own eval runner. Without --yes it only prints the size of the run, because real runs use the
developer's own model quota.
"""
import argparse
import json
import math
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import locks  # noqa: E402
from build import prepare  # noqa: E402
from common import ROUND, SOURCE_FILE, Problem, as_list, in_round, load, run, save, split_frontmatter, workspace  # noqa: E402

FIXTURES = "crib-fixtures.sh"
PRIVATE = ("before.*", "proof.*", "versions-*", "dropped/")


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


def start_checks(case):
    """Names of the checks that ask whether the component started; without it they can never pass."""
    return {g["name"] for g in case.get("graders", []) if g.get("config", {}).get("tool") in ("Skill", "Agent")}


def outcomes(result, arm, every=False):
    """Yield (case, passed, checks) per run. With every, "did it start?" counts too, because both sides have the component. A run that ended in an outside error has passed None: it says nothing.

    Running out of turns or time is a failure. Leaving those runs out would flatter whatever is slow.
    """
    for case in result.get("cases", []):
        starts = set() if every else start_checks(case)
        for one in case.get("arms", {}).get(arm) or []:
            error = str(one.get("error") or "")
            late = bool(re.search(r"max.?turns|timed out", error))
            found = {g["name"]: bool(g["passed"]) for g in one.get("graders", [])
                     if g["name"] not in starts and (every or not g.get("withOnly") and g.get("scored", True))}
            if error and not late or one.get("skippedPaidGraders"):
                yield case["name"], None, {}
            elif found or late:
                yield case["name"], bool(found) and all(found.values()) and not late and not one.get("aborted"), found


def tally(result, only=None, every=False):
    """Passed and clean runs per arm, and how many runs ended in an outside error."""
    counts, broken = {"with": [0, 0], "without": [0, 0]}, 0
    for arm, count in counts.items():
        for case, passed, _ in outcomes(result, arm, every):
            if passed is None:
                broken += 1
            elif only is None or case in only:
                count[1] += 1
                count[0] += passed
    return counts, broken


def checks(result, arm, every=False):
    """Passes and clean runs per check."""
    out = {}
    for case, _, found in outcomes(result, arm, every):
        for name, passed in found.items():
            count = out.setdefault("%s / %s" % (case, name), [0, 0])
            count[0] += passed
            count[1] += 1
    return out


def unclear(*results):
    """Checks where the judge disagreed with itself. A vague check moves on its own, whatever the component does."""
    votes = {}
    for result in results:
        for case in result.get("cases", []):
            for one in [o for runs in case.get("arms", {}).values() for o in runs or []]:
                for grader in one.get("graders", []):
                    count = votes.setdefault("%s / %s" % (case["name"], grader["name"]), [0, 0])
                    count[0] += len({bool(v) for v in grader.get("judgeVotes") or []}) > 1
                    count[1] += 1
    return {k: v for k, v in votes.items() if v[0] > 1 and v[0] * 4 >= v[1]}  # one split vote is ordinary noise


def print_unclear(vague):
    if vague:
        print("UNCLEAR CHECKS: the judge disagreed with itself here. Reword the check before you trust its result:")
        print("\n".join("  %s (split in %d of %d runs)" % (k, *v) for k, v in sorted(vague.items())))


def starting(result):
    """How often it started when it should, and stayed out when it should."""
    lines, wrong = [], 0
    for case in result.get("cases", []):
        for grader in (g for g in case.get("graders", []) if g["name"] in start_checks(case)):
            quiet = grader["config"].get("max") == 0
            got = [g["passed"] for one in case.get("arms", {}).get("with") or [] if not one.get("error")
                   for g in one.get("graders", []) if g["name"] == grader["name"]]
            wrong += quiet and not all(got)
            lines.append("  %-45s %s in %d of %d" % (case["name"], "stayed out" if quiet else "started", sum(map(bool, got)), len(got)))
    return lines, wrong


def enough(cases):
    """The fewest runs per case with which a perfect result could count as proof."""
    return next(n for n in range(3, 51) if verdict(cases * n, cases * n, 0, cases * n)[0] == "HELPED")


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
    odd = [p.parent.name for p in cases.glob("*/case.yaml") if not (p.parent / "prompt.md").is_file()]
    if odd:
        raise Problem("evals/%s has no prompt.md; move its request out of case.yaml, so that it is counted" % odd[0])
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


def held_out(cases):
    """Tests that whoever writes the change must not look at."""
    return {p.parent.name for p in Path(cases).glob("*/prompt.md")
            if "held-out" in as_list(split_frontmatter(p.read_text(encoding="utf-8"))[0].get("tags", ""))}


def old_project(root, name, target):
    """The frozen version, laid out as a project of its own."""
    folder, frozen = workspace(target, name), workspace(root, name) / ROUND
    shutil.copytree(frozen, folder, symlinks=True)
    record = json.loads((folder / "record.json").read_text(encoding="utf-8"))
    for item in record["evidence"]:  # it was built before these were rejected
        item["result"] = None if item["result"] == "rejected" else item["result"]
    save(target, record)
    return target


def assemble(root, name, target):
    """Pack what was built, and its locks, as a plugin that the runner can load."""
    done, record = prepare(root, name, ["claude"]), load(root, name)
    if not done["kinds"] & {"skill", "agent", "instructions"}:
        raise Problem("only skills, agents and instruction files can be proved this way")
    if done["errors"]:
        raise Problem("fix the free checks first:\n  " + "\n  ".join(done["errors"]))
    for path, data in done["out"].items():
        if path.startswith((".claude/skills/", ".claude/agents/")):
            if path.startswith(".claude/agents/"):  # both sides on one model, so that only the instructions differ
                data = re.sub(rb"(?m)^model: .*$", b"model: inherit", data, count=1)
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


def keep_private(folder):
    """Keep run results out of git."""
    ignore = folder / ".gitignore"  # these hold whole conversations and copies of the sample files
    kept = ignore.read_text(encoding="utf-8").splitlines() if ignore.is_file() else []
    if set(PRIVATE) - set(kept):
        ignore.write_text("\n".join(kept + [p for p in PRIVATE if p not in kept]) + "\n", encoding="utf-8")


def execute(args, target, scaffold, word=None):
    if not shutil.which("claude"):
        raise Problem("Claude Code is not installed; run the cases by hand (references/testing.md)")
    word = word or ("before" if args.before else "proof")
    folder, output = workspace(args.root, args.name), target.parent / "result.json"
    command = ["claude", "plugin", "eval", str(target), "--runs", str(args.runs), "--trust-plugin", "--no-publish",
               "--ablation", "none" if args.before or args.versions else "with-without", "-j", "3", "--json", str(output),
               "--report", str((folder / (word + ".html")).resolve())]
    command += ["--model", args.model] if args.model else []
    command += ["--allow-tools", args.allow_tools] if args.allow_tools else []
    command += ["--scaffold"] if scaffold else []
    done = subprocess.run(command, stdin=subprocess.DEVNULL)
    if not output.is_file():
        raise Problem("the eval runner stopped with exit code %d and no result" % done.returncode)
    shutil.copy(output, folder / (word + ".json"))
    keep_private(folder)
    return json.loads(output.read_text(encoding="utf-8"))


def gap(args, result, record, cases):
    """What the model gets wrong by itself is what is worth building."""
    found, runs = checks(result, "with"), list(outcomes(result, "with"))
    lost = sorted({c for c in cases if not any(name == c and passed is not None for name, passed, _ in runs)})
    if result.get("partial") or lost or not found:
        raise Problem("the trial did not finish, so it settles nothing: %s" % (
            result.get("partialReason") or "every run failed for %s" % ", ".join(lost or cases)))
    wrong = ["%s (failed %d of %d)" % (k, t - p, t) for k, (p, t) in found.items() if p < t]
    right = [k for k, (p, t) in found.items() if p == t]
    print("\nWITHOUT HELP, the model")
    print("\n".join(["  got wrong:    %s" % w for w in wrong] + ["  already does: %s" % r for r in right]))
    broken = sum(passed is None for _, passed, _ in runs)
    if broken:
        print("%d run(s) ended in an outside error and were not counted" % broken)
    fewest = min(t for _, t in found.values())
    if not wrong and fewest < 3:
        print("TOO FEW RUNS to say it needs no help. Nothing was recorded; use at least 3 runs per case.")
        return 0
    record["trial"] = {"by": "script", "wrong": "; ".join(wrong), "right": "; ".join(right),
                       "cases": sorted({name for name, passed, _ in runs if passed is False}),
                       "source": "%d run(s) per case with %s, details in before.html" % (args.runs, args.model or "the default model")}
    record["review"], record["verdict"] = None, None
    save(args.root, record)
    if wrong:
        print("BUILD ONLY THIS: write rules for what it got wrong, and nothing for what it already does.")
        if fewest < 3:
            print("One or two runs can be luck. Treat this as a hint.")
    else:
        print("NOTHING TO FIX in %d runs of each case: recommend not building it, or write a harder case. A mistake it makes "
              "only now and then could still be missed." % fewest)
    return 0


def judge(word, before, after):
    """Turn the comparison into advice, and name the checks that pass without help."""
    idle = [k for k, (p, t) in before.items() if p == t and after.get(k, [0, 1])[0] == after.get(k, [0, 1])[1]]
    if word == "HURT":
        return "DO NOT KEEP: it did worse than no help.", idle
    if before and all(p == t for p, t in before.values()) and min(t for _, t in before.values()) >= 3:
        return "DO NOT KEEP: the model passed every check without it. Write a harder case if these miss the real trouble.", idle
    if word == "HELPED":
        return "KEEP: it does what the model alone does not.", idle
    return "NOT SETTLED: too little to call it a gain or a waste. The checks above show where it differed.", idle


def compare(args, result, record, cases):
    known = set((record.get("trial") or {}).get("cases", [])) & set(cases)
    counts, broken = tally(result, known or None)
    word, chance = verdict(*counts["with"], *counts["without"])
    whole, _ = tally(result)
    if verdict(*whole["with"], *whole["without"])[0] == "HURT":
        word = "HURT"
    after, before = checks(result, "with"), checks(result, "without")
    print("\nCHECK BY CHECK")
    for name in sorted(set(after) | set(before)):
        print("  %-45s with %d of %d, without %d of %d" % (name, *after.get(name, (0, 0)), *before.get(name, (0, 0))))
    lines, wrong = starting(result)
    print("\n".join(["STARTING"] + lines) if lines else "No case checks when it starts.")
    print("\n%s: with it %d of %d runs passed, without it %d of %d (p = %.3f; details in proof.html)" % (
        "The cases the model got wrong in the trial" if known else "All cases", *counts["with"], *counts["without"], chance))
    if broken:
        print("%d run(s) ended in an outside error and were not counted" % broken)
    advice, idle = judge(word, before, after)
    if result.get("partial"):
        advice, idle = "NOT SETTLED: the runs did not finish: %s" % result.get("partialReason"), []
    if wrong:
        advice += " It also started when it should not; fix its description first."
    print(advice)
    print_unclear(unclear(result))
    if idle and advice.startswith("KEEP"):
        print("TRIM: the model passes these without it, so a rule that is only there for one of them can go:")
        print("\n".join("  " + name for name in idle))
    if advice.startswith("NOT SETTLED") and args.runs < enough(len(known or cases)):
        print("%d runs per case is the fewest that could settle it." % enough(len(known or cases)))
    record["verdict"] = "%s With it %d of %d runs passed, without it %d of %d (%s)." % (
        advice, *counts["with"], *counts["without"], args.model or "default model")
    save(args.root, record)
    return 0


def judge_versions(new, old, target, held, counts, others, shorter, vague=()):
    """Is the new version better? new and old map each check to [passes, runs]."""
    def rate(pair):
        return pair[0] / pair[1] if pair[1] else 0
    worse = ["%s (%d of %d, was %d of %d)" % (k, *new.get(k, [0, 0]), *old[k]) for k in sorted(old) if rate(new.get(k, [0, 0])) < rate(old[k])]
    fewest = min((t for _, t in [*new.values(), *old.values()]), default=0)
    was = [v for k, v in old.items() if k.split(" / ")[0] in target]
    firm = [k for k in old if k not in vague and rate(new.get(k, [0, 0])) < rate(old[k])]
    slipped = sum(round((rate(old[k]) - rate(new.get(k, [0, 0]))) * old[k][1]) for k in firm)
    if worse and not firm or target and all(k in vague for k in old if k.split(" / ")[0] in target):
        return "NOT SETTLED: the difference rests on a check that the judge could not agree on. Reword it, then compare again.", worse
    if verdict(*others["with"], *others["without"])[0] == "HURT" or target and verdict(*counts["with"], *counts["without"])[0] == "HURT":
        return "DROP IT: the new version does worse.", worse
    if target and was and all(p == t for p, t in was):
        return ("DROP IT: the old version already passes the tests this was written for, so they do not show the problem. "
                "Write a test that fails today."), worse
    if target and verdict(*counts["with"], *counts["without"])[0] == "HELPED":
        if slipped > 1:
            return "NOT SETTLED: it fixes what it was written for, but something else got worse.", worse
        if worse:
            return ("KEEP THE NEW VERSION, with a doubt: it fixes what it was written for, but one other run failed that passed before. "
                    "That can be chance; read that run first."), worse
        if held:
            return "KEEP THE NEW VERSION: it fixes what it was written for, and no other test got worse, held-out ones included.", worse
        return ("KEEP THE NEW VERSION, with a doubt: it fixes the tests it was written for and no other got worse, but no held-out test "
                "shows that it works beyond them."), worse
    if not target and shorter and not worse and fewest >= 3:
        return "KEEP THE SHORTER VERSION: no test got worse. A small loss could still be missed.", worse
    return "NOT SETTLED: the runs do not show that the new version is better.", worse


def versions(args, new, old, record, target, held):
    """Compare two versions of the same thing. The tests are the frozen ones, so neither side can bend them."""
    import retro
    folder = workspace(args.root, args.name)
    arms = {c["name"]: c.get("arms", {}).get("with") for c in old.get("cases", [])}
    both = {"cases": [dict(c, arms={"with": c.get("arms", {}).get("with"), "without": arms.get(c["name"])}) for c in new.get("cases", [])]}
    names = {c["name"] for c in both["cases"]}
    counts, broken = tally(both, target, True)
    others, _ = tally(both, names - target, True)
    after, before = checks(both, "with", True), checks(both, "without", True)
    print("\nCHECK BY CHECK")
    for name in sorted(set(after) | set(before)):
        print("  %-45s new %d of %d, old %d of %d" % (name, *after.get(name, (0, 0)), *before.get(name, (0, 0))))
    size = retro.words(folder / "src"), retro.words(folder / ROUND / "src")
    vague = unclear(both)
    advice, worse = judge_versions(after, before, target, held, counts, others, size[0] < size[1], vague)
    lost = sorted(n for n in names if not all(any(name == n and passed is not None for name, passed, _ in outcomes(both, arm, True))
                                              for arm in ("with", "without")))
    if new.get("partial") or old.get("partial") or lost or set(arms) != names:
        advice = "NOT SETTLED: the runs did not finish%s." % (": " + ", ".join(lost) if lost else "")
    if target:
        print("\nThe tests it was written for: new %d of %d runs passed, old %d of %d (p = %.3f)" % (
            *counts["with"], *counts["without"], verdict(*counts["with"], *counts["without"])[1]))
    print("Length: %d words, was %d" % size)
    if broken:
        print("%d run(s) ended in an outside error and were not counted" % broken)
    print(advice)
    if worse:
        print("WORSE THAN BEFORE:\n" + "\n".join("  " + w for w in worse))
    print_unclear(vague)
    if advice.startswith("NOT SETTLED") and target and args.runs < enough(len(target)):
        print("%d runs per case is the fewest that could settle it." % enough(len(target)))
    record["compared"] = {"source": retro.digest(folder / "src"), "advice": "%s On its own tests: new %d of %d, old %d of %d (%s)." % (
        advice, *counts["with"], *counts["without"], args.model or "default model")}
    save(args.root, record)
    print("Show the developer this, then close the round with retro.py keep or drop.")
    return 0


def part(plugin, names):
    """A copy of the plugin with only these cases."""
    copy = plugin.parent / "first" / plugin.name
    shutil.copytree(plugin, copy, symlinks=True)
    for case in (copy / "evals").iterdir():
        if case.is_dir() and case.name not in names:
            shutil.rmtree(case)
    return copy


def compare_versions(args):
    """Run the frozen tests on the old version and on the new one."""
    import retro
    if not in_round(args.root, args.name):
        raise Problem("no round is open; start one with retro.py start %s" % args.name)
    record, folder = load(args.root, args.name), workspace(args.root, args.name)
    wrong = retro.forbidden(args.root, record)
    if wrong:
        raise Problem("a round cannot do this:\n  " + "\n  ".join(wrong))
    if retro.digest(folder / "src") == retro.digest(folder / ROUND / "src"):
        raise Problem("src/ is still the same; make the change first")
    for path in retro.copied(folder):
        print("NOTE  the change repeats 8 words or more of evals/%s. Check that it would also help with a different request" % path)
    if (folder / "evals").is_dir() and retro.source_files(folder / "evals") != retro.source_files(folder / ROUND / "evals"):
        print("NOTE  evals/ changed since the round started. This run uses the frozen tests; the new ones count from the next round")
    with tempfile.TemporaryDirectory() as temporary:
        before = old_project(args.root, args.name, Path(temporary) / "old-project")
        sides = {}
        for side, root in (("old", before), ("new", Path(args.root))):
            target = Path(temporary) / side / args.name
            put(target, ".claude-plugin/plugin.json", json.dumps({"name": args.name, "version": "0.0.0", "description": "Proof run"}))
            assemble(root, args.name, target)
            sides[side] = target, copy_cases(before, args.name, target, False)
        cases, staged, own = sides["new"][1]
        target = {c for x in retro.lessons(record, None) for c in x["cases"]}
        least = enough(len(target)) if target else 3
        args.runs = args.runs or least
        if args.runs < least:
            print("NOTE  with fewer than %d runs per case, even a perfect result cannot settle whether it is better" % least)
        if own and not args.scaffold:
            print("NOTE  a case.yaml may name a setup script; it only runs with --scaffold")
        if own and staged and not args.scaffold:
            raise Problem("some cases have fixtures/ and others their own case.yaml; read the setup scripts, then add --scaffold")
        size(cases, args.runs, 2, " x 2 (old and new version)", args.yes)
        if not args.yes:
            return 0
        setup, first = staged or args.scaffold, None
        if target and len(target) < len(cases):  # the cheap question first: do the new tests fail today?
            first = part(sides["old"][0], target)
            result = execute(args, first, setup, "versions-old")
            seen = checks(result, "with", True)
            if seen and not result.get("partial") and all(p == t and t >= 3 for p, t in seen.values()):
                advice = "DROP IT: the old version already passes the new test, so it does not show the problem. Write one that fails today."
                print("\n%s\nStopped after %d runs, before the rest." % (advice, len(target) * args.runs))
                record["compared"] = {"source": retro.digest(folder / "src"), "advice": advice}
                save(args.root, record)
                return 0
            for name in target:
                shutil.rmtree(sides["old"][0] / "evals" / name)
        results = {side: execute(args, sides[side][0], setup, "versions-" + side) for side in ("old", "new")}
        if first:
            results["old"]["cases"] += result["cases"]
            results["old"]["partial"] = results["old"].get("partial") or result.get("partial")
            (folder / "versions-old.json").write_text(json.dumps(results["old"]), encoding="utf-8")
    return versions(args, results["new"], results["old"], record, target, held_out(folder / ROUND / "evals"))


def size(cases, runs, arms, what, yes):
    """Say what a run takes, before it can start."""
    graders = sum(1 for c in cases for g in c.glob("graders/*.md") if "type: llm" in g.read_text(encoding="utf-8"))
    print("%d case(s) x %d run(s)%s = %d agent runs, plus up to %d short judge calls" % (
        len(cases), runs, what, len(cases) * runs * arms, graders * runs * arms * 3), flush=True)
    if not yes:
        print("Nothing has run. Show the user this size, and add --yes only when they agree.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("name")
    p.add_argument("--root", default=".")
    p.add_argument("--before", action="store_true", help="try the cases without help, before anything is built")
    p.add_argument("--versions", action="store_true", help="compare the version being improved with the one before it")
    p.add_argument("--runs", type=int, help="runs per case (default 3, or as many as a result needs to count)")
    p.add_argument("--model")
    p.add_argument("--allow-tools", help="comma list the cases need beyond reading, for example Write,Edit,Bash")
    p.add_argument("--scaffold", action="store_true", help="also run setup scripts named in a case.yaml; read them first")
    p.add_argument("--yes", action="store_true", help="the user has seen the size of the run and agreed")
    args = p.parse_args()
    if args.runs is not None and not 1 <= args.runs <= 50:
        raise Problem("--runs must be 1-50")
    if args.versions:
        return compare_versions(args)
    if in_round(args.root, args.name):
        raise Problem("a round of improvement is open; use --versions, or close the round first")
    with tempfile.TemporaryDirectory() as temporary:
        target = Path(temporary) / args.name
        put(target, ".claude-plugin/plugin.json", json.dumps({"name": args.name, "version": "0.0.0", "description": "Proof run"}))
        record = load(args.root, args.name) if args.before else assemble(args.root, args.name, target)
        cases, staged, own = copy_cases(args.root, args.name, target, args.before)
        known = {c.name for c in cases} & set((record.get("trial") or {}).get("cases", []))
        least = enough(len(known or cases))
        args.runs = args.runs or (3 if args.before else least)
        if own and not args.scaffold:
            print("NOTE  a case.yaml may name a setup script; it only runs with --scaffold")
        if staged:
            print("NOTE  sample files from fixtures/ are copied into each run's empty folder")
        if not args.before and args.runs < least:
            print("NOTE  with fewer than %d runs per case, even a perfect result cannot settle whether it helps" % least)
        size(cases, args.runs, 1 if args.before else 2, "" if args.before else " x 2 (with and without)", args.yes)
        if not args.yes:
            return 0
        if own and staged and not args.scaffold:
            raise Problem("some cases have fixtures/ and others their own case.yaml; read the setup scripts, then add --scaffold")
        result = execute(args, target, staged or args.scaffold)
    return (gap if args.before else compare)(args, result, record, [c.name for c in cases])


if __name__ == "__main__":
    run(main)
