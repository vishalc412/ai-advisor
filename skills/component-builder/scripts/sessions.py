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
SECRETS = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*|\b(?:sk|pk|rk|ghp|gho|ghs|github_pat|glpat|xox[abprs]|npm|hf)[-_][\w-]{10,}|\bAKIA[0-9A-Z]{12,}"
    r"|\beyJ[\w-]{8,}\.[\w.-]+|(?<=://)[^\s/@:]+:[^\s/@]+(?=@)|\b[\w.+-]+@[\w-]+\.[\w.]+"
    r"|(?i:(?<=password)|(?<=passwd)|(?<=secret)|(?<=token)|(?<=api_key)|(?<=apikey)|(?<=api-key)|(?<=_key)|(?<=bearer))"
    r"[\"']?\s*[:= ]\s*[\"']?[^\s\"',;]{6,}", re.S)


def clean(text, size=220):
    """One short line without the secrets it can recognise. It cannot recognise all of them."""
    text = re.sub(r"\s+", " ", SECRETS.sub(" (hidden)", str(text))).strip()
    return text if len(text) <= size else text[:size].rstrip() + "…"


def lines(file):
    with open(file, encoding="utf-8", errors="replace") as handle:
        for number, line in enumerate(handle, 1):
            try:
                data = json.loads(line)
            except ValueError:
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
    return [b["text"] for b in content or [] if isinstance(b, dict) and isinstance(b.get("text"), str)]


def claude(file):
    helper = "subagents" in Path(file).parts  # there, the "user" is another agent
    for number, d in lines(file):
        content = (d.get("message") or {}).get("content")
        blocks = content if isinstance(content, list) else []
        if d.get("type") == "assistant":
            for b in blocks:
                if b.get("type") == "tool_use":
                    yield number, "call", (b.get("name", ""), b.get("input"))
        elif d.get("type") == "user":
            for b in blocks:
                if b.get("type") == "tool_result" and b.get("is_error"):
                    yield number, "error", flat(b.get("content"))
            human = (d.get("origin") or {}).get("kind", "human") == "human"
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
            text = flat((p.get("error") or {}) if p.get("success") is False else (p.get("result") or {}).get("content"))
            if p.get("success") is False or FAILED.search(text[-120:]):
                yield number, "error", text


def gemini(file):
    done = set()
    for number, d in lines(file):
        if d.get("type") == "user":
            for text in texts(d.get("content")):
                yield number, "user", text
        for tool in d.get("toolCalls") or []:  # the same call is written again each time its status changes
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
        return note.read_text(encoding="utf-8").strip() if note.is_file() else ""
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
        for file in folder.glob(pattern):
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
    given = flat(given)
    if tool.lower() in STARTERS and any(line.strip().split(":")[-1] in names for line in given.splitlines()):
        return True
    return any("/%s/SKILL.md" % n in given or "/%s.md" % n in given and "agents" in given for n in names)


def typed(text):
    """A person's own words, or nothing when the coding agent wrote this message itself."""
    text = re.sub(r"<(system-reminder|pasted_content)\b.*?</\1[^>]*>", "", text, flags=re.S).strip()
    said = re.search(r"<command-args>(.*?)</command-args>", text, re.S)
    if said:
        return said.group(1).strip()
    return "" if text.startswith(("<", "# AGENTS.md", "[Request interrupted")) else text


def friction(root, names, everywhere=False, last=20):
    """Return (sessions read, sessions that used it, rows). A row is [kind, text, count, "file:line"]."""
    names, rows, used = set(names), {}, 0
    files = recent(root, last)
    for agent, reader, file in files:
        on, opened = everywhere, False
        for number, kind, value in reader(file):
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
