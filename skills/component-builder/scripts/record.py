#!/usr/bin/env python3
"""Keep the decision record: evidence, choices, their consequences and the user's final word.

The gate fails until every choice has been evaluated and every override confirmed by the user.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import KINDS, PART_KINDS, Problem, ids_in, load, run, save, valid_name, workspace  # noqa: E402

EVIDENCE = ("said", "repo", "doc", "example", "failure", "assumption")
NEEDS_SOURCE = ("repo", "doc", "example", "failure")


def find(items, wanted):
    for item in items:
        if item["id"] == wanted:
            return item
    raise Problem("%s is not in the record" % wanted)


def next_id(letter, items):
    return "%s%d" % (letter, len(items) + 1)


def overridden(decision):
    return decision["chosen"].strip().casefold() != decision["recommended"].strip().casefold()


def blockers(record):
    """Everything that must be settled before anything is built."""
    out = []
    if not record["kind"]:
        out.append("what to build is not decided: record a decision with --builds")
    if not record["evidence"]:
        out.append("no evidence: record what the user said, or an assumption")
    if not any(e["type"] in ("example", "failure") for e in record["evidence"]) and not record.get("no_example"):
        out.append("no example: ask for a real one, or save their answer with 'no-example' if they have none yet")
    if record["kind"] == "bundle" and len(record.get("parts", [])) < 2:
        out.append("a bundle needs at least two parts: add each with 'part'")
    for item in record["decisions"]:
        if overridden(item) and not item["check"]:
            out.append("%s: the user overrode the recommendation; run 'check' and show them the consequences" % item["id"])
        elif overridden(item) and not item["settled"]:
            out.append("%s: consequences recorded, but the user has not given a final answer" % item["id"])
    for item in record["questions"]:
        if item["answer"] is None:
            out.append("%s is still open: %s" % (item["id"], item["text"]))
    if not record["review"]:
        out.append("the user has not approved the final review")
    return out


def untested(record):
    return [e for e in record["evidence"] if e["type"] == "assumption" and e["result"] is None]


def cited(root, name):
    """The IDs the written source relies on, or None while there is no source."""
    source = workspace(root, name) / "src"
    files = sorted(source.rglob("*.md")) if source.is_dir() else []
    return {i for f in files for i in ids_in(f.read_text(encoding="utf-8", errors="replace"))} if files else None


def status(record, used):
    """Judge only what the source relies on; an assumption that no rule uses any more does not count."""
    rejected = [e["id"] for e in record["evidence"] if e["result"] == "rejected" and used and e["id"] in used]
    if rejected:
        return "NEEDS REWORK: rules still rely on rejected assumptions %s" % ", ".join(rejected)
    waiting = [e for e in untested(record) if used is None or e["id"] in used]
    if waiting:
        return "UNPROVEN: %d assumption(s) not tested in real use" % len(waiting)
    if any(e["type"] in ("example", "failure") or e["result"] == "confirmed" for e in record["evidence"]):
        return "GROUNDED: based on real use, with no untested assumptions"
    return "UNPROVEN: nothing in the record comes from real use yet"


def cell(value):
    return str(value).replace("|", "\\|").replace("\n", " ")


def agreed(record):
    """What the developer confirmed before anything was built, and the parts of a bundle."""
    out = []
    if record["review"] and record.get("summary"):
        out += ["## What we agreed", "", record["summary"], "", 'Approved: "%s"' % record["review"], ""]
    if record.get("parts"):
        out += ["## Parts", "", "| Part | Kind | Job |", "|---|---|---|"]
        out += ["| %s | %s | %s |" % (p["name"], p["kind"], cell(p["job"])) for p in record["parts"]] + [""]
    if record.get("no_example"):
        out += ['No example yet. The developer said: "%s"' % record["no_example"], ""]
    return out


def render(record, used):
    out = ["# Decisions: %s" % record["name"], "", "- **Goal:** %s" % record["goal"],
           "- **Building:** %s" % (record["kind"] or "not decided"), "- **Status:** %s" % status(record, used), "",
           *agreed(record), "## Choices", "", "| # | Topic | Recommended | Chosen | What it leads to |", "|---|---|---|---|---|"]
    for d in record["decisions"]:
        out.append("| %s | %s | %s | %s | %s |" % tuple(
            cell(d[k]) for k in ("id", "topic", "recommended", "chosen", "effect")))
    checked = [d for d in record["decisions"] if d["check"]]
    if checked:
        out += ["", "## Overrides, and the consequences the user saw"]
    for d in checked:
        c = d["check"]
        out += ["", "**%s, %s: first choice was %s**" % (d["id"], d["topic"], c["choice"]), "",
                "- Gain: %s" % c["gain"], "- Risk (%s): %s" % (c["likelihood"], c["risk"]),
                "- Undoing it later: %s" % c["undo"], "- Safer way: %s" % c["safer"],
                "- Final answer: %s" % ('"%s"' % d["settled"] if d["settled"] else "waiting")]
    out += ["", "## Evidence", "", "| # | Type | What | Source | Result |", "|---|---|---|---|---|"]
    for e in record["evidence"]:
        result = e["result"] or ("untested" if e["type"] == "assumption" else "-")
        out.append("| %s | %s | %s | %s | %s |" % (e["id"], e["type"], cell(e["text"]), cell(e["source"] or "-"),
                                                   cell(result + (": " + e["note"] if e["note"] else ""))))
    if record["questions"]:
        out += ["", "## Questions", ""]
        out += ["- %s %s: %s" % (q["id"], q["text"], q["answer"] or "OPEN") for q in record["questions"]]
    return "\n".join(out) + "\n"


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", default=".", help="project folder (default: current folder)")
    sub = p.add_subparsers(dest="action", required=True)

    def add(name, text, *required, **optional):
        s = sub.add_parser(name, help=text)
        s.add_argument("name")
        for flag in required:
            s.add_argument("--" + flag, required=True)
        for flag, options in optional.items():
            s.add_argument("--" + flag, **options)
        return s

    kinds = {"choices": KINDS, "help": "set when this choice decides what gets built"}
    add("start", "open a record", "goal")
    add("evidence", "add one fact or assumption", "text", source={"default": ""},
        type={"choices": EVIDENCE, "required": True})
    add("decide", "record a choice and what it leads to", "topic", "recommended", "chosen", "effect", builds=kinds,
        replaces={"metavar": "ID", "help": "rewrite an earlier choice the user changed their mind about"})
    add("check", "record the consequences of an override", "gain", "risk", "undo", "safer",
        likelihood={"choices": ("low", "medium", "high"), "required": True}).add_argument("id")
    add("settle", "record the user's final answer after a check", "chosen", "effect", "words", builds=kinds).add_argument("id")
    add("ask", "log a question that must be answered before building", "text")
    add("answer", "close a question", "text").add_argument("id")
    add("no-example", "record that the user was asked for a real example and has none yet", "words")
    add("part", "add or change one part of a bundle", "job", kind={"choices": PART_KINDS, "required": True},
        remove={"action": "store_true"}).add_argument("part")
    add("review", "record the summary the user was shown, and their approval", "summary", "words")
    result = add("result", "record what real use showed about an assumption", "note")
    result.add_argument("id")
    result.add_argument("outcome", choices=("confirmed", "rejected"))
    add("gate", "exit 1 while anything still blocks building")
    add("show", "write DECISIONS.md and print it")
    return p


def main():
    args = parser().parse_args()
    for key, value in vars(args).items():
        if isinstance(value, str) and not value.strip() and key != "source":
            raise Problem("--%s cannot be empty" % key)
    if args.action == "start":
        folder = workspace(args.root, valid_name(args.name))
        if (folder / "record.json").exists():
            raise Problem("%s already exists; continue it, or choose another name" % folder)
        save(args.root, {"schema": 1, "name": args.name, "goal": args.goal, "kind": None, "evidence": [],
                         "decisions": [], "questions": [], "review": None})
        print("started %s" % folder)
        return 0

    record = load(args.root, args.name)
    if args.action == "gate":
        found = blockers(record)
        print("\n".join("BLOCKED %s" % b for b in found) or "READY to build: %s" % record["kind"])
        print(status(record, cited(args.root, args.name)))
        return 1 if found else 0
    if args.action == "show":
        text = render(record, cited(args.root, args.name))
        (workspace(args.root, args.name) / "DECISIONS.md").write_text(text, encoding="utf-8")
        print(text)
        return 0

    reopen = True  # anything that changes the plan withdraws the user's earlier approval
    if args.action == "evidence":
        if args.type in NEEDS_SOURCE and not args.source.strip():
            raise Problem("--type %s needs --source (a file, link or place it was seen)" % args.type)
        item = {"id": next_id("E", record["evidence"]), "type": args.type, "text": args.text,
                "source": args.source, "result": None, "note": ""}
        record["evidence"].append(item)
    elif args.action == "decide":
        old = find(record["decisions"], args.replaces) if args.replaces else None
        if old and old["builds"] and not args.builds:
            raise Problem("%s decides what gets built, so replace it with --builds" % old["id"])
        item = {"id": old["id"] if old else next_id("D", record["decisions"]), "topic": args.topic, "recommended": args.recommended,
                "chosen": args.chosen, "effect": args.effect, "check": None, "settled": None, "builds": args.builds}
        if old:
            record["decisions"][record["decisions"].index(old)] = item
        else:
            record["decisions"].append(item)
        if args.builds:
            record["kind"] = args.builds
    elif args.action == "check":
        item = find(record["decisions"], args.id)
        if not overridden(item):
            raise Problem("%s follows the recommendation, so it has no override to check" % args.id)
        item["check"] = {"choice": item["chosen"], "gain": args.gain, "risk": args.risk,
                         "likelihood": args.likelihood, "undo": args.undo, "safer": args.safer}
        item["settled"] = None
    elif args.action == "settle":
        item = find(record["decisions"], args.id)
        if not item["check"]:
            raise Problem("%s has no consequence check yet; the user must see one before settling" % args.id)
        if item["builds"] and not args.builds:
            raise Problem("%s decides what gets built, so settle it with --builds" % args.id)
        item["chosen"], item["effect"], item["settled"] = args.chosen, args.effect, args.words
        if args.builds:
            item["builds"] = record["kind"] = args.builds
    elif args.action == "no-example":
        item, record["no_example"] = {"id": "answer"}, args.words
    elif args.action == "part":
        if record["kind"] != "bundle":
            raise Problem("only a bundle has parts; first decide what to build with --builds bundle")
        item = {"id": valid_name(args.part)}
        parts = [p for p in record.get("parts", []) if p["name"] != args.part]
        record["parts"] = parts if args.remove else parts + [{"name": args.part, "kind": args.kind, "job": args.job}]
    elif args.action == "ask":
        item = {"id": next_id("Q", record["questions"]), "text": args.text, "answer": None}
        record["questions"].append(item)
    elif args.action == "answer":
        item = find(record["questions"], args.id)
        item["answer"] = args.text
    elif args.action == "review":
        item, reopen = {"id": "review"}, False
        record["review"] = None
        left = [b for b in blockers(record) if "final review" not in b]
        if left:
            raise Problem("not ready for review:\n  " + "\n  ".join(left))
        record["review"], record["summary"] = args.words, args.summary
    else:  # result
        item, reopen = find(record["evidence"], args.id), args.outcome == "rejected"
        if item["type"] != "assumption":
            raise Problem("%s is not an assumption" % args.id)
        item["result"], item["note"] = args.outcome, args.note
    if reopen:
        record["review"] = None
    save(args.root, record)
    print("%s saved" % item["id"])
    if args.action == "decide" and overridden(item):
        print("OVERRIDE: evaluate this choice with 'check' and show the user before going on")
    return 0


if __name__ == "__main__":
    run(main)
