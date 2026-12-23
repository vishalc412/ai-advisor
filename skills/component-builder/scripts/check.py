#!/usr/bin/env python3
"""Free checks for a skill folder or a Markdown agent file. No model, no network, no installs."""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import NAME, Problem, lines_outside_code, run, split_frontmatter  # noqa: E402

MAX_LINES, MAX_WORDS, MAX_DESCRIPTION = 100, 900, 1024
TRIGGER_BY = 100  # Claude Code was seen cutting descriptions at about 120 characters with 192 skills installed
TRIGGER = re.compile(r"\bwhen(ever)?\b|\buse (this )?(first,? |only )?(for|before|after)\b", re.I)
SPEC_FIELDS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools",
               "disable-model-invocation"}
SETTINGS = {".claude/settings.json", ".claude/settings.local.json", ".gemini/settings.json", ".codex/hooks.json", ".codex/config.toml",
            ".cursor/hooks.json", ".cursor/mcp.json", ".mcp.json"}  # shared with people and other tools, so only merged, never replaced
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
LEFTOVER = re.compile(r"\b(TODO|TBD|FIXME|XXX)\b")
HIDDEN = re.compile("[\u200b\u200e\u200f\u202a-\u202e\u2060-\u2069\ufeff\U000e0000-\U000e007f]")
DANGER = [
    (re.compile(r"\b(?:curl|wget)\b[^\n|]*\|\s*(?:sudo\s+)?(?:ba|z|da)?sh\b"), "pipes a download into a shell"),
]
SECRET = [
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "contains a private key"),
    (re.compile(r"\b(?:(?:AKIA|ASIA)[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{36,}|github_pat_\w{30,}|glpat-[\w-]{20,}|xox[abeprs]-[\w-]{20,}|AIza[\w-]{35}"
                r"|sk-[A-Za-z0-9_-]{32,})(?![\w-])"), "contains a credential"),
]
ASSIGNED = re.compile(r"(?<![A-Za-z0-9])[\w-]{0,40}?(?:(?:api|access|private|secret|signing|encryption)[ _-]?key|secret|password|passwd|token)[\"'`]?\s{0,3}[:=]\s{0,3}"
                      r"(?:([\"'`])([^\"'`\s]{8,200})\1|([\w+/=-]{12,200})(?![\w(.\[]))|\b(?:bearer|basic) ()([\w.+/=~-]{16,200})", re.I)
ADDRESS = re.compile(r"://([^\s/:@\"'`<>]{1,64}):([^\s/@\"'`<>${%]{3,200})@([\w.-]+)")
MADE_UP = re.compile(r"example|dummy|fake|placeholder|change.?me|your|x{3}|redacted|\*{3}|\.{3}|^(?-i:[A-Z]+(?:_[A-Z0-9]+)+)$", re.I)
LOCAL = re.compile(r"localhost|127\.|0\.0\.0\.0|(?:db|database|host|postgres|mysql|mariadb|redis|mongo)$", re.I)
KEPT = "seems to contain a key or a password, and git keeps it; read it from an environment variable (if it is made up, put the word example in it)"
EMAIL = re.compile(r"\b[\w.+-]+@(?!example\.)(?:[\w-]+\.)+[a-z]{2,}\b", re.I)
COMMON = set("a an and any are as at be by do for from if in into is it its of on or so that the this to use used user "
             "uses using when with asks wants not".split())


def secrets(text):
    """Why this text should not be committed. It knows common forms only, so it can miss one."""
    found = [why for pattern, why in SECRET if pattern.search(text)]
    values = [m[2] or m[3] or m[5] for m in ASSIGNED.finditer(text)]
    real = [v for v in values if re.search(r"\d", v) and re.search("[A-Za-z]", v) and not MADE_UP.search(v) and v[0] not in "$<{%" and (
        len(v) > 11 or re.search(r"[^\w-]", v))]
    real += [a for a in ADDRESS.finditer(text) if not LOCAL.match(a[3]) and a[1] != a[2] and not MADE_UP.search(a[2] + " " + a[3])
             and a[2].lower() not in ("password", "pass", "secret")]
    return found or ([KEPT] if real else [])


def dangers(text):
    return [why for pattern, why in DANGER if pattern.search(text)] + secrets(text)


def words(text):
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in COMMON}


def overlap(one, two):
    a, b = words(one), words(two)
    return len(a & b) / len(a | b) if a and b else 0.0


def as_text(data):
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None


def lint_text(path, text, limits):
    errors = []
    if path.endswith(".md") and not path.startswith("assets/"):
        lines, count = len(text.splitlines()), len(text.split())
        if lines > limits[0]:
            errors.append("%s: %d lines, limit %d; move what only some runs need into references/" % (path, lines, limits[0]))
        if count > limits[1]:
            errors.append("%s: %d words, limit %d; cut lines that change nothing" % (path, count, limits[1]))
        for number, line in lines_outside_code(text):
            if LEFTOVER.search(re.sub(r"`[^`]*`", "", line)):
                errors.append("%s:%d: unfinished text left in" % (path, number))
    if HIDDEN.search(text):
        errors.append("%s: contains hidden Unicode characters" % path)
    errors += ["%s: %s" % (path, why) for why in dangers(text)]
    if path.startswith(("assets/", "evals/")) and EMAIL.search(text):
        errors.append("%s: contains an email address; replace personal data with made-up data" % path)
    if path.endswith(".py"):
        try:
            compile(text, path, "exec")
        except (SyntaxError, ValueError) as error:
            errors.append("%s: does not compile: %s" % (path, error))
    return errors


