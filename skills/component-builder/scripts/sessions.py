#!/usr/bin/env python3
"""Read this project's past sessions with a coding agent, and keep only where things went wrong.

Reads files on this machine and sends nothing anywhere. Formats checked against real logs of Claude Code 2.1, Codex 0.179,
Copilot CLI 1.0 and Gemini CLI 0.74; other coding agents keep no log this can read.
"""
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

STARTERS = {"skill", "agent", "task", "activate_skill", "spawn_agent"}
LOCKED = re.compile(r"Blocked(?: by a lock this project agreed on \(([\w-]+)\)|: the lock ([\w-]+) )")
FAILED = re.compile(r"(?:exit(?:ed with)? code:?|completed with exit code) (?!0\b)\d+", re.I)
NAMED = (r"(?:pass(?:word|wd|phrase)|secret|token|(?<![a-z])(?:pass(?:code)?|pwd|auth|credentials?|session[_-]?id"
         r"|(?:api|access|secret|private|encryption|signing)[_-]?key))(?:[_-]\w{1,20})?")
SECRETS = re.compile(  # every repeat has a limit, so that no text can make this slow
    r"-----BEGIN [A-Z ]{0,30}PRIVATE KEY-----.*"
    r"|\b(?:(?:gh[pousr]|github_pat|glpat|xox[abeprs]|shpat)[-_](?=[\w-]{0,200}\d)[\w-]{10,200}|(?:hf|npm)_[A-Za-z0-9]{20,200}"
    r"|[spr]k[-_](?=[\w-]{0,200}\d)[\w-]{20,200}|(?:AKIA|ASIA)[0-9A-Z]{12,40}|AIza[\w-]{20,60}|eyJ[\w-]{8,2000}\.[\w.-]{1,2000}"
    r"|(?!git@)[\w.+-]{1,64}@(?!\d)[\w-]{1,63}(?:\.[\w-]{1,63}){1,5})"
    r"|(?<=hooks\.slack\.com/services/)\S{1,200}|(?<=://)[^\s/:@\"'<>]{0,100}:(?!\d{1,5}/)[^\s\"'<>]{1,200}@"
    r"|(?i:\bcookie\\?[\"']?\s{0,3}[:=]\s{0,3}(?=[^\n\"'=]{1,100}=)[^\n\"']{4,300}"
    r"|\bauthorization\\?[\"']?\s{0,3}[:=]\s{0,3}(?:\w{1,20}\s{1,3})?(?=\S{0,300}[\d=])[^\s\"']{8,2000}"
    r"|" + NAMED + r"\\?[\"']?(?:\s{0,3}[:=]\s{0,3}(?:\\?\"[^\"\n]{1,200}\"?|\\?'[^'\n]{1,200}'?|(?=\S{0,200}\d)[^\s\"'/~]\S{1,200})|=[^\s\"'/~]\S{1,200})"
    r"|\b(?:password|passphrase|passcode|secret|token|key)\s{1,3}(?:is|was|to)\s{1,3}(?=\S{0,100}\d)\S{6,200}"
    r"|\bpass(?:word|phrase|code)\s{1,3}(?=\S{0,100}\d)(?=\S{0,100}[a-z])\S{6,200}|\bcurl\b[^\n]{0,200}?\s(?:-u|--user)\s{0,3}[^\s:]{1,64}:\S{1,200}"
    r"|\bsshpass\s{1,3}-p\s{0,3}\S{1,200}|\bmysql\w{0,10}\b[^\n]{0,100}?\s-p(?=[^a-z\s]|\S{6})\S{1,200})"
    r"|(?i:\bbearer|\bbasic)\s{1,3}(?=\S{0,200}[\d=])[\w.+/=~-]{12,2000}", re.S)
UNSEEN = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]")  # could steer a terminal


def clean(text, size=220):
    """One short line without the secrets it can recognise. It cannot recognise all of them."""
    text = SECRETS.sub("(hidden)", UNSEEN.sub(" ", str(text)[:4000]))
    text = " ".join(text.split())
    return text if len(text) <= size else text[:size].rstrip() + "…"


def lines(file):
    with open(file, encoding="utf-8", errors="replace") as handle:
        for number, line in enumerate(handle, 1):
            try:
                data = json.loads(line)
            except (ValueError, RecursionError):
                continue
            if isinstance(data, dict):
                yield number, data


