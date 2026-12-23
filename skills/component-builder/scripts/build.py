#!/usr/bin/env python3
"""Turn an approved record and its src/ folder into native files for each coding agent.

Refuses to write when the gate, the source trace or a free check fails, or when a file was edited by hand.
"""
import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit  # noqa: E402
import check  # noqa: E402
import connect  # noqa: E402
import formats  # noqa: E402
import locks  # noqa: E402
import record as records  # noqa: E402
from common import (BUILDABLE, CARRIES_FILES, HOME, OLD_NAMES, SOURCE_FILE, Problem, as_list, ids_in, in_round, lines_outside_code, load,  # noqa: E402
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
LISTED = "FILES.txt"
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
    return "## Not yet proven\n\nCheck these against the project before relying on them, and speak up only when one is wrong:\n\n%s\n" % "\n".join(rows)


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
    fields, body = split_frontmatter(files["SKILL.md"].decode("utf-8"))
    if fields.get("invocation", "auto") not in ("auto", "manual"):
        return out, [], ["SKILL.md: invocation must be auto or manual"], []
    if warning:
        body = body.rstrip("\n") + "\n\n" + warning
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
        errors.append('AGENT.md: access is %s, but the developer never agreed to that; agree on it first, then add '
                      'the choice {"topic": "%s", "chosen": "%s", "why": "…"}' % (fields["access"], topic, fields["access"]))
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
    body = body.rstrip("\n") + "\n\n" + warning if warning else body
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
        tags = set(as_list(split_frontmatter(read_text(case / "prompt.md"))[0].get("tags", "")))
        seen |= tags
        if {"should-trigger", "should-not-trigger"} <= tags:
            errors.append("evals/%s: one request cannot be both should-trigger and should-not-trigger" % case.name)
        if not any((case / "graders").glob("*.md")):
            errors.append("evals/%s: has no graders" % case.name)
    return errors + ["evals: no case tagged [%s]: %s" % (tag, why) for tag, why in CASE_TAGS.items() if tag not in seen]


def missing_files(folder):
    """A case that names a file nobody has cannot be run by anyone."""
    out = []
    for case in sorted(p for p in folder.glob("*") if (p / "prompt.md").is_file()):
        fields, prompt = split_frontmatter(read_text(case / "prompt.md"))
        named = [t for t in audit.PATH.findall(prompt) if not (case / "fixtures" / t).exists()]
        if named and "output" in as_list(fields.get("tags", "")):
            out.append("evals/%s: names %s, which is not in its fixtures/ folder, so the case cannot be run elsewhere" % (case.name, ", ".join(named)))
    return out


def substance(root, main, text, record, used):
    """Is there anything in it that the model does not do by itself, and are its commands real?"""
    errors, warnings = [], []
    known = {i["id"] for key in ("evidence", "decisions", "locks") for i in record.get(key, [])}
    if main != "PROMPT.md" and not used & known:
        errors.append("%s: no line says where it comes from, so nothing in it is known to be theirs; end each rule with its source, such as <!-- E1 -->" % main)
    vague = [n for n, line in lines_outside_code(text) if audit.VAGUE.search(line)]
    lines = [n for n, line in lines_outside_code(split_frontmatter(text)[1]) if line.strip() and not line.startswith("#")]
    if vague and len(vague) * 3 >= len(lines):
        errors.append("%s: mostly general advice that the model already has (line %s); write what is special here" % (main, ", ".join(map(str, vague[:5]))))
    elif vague:
        warnings.append("%s: general advice that the model already has (line %s); replace it with your own rule or delete it" % (
            main, ", ".join(map(str, vague[:5]))))
    for level, what in audit.commands(root, Path(root).resolve() / "SKILL.md", text, workspace(root, record["name"]) / "src"):
        (errors if level == audit.FIX else warnings).append("%s: %s" % (main, what))
    return errors, warnings


def project_files(source, root, kind):
    """The files of a script or a server, at their place in the project. After the first build they live only there, named in FILES.txt."""
    top, out, errors = source / "files", {}, []
    listed = source / LISTED
    for path in read_text(listed).split("\n") if listed.is_file() else []:
        path = path.strip()
        if not path or path.startswith("#") or (top / path).is_file():
            continue
        if ".." in Path(path).parts or Path(path).is_absolute() or not (Path(root) / path).is_file():
            errors.append("%s names %s, which is not in the project; put the file back, or take the line out" % (LISTED, path))
        else:
            out[path] = (Path(root) / path).read_bytes()
    for file in sorted(p for p in top.rglob("*") if p.is_file()) if top.is_dir() else []:
        path = file.relative_to(top).as_posix()
        if any(part in ("__pycache__", ".DS_Store") for part in file.parts):
            continue
        if path.startswith((".git/", HOME + "/", ".agents/guards/")) or path in check.SETTINGS:
            errors.append("files/%s: this place belongs to git, to AI Advisor or to a coding agent's settings; put the file somewhere else" % path)
            continue
        out[path] = file.read_bytes()
        errors += ["files/%s: %s" % (path, why) for why in check.secrets(check.as_text(out[path]) or "")]
    if kind == "script" and not out:
        errors.append("write the script under %s, at the path it should get in the project, such as files/scripts/check.py" % (top.parent / "files"))
    return out, errors


def settle(source, paths):
    """The project's copy is the only one from now on: a second one would be tested, linted and forgotten."""
    text = "# These files belong to this component. They live in the project: change them there. A new version can also go in files/ here.\n"
    (source / LISTED).write_text(text + "".join("%s\n" % p for p in sorted(paths)), encoding="utf-8")
    shutil.rmtree(source / "files", ignore_errors=True)


def try_it(done, hosts, folder):
    """The last thing on screen: what to type, in each coding agent, to use what was just built."""
    record, rows, ask = done["record"], [], ""
    for case in sorted(p for p in (folder / "evals").glob("*") if (p / "prompt.md").is_file()):
        fields, prompt = split_frontmatter(read_text(case / "prompt.md"))
        if {"should-trigger", "output"} & set(as_list(fields.get("tags", ""))) and "held-out" not in as_list(fields.get("tags", "")):
            ask = ask or " ".join(prompt.split())
    parts = record["parts"] if record["kind"] == "bundle" else [{"name": record["name"], "kind": record["kind"]}]
    for part in parts:
        kind = {"prompt": "skill"}.get(part["kind"], part["kind"])
        for host in hosts if kind in ("skill", "agent") else []:
            how = HOSTS[host]["call"]["skill" if kind == "agent" and not HOSTS[host]["agent"] else kind].format(name=part["name"])
            rows.append("  %-24s %s" % (HOSTS[host]["label"], how))
    if rows:
        print("\nTRY IT, in a new chat:\n%s" % "\n".join(dict.fromkeys(rows)))
        if ask:
            print("  For example: %s" % (ask if len(ask) < 200 else ask[:199].rsplit(" ", 1)[0] + " …"))
    promised = {name: spec.get("tools") or ["<tool>"] for name, spec in done["servers"] if spec.get("command")}
    tries = ["python3 -I \"%s\" try %s%s --call %s --with '{…}'   (fill in real values)" % (
        Path(connect.__file__).resolve(), record["name"], " --part " + p["name"] if len(parts) > 1 else "", promised[p["name"]][0])
             for p in parts if p["name"] in promised]
    if record.get("check") or tries:
        print("\nNOW RUN THIS, and show the developer the result:\n  %s" % "\n  ".join(tries + ([record["check"]] if record.get("check") else [])))
    else:
        print("\nNOT TRIED YET: there is no command that checks this kind. It is known to work once somebody has used it")
    measured = {"skill", "agent", "instructions"} & done["kinds"]
    if not measured or done["servers"]:
        print("NOTE  prove.py cannot measure %s, so do not offer that; offer one real try instead" % (
            "this kind" if not measured else "a skill together with its server, because it starts no servers"))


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


def write(root, folder, out, shared, replace, dry, hosts, unlocked=False, remember=()):
    """Write files, but never over someone else's work unless --replace was given."""
    state = folder / "built.json"
    built = read_json(state) if state.is_file() else {}
    clashes, stale, left, spots = [], [], [], {}
    for path, data in out.items():
        target = root / path
        loose = next((p for p in (target, *target.parents) if p.is_symlink() and not p.exists()), None)
        if loose:
            raise Problem("%s is a link to something that is not there; repair it or delete it. Nothing was written" % loose)
        twin = spots.setdefault(os.path.realpath(target), path)
        if out[twin] != data:
            raise Problem("%s and %s are one file here, because of a link, but their coding agents need a different text. Make them two files, or build "
                          "for one of the two. Nothing was written" % (twin, path))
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
            ours = path + "#file" not in built and path.startswith(tuple(places(hosts))) and digest((root / path).read_bytes()) == built[path]
            (stale if ours else left).append(path)
    if clashes and not replace:
        raise Problem("these files exist and were not written by this build, or were edited since:\n  %s\n"
                      "Show the user, then use --replace only if they agree" % "\n  ".join(clashes))
    stale += [p for p in clashes if p not in out]
    twice = {os.path.realpath(root / p): p for p in reversed(stale)}  # through a link, one file can have two names
    built = {k: v for k, v in built.items() if k not in stale or k in twice.values()}
    stale = [p for p in twice.values() if os.path.realpath(root / p) not in spots]
    blocked = [] if dry else [p for p in [*out, *stale] if not may_write(root / p)]
    if blocked:
        raise Problem("this command may not write to:\n  %s\nNothing was written. A sandbox does this. Ask the developer to allow this one command, or to "
                      "run it in their own terminal:\n  cd %s && %s" % ("\n  ".join(blocked), shlex.quote(str(root.resolve())), shlex.join(
                          ["python3", "-I", str(Path(sys.argv[0]).resolve()), *sys.argv[1:]])))
    first = {p: (root / p).read_bytes() if (root / p).is_file() else None for p in [*out, *stale]}
    known = dict(built)
    try:
        for path in stale:
            print("%s %s" % ("would remove" if dry else "removed", path))
            if not dry:
                (root / path).unlink()
                built.pop(path)
                for up in list((root / path).parents)[:-1]:  # a skill's folder goes too, but not the folder of all skills
                    if len(up.relative_to(root).parts) < 3 or up.is_symlink() or any(up.iterdir()):
                        break
                    up.rmdir()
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
        if not dry:
            carried = {k: v for k, v in built.items() if k.endswith("#file") and k[:-5] in built}
            built = {**{k: v for k, v in built.items() if "#" not in k}, **carried, **dict(remember)}
            state.write_text(json.dumps(built, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    except OSError as error:  # a full disk, for example: everything goes back to how it was
        lost = [p for p, data in first.items() if not put_back(root / p, data)]
        if known:
            put_back(state, (json.dumps(known, indent=2, sort_keys=True) + "\n").encode("utf-8"))
        raise Problem("writing stopped: %s (%s). %s" % (error.strerror or error, error.filename or "?", "These could not be put back: %s" % ", ".join(
            lost) if lost else "Everything was put back as it was"))
    left = [p for p in left if not p.startswith((".agents/guards/", ".github/hooks/"))]
    return ["Still there from an earlier build, and not changed by this one: %s. Delete what is no longer wanted, or build for those "
            "coding agents too" % ", ".join(left)] if left else []


def may_write(target):
    """Can this program write there? A read-only place says no even to an administrator."""
    if target.exists() and not os.access(target, os.W_OK):
        return False
    return os.access(next(p for p in target.parents if p.is_dir()), os.W_OK | os.X_OK)


def put_back(file, data):
    try:
        if data is None:
            file.unlink(missing_ok=True)
        elif not file.is_file() or file.read_bytes() != data:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)
        return True
    except OSError:
        return False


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
    now = {p["name"] for p in parts if p["kind"] in ("instructions", "hook")}
    theirs = {}
    mine = before | {record["name"]} | {p["name"] for p in parts}
    others = set()
    for file in workspace(root, record["name"]).parent.glob("*/record.json"):
        if file.parent.name != record["name"]:
            others.add(file.parent.name)
            built = file.parent / "built.json"
            theirs.update({k: file.parent.name for k in (read_json(built) if built.is_file() else {})})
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
    result["errors"] += ["%s already has a section named %s, from the component %s; give this one another name" % (*k.split("#"), theirs[k])
                         for k in sorted(result["sections"] & set(theirs))]


def prepare(root, name, hosts, replace=False):
    """Check and render every part. Nothing is written here."""
    record = load(root, name)
    blocked = records.blockers(record)
    if blocked:
        raise Problem("not ready to build:\n  " + "\n  ".join(blocked))
    folder, bundle = workspace(root, name), record["kind"] == "bundle"
    parts = record["parts"] if bundle else [{"name": name, "kind": record["kind"]}]
    result = {"record": record, "out": {}, "shared": {}, "notes": [], "errors": [], "warnings": [], "texts": {}, "modes": {}, "carried": [], "servers": [],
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
        source = folder / "src" / this if bundle else folder / "src"
        if kind in CARRIES_FILES:
            out, errors = project_files(source, root, kind)
            if kind == "mcp":
                spec, more = connect.read_spec(source / SOURCE_FILE["mcp"])
                result["servers"].append((this, spec))
                errors += more
            twice = sorted(set(out) & set(result["out"]))
            result["errors"] += ["%s: %s" % (this, e) for e in errors] + ["%s is written by two parts" % p for p in twice]
            result["out"].update(out)
            result["modes"].update({p: (source / "files" / p).stat().st_mode & 0o777 for p in out if (source / "files" / p).is_file()})
            result["carried"].append((source, out))
            continue
        files, warning, cited, errors, doubts = read_source(source, kind, record)
        used |= cited
        main = SOURCE_FILE[kind]
        poor, thin = substance(root, main, files[main].decode("utf-8"), record, cited)
        errors, doubts = errors + poor, doubts + thin
        result["texts"][this] = files
        notes, more, less = [], [], []
        if kind == "prompt":
            text = split_frontmatter(files[main].decode("utf-8"))[1]
            more = [] if text.strip() else ["%s: is empty" % main]
            head = "---\nname: %s\ndescription: %s\ninvocation: manual\n---\n\n" % (this, quoted(
                "Use when called by name: %s" % (part.get("job") or record["goal"])))
            files = {"SKILL.md": (head + text).encode("utf-8")}
        if kind in ("skill", "prompt"):
            out, notes, wrong, less = render_skill(this, files, warning, hosts)
            more += wrong
        elif kind == "agent":
            out, notes, more, less = render_agent(this, files, warning, hosts, record, bundle)
        else:
            fields, text = split_frontmatter(files[main].decode("utf-8"))
            more = check.lint_text(main, text, (check.MAX_LINES, check.MAX_WORDS)) + ([] if text.strip() else ["%s: is empty" % main])
            whole, shared, notes = formats.instruction_files(root, this, text, as_list(fields.get("applies-to", "")), hosts)
            if warning:  # every task pays for this file, so the doubts go to the developer instead
                notes.append("some lines rest on assumptions. Tell the developer which: %s" % "; ".join(
                    e["text"] for e in records.untested(record) if e["id"] in cited))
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
        if lock["id"] not in used and result["texts"]:
            result["warnings"].append("no line in the source mentions this limit, so the agent only learns of it when it is "
                                      "stopped: %s; add it, marked <!-- %s -->" % (lock["rule"], lock["id"]))
    unheld = [h for h in hosts if locks.rules(record) and (not locks.settings_path(h, name) or any(locks.beyond(h, r) for r in locks.rules(record)))]
    if record["kind"] == "hook" and unheld:  # there the rule has to be read instead
        text = "\n".join("- %s." % r.rstrip(".") for r in dict.fromkeys(k["rule"] for k in record["locks"])) + "\n"
        for path, sections in formats.instruction_files(root, name, text, [], unheld)[1].items():
            result["shared"].setdefault(path, []).extend(sections)
    clear_out(root, record, parts, result)
    whole, result["settings"], notes = locks.files(root, record, hosts)
    result["out"].update({p: t.encode("utf-8") for p, t in whole.items()})
    result["notes"] += notes
    result["errors"] += check_cases(folder / "evals", result["kinds"])
    result["warnings"] += blind_graders(folder / "evals") + missing_files(folder / "evals")
    state = folder / "built.json"
    built = read_json(state) if state.is_file() else {}
    result["remember"] = {k: v for k, v in built.items() if connect.SERVERS in k}
    if not result["errors"] and (result["servers"] or result["remember"]):  # a lock may use the same settings file
        result["settings"], notes, result["remember"] = connect.connected(root, result["servers"], hosts, result["settings"], built, replace)
        result["notes"] += notes
    result["remember"].update({"%s#file" % p: "carried" for source, paths in result["carried"] for p in paths})
    result["remember"].update({k: "section" for k in result["sections"]})
    result["warnings"] += ["%s was decided but no rule uses it" % d["id"] for d in record["decisions"]
                           if d["id"] not in used and not d["builds"] and not d["topic"].casefold().startswith(SETTINGS)]
    return result


def one_text(root, shared):
    """CLAUDE.md can be a link to AGENTS.md. That is one file: it gets the text once, and no line that imports itself."""
    first = {}
    for path in list(shared):
        home = first.setdefault(os.path.realpath(root / path), path)
        if home != path:
            both = shared[home] + [s for s in shared.pop(path) if s not in shared[home]]
            wanted = {n for n, text in both if text}
            shared[home] = [(n, text) for n, text in both if text or n not in wanted]
    for path in shared:
        if os.path.realpath(root / path) == os.path.realpath(root / "AGENTS.md"):
            shared[path] = [(n, None if n == "shared-instructions" else text) for n, text in shared[path]]


def build(root, name, chosen, dry=False, replace=False, unlock=False, design=False):
    """Check everything, then write. Returns (were files written, exit code)."""
    root, folder = Path(root), workspace(root, name)
    if in_round(root, name) and not dry:
        raise Problem("a round of improvement is open, and its result is not accepted yet. Close it first with retro.py keep or drop")
    hosts = formats.parse_hosts(chosen)
    done = prepare(root, name, hosts, replace)
    looser = locks.loosened(root, done["record"])
    if looser and dry:
        done["warnings"].append("the real build will stop, because it would take off a lock: %s" % "; ".join(looser))
    if looser and not unlock and not dry:
        raise Problem("this build would take off a lock that is in place: %s\nOnly a person does that. Ask the developer to run this "
                      "in their own terminal:\n  python3 -I \"%s\" %s --hosts %s --unlock%s" % (
                          "; ".join(looser), Path(__file__).resolve(), name, chosen, " --design" if design else ""))
    out, made = done["out"], {Path(p).parent.name for p in done["out"] if p.endswith("/SKILL.md")}
    for path, data in sorted(out.items()):
        if path.endswith("/SKILL.md"):
            mine = split_frontmatter(data.decode("utf-8"))[0].get("description", "")
            home = Path(path).parent.parent
            for other, text in check.descriptions(root / home).items():
                if other not in made and check.overlap(mine, text) >= 0.4:
                    done["warnings"].append("description is close to the existing skill %s/%s" % (home.as_posix(), other))
    if check.report(done["errors"], done["warnings"]):
        return False, 1
    one_text(root, done["shared"])
    for path, sections in done["shared"].items():
        target = root / path
        text = read_text(target) if target.is_file() else ""
        for part, section in sections:
            text = merge_block(text, part, section) if section or "<!-- ai-advisor:%s:start -->" % part in text or part != "shared-instructions" else text
        out[path] = as_before(target, text)
    out.update({p: as_before(root / p, t) for p, t in done["settings"].items()})
    if "AGENTS.md" in done["shared"] and b"<!-- ai-advisor:" not in out["AGENTS.md"]:  # nothing of ours is left, so nobody needs our import
        for path in ("CLAUDE.md", "GEMINI.md"):
            text = read_text(root / path) if (root / path).is_file() else ""
            if "<!-- ai-advisor:shared-instructions:start -->" in text:
                done["shared"].setdefault(path, [])
                out[path] = as_before(root / path, merge_block(text, "shared-instructions", None))
    done["notes"] += write(root, folder, out, {**done["shared"], **done["settings"]}, replace, dry, hosts, not locks.rules(done["record"]),
                           done["remember"])
    if dry:
        done["notes"] += locks.elsewhere(root, done["record"], hosts)
        for note in done["notes"]:
            print("NOTE  %s" % note)
        print(records.status(done["record"], records.cited(root, name)))
        return False, 0
    done["record"]["hosts"] = chosen
    records.store(root, done["record"])
    try:
        return True, 1 if finish(root, folder, done, hosts) else 0
    except Exception as error:  # the files are in place, so the record has to stay
        print("PROBLEM: the files are written, but what comes after that stopped: %s. Fix it and build again" % (error if isinstance(error, Problem) else repr(error)))
        return True, 1


def finish(root, folder, done, hosts):
    """After the files are written: tidy up, attack the locks, and say what to do next. Returns True when a lock fails."""
    name = done["record"]["name"]
    for path, mode in done["modes"].items():
        (root / path).chmod(mode)
    for source, paths in done["carried"]:
        if paths:
            settle(source, paths)
    done["notes"] += locks.elsewhere(root, done["record"], hosts)
    if (folder / "evals").is_dir():
        (folder / "TESTS.md").write_text(test_sheet(folder / "evals", name), encoding="utf-8")
        print("wrote %s" % (folder / "TESTS.md").relative_to(root).as_posix())
    for note in done["notes"]:
        print("NOTE  %s" % note)
    failed = False
    if not locks.rules(done["record"]):
        locks.check(root, dict(done["record"], locks=[]), hosts)
    if done["record"].get("locks"):
        print("\nTrying to break the locks:")
        failed = locks.check(root, done["record"], hosts)
        if failed:
            print("LOCK PROBLEM: something that should hold did not, or ordinary work was stopped. Fix it before use")
    print(records.status(done["record"], records.cited(root, name)))
    try_it(done, hosts, folder)
    return failed


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("name")
    p.add_argument("--hosts", required=True, help="all, or a comma list of: " + ", ".join(HOSTS))
    p.add_argument("--root", default=".", help="project folder (default: current folder)")
    p.add_argument("--dry-run", action="store_true", help="run every check and list files, but write nothing")
    p.add_argument("--replace", action="store_true", help="overwrite files this build did not write")
    p.add_argument("--unlock", action="store_true", help="for a person: allow this build to take off or change an installed lock")
    p.add_argument("--design", action="store_true", help="take what was agreed from design.json first, as make.py does")
    args = p.parse_args()
    if args.design:
        import make
        return make.make(args.root, args.name, args.hosts, args.dry_run, args.replace, args.unlock)
    return build(args.root, args.name, args.hosts, args.dry_run, args.replace, args.unlock)[1]


if __name__ == "__main__":
    run(main)