def lint_header(path, fields, expected):
    errors, warnings = [], []
    name, description = fields.get("name", ""), fields.get("description", "")
    if len(name) > 64 or not NAME.fullmatch(name):
        errors.append("%s: name must be 1-64 lowercase letters, digits and single hyphens" % path)
    elif name != expected:
        errors.append("%s: name %r must match %r" % (path, name, expected))
    size = len(description.encode("utf-16-le")) // 2
    if not 1 <= size <= MAX_DESCRIPTION:
        errors.append("%s: description is %d characters; it must be 1-%d" % (path, size, MAX_DESCRIPTION))
    elif not TRIGGER.search(description):
        warnings.append("%s: description never says when to use it" % path)
    elif not TRIGGER.search(description[:TRIGGER_BY]):
        warnings.append("%s: description says when to use it only after %d characters; agents with many skills cut it "
                        "off, so put the trigger first" % (path, TRIGGER_BY))
    return errors, warnings


def lint_links(files, texts):
    errors, warnings = [], []
    for path, text in texts.items():
        if not path.endswith(".md") or path.startswith("assets/"):
            continue
        for _, line in lines_outside_code(text):
            for target in LINK.findall(re.sub(r"`[^`]*`", "", line)):
                if re.match(r"[a-z][a-z0-9+.-]*:|#", target, re.I):
                    continue
                parts = []
                for part in (Path(path).parent / target.split("#")[0]).as_posix().split("/"):
                    if part == ".." and parts:
                        parts.pop()
                    elif part != ".":
                        parts.append(part)
                if "/".join(parts) not in files:
                    errors.append("%s: broken link %s" % (path, target))
    for path in files:
        folder, stem = path.split("/")[0], Path(path).stem
        if folder not in ("references", "scripts", "assets") or "/" not in path or stem == "__init__":
            continue
        others = "\n".join(t for p, t in texts.items() if p != path)
        if Path(path).name not in others and not (path.endswith(".py") and re.search(r"\b%s\b" % re.escape(stem), others)):
            errors.append("%s: nothing points to this file, so no agent will ever read it" % path)
        elif path.endswith(".md") and folder != "assets" and Path(path).name not in texts.get("SKILL.md", ""):
            warnings.append("%s: SKILL.md does not point to it directly" % path)
    return errors, warnings


def lint_skill(files, name, neighbours=None, limits=(MAX_LINES, MAX_WORDS)):
    """files maps relative paths to bytes. Returns (errors, warnings)."""
    texts = {p: t for p, t in ((p, as_text(d)) for p, d in files.items()) if t is not None}
    if "SKILL.md" not in texts:
        return ["SKILL.md is missing or is not UTF-8"], []
    fields, body = split_frontmatter(texts["SKILL.md"])
    errors, warnings = lint_header("SKILL.md", fields, name)
    if not body.strip():
        errors.append("SKILL.md: has no instructions")
    extra = sorted(set(fields) - SPEC_FIELDS)
    if extra:
        warnings.append("SKILL.md: fields outside the Agent Skills specification: %s" % ", ".join(extra))
    for path, text in texts.items():
        errors += lint_text(path, text, limits)
    more, less = lint_links(files, texts)
    less += ["%s: %.1f MB; every copy of the skill carries it" % (p, len(d) / 1e6) for p, d in files.items() if len(d) > 5e6]
    for other, description in (neighbours or {}).items():
        score = overlap(fields.get("description", ""), description)
        if other != name and score >= 0.4:
            less.append("description overlaps %s (%d%% shared words); an agent may pick the wrong one" % (other, score * 100))
    return errors + more, warnings + less


def read_folder(folder):
    files = {}
    for path in sorted(Path(folder).rglob("*")):
        relative = path.relative_to(folder)
        if "__pycache__" in relative.parts or path.name == ".DS_Store" or relative.parts[0] in ("evals", ".git"):
            continue
        if path.is_symlink():
            raise Problem("%s is a symlink; some agents skip those, so use a real copy" % path)
        if path.is_file():
            files[relative.as_posix()] = path.read_bytes()
    return files


def descriptions(folder):
    found = {}
    for path in sorted(Path(folder).glob("*/SKILL.md")):
        try:
            found[path.parent.name] = split_frontmatter(path.read_text(encoding="utf-8"))[0].get("description", "")
        except (Problem, UnicodeDecodeError, OSError):
            continue
    return found


def report(errors, warnings):
    for line in errors:
        print("ERROR %s" % line)
    for line in warnings:
        print("WARN  %s" % line)
    print("%d error(s), %d warning(s)" % (len(errors), len(warnings)))
    return 1 if errors else 0


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path", help="a skill folder, or a Markdown agent file")
    p.add_argument("--max-lines", type=int, default=MAX_LINES)
    p.add_argument("--max-words", type=int, default=MAX_WORDS)
    args = p.parse_args()
    path, limits = Path(args.path).resolve(), (args.max_lines, args.max_words)
    path = path.parent if path.name == "SKILL.md" else path
    if path.is_dir():
        return report(*lint_skill(read_folder(path), path.name, descriptions(path.parent), limits))
    if not path.is_file():
        raise Problem("%s does not exist" % path)
    text = as_text(path.read_bytes())
    if text is None:
        raise Problem("%s is not UTF-8 text" % path)
    errors, warnings = lint_header(path.name, split_frontmatter(text)[0], path.name.split(".")[0])
    return report(errors + lint_text(path.name, text, limits), warnings)


if __name__ == "__main__":
    run(main)
