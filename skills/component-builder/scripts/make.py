#!/usr/bin/env python3
"""After the developer's yes: record what was agreed, then build it. One command, all or nothing.

Reads .ai-advisor/<name>/design.json, and the source in src/. Lists every problem at once; until all are gone, nothing is written.
"""
import argparse
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402
import formats  # noqa: E402
import record as records  # noqa: E402
from check import secrets  # noqa: E402
from common import KINDS, PART_KINDS, Problem, in_round, load, read_json, run, valid_name, workspace  # noqa: E402

RISK = ("gain", "risk", "likelihood", "undo", "safer")
SHAPE = {"goal": str, "build": str, "why": str, "recommended": str, "facts": list, "choices": list, "never": list, "parts": list,
         "tests": list, "check": str, "trial": dict, "summary": str, "words": str, "against": dict}
FIELD = {"checks": list, "match": (str, list), "starts": bool, "files": dict, "against": dict}  # every other field of a row is a text
EXAMPLE = """{
  "goal": "Release Harbor without forgetting a step",
  "build": "skill",
  "why": "it loads only when somebody releases",
  "facts": [
    {"type": "failure", "text": "The version in openapi.yaml was forgotten", "source": "the developer, last release"},
    {"type": "repo", "text": "pnpm gen:client writes src/generated", "source": "package.json"}
  ],
  "choices": [{"topic": "approval", "chosen": "ask before the tag is pushed", "why": "a pushed tag deploys"}],
  "never": [{"rule": "Never force push", "blocks": "run", "match": "git push --force"}],
  "tests": [
    {"ask": "Release Harbor 1.4.0", "checks": ["Raises the version in openapi.yaml too", "Waits for a yes before it pushes the tag"]},
    {"ask": "Write a changelog entry for last week", "starts": false}
  ],
  "summary": "What they saw and said yes to, in three sentences",
  "words": "their yes, word for word"
}"""


