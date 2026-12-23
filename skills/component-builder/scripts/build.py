#!/usr/bin/env python3
"""Turn an approved record and its src/ folder into native files for each coding agent.

Refuses to write when the gate, the source trace or a free check fails, or when a file was edited by hand.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402
import formats  # noqa: E402
import locks  # noqa: E402
import record as records  # noqa: E402
from common import (BUILDABLE, OLD_NAMES, SOURCE_FILE, Problem, as_list, ids_in, in_round, lines_outside_code, load,  # noqa: E402
                    plain_name, quoted, read_json, read_text, run, split_frontmatter, strip_marks, workspace)

HOSTS = formats.HOSTS
SKILL_KEEPS = {"name", "description", "license", "compatibility", "allowed-tools"}
SETTINGS = ("access", "model", "budget", "limits")  # choices that live in the frontmatter, not in a rule
CASE_TAGS = {"should-trigger": "a request that should start it", "should-not-trigger": "a similar request that should not",
             "output": "a check on the quality of the result"}
ITEM = re.compile(r"(?:\d+[.)]|[-*+])\s")
FILLS = re.compile(r"\b(?:up to|at most|at least|exactly|maximum of|no more than|top|between \w+ and) "
                   r"(?:\d+|two|three|four|five|six|seven|eight|nine|ten|twelve) (?:[\w-]+ ){0,2}"
                   r"(?:findings?|points?|items?|issues?|problems?|suggestions?|risks?|comments?|recommendations?)\b", re.I)
EASED = re.compile(r"\b(?:fewer|none|zero|nothing|(?:not|never) pad)\b", re.I)
HEADING = re.compile(r"(#{1,6})\s")


def trace(path, text, record):
    """Every rule must name the evidence or decision behind it, on its own line or on a heading above it."""
    known = {e["id"]: e for e in record["evidence"]}
    known.update({d["id"]: d for d in record["decisions"] + record.get("locks", [])})
    errors, heads, item = [], [], None

    def close():
        if item and not item[1]:
            errors.append("%s:%d: rule has no source; add <!-- E1 --> or <!-- D1 -->" % (path, item[0]))

    for number, line in lines_outside_code(text):
        heading = HEADING.match(line)
        if heading:
            close()
            item, level = None, len(heading.group(1))
            heads = [h for h in heads if h[0] < level] + [(level, bool(ids_in(line)))]
        elif ITEM.match(line):
            close()
            item = [number, bool(ids_in(line)) or any(h[1] for h in heads)]
        elif item and ids_in(line):
            item[1] = True
        for wanted in ids_in(line):
            if wanted not in known:
                errors.append("%s:%d: %s is not in the record" % (path, number, wanted))
            elif known[wanted].get("result") == "rejected":
                errors.append("%s:%d: relies on %s, which real use rejected (%s)" % (
                    path, number, wanted, known[wanted]["note"]))
    close()
    return errors


def codes(text, record):
    """Record IDs such as E4 mean nothing to a reader of the finished file."""
    known = {i["id"] for key in ("evidence", "decisions", "locks") for i in record.get(key, [])}
    return sorted(known & set(re.findall(r"\b[EDL]\d+\b", text)))


def without_codes(text, record):
    for code in codes(text, record):
        text = re.sub(r"\s*\((?:[EDL]\d+[,;\s]*)+\)", "", text)
        text = re.sub(r"\s*\b%s\b:?" % code, "", text)
    return text.strip()


def unproven(record, used):
    rows = ["- %s" % without_codes(e["text"].strip().replace("\n", " "), record) for e in records.untested(record) if e["id"] in used]
    if not rows:
        return ""
    return ("These points are assumptions that have not been tested in real use. Before relying on one, check it against "
            "the project in front of you. Bring one up only when what you see contradicts it.\n\n"
            + "\n".join(rows) + "\n")


def after_title(body, addition):
    lines = body.splitlines(keepends=True)
    at = 1 if lines and lines[0].startswith("# ") else 0
    return "".join(lines[:at]) + ("\n" if at else "") + addition + ("" if at else "\n") + "".join(lines[at:])


def read_source(source, kind, record):
    """Return (files without markers, unproven text, IDs used, errors)."""
    main = SOURCE_FILE[kind]
    if not (source / main).is_file():
        raise Problem("write %s first" % (source / main))
    files = check.read_folder(source)
    if kind != "skill" and set(files) != {main}:
        raise Problem("%s is a single file; move the rest out of %s" % (kind, source))
    errors, warnings, used = [], [], set()
    for path in files:
        if path.endswith(".md") and not path.startswith("assets/"):
            text = check.as_text(files[path])
            if text is None:
                raise Problem("%s is not UTF-8 text" % path)
            errors += trace(path, text, record)
            used |= ids_in(text)
            clean = strip_marks(text)
            left = codes("\n".join(re.sub(r"`[^`]*`", "", line) for _, line in lines_outside_code(clean)), record)
            if left:
                errors.append("%s: mentions %s, a code its reader never sees; say what it means, or put it in `backticks` if "
                              "it is a real name" % (path, ", ".join(left)))
            warnings += ["%s:%d: an \"up to N\" limit tends to get filled; say what qualifies, and that fewer is fine" % (path, n)
                         for n, line in lines_outside_code(clean) if FILLS.search(line) and not EASED.search(line)]
            files[path] = clean.encode("utf-8")
    return files, unproven(record, used), used, errors, warnings


def render_skill(name, files, warning, hosts):
    out = {}
    if warning:
        if "references/unproven.md" in files:
            raise Problem("references/unproven.md is written by the builder; rename yours")
        files = dict(files, **{"references/unproven.md": ("# Not yet proven\n\n" + warning).encode("utf-8")})
    fields, body = split_frontmatter(files["SKILL.md"].decode("utf-8"))
    if fields.get("invocation", "auto") not in ("auto", "manual"):
        return out, [], ["SKILL.md: invocation must be auto or manual"], []
    if warning:
        body = after_title(body, "Read [references/unproven.md](references/unproven.md) before the first step: some rules "
                                 "here are untested.\n")
    unknown = sorted(set(fields) - formats.SKILL_FIELDS - SKILL_KEEPS)
    if unknown:
        return out, [], ["SKILL.md: the builder cannot carry %s; use invocation: manual to stop it starting by itself"
                         % ", ".join(unknown)], []
    kept = {k: v for k, v in fields.items() if k in SKILL_KEEPS}
    if kept.get("allowed-tools", "").startswith(("- ", "[")):
        kept["allowed-tools"] = ", ".join(as_list(kept["allowed-tools"]))
    head = ["%s: %s" % (k, plain_name(v) if k == "name" and v else quoted(v)) for k, v in kept.items()]
    head += ["disable-model-invocation: true"] if fields.get("invocation") == "manual" else []
    files = dict(files, **{"SKILL.md": ("---\n%s\n---\n\n%s" % ("\n".join(head), body)).encode("utf-8")})
    errors, warnings = check.lint_skill(files, name)
    for host in hosts:
        for path, data in files.items():
            out["%s/%s/%s" % (HOSTS[host]["skills"], name, path)] = data
    if "codex" in hosts and not errors:
        out.setdefault("%s/%s/agents/openai.yaml" % (HOSTS["codex"]["skills"], name),
                       formats.openai_yaml(name, fields).encode("utf-8"))
    notes = []
    if fields.get("invocation") == "manual":
        unsure = [HOSTS[h]["label"] for h in hosts if HOSTS[h]["support"]["manual"] != "yes"]
        notes += ["%s: not confirmed that a skill can be kept from starting by itself" % ", ".join(unsure)] if unsure else []
    return out, notes, errors, warnings


def render_agent(name, files, warning, hosts, record, bundle):
    out, text = {}, files["AGENT.md"].decode("utf-8")
    fields, body = split_frontmatter(text)
    errors, warnings = check.lint_header("AGENT.md", fields, name)
    errors += formats.check_agent_fields(fields) + check.lint_text("AGENT.md", text, (check.MAX_LINES, check.MAX_WORDS))
    if errors:
        return out, [], errors, warnings
    topic = "access %s" % name if bundle else "access"
    agreed = [d for d in record["decisions"] if d["topic"].strip().casefold() == topic]
    if not agreed or agreed[-1]["chosen"].split()[0].strip(",:;.").casefold() != fields["access"]:
        errors.append('AGENT.md: access is %s, but the developer never agreed to that; review it with them and record a '
                      'decision with --topic "%s" --chosen %s' % (fields["access"], topic, fields["access"]))
    costly = [v for k, v in fields.items() if k == "model" and v == "strongest" or k == "model-claude" and re.search("opus|fable", v, re.I)]
    if costly and not any(d["topic"].strip().casefold().startswith("model") and
                          d["chosen"].strip().casefold() in [c.casefold() for c in costly] for d in record["decisions"]):
        warnings.append("AGENT.md: %s is" % costly[0] + " the most expensive model; start with balanced, and record a decision with "
                        "--topic model once a trial shows that balanced misses something")
    if "max-turns" not in fields:
        warnings.append("AGENT.md: no max-turns, so nothing stops a run that goes wrong")
    headings = " ".join(line for _, line in lines_outside_code(body) if line.startswith("#")).lower()
    for wanted, why in (("input", "what it is given"), ("limit", "what it must not do"), ("report", "what it returns")):
        if wanted not in headings:
            warnings.append("AGENT.md: no %s section, so the agent has to guess %s" % (wanted.capitalize(), why))
    body += "\n## Not yet proven\n\n" + warning if warning else ""
    for host in hosts:
        if HOSTS[host]["agent"]:
            out[HOSTS[host]["agent"]["path"].format(name=name)] = formats.agent_file(host, fields, body).encode("utf-8")
        else:
            skill = "---\nname: %s\ndescription: %s\n---\n\n%s" % (plain_name(name), quoted(fields["description"]), body)
            out["%s/%s/SKILL.md" % (HOSTS[host]["skills"], name)] = skill.encode("utf-8")
    return out, formats.agent_notes(hosts, fields), errors, warnings


def check_cases(folder, kinds):
    """Skills and agents ship with tests: when to start, when not to, and what good looks like."""
    if not kinds & {"skill", "agent"}:
        return []
    errors, seen = [], set()
    for case in sorted(p for p in folder.glob("*") if (p / "prompt.md").is_file()):
        seen |= set(as_list(split_frontmatter(read_text(case / "prompt.md"))[0].get("tags", "")))
        if not any((case / "graders").glob("*.md")):
            errors.append("evals/%s: has no graders" % case.name)
    return errors + ["evals: no case tagged [%s]: %s" % (tag, why) for tag, why in CASE_TAGS.items() if tag not in seen]


def blind_graders(folder):
    """A judge that reads the log does not see what was saved, so it fails good work or passes bad work."""
    out = []
    for case in sorted(p for p in folder.glob("*") if (p / "prompt.md").is_file()):
        if "Write" in as_list(split_frontmatter(read_text(case / "prompt.md"))[0].get("allowed_tools", "")):
            out += ["evals/%s/graders/%s: the judge reads a shortened log, not the file that was saved; name it with "
                    "focus: {source: file, path: <file>}" % (case.name, g.name) for g in sorted((case / "graders").glob("*.md"))
                    if split_frontmatter(read_text(g))[0].get("focus") == "trace"]
    return out


def test_sheet(folder, name):
    """The same cases as a checklist, for coding agents without an eval runner."""
    out = ["# Tests: %s" % name, "", "Give each request to a fresh session, then check the result.", ""]
    for case in sorted(p for p in folder.glob("*") if (p / "prompt.md").is_file()):
        fields, prompt = split_frontmatter(read_text(case / "prompt.md"))
        if "held-out" in as_list(fields.get("tags", "")):
            out += ["## %s" % case.name, "", "Held out: whoever improves this must not read it. A person finds it in `evals/%s/`." % case.name, ""]
            continue
        out += ["## %s" % case.name, "", "Checks: %s" % (", ".join(as_list(fields.get("tags", ""))) or "untagged"), "",
                "> " + prompt.strip().replace("\n", "\n> "), ""]
        if (case / "fixtures").is_dir():
            out += ["First copy the files in `evals/%s/fixtures/` into an empty project." % case.name, ""]
        for grader in sorted((case / "graders").glob("*.md")):
            fields, claim = split_frontmatter(read_text(grader))
            if fields.get("type") == "tool_used":
                never = fields.get("max") == "0"
                starts = fields.get("tool") in ("Skill", "Agent")
                claim = "It does %s%s %s." % ("not " if never else "", "start" if starts else "use", name if starts else fields.get("tool"))
            out.append("- [ ] %s" % (claim.strip().replace("\n", " ") or grader.stem))
        out.append("")
    return "\n".join(out)


def merge_block(existing, name, text):
    """Replace or append only this record's own section of a shared instruction file. Without text, take the section out."""
    if "\r\n" in existing and existing.count("\r\n") == existing.count("\n"):  # a Windows file stays one
        return merge_block(existing.replace("\r\n", "\n"), name, text).replace("\n", "\r\n")
    start, end = "<!-- ai-advisor:%s:start -->" % name, "<!-- ai-advisor:%s:end -->" % name
    block = "%s\n%s\n%s" % (start, text.strip(), end) if text else ""
    for old in OLD_NAMES:  # a section from before the rename is replaced, not added a second time
        for edge in ("start", "end"):
            existing = existing.replace("<!-- %s:%s:%s -->" % (old, name, edge), start if edge == "start" else end)
    if existing.count(start) != existing.count(end) or existing.count(start) > 1 or existing.find(end) < existing.find(start):
        raise Problem("the shared instruction file has damaged markers for %s; repair them by hand" % name)
    if start in existing:
        before, after = existing[:existing.index(start)], existing[existing.index(end) + len(end):]
        return before + block + after if block else (before.rstrip("\n") + "\n\n" + after.lstrip("\n")).strip("\n") + "\n"
    return (existing.rstrip("\n") + "\n\n" if existing.strip() else "") + block + "\n"


