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
import record as records  # noqa: E402
from common import (BUILDABLE, SOURCE_FILE, Problem, ids_in, lines_outside_code, load, quoted, run,  # noqa: E402
                    split_frontmatter, strip_marks, workspace)

HOSTS = json.loads((Path(__file__).resolve().parent / "hosts.json").read_text(encoding="utf-8"))["hosts"]
ACCESS = {
    "read": {"claude": "Read, Grep, Glob", "copilot": ["read", "search"], "codex": "read-only",
             "gemini": ["read_file", "list_directory", "glob", "grep_search"]},
    "edit": {"claude": "Read, Grep, Glob, Edit, Write", "copilot": ["read", "search", "edit"], "codex": "workspace-write",
             "gemini": ["read_file", "list_directory", "glob", "grep_search", "replace", "write_file"]},
    "run": {"claude": "Read, Grep, Glob, Edit, Write, Bash", "copilot": ["read", "search", "edit", "execute"],
            "codex": "workspace-write", "gemini": ["read_file", "list_directory", "glob", "grep_search", "replace",
                                                   "write_file", "run_shell_command"]},
    "all": {},
}
ITEM = re.compile(r"(?:\d+[.)]|[-*+])\s")
HEADING = re.compile(r"(#{1,6})\s")


def trace(path, text, record):
    """Every rule must name the evidence or decision behind it, on its own line or on a heading above it."""
    known = {e["id"]: e for e in record["evidence"]}
    known.update({d["id"]: d for d in record["decisions"]})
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


def unproven(record, used):
    rows = ["- %s: %s" % (e["id"], e["text"].strip().replace("\n", " "))
            for e in records.untested(record) if e["id"] in used]
    if not rows:
        return ""
    return ("These points are assumptions that have not been tested in real use. Before relying on one, check it against "
            "the project in front of you. Tell the user which ones this run confirmed or contradicted.\n\n"
            + "\n".join(rows) + "\n")


def after_title(body, addition):
    lines = body.splitlines(keepends=True)
    at = 1 if lines and lines[0].startswith("# ") else 0
    return "".join(lines[:at]) + ("\n" if at else "") + addition + ("" if at else "\n") + "".join(lines[at:])


def read_source(folder, record):
    source = folder / "src"
    main = SOURCE_FILE[record["kind"]]
    if not (source / main).is_file():
        raise Problem("write %s first" % (source / main))
    files = check.read_folder(source)
    if record["kind"] != "skill" and set(files) != {main}:
        raise Problem("%s is a single file; move the rest out of %s" % (record["kind"], source))
    errors, used = [], set()
    for path in files:
        if path.endswith(".md"):
            text = check.as_text(files[path])
            if text is None:
                raise Problem("%s is not UTF-8 text" % path)
            errors += trace(path, text, record)
            used |= ids_in(text)
            files[path] = strip_marks(text).encode("utf-8")
    unused = [d["id"] for d in record["decisions"] if d["id"] not in used and not d["builds"]]
    warnings = ["%s was decided but no rule uses it" % i for i in unused]
    return files, unproven(record, used), errors, warnings


def agent_file(style, fields, body, access):
    allowed = ACCESS[access].get(style)
    name, description = quoted(fields["name"]), quoted(fields["description"])
    if style == "codex":
        head = "name = %s\ndescription = %s\n" % (name, description)
        head += "sandbox_mode = %s\n" % quoted(allowed) if allowed else ""
        safe = body.replace("\\", "\\\\").replace('"""', '""\\"')
        return head + 'developer_instructions = """\n%s"""\n' % (safe if safe.endswith("\n") else safe + "\n")
    head = ["---", "name: %s" % fields["name"], "description: %s" % description]
    if style == "cursor" and access == "read":
        head.append("readonly: true")
    elif allowed:
        head.append("tools: %s" % (allowed if isinstance(allowed, str) else json.dumps(allowed)))
    return "\n".join(head) + "\n---\n\n" + body


def render(record, files, warning, hosts):
    """Return ({project path: bytes}, notes, errors, warnings)."""
    kind, name, out, notes = record["kind"], record["name"], {}, []
    if kind == "skill":
        if warning:
            if "references/unproven.md" in files:
                raise Problem("references/unproven.md is written by the builder; rename yours")
            text = files["SKILL.md"].decode("utf-8")
            body = split_frontmatter(text)[1]
            pointer = "Read [references/unproven.md](references/unproven.md) before the first step: some rules here are untested.\n"
            files = dict(files, **{"references/unproven.md": ("# Not yet proven\n\n" + warning).encode("utf-8")})
            files["SKILL.md"] = (text[:len(text) - len(body)] + after_title(body, pointer)).encode("utf-8")
        errors, warnings = check.lint_skill(files, name)
        for host in hosts:
            for path, data in files.items():
                out["%s/%s/%s" % (HOSTS[host]["skills"], name, path)] = data
        return out, notes, errors, warnings
    text = files[SOURCE_FILE[kind]].decode("utf-8")
    if kind == "agent":
        fields, body = split_frontmatter(text)
        access = fields.get("access", "")
        if access not in ACCESS:
            raise Problem("AGENT.md frontmatter needs access: read, edit, run or all")
        errors, warnings = check.lint_header("AGENT.md", fields, name)
        body += "\n## Not yet proven\n\n" + warning if warning else ""
        errors += check.lint_text("AGENT.md", text, (check.MAX_LINES, check.MAX_WORDS))
        if errors:
            return out, notes, errors, warnings
        for host in hosts:
            target = HOSTS[host]["agent"]
            if target:
                out[target["path"].format(name=name)] = agent_file(target["format"], fields, body, access).encode("utf-8")
            else:
                skill = "---\nname: %s\ndescription: %s\n---\n\n%s" % (name, quoted(fields["description"]), body)
                out["%s/%s/SKILL.md" % (HOSTS[host]["skills"], name)] = skill.encode("utf-8")
                notes.append("%s: written as a skill, which cannot limit tools and is also visible to other agents "
                             "that read %s" % (HOSTS[host]["label"], HOSTS[host]["skills"]))
        if access == "edit" and "codex" in hosts:
            notes.append("OpenAI Codex: editing access also allows commands inside the workspace")
        if access in ("edit", "run") and "cursor" in hosts:
            notes.append("Cursor: only read access can be limited here, so this agent gets the default tools")
        return out, notes, errors, warnings
    text += "\n## Not yet proven\n\n" + warning if warning else ""
    errors = check.lint_text(SOURCE_FILE[kind], text, (check.MAX_LINES, check.MAX_WORDS))
    path = "prompts/%s.md" % name if kind == "prompt" else "AGENTS.md"
    out[path] = text.encode("utf-8")
    return out, notes, errors, []