def wrong(design):
    """Everything that is missing or misspelled, in one list."""
    out = ["unknown field %r; the fields are: %s" % (k, ", ".join(SHAPE)) for k in design if k not in SHAPE]
    out += ["%s must be %s" % (k, {str: "a text", list: "a list", dict: "an object"}[SHAPE[k]]) for k, v in design.items()
            if k in SHAPE and not isinstance(v, SHAPE[k])]
    out += ["%s.%s must be a text" % (key, k) for key in ("against", "trial") for k, v in (design.get(key) if isinstance(design.get(key), dict) else {}).items()
            if not isinstance(v, str)]
    if any(k in SHAPE and not isinstance(v, SHAPE[k]) for k, v in design.items()):
        return out
    out += ["%s is missing" % k for k in ("goal", "build", "why", "summary", "words") if not str(design.get(k) or "").strip()]
    design = dict({"build": ""}, **design)
    if design["build"] and design["build"] not in KINDS:
        out.append("build must be one of: %s" % ", ".join(KINDS))

    def rows(key, needed, allowed):
        for number, item in enumerate(design.get(key, []), 1):
            if not isinstance(item, dict):
                out.append("%s %d must be an object" % (key, number))
                continue
            odd = [k for k, v in item.items() if k in needed + allowed and not isinstance(v, FIELD.get(k, str))]
            odd += [k for k in ("match", "checks") if k not in odd and isinstance(item.get(k), list) and not all(isinstance(x, str) for x in item[k])]
            if odd:
                out.extend("%s %d: %s must be %s" % (key, number, k, {"checks": "a list of sentences", "match": "a text or a list of texts", "starts":
                           "true or false", "files": "an object of path and content", "against": "an object"}.get(k, "a text")) for k in odd)
                continue
            out.extend("%s %d: unknown field %r" % (key, number, k) for k in item if k not in needed + allowed)
            out.extend("%s %d: %s is missing" % (key, number, k) for k in needed if not str(item.get(k) or "").strip())
            yield number, item

    for number, fact in rows("facts", ("type", "text"), ("source",)):
        if fact.get("type") not in records.EVIDENCE:
            out.append("facts %d: type must be one of: %s" % (number, ", ".join(records.EVIDENCE)))
        elif fact["type"] in records.NEEDS_SOURCE and not str(fact.get("source") or "").strip():
            out.append("facts %d: a %s needs its source (a file, a link, or who said it and when)" % (number, fact["type"]))
    choices = list(rows("choices", ("topic", "chosen", "why"), ("recommended", "against")))
    for label, item in [("build", dict(design, chosen=design["build"]))] + [("choices %d" % n, c) for n, c in choices]:
        if differs(item, label == "build"):
            lacking = [k for k in RISK if not str((item.get("against") or {}).get(k) or "").strip()]
            if lacking:
                out.append('%s: they chose something else than you recommended, so add "against" with what you told them: %s' % (label, ", ".join(lacking)))
            elif item["against"]["likelihood"] not in ("low", "medium", "high"):
                out.append("%s: likelihood must be low, medium or high" % label)
    list(rows("never", ("rule", "blocks"), ("match", "scope", "outside")))
    parts = list(rows("parts", ("name", "kind", "job"), ()))
    for number, part in parts:
        if part.get("kind") not in PART_KINDS:
            out.append("parts %d: kind must be one of: %s" % (number, ", ".join(PART_KINDS)))
    if design["build"] == "bundle" and len(parts) < 2:
        out.append('parts: a bundle needs at least two. For one part and a lock, build that part itself and keep the lock in "never"')
    startable = [p.get("name") for _, p in parts if p.get("kind") in ("skill", "agent")]
    tests = list(rows("tests", ("ask",), ("checks", "starts", "files", "saves", "part")))
    for number, test in tests:
        if test.get("part") and test["part"] not in startable:
            out.append("tests %d: part names the skill or agent of a bundle that the request should start%s. Leave it out for anything else" % (
                number, ": " + ", ".join(startable) if startable else ""))
        elif test.get("starts", True) and not test.get("checks"):
            out.append("tests %d: checks is missing: what does a good answer show? One claim each" % number)
        elif any(p.startswith(("/", "..")) or "/../" in p for p in test.get("files", {})):
            out.append("tests %d: a path in files leaves the project" % number)
    if tests and {design["build"], *(p.get("kind") for p in design.get("parts", []) if isinstance(p, dict))} & {"skill", "agent"} and all(
            t.get("starts", True) for _, t in tests):
        out.append('tests: add a near miss, a request that sounds similar and must not start it, with "starts": false')
    if not design.get("facts"):
        out.append("facts is empty: add what they told you and what you found in the project")
    if {design["build"], *(p.get("kind") for p in design.get("parts", []) if isinstance(p, dict))} & {"script"} and not design.get("check"):
        out.append('check is missing: the command that shows it works, such as "node --test scripts/check-pr.test.mjs"')
    return out + ["design.json %s" % why for why in secrets(json.dumps(design, ensure_ascii=False))]


def differs(item, builds):
    return bool(item.get("recommended")) and records.overridden(
        {"recommended": item["recommended"], "chosen": str(item.get("chosen") or ""), "builds": item.get("build") if builds else None})


def slug(text):
    return "-".join(re.findall(r"[a-z0-9]+", text.lower())[:6])[:40].strip("-") or "case"


def test_files(design, name):
    """The requests and checks of the design as test cases that both AI Advisor and a person can run: {path: text}."""
    parts = {p["name"]: p["kind"] for p in design.get("parts", [])} or {name: design["build"]}
    first, out = next((n for n, k in parts.items() if k in ("skill", "agent")), None), {}
    for number, test in enumerate(design["tests"], 1):
        starts, target, case = test.get("starts", True), test.get("part") or first, "%02d-%s" % (number, slug(test["ask"]))
        tags = (["should-trigger" if starts else "should-not-trigger"] if target else []) + (["output"] if test.get("checks") else [])
        tools = ["Read", "Glob", "Grep", "Skill"] + (["Agent"] if parts.get(target) == "agent" else []) + (["Write", "Edit"] if test.get("saves") else [])
        out[case + "/prompt.md"] = "---\ntags: [%s]\nmax_turns: 20\ntimeout_seconds: 600\nallowed_tools: [%s]\n---\n\n%s\n" % (
            ", ".join(tags), ", ".join(tools), test["ask"].strip())
        look = "{source: file, path: %s}" % json.dumps(test["saves"]) if test.get("saves") else "last_message"
        for n, claim in enumerate(test.get("checks", []), 1):
            out["%s/graders/%02d-%s.md" % (case, n, slug(claim))] = "---\ntype: llm\nfocus: %s\nweight: 1\n---\n\n%s\n" % (look, claim.strip())
        if target:
            tool, field = ("Agent", "subagent_type") if parts[target] == "agent" else ("Skill", "skill")
            limits = "arm: with-only" if starts else "min: 0\nmax: 0\narm: both"
            out[case + "/graders/90-starts.md"] = "---\ntype: tool_used\ntool: %s\n%s\ninput_match: '\"%s\"\\s*:\\s*\"(?:[\\w-]+:)?%s\"'\n---\n" % (
                tool, limits, field, target)
        for path, text in test.get("files", {}).items():
            out["%s/fixtures/%s" % (case, path)] = text if isinstance(text, str) else json.dumps(text, indent=2) + "\n"
    return out