def as_before(file, text):
    """The new text of a file that people edit too, with the byte order mark and the line ends it had."""
    old = file.read_bytes() if file.is_file() else b""
    if b"\r\n" in old and old.count(b"\r\n") == old.count(b"\n"):
        text = text.replace("\r\n", "\n").replace("\n", "\r\n")
    return (b"\xef\xbb\xbf" if old.startswith(b"\xef\xbb\xbf") else b"") + text.encode("utf-8")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write(root, folder, out, shared, replace, dry, hosts, unlocked=False, sections=()):
    """Write files, but never over someone else's work unless --replace was given."""
    state = folder / "built.json"
    built = read_json(state) if state.is_file() else {}
    clashes, stale, left = [], [], []
    for path, data in out.items():
        target = root / path
        over = next((p for p in target.parents if p.exists() and not p.is_dir()), None)
        if over or target.is_dir():
            raise Problem("%s is in the way: %s has to be a %s. Nothing was written" % (over or target, over or target, "folder" if over else "file"))
        if target.is_file() and path not in shared:
            now = target.read_bytes()
            if now != data and digest(now) != built.get(path):
                clashes.append(path)
    folders = {str(Path(p).parent) for p in out if p.endswith("/SKILL.md")}
    for path in built:
        renamed = path.startswith(".github/hooks/crib-") and any(p.startswith(".github/hooks/ai-advisor-") for p in out)
        gone = renamed or unlocked and path.startswith((".agents/guards/", ".github/hooks/ai-advisor-", ".github/hooks/crib-"))
        if path not in out and (gone or any(path.startswith(f + "/") for f in folders)) and (root / path).is_file():
            (stale if digest((root / path).read_bytes()) == built[path] else clashes).append(path)
        elif path not in out and (root / path).is_file():  # from other coding agents, or from a part that is gone
            ours = path.startswith(tuple(places(hosts))) and digest((root / path).read_bytes()) == built[path]
            (stale if ours else left).append(path)
    if clashes and not replace:
        raise Problem("these files exist and were not written by this build, or were edited since:\n  %s\n"
                      "Show the user, then use --replace only if they agree" % "\n  ".join(clashes))
    for path in stale:
        print("%s %s" % ("would remove" if dry else "removed", path))
        if not dry:
            (root / path).unlink()
            built.pop(path)
    try:
        for path, data in out.items():
            print("%s %s" % ("would write" if dry else "wrote", path))
            if not dry:
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                if path in shared and not data.strip():  # only this tool's text was in it
                    target.unlink(missing_ok=True)
                    continue
                target.write_bytes(data)
                if path not in shared:
                    built[path] = digest(data)
    finally:  # a build that stops half way still knows its own files
        if not dry:
            built = dict({k: v for k, v in built.items() if "#" not in k}, **{k: "section" for k in sections})
            state.write_text(json.dumps(built, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    left = [p for p in left if not p.startswith((".agents/guards/", ".github/hooks/"))]
    return ["Still there from an earlier build, and not changed by this one: %s. Delete what is no longer wanted, or build for those "
            "coding agents too" % ", ".join(left)] if left else []


def places(hosts):
    """Where the builds for these coding agents put files that hold nothing but this tool's text."""
    out = ["prompts/"]
    for host in hosts:
        out.append(HOSTS[host]["skills"] + "/")
        out += [HOSTS[host]["agent"]["path"].split("{")[0]] if HOSTS[host]["agent"] else []
        out += {"claude": [".claude/rules/"], "copilot": [".github/instructions/"], "cursor": [".cursor/rules/"]}.get(host, [])
    return out


def clear_out(root, record, parts, result):
    """Take out text in shared files from a part that is gone, or that is something else now."""
    state = workspace(root, record["name"]) / "built.json"
    before = {k.partition("#")[2] for k in (read_json(state) if state.is_file() else {}) if "#" in k}
    now = {p["name"] for p in parts if p["kind"] == "instructions"}
    mine = before | {record["name"]} | {p["name"] for p in parts}
    others = set()
    for file in workspace(root, record["name"]).parent.glob("*/record.json"):
        if file.parent.name != record["name"]:
            others.add(file.parent.name)
            try:
                others |= {p["name"] for p in read_json(file).get("parts", [])}
            except Problem:  # not this build's concern
                pass
    for path in ("AGENTS.md", *formats.ALONE.values()):
        for name in sorted(formats.sections(Path(root) / path) - now - others):
            if name in mine:
                result["shared"].setdefault(path, []).append((name, None))
                result["notes"].append("%s: took out the text of %s, which is not an instruction any more" % (path, name))
            else:
                result["notes"].append("%s has a section named %s that belongs to no saved component; delete it if it is no longer wanted" % (path, name))
    result["sections"] = {"%s#%s" % (p, n) for p, parts_ in result["shared"].items() for n, text in parts_ if text and n != "shared-instructions"}


def prepare(root, name, hosts):
    """Check and render every part. Nothing is written here."""
    record = load(root, name)
    blocked = records.blockers(record)
    if blocked:
        raise Problem("not ready to build:\n  " + "\n  ".join(blocked))
    folder, bundle = workspace(root, name), record["kind"] == "bundle"
    parts = record["parts"] if bundle else [{"name": name, "kind": record["kind"]}]
    result = {"record": record, "out": {}, "shared": {}, "notes": [], "errors": [], "warnings": [], "texts": {},
              "kinds": {p["kind"] for p in parts}}
    if not result["kinds"] & set(BUILDABLE) and not (
            record["kind"] == "hook" and (locks.rules(record) or (Path(root) / locks.guard_path(name)).is_file())):
        raise Problem("%r has no builder here; follow references/other-things.md%s" % (
            record["kind"], " (a hook that blocks something is a lock: record it with record.py lock)" if record["kind"] == "hook" else ""))
    used = set()
    for part in parts:
        this, kind = part["name"], part["kind"]
        if kind == "hook" and locks.rules(record):
            if bundle:
                result["notes"].append("%s (hook): the locks are built; anything else it should do is made by hand, following "
                                       "references/other-things.md" % this)
            continue
        if kind not in BUILDABLE:
            result["notes"].append("no lock is left, so this build only takes the old one off" if kind == "hook" and not bundle else
                                   "%s (%s): make this part by hand, following references/other-things.md" % (this, kind))
            continue
        files, warning, cited, errors, doubts = read_source(folder / "src" / this if bundle else folder / "src", kind, record)
        used |= cited
        result["texts"][this] = files
        notes, more, less = [], [], []
        if kind == "skill":
            out, notes, more, less = render_skill(this, files, warning, hosts)
        elif kind == "agent":
            out, notes, more, less = render_agent(this, files, warning, hosts, record, bundle)
        else:
            main = SOURCE_FILE[kind]
            fields, text = split_frontmatter(files[main].decode("utf-8"))
            more = check.lint_text(main, text, (check.MAX_LINES, check.MAX_WORDS)) + ([] if text.strip() else ["%s: is empty" % main])
            text += "\n## Not yet proven\n\n" + warning if warning else ""
            out = {"prompts/%s.md" % this: text.encode("utf-8")}
            if kind == "instructions":
                whole, shared, notes = formats.instruction_files(
                    root, this, text, as_list(fields.get("applies-to", "")), hosts)
                out = {p: t.encode("utf-8") for p, t in whole.items()}
                for path, sections in shared.items():
                    result["shared"].setdefault(path, []).extend(sections)
        prefix = this + ": " if bundle else ""
        twice = sorted(set(out) & set(result["out"]))
        result["errors"] += [prefix + e for e in errors + more] + ["%s is written by two parts" % p for p in twice]
        result["warnings"] += [prefix + w for w in doubts + less]
        result["notes"] += [prefix + n for n in notes]
        result["out"].update(out)
    for lock in record.get("locks", []):
        if lock["id"] not in used and record["kind"] != "hook":
            result["warnings"].append("no line in the source mentions this limit, so the agent only learns of it when it is "
                                      "stopped: %s; add it, marked <!-- %s -->" % (lock["rule"], lock["id"]))
    clear_out(root, record, parts, result)
    whole, result["settings"], notes = locks.files(root, record, hosts)
    result["out"].update({p: t.encode("utf-8") for p, t in whole.items()})
    result["notes"] += notes
    result["errors"] += check_cases(folder / "evals", result["kinds"])
    result["warnings"] += blind_graders(folder / "evals")
    result["warnings"] += ["%s was decided but no rule uses it" % d["id"] for d in record["decisions"]
                           if d["id"] not in used and not d["builds"] and not d["topic"].casefold().startswith(SETTINGS)]
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("name")
    p.add_argument("--hosts", required=True, help="all, or a comma list of: " + ", ".join(HOSTS))
    p.add_argument("--root", default=".", help="project folder (default: current folder)")
    p.add_argument("--dry-run", action="store_true", help="run every check and list files, but write nothing")
    p.add_argument("--replace", action="store_true", help="overwrite files this build did not write")
    p.add_argument("--unlock", action="store_true", help="for a person: allow this build to take off or change an installed lock")
    args = p.parse_args()
    root, folder = Path(args.root), workspace(args.root, args.name)
    if in_round(args.root, args.name) and not args.dry_run:
        raise Problem("a round of improvement is open, and its result is not accepted yet. Close it first with retro.py keep or drop")
    hosts = formats.parse_hosts(args.hosts)
    done = prepare(root, args.name, hosts)
    looser = locks.loosened(root, done["record"])
    if looser and args.dry_run:
        done["warnings"].append("the real build will stop, because it would take off a lock: %s" % "; ".join(looser))
    if looser and not args.unlock and not args.dry_run:
        raise Problem("this build would take off a lock that is in place: %s\nOnly a person does that. Ask the developer to run this "
                      "in their own terminal:\n  python3 -I \"%s\" %s --hosts %s --unlock" % (
                          "; ".join(looser), Path(__file__).resolve(), args.name, args.hosts))
    out, made = done["out"], {Path(p).parent.name for p in done["out"] if p.endswith("/SKILL.md")}
    for path, data in sorted(out.items()):
        if path.endswith("/SKILL.md"):
            mine = split_frontmatter(data.decode("utf-8"))[0]["description"]
            home = Path(path).parent.parent
            for other, text in check.descriptions(root / home).items():
                if other not in made and check.overlap(mine, text) >= 0.4:
                    done["warnings"].append("description is close to the existing skill %s/%s" % (home.as_posix(), other))
    if check.report(done["errors"], done["warnings"]):
        return 1
    for path, sections in done["shared"].items():
        target = root / path
        text = read_text(target) if target.is_file() else ""
        for name, section in sections:
            text = merge_block(text, name, section)
        out[path] = as_before(target, text)
    out.update({p: as_before(root / p, t) for p, t in done["settings"].items()})
    if "AGENTS.md" in done["shared"] and b"<!-- ai-advisor:" not in out["AGENTS.md"]:  # nothing of ours is left, so nobody needs our import
        for path in ("CLAUDE.md", "GEMINI.md"):
            text = read_text(root / path) if (root / path).is_file() else ""
            if "<!-- ai-advisor:shared-instructions:start -->" in text:
                done["shared"].setdefault(path, [])
                out[path] = as_before(root / path, merge_block(text, "shared-instructions", None))
    done["notes"] += write(root, folder, out, {**done["shared"], **done["settings"]}, args.replace, args.dry_run, hosts, not locks.rules(done["record"]),
                           done["sections"])
    done["notes"] += locks.elsewhere(root, done["record"], hosts)
    if not args.dry_run and (folder / "evals").is_dir():
        (folder / "TESTS.md").write_text(test_sheet(folder / "evals", args.name), encoding="utf-8")
        print("wrote %s" % (folder / "TESTS.md").relative_to(root).as_posix())
    if not args.dry_run:
        done["record"]["hosts"] = args.hosts
        records.store(root, done["record"])
    for note in done["notes"]:
        print("NOTE  %s" % note)
    failed = False
    if not args.dry_run and not locks.rules(done["record"]):
        locks.check(root, dict(done["record"], locks=[]), hosts)
    if not args.dry_run and done["record"].get("locks"):
        print("\nTrying to break the locks:")
        failed = locks.check(root, done["record"], hosts)
        if failed:
            print("LOCK PROBLEM: something that should hold did not, or ordinary work was stopped. Fix it before use")
    print(records.status(done["record"], records.cited(root, args.name)))
    return 1 if failed else 0


if __name__ == "__main__":
    run(main)