def flat(value):
    """All text inside a tool result, whatever its shape."""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return "\n".join(filter(None, map(flat, value.values())))
    return "\n".join(filter(None, map(flat, value))) if isinstance(value, list) else ""


def texts(content):
    """What a person typed: plain text, or the text blocks of a message."""
    if isinstance(content, str):
        return [content]
    return [b["text"] for b in (content if isinstance(content, list) else []) if isinstance(b, dict) and isinstance(b.get("text"), str)]


def part(value, *keys):
    """The dictionary under these keys, or an empty one when a log has something else there."""
    for key in keys:
        value = value.get(key) if isinstance(value, dict) else None
    return value if isinstance(value, dict) else {}


def claude(file):
    helper = "subagents" in Path(file).parts  # there, the "user" is another agent
    for number, d in lines(file):
        content = part(d, "message").get("content")
        blocks = [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []
        if d.get("type") == "assistant":
            for b in blocks:
                if b.get("type") == "tool_use":
                    yield number, "call", (b.get("name", ""), b.get("input"))
        elif d.get("type") == "user":
            for b in blocks:
                if b.get("type") == "tool_result" and b.get("is_error"):
                    yield number, "error", flat(b.get("content"))
            human = part(d, "origin").get("kind", "human") == "human"
            if human and not helper and not (d.get("isMeta") or d.get("isSidechain") or d.get("isCompactSummary")):
                for text in texts(content):
                    yield number, "user", text


def codex(file):
    helper = False
    for number, d in lines(file):
        p = d.get("payload") if isinstance(d.get("payload"), dict) else {}
        kind = p.get("type", "")
        if d.get("type") == "session_meta":
            helper = p.get("thread_source", "user") != "user"
        elif d.get("type") != "response_item":
            continue
        elif kind == "message" and p.get("role") == "user" and not helper:
            for text in texts(p.get("content")):
                yield number, "user", text
        elif kind in ("function_call", "custom_tool_call"):
            yield number, "call", (p.get("name", ""), p.get("arguments") or p.get("input"))
        elif kind.endswith("_call_output"):
            text = flat(p.get("output"))
            if "blocked by PreToolUse hook" in text or FAILED.search(text[:300]) or re.match(r"[\w ]+ failed:", text):
                yield number, "error", text


def copilot(file):
    for number, d in lines(file):
        p = d.get("data") if isinstance(d.get("data"), dict) else {}
        if d.get("type") == "user.message":
            yield number, "user", str(p.get("content") or "")
        elif d.get("type") == "tool.execution_start":
            yield number, "call", (p.get("toolName", ""), p.get("arguments"))
        elif d.get("type") == "tool.execution_complete":
            text = flat(p.get("error") if p.get("success") is False else part(p, "result").get("content"))
            if p.get("success") is False or FAILED.search(text[-120:]):
                yield number, "error", text


def gemini(file):
    done = set()
    for number, d in lines(file):
        if d.get("type") == "user":
            for text in texts(d.get("content")):
                yield number, "user", text
        for tool in d.get("toolCalls") if isinstance(d.get("toolCalls"), list) else []:  # written again at each change of status
            tool = tool if isinstance(tool, dict) else {}
            if tool.get("status") not in ("success", "error", "cancelled") or tool.get("id") in done:
                continue
            done.add(tool.get("id"))
            yield number, "call", (tool.get("name", ""), tool.get("args"))
            if tool["status"] == "error":
                yield number, "error", flat(tool.get("resultDisplay")) or flat(tool.get("result"))


def first(file, *keys):
    """The first value under these nested keys near the top of a log."""
    for number, d in lines(file):
        for key in keys:
            d = d.get(key) if isinstance(d, dict) else None
        if isinstance(d, str) or number > 40:
            return d if isinstance(d, str) else ""
    return ""


def stores():
    """Coding agent -> (how to read it, its log files, the folder each file belongs to)."""
    home, env = Path.home(), os.environ.get
    chats = Path(env("GEMINI_CLI_HOME") or home) / ".gemini/tmp"

    def of_gemini(file):
        note = file.parent.parent / ".project_root"
        return note.read_text(encoding="utf-8", errors="replace").strip() if note.is_file() else ""
    return {
        "Claude Code": (claude, Path(env("CLAUDE_CONFIG_DIR") or home / ".claude") / "projects", "**/*.jsonl", lambda f: first(f, "cwd")),
        "Codex": (codex, Path(env("CODEX_HOME") or home / ".codex") / "sessions", "**/rollout-*.jsonl", lambda f: first(f, "payload", "cwd")),
        "Copilot CLI": (copilot, Path(env("COPILOT_HOME") or home / ".copilot") / "session-state", "*/events.jsonl",
                        lambda f: first(f, "data", "context", "cwd")),
        "Gemini CLI": (gemini, chats, "*/chats/*.jsonl", of_gemini)}


def recent(root, last):
    """The newest logs that belong to this project, as (coding agent, reader, file)."""
    root, found = os.path.realpath(root), []
    for agent, (reader, folder, pattern, place) in stores().items():
        if not folder.is_dir():
            continue
        near = re.sub(r"[^A-Za-z0-9]", "-", root) if reader is claude else None
        for file in (f for f in folder.glob(pattern) if f.is_file()):
            if near and not file.relative_to(folder).parts[0].startswith(near):
                continue  # Claude Code names its folders after the project, which saves opening the others
            found.append((file.stat().st_mtime, agent, reader, file, place))
    out = []
    for _, agent, reader, file, place in sorted(found, key=lambda f: -f[0]):
        cwd = place(file)
        if cwd and (os.path.realpath(cwd) + os.sep).startswith(root + os.sep):
            out.append((agent, reader, file))
            if len(out) == last:
                break
    return out


def starts(kind, value, names):
    """Does this event show that one of these components was put to work?"""
    if kind == "error":
        return any(set(m) & names for m in LOCKED.findall(value))
    if kind == "user":
        found = re.findall(r"<command-name>/?(?:[\w-]+:)?([\w-]+)|<name>([\w-]+)</name>|(?:^|\s)[$/@]([\w-]+)", value[:2000])
        return any(set(m) & names for m in found)
    tool, given = value
    tool, given = str(tool or ""), flat(given)
    if tool.lower() in STARTERS and any(line.strip().split(":")[-1] in names for line in given.splitlines()):
        return True
    return any("/%s/SKILL.md" % n in given or "/%s.md" % n in given and "agents" in given for n in names)


def without(text, tag):
    """The text outside this tag. One that is never closed was typed by a person, so it stays."""
    out, at = [], 0
    while True:
        start = text.find("<" + tag, at)
        end = text.find("</" + tag, start) if start >= 0 else -1
        end = text.find(">", end) if end >= 0 else -1
        if end < 0:
            return "".join(out) + text[at:].replace("</%s>" % tag, "")
        out.append(text[at:start])
        at = end + 1


def typed(text):
    """A person's own words, or nothing when the coding agent wrote this message itself."""
    for tag in ("system-reminder", "pasted_content"):
        text = without(text, tag)
    text = text.strip()
    said = re.search(r"<command-args>(.*?)</command-args>", text, re.S)
    if said:
        return said.group(1).strip()
    return "" if text.startswith(("<", "# AGENTS.md", "[Request interrupted")) else text


def readable(reader, file):
    """The events of a log. One that breaks off or has an unknown shape gives what could be read."""
    try:
        yield from reader(file)
    except (OSError, AttributeError, TypeError, RecursionError):
        yield 0, "error", "this log could not be read to the end"


def friction(root, names, everywhere=False, last=20):
    """Return (sessions read, sessions that used it, rows). A row is [kind, text, count, "file:line"]."""
    names, rows, used = set(names), {}, 0
    files = recent(root, last)
    for agent, reader, file in files:
        on, opened = everywhere, False
        for number, kind, value in readable(reader, file):
            begins = starts(kind, value, names)
            if begins or everywhere:
                used += not opened
                on = opened = True
            if not on or kind == "call":
                continue
            if kind == "user":
                text = typed(value)
                if not text or begins:
                    continue  # the request that started it is not a comment on its work
                label = "SAID"
            else:
                text, label = value, "BLOCKED" if LOCKED.search(value) else "ERROR"
            text = clean(text)
            key = (label, re.sub(r"\d+", "#", text[:120]).lower())
            row = rows.setdefault(key, [label, text, 0, "%s:%d" % (file, number)])
            row[2] += 1
    order = {"BLOCKED": 0, "SAID": 1, "ERROR": 2}
    return len(files), used, sorted(rows.values(), key=lambda r: (order[r[0]], -r[2]))