def write_tests(folder, design, name, old):
    """Write the tests, but keep every file that somebody sharpened by hand. Returns {path: what was written}."""
    was = old.get("made_tests") if isinstance(old.get("made_tests"), dict) else {}
    new, made = test_files(design, name), {}

    def by_hand(path):
        return (folder / path).is_file() and build.digest((folder / path).read_bytes()) != was.get(path)

    for path, text in new.items():
        data, made[path] = text.encode("utf-8"), build.digest(text.encode("utf-8"))
        if by_hand(path) and (folder / path).read_bytes() != data:
            print("NOTE  kept evals/%s as it is, because somebody changed it by hand. Delete it to get the one from design.json" % path)
            made[path] = was.get(path, "")
            continue
        (folder / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / path).write_bytes(data)
    for path in set(was) - set(new):
        if not by_hand(path):
            (folder / path).unlink(missing_ok=True)
    for case in sorted({p.split("/")[0] for p in set(was) - set(new)} - {p.split("/")[0] for p in new}):
        left = [p for p in (folder / case).rglob("*") if p.is_file()]
        if left:
            print("NOTE  evals/%s is not in design.json any more, but holds files changed by hand; keep it only if it still counts as a test" % case)
        else:
            shutil.rmtree(folder / case, ignore_errors=True)
    return made


def agreed(design, name, old):
    """The whole record, as if every step had been saved one by one."""
    words = design["words"]
    record = {"schema": 2, "name": name, "goal": design["goal"], "kind": design["build"], "evidence": [], "decisions": [], "questions": [],
              "review": words, "summary": design["summary"], "lock_count": 0}
    was = {e["text"]: e for e in old.get("evidence", [])}
    for number, fact in enumerate(design["facts"], 1):
        before = was.get(fact["text"], {})
        record["evidence"].append({"id": "E%d" % number, "type": fact["type"], "text": fact["text"], "source": fact.get("source", ""),
                                   "result": before.get("result"), "note": before.get("note", "")})
    what = {"topic": "what to build", "chosen": design["build"], "recommended": design.get("recommended"), "why": design["why"],
            "against": design.get("against")}
    for number, item in enumerate([what] + design.get("choices", []), 1):
        one = {"id": "D%d" % number, "topic": item["topic"], "recommended": item.get("recommended") or item["chosen"], "chosen": item["chosen"],
               "effect": item["why"], "check": None, "settled": None, "builds": design["build"] if number == 1 else None}
        if records.overridden(one):
            one["check"], one["settled"] = dict({k: item["against"][k] for k in RISK}, choice=item["chosen"]), words
        record["decisions"].append(one)
    if design.get("parts"):
        record["parts"] = [{"name": valid_name(p["name"]), "kind": p["kind"], "job": p["job"]} for p in design["parts"]]
    if design.get("check"):
        record["check"] = design["check"]
    if not any(f["type"] in ("example", "failure") for f in design["facts"]):
        record["no_example"] = words
    trial = design.get("trial")
    if trial:
        if not str(trial.get("source") or "").strip():
            raise Problem('trial needs a source, such as "two requests in a fresh session"')
        record["trial"] = {"by": "hand", "wrong": trial.get("wrong", ""), "right": trial.get("right", ""), "source": trial["source"]}
    elif old.get("trial"):
        record["trial"] = old["trial"]
    else:
        record["no_trial"] = words
    for lock in design.get("never", []):
        args = argparse.Namespace(rule=lock["rule"], blocks=lock["blocks"], scope=lock.get("scope", ""), outside=lock.get("outside", ""),
                                  match=", ".join(lock["match"]) if isinstance(lock.get("match"), list) else lock.get("match", ""))
        if args.blocks not in records.BLOCKS:
            raise Problem("never: blocks must be one of: %s" % ", ".join(records.BLOCKS))
        record["lock_count"] += 1
        record.setdefault("locks", []).append(dict({"id": "L%d" % record["lock_count"]}, **records.new_lock(record, args)))
    if not record.get("locks"):
        record["no_locks"] = words
    return record


