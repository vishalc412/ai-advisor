#!/usr/bin/env python3
"""Keep the decision record: evidence, choices, their consequences and the user's final word.

The gate fails until every choice has been evaluated and every override confirmed by the user.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (KINDS, PART_KINDS, STANDARDS, TOOL, Problem, as_list, home, ids_in, in_round, load, run, save, spelled_out, valid_name,  # noqa: E402
                    workspace)

EVIDENCE = ("said", "repo", "doc", "example", "failure", "assumption")
NEEDS_SOURCE = ("repo", "doc", "example", "failure")
BLOCKS = ("change", "read", "run", "tool", "nothing")
SHAPES_BEHAVIOUR = ("skill", "agent", "instructions", "bundle")  # what a trial and the limits apply to
WORTH = "worth building"
FIXES = ("rule", "cut", "description", "script", "setting", "none")  # how a lesson is acted on


def find(items, wanted):
    for item in items:
        if item["id"] == wanted:
            return item
    raise Problem("%s is not in the record" % wanted)


def next_id(letter, items):
    return "%s%d" % (letter, len(items) + 1)


def plain(text):
    """One spelling for "A. A skill (my pick)" and "skill"."""
    text = re.sub(r"\([^)]*\)", " ", text.casefold())
    text = re.sub(r"^\s*(?:option\s+)?[a-z][.):]\s+", "", text)
    return " ".join(re.sub(r"\b(?:an?|the|my pick|recommended)\b", " ", text).split()).strip(" .,;:!")


def kinds_in(text):
    text = re.sub(r"instruction files?|\bagents\.md|\bclaude\.md", "instructions", text.casefold())
    return {k for k in KINDS if re.search(r"\b%s\b" % k, re.sub(r"\block\b", "hook", text))}


def overridden(decision):
    """Did the developer go another way? Only the wording may differ, such as "a skill" and "skill"."""
    one, two = decision["recommended"], decision["chosen"]
    if decision.get("builds") and kinds_in(one) and kinds_in(one) == kinds_in(two):
        return False
    letter = re.compile(r"\s*(?:option\s+)?([a-z])(?:[.):]\s.*|\s*)$", re.I | re.S)
    if letter.match(one) and letter.match(two) and min(len(plain(one)), len(plain(two))) <= 1:
        return letter.match(one)[1].casefold() != letter.match(two)[1].casefold()
    return plain(one) != plain(two)


def already_good(record):
    """True when a trial found nothing that the model gets wrong by itself."""
    trial = record.get("trial")
    return bool(trial) and not trial["wrong"]


def agent_names(record):
    """The agents a lock can belong to."""
    if record["kind"] == "bundle":
        return [p["name"] for p in record.get("parts", []) if p["kind"] == "agent"]
    return [record["name"]] if record["kind"] == "agent" else []


def early_blockers(record):
    """The two questions that decide whether to build at all, and what must be impossible."""
    out = ["%s belongs to %s, which is no longer an agent here, so it would hold for nobody: record it again with "
           "'lock --replaces %s'" % (k["id"], k["scope"], k["id"]) for k in record.get("locks", [])
           if k["scope"] and k["scope"] not in agent_names(record)]
    if record["kind"] in SHAPES_BEHAVIOUR:
        if record.get("schema", 1) < 2 and not (record.get("trial") or record.get("no_trial")):
            out.append("this record comes from an earlier version, which did not ask the next two questions; "
                       "ask the developer now, and do not answer for them")
        if not record.get("trial") and not record.get("no_trial"):
            out.append("not tried without help yet: write the test cases, then offer 'prove.py %s --before'; "
                       "if they decline, save their words with 'no-trial'" % record["name"])
        if not record.get("locks") and not record.get("no_locks"):
            out.append("limits are not settled: record each 'must never' with 'lock', "
                       "or save their words with 'no-locks' if there is none")
        if already_good(record) and not any(
                d["topic"].strip().casefold() == WORTH and (d["check"] or overridden(d)) for d in record["decisions"]):
            out.append("the model did this well without help, so recommend not building it. If they agree, change what to build to "
                       "'nothing'. If they still want it, record that with decide --topic \"%s\" --recommended no --chosen yes" % WORTH)
    return out


def blockers(record):
    """Everything that must be settled before anything is built."""
    out = []
    if not record["kind"]:
        out.append("what to build is not decided: record a decision with --builds")
    if not record["evidence"]:
        out.append("no evidence: record what the user said, or an assumption")
    if record["kind"] in SHAPES_BEHAVIOUR and not record.get("no_example") and not any(
            e["type"] in ("example", "failure") for e in record["evidence"]):
        out.append("no example: ask for a real one, or save their answer with 'no-example' if they have none yet")
    if record["kind"] == "bundle" and len(record.get("parts", [])) < 2:
        out.append("a bundle needs at least two parts: add each with 'part'")
    out += early_blockers(record)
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
    if record["kind"] in ("script", "mcp"):
        return "BUILT: whether it works shows when you run its check%s" % (": " + record["check"] if record.get("check") else "")
    if record["kind"] == "hook" and all(lock["blocks"] == "nothing" for lock in record.get("locks", [])):
        return "NO LOCKS: nothing is held by a machine now"
    if record["kind"] == "hook":
        return "LOCKS ONLY: what held is in LOCKS.md. Try one forbidden request in a real session before relying on it"
    rejected = [e["id"] for e in record["evidence"] if e["result"] == "rejected" and used and e["id"] in used]
    if rejected:
        return "NEEDS REWORK: rules still rely on rejected assumptions %s" % ", ".join(rejected)
    waiting = [e for e in untested(record) if used is None or e["id"] in used]
    if waiting:
        return "UNPROVEN: %d assumption(s) not tested in real use" % len(waiting)
    if any(e["type"] in ("example", "failure") or e["result"] == "confirmed" for e in record["evidence"] if used is None or e["id"] in used):
        return "GROUNDED: its rules rest on real examples or results. %s" % (
            "The comparison is in DECISIONS.md" if record.get("verdict") else "Whether it helps has not been measured")
    return "UNPROVEN: no rule rests on a real example or result yet"


def cell(value):
    return line(value).replace("|", "\\|")


def line(value):
    """One line that cannot hide or restructure the rest of the page."""
    return " ".join(str(value).replace("<!--", "&lt;!--").split())


def agreed(record):
    """What the developer confirmed before anything was built, and the parts of a bundle."""
    out = []
    if record["review"] and record.get("summary"):
        out += ["## What we agreed", "", record["summary"].replace("<!--", "&lt;!--"), "", 'Approved: "%s"' % line(record["review"]), ""]
    if record.get("parts"):
        out += ["## Parts", "", "| Part | Kind | Job |", "|---|---|---|"]
        out += ["| %s | %s | %s |" % (p["name"], p["kind"], cell(p["job"])) for p in record["parts"]] + [""]
    trial = record.get("trial")
    if trial:
        out += ["## Tried without help first", "", "- What the model got wrong: %s" % (trial["wrong"] or "nothing"),
                "- What it already did well: %s" % (trial["right"] or "not noted"), "- Seen in: %s" % trial["source"], ""]
    elif record.get("no_trial"):
        out += ['Not tried without help. The developer said: "%s"' % line(record["no_trial"]), ""]
    if record.get("verdict"):
        out += ["## After building", "", record["verdict"], ""]
    if record.get("lessons"):
        out += ["## Learned from use", "", "| # | What went wrong | Seen in | Fix | Outcome |", "|---|---|---|---|---|"]
        out += ["| %s | %s | %s | %s | %s |" % (x["id"], cell(x["saw"]), cell(x["where"]), cell("%s: %s" % (x["fix"], x["change"])),
                                               x["outcome"] or ("left as it is" if x["fix"] == "none" else "waiting")) for x in record["lessons"]] + [""]
        for one in record.get("rounds", []):
            out += ["- %s, round for %s: %s %s The developer said: \"%s\"" % (
                one["date"], ", ".join(one["lessons"]), "kept." if one["kept"] else "dropped.", line(one["result"]), line(one["words"]))]
            out += ["  - Before that, in the same round: %s" % line(x) for x in one.get("earlier", [])]
            out += ["  - The plan: %s Approved: \"%s\"" % (line(one["plan"]), line(one.get("agreed", "")))] if one.get("plan") else []
        out += [""] if record.get("rounds") else []
    if record.get("locks"):
        out += ["## Locks", "", "| # | Must never | Blocked by machine | Applies to | Also held by |", "|---|---|---|---|---|"]
        out += ["| %s | %s | %s | %s | %s |" % (
            k["id"], cell(k["rule"]), "no" if k["blocks"] == "nothing" else cell("%s: %s" % (k["blocks"], ", ".join(k["match"]))),
            k["scope"] or "everyone in this project", cell(k["outside"] or "-")) for k in record["locks"]] + [""]
    elif record.get("no_locks"):
        out += ['Nothing has to be blocked. The developer said: "%s"' % line(record["no_locks"]), ""]
    if record.get("no_example"):
        out += ['No example yet. The developer said: "%s"' % line(record["no_example"]), ""]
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


def new(name, goal):
    return {"schema": 2, "name": name, "goal": goal, "kind": None, "evidence": [], "decisions": [], "questions": [], "review": None}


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
    trial = add("trial", "record what the model did without help, when you ran the trial by hand", "source",
                right={"default": "", "help": "what it already did well"})
    wrong = trial.add_mutually_exclusive_group(required=True)
    wrong.add_argument("--wrong", help="what it got wrong; this is what is worth building")
    wrong.add_argument("--nothing-wrong", action="store_true")
    add("no-trial", "record that the developer does not want a trial first", "words")
    add("lock", "record something that must never happen, and what blocks it", "rule",
        blocks={"choices": BLOCKS, "required": True, "help": "change or read a file, run a command, use a tool, or nothing "
                                                             "when no machine can block it"},
        match={"default": "", "help": "comma list: paths such as db/prod/**, commands such as git push, or tool names"},
        scope={"default": "", "help": "project, or the name of the one agent it applies to (default: the agent being built)"},
        outside={"default": "", "help": "what else holds it, such as branch protection; required when nothing blocks it"},
        replaces={"metavar": "ID"})
    add("unlock", "remove a lock").add_argument("id")
    add("no-locks", "record that nothing has to be blocked", "words")
    add("part", "add or change one part of a bundle", "job", kind={"choices": PART_KINDS, "required": True},
        remove={"action": "store_true"}).add_argument("part")
    add("review", "record the summary the user was shown, and their approval", "summary", "words")
    result = add("result", "record what real use showed about an assumption", "note")
    result.add_argument("id")
    result.add_argument("outcome", choices=("confirmed", "rejected"))
    add("lesson", "record one thing that went wrong in use, and the fix to try", "saw", "where", "topic", "change",
        fix={"choices": FIXES, "required": True, "help": "cut: remove a rule that does nothing; none: leave it as it is, and why"},
        cases={"default": "", "help": "comma list of the cases in evals/ that show it; required unless the fix is cut or none"})
    add("gate", "exit 1 while anything still blocks building")
    add("show", "write DECISIONS.md and print it")
    return p


def new_lesson(root, record, args):
    """One grounded finding: what was seen, where, and the test that shows it."""
    cases = as_list(args.cases)
    if in_round(root, args.name):
        raise Problem("a round is open; a new lesson waits for the next one, so that each result says what caused it")
    if args.fix in ("cut", "none"):
        if cases:
            raise Problem("--fix %s takes no --cases" % args.fix)
    elif not cases:
        raise Problem("--fix %s needs --cases: write a test that fails today, so that a fix can be seen to work" % args.fix)
    for case in cases:
        if case == "results":
            raise Problem("evals/results is where the runner writes; give the case another name")
        folder = workspace(root, args.name) / "evals" / valid_name(case)
        if not (folder / "prompt.md").is_file() or not any((folder / "graders").glob("*.md")):
            raise Problem("evals/%s needs a prompt.md and a grader; write the failing test first" % case)
    seen = None
    if args.fix not in ("cut", "none"):  # new rules cite this
        seen = next_id("E", record["evidence"])
        record["evidence"].append({"id": seen, "type": "failure", "text": args.saw, "source": args.where, "result": None, "note": ""})
    return {"id": next_id("R", record.setdefault("lessons", [])), "saw": args.saw, "where": args.where, "topic": " ".join(args.topic.split()),
            "fix": args.fix, "change": args.change, "cases": cases, "evidence": seen, "outcome": None}


def new_lock(record, args):
    match = [one for item in as_list(args.match) for one in spelled_out(item)]
    if args.blocks == "nothing":
        if match or not args.outside.strip():
            raise Problem("--blocks nothing takes no --match, and needs --outside: what does this rest on instead?")
    elif not match:
        raise Problem("--blocks %s needs --match" % args.blocks)
    for item in match:
        if args.blocks in ("change", "read") and item.startswith(("/", "~")):
            raise Problem("%r is not a path inside this project. Write it from the project folder, or for a file outside it use "
                          "--blocks nothing --outside" % item)
        if args.blocks in ("change", "read") and (not item.strip("*/. ") or item.startswith("..")):
            raise Problem("%r would lock the whole project or something outside it; name the files" % item)
        if args.blocks in ("run", "tool") and not item.split()[0].rsplit("/", 1)[-1].strip("*"):
            raise Problem("%r would block everything; name the command or tool" % item)
        if args.blocks == "tool" and not TOOL.fullmatch(item):
            raise Problem("%r is not the name of a connected tool, so the lock would stop nothing. Write mcp__<server>__<tool>, such as "
                          "mcp__github__merge*. For a command use run, and for files change or read. Tools that come with a coding agent, such as web "
                          "search, cannot be locked here: build an agent that does not get them, or use nothing with outside" % item)
    agents = agent_names(record)
    scope = {"project": "", "": agents[0] if record["kind"] == "agent" else ""}.get(args.scope, args.scope)
    if scope and scope not in agents:
        raise Problem("--scope must be project%s" % "".join(", or " + a for a in agents))
    return {"rule": args.rule, "blocks": args.blocks, "match": match, "scope": scope, "outside": args.outside}


def store(root, record):
    """Save the record, and the page that people read."""
    save(root, record)
    (workspace(root, record["name"]) / "DECISIONS.md").write_text(render(record, cited(root, record["name"])), encoding="utf-8")


def main():
    args = parser().parse_args()
    for key, value in vars(args).items():
        if isinstance(value, str) and not value.strip() and key not in ("source", "right", "match", "scope", "outside", "cases"):
            raise Problem("--%s cannot be empty" % key)
    if args.action == "start":
        folder = workspace(args.root, valid_name(args.name))
        if (folder / "record.json").exists():
            raise Problem("%s already exists; continue it, or choose another name" % folder)
        save(args.root, new(args.name, args.goal))
        print("started %s" % folder)
        rules = home(args.root) / STANDARDS
        lines = [x for x in rules.read_text(encoding="utf-8").splitlines() if x.startswith("- ")] if rules.is_file() else []
        if lines:
            print("%s has %d line(s) agreed for this project. Offer each that fits as a default:\n%s" % (STANDARDS, len(lines), "\n".join(lines)))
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

    if args.action in ("evidence", "lock", "lesson"):  # these texts end up in files whose readers never see the record
        text = {"evidence": "text", "lock": "rule", "lesson": "saw"}[args.action]
        text = getattr(args, text)
        code = re.search(r"\b[EDL]\d+\b", re.sub(r"`[^`]*`", "", text))
        if code and code.group() in {i["id"] for k in ("evidence", "decisions", "locks") for i in record.get(k, [])}:
            raise Problem("say what %s means instead of its code, because readers of the finished file never see the record "
                          "(put it in `backticks` if it is a real name)" % code.group())

    reopen = True  # anything that changes the plan withdraws the user's earlier approval
    if args.action == "evidence":
        if args.type in NEEDS_SOURCE and not args.source.strip():
            raise Problem("--type %s needs --source (a file, link or place it was seen)" % args.type)
        item = {"id": next_id("E", record["evidence"]), "type": args.type, "text": args.text,
                "source": args.source, "result": None, "note": ""}
        record["evidence"].append(item)
        reopen = False  # a new fact does not change what was agreed
        if record["review"]:
            print("NOTE  the approval stands. Mention this when you hand over: %s" % args.text)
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
    elif args.action == "no-trial":
        item, record["no_trial"] = {"id": "answer"}, args.words
    elif args.action == "trial":
        if not args.source.strip():
            raise Problem("--source: say what was run, such as \"two requests in a fresh session\"")
        item = {"id": "trial"}
        record["trial"] = {"by": "hand", "wrong": args.wrong or "", "right": args.right, "source": args.source}
    elif args.action == "no-locks":
        if record.get("locks"):
            raise Problem("there are locks on record; remove them with 'unlock' first")
        item, record["no_locks"] = {"id": "answer"}, args.words
    elif args.action in ("lock", "unlock") and in_round(args.root, args.name) and (args.action == "unlock" or args.replaces):
        raise Problem("a round is open, and a round never changes a lock. Close it first")
    elif args.action == "lock":
        if not record["kind"]:
            raise Problem("first decide what to build, because that settles who a lock applies to")
        locks = record.setdefault("locks", [])
        old = find(locks, args.replaces) if args.replaces else None
        item = {"id": old["id"] if old else "L%d" % (record.get("lock_count", 0) + 1), **new_lock(record, args)}
        if old:
            locks[locks.index(old)] = item
        else:
            locks.append(item)
            record["lock_count"] = record.get("lock_count", 0) + 1
    elif args.action == "lesson":
        if not record["review"] and not record.get("lessons"):
            raise Problem("nothing was built here yet, so there is nothing to learn from")
        before = [x for x in record.get("lessons", []) if x["topic"].casefold() == args.topic.strip().casefold() and x["fix"] != "none"]
        item, reopen = new_lesson(args.root, record, args), args.fix != "none"
        record["lessons"].append(item)
        for old in before:
            print("NOTE  %s was about the same (%s): %s" % (old["id"], old["outcome"] or "waiting", old["change"]))
        if len(before) > 1:
            print("NOTE  this is attempt %d. Another rule may not be the answer: consider a script, a lock, a different component, or "
                  "leaving it to a person" % (len(before) + 1))
    elif args.action == "unlock":
        item = find(record.get("locks", []), args.id)
        record["locks"].remove(item)
    elif args.action == "part":
        if record["kind"] != "bundle":
            raise Problem("only a bundle has parts; first decide what to build with --builds bundle")
        item = {"id": valid_name(args.part)}
        parts = [p for p in record.get("parts", []) if p["name"] != args.part]
        if args.remove and len(parts) == len(record.get("parts", [])):
            raise Problem("there is no part %s; the parts are: %s" % (args.part, ", ".join(p["name"] for p in parts) or "none yet"))
        record["parts"] = parts if args.remove else parts + [{"name": args.part, "kind": args.kind, "job": args.job}]
    elif args.action == "ask":
        item = {"id": next_id("Q", record["questions"]), "text": args.text, "answer": None}
        record["questions"].append(item)
    elif args.action == "answer":
        item = find(record["questions"], args.id)
        item["answer"] = args.text
    elif args.action == "review":
        item, reopen = {"id": "review"}, False
        first, record["review"] = record.get("agreed_before") or record["review"], None
        left = [b for b in blockers(record) if "final review" not in b]
        if left:
            raise Problem("not ready for review:\n  " + "\n  ".join(left))
        planned = record.get("summary") and any(x["fix"] != "none" and not x["outcome"] for x in record.get("lessons", []))
        if planned:  # the approval of the whole thing stays; this one is for the round
            record["round_plan"], record["round_words"] = args.summary, args.words
            record["review"] = first or args.words
        else:
            record["review"], record["summary"] = args.words, args.summary
        record["agreed_before"] = None
    else:  # result
        item, reopen = find(record["evidence"], args.id), args.outcome == "rejected"
        if item["type"] != "assumption":
            raise Problem("%s is not an assumption" % args.id)
        item["result"], item["note"] = args.outcome, args.note
    if reopen:
        before = record["review"] or record.get("agreed_before")
        record["review"], record["agreed_before"] = None, before if args.action == "lesson" else None
    store(args.root, record)
    print("%s saved" % item["id"])
    if args.action == "lesson" and item["evidence"]:
        print("Mark the rule that fixes it with <!-- %s -->" % item["evidence"])
    if args.action == "decide" and overridden(item):
        print("OVERRIDE: evaluate this choice with 'check' and show the user before going on")
    return 0


if __name__ == "__main__":
    run(main)