def merge_block(existing, name, text):
    """Replace or append only this record's own section of a shared instruction file."""
    start, end = "<!-- crib-builder:%s:start -->" % name, "<!-- crib-builder:%s:end -->" % name
    block = "%s\n%s\n%s" % (start, text.strip(), end)
    if existing.count(start) != existing.count(end) or existing.count(start) > 1:
        raise Problem("AGENTS.md has damaged markers for %s; repair them by hand" % name)
    if start in existing:
        return existing[:existing.index(start)] + block + existing[existing.index(end) + len(end):]
    return (existing.rstrip("\n") + "\n\n" if existing.strip() else "") + block + "\n"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write(root, folder, out, replace, dry):
    """Write files, but never over someone else's work unless --replace was given."""
    state = folder / "built.json"
    built = json.loads(state.read_text(encoding="utf-8")) if state.is_file() else {}
    clashes, stale = [], []
    for path, data in out.items():
        target = root / path
        if target.is_file() and path != "AGENTS.md":
            now = target.read_bytes()
            if now != data and digest(now) != built.get(path):
                clashes.append(path)
    folders = {str(Path(p).parent) for p in out if p.endswith("/SKILL.md")}
    for path in built:
        if path not in out and any(path.startswith(f + "/") for f in folders) and (root / path).is_file():
            (stale if digest((root / path).read_bytes()) == built[path] else clashes).append(path)
    if clashes and not replace:
        raise Problem("these files exist and were not written by this build, or were edited since:\n  %s\n"
                      "Show the user, then use --replace only if they agree" % "\n  ".join(clashes))
    for path in stale:
        print("%s %s" % ("would remove" if dry else "removed", path))
        if not dry:
            (root / path).unlink()
            built.pop(path)
    for path, data in out.items():
        print("%s %s" % ("would write" if dry else "wrote", path))
        if not dry:
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            if path != "AGENTS.md":
                built[path] = digest(data)
    if not dry:
        state.write_text(json.dumps(built, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def prepare(root, name, hosts):
    record = load(root, name)
    blocked = records.blockers(record)
    if blocked:
        raise Problem("not ready to build:\n  " + "\n  ".join(blocked))
    if record["kind"] not in BUILDABLE:
        raise Problem("%r has no builder here; follow references/other-things.md" % record["kind"])
    files, warning, errors, warnings = read_source(workspace(root, name), record)
    out, notes, more, less = render(record, files, warning, hosts)
    return record, out, notes, errors + more, warnings + less


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("name")
    p.add_argument("--hosts", required=True, help="all, or a comma list of: " + ", ".join(HOSTS))
    p.add_argument("--root", default=".", help="project folder (default: current folder)")
    p.add_argument("--dry-run", action="store_true", help="run every check and list files, but write nothing")
    p.add_argument("--replace", action="store_true", help="overwrite files this build did not write")
    args = p.parse_args()
    hosts = list(HOSTS) if args.hosts == "all" else [h.strip() for h in args.hosts.split(",") if h.strip()]
    if not hosts or set(hosts) - set(HOSTS):
        raise Problem("--hosts takes all, or a comma list of: " + ", ".join(HOSTS))
    root = Path(args.root)
    record, out, notes, errors, warnings = prepare(root, args.name, hosts)
    if record["kind"] == "skill":
        mine = split_frontmatter(next(d for p, d in out.items() if p.endswith("/SKILL.md")).decode("utf-8"))[0]
        for folder in sorted({HOSTS[h]["skills"] for h in hosts}):
            for other, text in check.descriptions(root / folder).items():
                if other != args.name and check.overlap(mine["description"], text) >= 0.4:
                    warnings.append("description is close to the existing skill %s/%s" % (folder, other))
    if check.report(errors, warnings):
        return 1
    if record["kind"] == "instructions":
        target = root / "AGENTS.md"
        existing = target.read_text(encoding="utf-8") if target.is_file() else ""
        out["AGENTS.md"] = merge_block(existing, args.name, out["AGENTS.md"].decode("utf-8")).encode("utf-8")
        notes += ["%s: %s" % (HOSTS[h]["label"], HOSTS[h]["note"]) for h in hosts if h in ("claude", "gemini")]
    write(root, workspace(root, args.name), out, args.replace, args.dry_run)
    for note in notes:
        print("NOTE  %s" % note)
    print(records.status(record, records.cited(root, args.name)))
    return 0


if __name__ == "__main__":
    run(main)