def make(root, name, hosts, dry=False, replace=False, unlock=False, tests_only=False):
    """Build what design.json says. When nothing gets built, everything is as it was."""
    folder = workspace(root, name)
    file, saved, evals = folder / "design.json", folder / "record.json", folder / "evals"
    if not file.is_file():
        raise Problem("write %s first. It looks like this:\n%s" % (file, EXAMPLE))
    old, before = load(root, name) if saved.is_file() else {}, saved.read_bytes() if saved.is_file() else None
    if in_round(root, name) or old.get("lessons"):
        raise Problem("%s has learned from use, and design.json knows nothing of that. Change it with record.py, then build.py" % name)
    design = read_json(file)
    problems = wrong(design)
    if tests_only:
        problems = [p for p in problems if p.startswith(("tests", "goal", "build", "parts", "unknown"))]
        if problems or not design.get("tests"):
            raise Problem("a trial needs goal, build and tests in %s:\n  %s" % (file, "\n  ".join(problems or ["tests is missing"])))
        record = old or dict(records.new(name, design["goal"]), kind=design["build"])
        record["made_tests"] = write_tests(evals, design, name, old)
        records.store(root, record)
        print("wrote %d test(s). Next: prove.py %s --before" % (len(design["tests"]), name))
        return 0
    if problems:
        raise Problem("%s is not complete:\n  %s" % (file, "\n  ".join(problems)))
    build.formats.parse_hosts(hosts)
    record = agreed(design, name, old)
    left = records.blockers(record)
    if left:
        raise Problem("not ready to build:\n  %s" % "\n  ".join(left))
    done = False
    with tempfile.TemporaryDirectory() as temporary:
        kept = Path(temporary) / "evals"
        if evals.is_dir():
            shutil.copytree(evals, kept)
        try:
            if design.get("tests"):
                record["made_tests"] = write_tests(evals, design, name, old)
            records.store(root, record)
            if record["kind"] == "nothing":
                done = True
                print("Saved in %s: nothing gets built, and why" % (folder / "DECISIONS.md"))
                return 0
            done, code = build.build(root, name, hosts, dry=dry, replace=replace, unlock=unlock, design=True)
            return code
        finally:
            if not done:  # nothing was built, so nothing was agreed yet either
                saved.write_bytes(before) if before else saved.unlink(missing_ok=True)
                page = folder / "DECISIONS.md"
                page.write_text(records.render(old, records.cited(root, name)), encoding="utf-8") if before else page.unlink(missing_ok=True)
                for file in [p for p in evals.rglob("*") if p.is_file()]:
                    if not (kept / file.relative_to(evals)).is_file():
                        file.unlink()
                for file in [p for p in kept.rglob("*") if p.is_file()]:
                    build.put_back(evals / file.relative_to(kept), file.read_bytes())
                for empty in sorted((p for p in [evals, *evals.rglob("*")] if p.is_dir() and not (kept / p.relative_to(evals)).is_dir()), reverse=True):
                    empty.rmdir()


def main():
    p = argparse.ArgumentParser(description=__doc__, epilog="design.json looks like this:\n" + EXAMPLE, formatter_class=argparse.RawDescriptionHelpFormatter,
                                allow_abbrev=False)
    p.add_argument("name")
    p.add_argument("--hosts", help="all, or a comma list of: " + ", ".join(formats.HOSTS))
    p.add_argument("--root", default=".", help="project folder (default: current folder)")
    p.add_argument("--tests-only", action="store_true", help="only write the tests, for a trial before anything is agreed or built")
    p.add_argument("--dry-run", action="store_true", help="run every check and list the files, but write nothing")
    p.add_argument("--replace", action="store_true", help="overwrite files this build did not write")
    args = p.parse_args()
    if not args.hosts and not args.tests_only:
        raise Problem("--hosts is missing: all, or a comma list of the coding agents they use")
    return make(args.root, args.name, args.hosts, args.dry_run, args.replace, tests_only=args.tests_only)


if __name__ == "__main__":
    run(main)
