#!/usr/bin/env python3
"""After the developer's yes: record what was agreed, then build it. One command, all or nothing.

Reads .ai-advisor/<name>/design.json, and the source in src/. Lists every problem at once; until all are gone, nothing is written.
"""
import argparse
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402
import formats  # noqa: E402
import record as records  # noqa: E402
from common import KINDS, PART_KINDS, Problem, in_round, load, read_json, run, valid_name, workspace  # noqa: E402

RISK = ("gain", "risk", "likelihood", "undo", "safer")
SHAPE = {"goal": str, "build": str, "why": str, "recommended": str, "facts": list, "choices": list, "never": list, "parts": list,
         "tests": list, "check": str, "trial": dict, "summary": str, "words": str, "against": dict}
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
    for number, part in rows("parts", ("name", "kind", "job"), ()):
        if part.get("kind") not in PART_KINDS:
            out.append("parts %d: kind must be one of: %s" % (number, ", ".join(PART_KINDS)))
    tests = list(rows("tests", ("ask",), ("checks", "starts", "files", "saves", "part")))
    for number, test in tests:
        if not isinstance(test.get("checks", []), list) or not isinstance(test.get("files", {}), dict):
            out.append("tests %d: checks is a list of sentences, and files is an object of path and content" % number)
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
    return out


def differs(item, builds):
    return bool(item.get("recommended")) and records.overridden(
        {"recommended": item["recommended"], "chosen": str(item.get("chosen") or ""), "builds": item.get("build") if builds else None})


def slug(text):
    return "-".join(re.findall(r"[a-z0-9]+", text.lower())[:6])[:40].strip("-") or "case"


def write_tests(folder, design, name, old):
    """Turn the requests and checks of the design into test cases that both AI Advisor and a person can run."""
    parts = {p["name"]: p["kind"] for p in design.get("parts", [])} or {name: design["build"]}
    first = next((n for n, k in parts.items() if k in ("skill", "agent")), None)
    made = []
    for number, test in enumerate(design["tests"], 1):
        starts, target = test.get("starts", True), test.get("part") or first
        case = folder / ("%02d-%s" % (number, slug(test["ask"])))
        made.append(case.name)
        shutil.rmtree(case, ignore_errors=True)
        (case / "graders").mkdir(parents=True)
        tags = (["should-trigger" if starts else "should-not-trigger"] if target else []) + (["output"] if test.get("checks") else [])
        tools = ["Read", "Glob", "Grep", "Skill"] + (["Agent"] if parts.get(target) == "agent" else []) + (["Write", "Edit"] if test.get("saves") else [])
        (case / "prompt.md").write_text("---\ntags: [%s]\nmax_turns: 20\ntimeout_seconds: 600\nallowed_tools: [%s]\n---\n\n%s\n" % (
            ", ".join(tags), ", ".join(tools), test["ask"].strip()), encoding="utf-8")
        look = "{source: file, path: %s}" % json.dumps(test["saves"]) if test.get("saves") else "last_message"
        for n, claim in enumerate(test.get("checks", []), 1):
            (case / "graders" / ("%02d-%s.md" % (n, slug(claim)))).write_text(
                "---\ntype: llm\nfocus: %s\nweight: 1\n---\n\n%s\n" % (look, claim.strip()), encoding="utf-8")
        if target:
            tool, field = ("Agent", "subagent_type") if parts[target] == "agent" else ("Skill", "skill")
            limits = "arm: with-only" if starts else "min: 0\nmax: 0\narm: both"
            (case / "graders" / "90-starts.md").write_text("---\ntype: tool_used\ntool: %s\n%s\ninput_match: '\"%s\"\\s*:\\s*\"(?:[\\w-]+:)?%s\"'\n---\n" % (
                tool, limits, field, target), encoding="utf-8")
        for path, text in test.get("files", {}).items():
            file = case / "fixtures" / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(text if isinstance(text, str) else json.dumps(text, indent=2) + "\n", encoding="utf-8")
    for gone in set(old.get("made_tests", [])) - set(made):  # only cases that this script wrote itself
        shutil.rmtree(folder / gone, ignore_errors=True)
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
    folder = workspace(args.root, args.name)
    file, saved = folder / "design.json", folder / "record.json"
    if not file.is_file():
        raise Problem("write %s first. It looks like this:\n%s" % (file, EXAMPLE))
    old, before = load(args.root, args.name) if saved.is_file() else {}, saved.read_bytes() if saved.is_file() else None
    if in_round(args.root, args.name) or old.get("lessons"):
        raise Problem("%s has learned from use, and design.json knows nothing of that. Change it with record.py, then build.py" % args.name)
    design = read_json(file)
    problems = wrong(design)
    if args.tests_only:
        if not design.get("tests") or not design.get("goal") or [p for p in problems if p.startswith("tests")]:
            raise Problem("a trial needs goal, build and tests in %s:\n  %s" % (file, "\n  ".join(p for p in problems if p.startswith(("tests", "goal")))))
        record = old or dict(records.new(args.name, design["goal"]), kind=design.get("build"))
        record["made_tests"] = write_tests(folder / "evals", design, args.name, old)
        records.store(args.root, record)
        print("wrote %d test(s). Next: prove.py %s --before" % (len(record["made_tests"]), args.name))
        return 0
    if not args.hosts:
        raise Problem("--hosts is missing: all, or a comma list of the coding agents they use")
    if problems:
        raise Problem("%s is not complete:\n  %s" % (file, "\n  ".join(problems)))
    build.formats.parse_hosts(args.hosts)
    record = agreed(design, args.name, old)
    left = records.blockers(record)
    if left:
        raise Problem("not ready to build:\n  %s" % "\n  ".join(left))
    if design.get("tests"):
        record["made_tests"] = write_tests(folder / "evals", design, args.name, old)
    done = False
    try:
        records.store(args.root, record)
        if record["kind"] == "nothing":
            done = True
            print("Saved in %s: nothing gets built, and why" % (folder / "DECISIONS.md"))
            return 0
        done, code = build.build(args.root, args.name, args.hosts, dry=args.dry_run, replace=args.replace)
        return code
    finally:
        if not done:  # nothing was built, so nothing was agreed yet either
            saved.write_bytes(before) if before else saved.unlink(missing_ok=True)
            page = folder / "DECISIONS.md"
            page.write_text(records.render(old, records.cited(args.root, args.name)), encoding="utf-8") if before else page.unlink(missing_ok=True)


if __name__ == "__main__":
    run(main)
