"""Shared helpers. Python 3.9+ standard library only."""
import json
import re
import sys
from pathlib import Path

HOME = ".ai-advisor"
OLD_NAMES = ("crib-ai-component-builder", "crib-builder", "bob-builder")  # what this tool was called before 0.7.0
STANDARDS = "STANDARDS.md"
ROUND = "round"  # the frozen old version while an improvement is being tried
KINDS = ("skill", "agent", "instructions", "prompt", "hook", "mcp", "script", "bundle", "nothing")
PART_KINDS = tuple(k for k in KINDS if k not in ("bundle", "nothing"))
BUILDABLE = ("skill", "agent", "instructions", "prompt", "script", "mcp")
CARRIES_FILES = ("script", "mcp")  # their source is a folder files/ that is copied into the project as it is
SOURCE_FILE = {"skill": "SKILL.md", "agent": "AGENT.md", "instructions": "INSTRUCTIONS.md", "prompt": "PROMPT.md", "mcp": "MCP.json"}
NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
MARK = re.compile(r"[ \t]*<!--\s*([EDL]\d+(?:[\s,;]+[EDL]\d+)*)\s*-->", re.I)
FENCE = re.compile(r"^\s*(```+|~~~+)")


TOOL = re.compile(r"mcp__[\w*-]+?__[\w*.-]+")  # how a coding agent names the tool of a connected server


class Problem(Exception):
    """An expected failure, shown to the caller without a traceback."""


def read_text(path):
    """Text that a person may have written with any editor."""
    try:
        return Path(path).read_bytes().decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Problem("%s is not UTF-8 text; save it as UTF-8 first" % path)


def valid_name(name):
    if len(name) > 64 or not NAME.fullmatch(name):
        raise Problem("name must be 1-64 lowercase letters, digits and single hyphens: %r" % name)
    if name == "shared-instructions":
        raise Problem("%s is a name this tool uses itself; pick another one" % name)
    return name


def home(root):
    """The folder with everything agreed in this project."""
    now = Path(root) / HOME
    for old in OLD_NAMES:
        if not now.exists() and (Path(root) / ("." + old)).is_dir():
            raise Problem("this project's saved work is in .%s, from before this tool was renamed to AI Advisor. Tell the developer, then "
                          "rename the folder and go on:\n  mv .%s %s" % (old, old, HOME))
    return now


def workspace(root, name):
    return home(root) / valid_name(name)


def in_round(root, name):
    return (workspace(root, name) / ROUND).is_dir()


def load(root, name):
    path = workspace(root, name) / "record.json"
    if not path.is_file():
        raise Problem("no record at %s; write design.json there and run make.py" % path)
    record = read_json(path)
    if {"name", "goal", "kind", "evidence", "decisions", "questions"} - set(record):
        raise Problem("%s is incomplete; restore it from your version control" % path)
    return record


def read_json(path):
    try:
        data = json.loads(read_text(path))
    except ValueError as error:
        raise Problem("%s is not valid JSON, for example after a merge conflict: %s" % (path, error))
    if not isinstance(data, dict):
        raise Problem("%s is not what this tool wrote; restore it from your version control" % path)
    return data


def save(root, record):
    folder = workspace(root, record["name"])
    folder.mkdir(parents=True, exist_ok=True)
    text = json.dumps(record, indent=2, ensure_ascii=False) + "\n"
    (folder / "record.json").write_text(text, encoding="utf-8")


def split_frontmatter(text):
    """Return (fields, body). Reads flat YAML: plain, quoted and folded strings."""
    text = text.lstrip("\ufeff").replace("\r\n", "\n")
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---", 3)
    if end < 0:
        raise Problem("frontmatter is opened with --- but never closed")
    fields, key = {}, None
    for line in text[4:end].splitlines():
        match = re.match(r"([A-Za-z][\w-]*):(?:\s+(.*)|$)", line)
        if match:
            key, value = match.group(1), (match.group(2) or "").strip()
            fields[key] = "" if re.fullmatch(r"[>|][+-]?", value) else value
        elif key and line.startswith((" ", "\t", "- ")):
            fields[key] = (fields[key] + " " + line.strip()).strip()
        elif line.strip() and not line.lstrip().startswith("#"):
            raise Problem("cannot read frontmatter line: %r" % line)
    for name, value in fields.items():
        if len(value) > 1 and value[0] == value[-1] == '"':
            try:
                fields[name] = json.loads(value)
            except ValueError:
                raise Problem("frontmatter %s has a badly escaped quoted value" % name)
        elif len(value) > 1 and value[0] == value[-1] == "'":
            fields[name] = value[1:-1].replace("''", "'")
    return fields, text[end + 4:].lstrip("\n")


def as_list(value):
    """Read a flat list written as "a, b", "[a, b]" or one "- a" per line. A comma inside {braces} belongs to its item."""
    if value.startswith("- "):
        value = ",".join(re.split(r"(?:^|\s)-\s+", value))
    return [v.strip().strip("\"'") for v in re.split(r",(?![^{}]*\})", value.strip().strip("[]")) if v.strip().strip("\"'")]


def spelled_out(pattern):
    """The guard knows no {braces}: db/{prod,live}/** becomes two patterns."""
    found = re.search(r"\{([^{}]*)\}", pattern)
    if not found:
        if set("{}") & set(pattern):
            raise Problem("%r has a brace without its partner" % pattern)
        return [pattern]
    return [one for choice in found[1].split(",") for one in spelled_out(pattern[:found.start()] + choice.strip() + pattern[found.end():])]


def mended(match):
    """The patterns of a lock. Before 0.7.1, db/{prod,live}/** was stored as two broken halves."""
    if not any("{" in m or "}" in m for m in match):
        return match
    try:
        return [one for item in as_list(", ".join(match)) for one in spelled_out(re.sub(r",\s+", ",", item))]
    except Problem:
        return match


def lines_outside_code(text):
    """Yield (number, line) for lines that are not inside a fenced code block."""
    fence = None
    for number, line in enumerate(text.splitlines(), 1):
        match = FENCE.match(line)
        if match:
            token = match.group(1)
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence):
                fence = None
            continue
        if fence is None:
            yield number, line


def ids_in(text):
    return {i.upper() for match in MARK.finditer(text) for i in re.split(r"[\s,;]+", match.group(1))}


def strip_marks(text):
    return MARK.sub("", text)


def quoted(value):
    """A JSON string is also a valid YAML and TOML basic string."""
    return json.dumps(value, ensure_ascii=False).replace("\x7f", "\\u007f")


def plain_name(name):
    """A name for YAML, which would read on, null, 123 or 2026-01-01 as something else than text."""
    return name if name[0].isalpha() and name not in ("on", "off", "yes", "no", "y", "n", "true", "false", "null") else quoted(name)


def run(main):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        sys.exit(main() or 0)
    except Problem as error:
        print("STOP: %s" % error, file=sys.stderr)
        sys.exit(2)
    except OSError as error:
        print("STOP: %s%s" % (error.strerror or error, ": %s" % error.filename if error.filename else ""), file=sys.stderr)
        sys.exit(2)
