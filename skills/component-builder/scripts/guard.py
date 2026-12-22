#!/usr/bin/env python3
"""Blocks what this project agreed an AI agent must never do. Written by Crib AI Component Builder.

The coding agent runs it before each tool call. Exit code 2 blocks the call, 0 lets it through.
To change a lock, change it in Crib and build again. To switch it off, remove its entry from the hook settings.
"""
import fnmatch
import glob
import json
import os
import re
import shlex
import sys
from pathlib import Path

NAME = ""
RULES = []
SHELLS = {"bash", "powershell", "run_shell_command", "shell", "execute", "exec_command", "local_shell"}
READERS = {"read", "read_file", "view", "read_many_files", "notebookread"}
SEARCHERS = {"grep", "grep_search", "search", "rg", "search_file_content"}
LISTERS = {"glob", "ls", "list_directory"}
WRITERS = {"edit", "write", "notebookedit", "multiedit", "replace", "write_file", "create", "apply_patch"}
QUIET = {"websearch", "webfetch", "web_search", "web_fetch", "google_web_search", "todowrite", "askuserquestion", "skill"}
PATH_KEYS = ("file_path", "filePath", "path", "notebook_path", "dir_path", "absolute_path", "paths", "include")
UNKNOWN = "[!/]*"  # stands for text only the shell will know, such as an unset variable
CODE = re.compile(r"(?:python|pypy|node|deno|bun|perl|ruby|php|osascript|awk|gawk|sed)[\d.]*$")
COPIES = {"cp", "scp", "rsync", "install", "ditto"}
SAFE = {"cat", "ls", "head", "tail", "less", "more", "wc", "diff", "grep", "egrep", "fgrep", "rg", "ag", "stat", "file", "echo",
        "printf", "cd", "pwd", "test", "[", "tree", "cut", "sort", "uniq", "jq", "md5sum", "sha256sum", "cmp", "which", "true", "nl", "tac", "od",
        "xxd", "hexdump", "strings", "du", "df", "readlink", "realpath", "dirname", "basename", "column", "lsattr", "getfacl",
        "shasum", "sha1sum", "comm", "paste", "fold", "bat", "zcat"}
SAFE_GIT = {"log", "diff", "show", "status", "blame", "grep", "ls-files", "add", "commit"}
SWEEPING = {"rm", "mv", "rmdir", "unlink", "shred", "chmod", "chown", "rsync", "truncate", "trash"}
SWEEPING_GIT = {"checkout", "restore", "clean", "rm", "mv", "reset"}
NAMES_ONLY_GIT = {"add", "commit", "tag", "branch", "checkout", "switch", "push", "pull", "fetch", "status", "merge", "rebase"}
NAMES_ONLY = {"ls", "echo", "printf", "cd", "pwd", "test", "[", "tree", "stat", "file", "which", "true", "rm", "touch", "mkdir"}
WRAPPERS = {"sudo", "env", "command", "nohup", "time", "xargs", "exec", "builtin", "nice", "timeout", "stdbuf", "then", "do",
            "else", "if", "while", "until", "!", "{", "}", "coproc", "watch", "doas", "setsid", "ionice", "caffeinate"}
INTERPRETERS = {"sh", "bash", "zsh", "dash", "ksh", "eval", "source", "."}
OPERATOR = re.compile(r"[;&|()<>\n]+")


def parts(path):
    return [p for p in path.replace("\\", "/").lower().split("/") if p not in ("", ".")]


def meets(path, pattern):
    """Could this path name the pattern, or something inside it? Either side may hold wildcards."""
    if not pattern:
        return True
    if pattern[0] == "**":
        return meets(path, pattern[1:]) or bool(path) and meets(path[1:], pattern)
    if not path:
        return False
    if path[0] == "**":
        return meets(path[1:], pattern) or meets(path, pattern[1:])
    if path[0][0] in "*?" and pattern[0][0] == ".":
        return False  # a shell wildcard skips names that start with a dot
    same = fnmatch.fnmatchcase(path[0], pattern[0]) or fnmatch.fnmatchcase(pattern[0], path[0])
    return same and meets(path[1:], pattern[1:])


def holds(path, pattern):
    """Is this path a folder that may contain what the pattern names?"""
    while pattern:
        if pattern[0] == "**" or not path:
            return True
        if not fnmatch.fnmatchcase(pattern[0], path[0]) and not fnmatch.fnmatchcase(path[0], pattern[0]):
            return False
        path, pattern = path[1:], pattern[1:]
    return False


class Call:
    """One tool call, reduced to the paths it touches and the commands it runs."""

    def __init__(self, data, root, host):
        self.host, self.root, self.cwd = host, root, data.get("cwd") or os.getcwd()
        self.tool = str(data.get("tool_name") or data.get("toolName") or "")
        given = data.get("tool_input", data.get("toolArgs", {}))
        if isinstance(given, str):
            try:
                given = json.loads(given)
            except ValueError:
                given = {"command": given}
        self.input = given if isinstance(given, dict) else {"value": given}

    def strings(self, value=None):
        value = self.input if value is None else value
        if isinstance(value, str):
            return [value]
        inner = value.values() if isinstance(value, dict) else value if isinstance(value, list) else []
        return [s for v in inner for s in self.strings(v)]

    def paths(self):
        found = [s for k in PATH_KEYS if k in self.input for s in self.strings(self.input[k])]
        for text in self.strings():
            if "*** Begin Patch" in text:
                found += re.findall(r"^\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+?)\s*$", text, re.M)
        return found

    def spots(self, path, pattern, cwd=None):
        """Yield (path parts, pattern parts) for every folder the pattern may be measured from."""
        path = re.sub(r"^file://", "", path)
        full = os.path.normpath(os.path.join(cwd or self.cwd, os.path.expanduser(path)))
        pattern = os.path.expanduser(pattern)
        for place in {full, os.path.realpath(full)}:
            if pattern.startswith("/"):
                yield parts(place), parts(pattern)
                continue
            roots = {self.root, os.path.realpath(self.root)}
            for folder in (Path(place), *Path(place).parents):  # a worktree or a nested copy has its own root
                if (folder / ".git").exists():
                    roots.add(str(folder))
                    break
            wanted = parts(pattern) if "/" in pattern.strip("/") else ["**"] + parts(pattern)
            for root in roots:
                if place == root or place.startswith(root.rstrip("/") + "/"):
                    yield parts(place[len(root):]), wanted
                elif root.startswith(place.rstrip("/") + "/"):
                    yield [], wanted  # a folder above the project holds everything in it

    def inside(self, path, pattern, cwd=None):
        return any(meets(a, b) for a, b in self.spots(path, pattern, cwd))

    def above(self, path, pattern, cwd=None):
        return any(holds(a, b) for a, b in self.spots(path, pattern, cwd))


def unwrap(text):
    """Split off documents fed to a command, and the commands hidden inside others."""
    inner = []

    def document(match):
        line = text[text.rfind("\n", 0, match.start()) + 1:match.start()] + match.group("rest")
        if re.search(r"\b(?:ba|z|da|k)?sh\b", line):
            inner.append(match.group("body"))
        return " " + match.group("rest")

    text = re.sub(r"<<-?\s*(?P<q>['\"]?)(?P<end>\w+)(?P=q)(?P<rest>[^\n]*)\n(?P<body>.*?)(?:^\s*(?P=end)\s*$|\Z)", document,
                  text, flags=re.S | re.M)
    found = True
    while found:
        found = re.search(r"[$<>]\(([^()]*)\)|`([^`]*)`", text)
        if found:
            inner.append(found.group(1) or found.group(2) or "")
            text = text[:found.start()] + UNKNOWN + text[found.end():]
    return text, inner


def commands(text, cwd, depth=0):
    """Yield (words, files written, files read, folder) for every simple command in a shell line."""
    text, inner = unwrap(text.replace("\\\n", " "))
    lexer = shlex.shlex(text, posix=True, punctuation_chars=";&|()<>\n")
    lexer.whitespace, lexer.whitespace_split, lexer.commenters = " \t\r", True, ""
    values, words, written, taken, pending, before, piped = {}, [], [], [], "", [], False

    def assign(word):
        if re.match(r"\w+=", word):
            key, value = word.split("=", 1)
            values[key] = value

    for token in [*lexer, "\n"]:
        if OPERATOR.fullmatch(token):
            if "<" in token or ">" in token:
                pending = token
                if words and words[-1].isdigit():
                    words.pop()
                continue
            pending, fed, also = "", False, False
            while words and (words[0] in WRAPPERS or re.match(r"\w+=", words[0]) or
                             re.fullmatch(r"\d+(?:\.\d+)?[smhd]?|-\S*", words[0])):
                assign(words[0])
                fed, also = fed or words[0] == "xargs", words[0].startswith("-")
                words.pop(0)
            if words and words[0] in ("export", "declare", "local", "readonly", "typeset"):
                for word in words[1:]:
                    assign(word)
            if fed and piped:
                words += found_by(before)
            if words or written or taken:
                yield words, written, taken, cwd
            if also and len(words) > 1:  # "sudo -u someone git push": the first word may belong to the option
                yield words[1:], written, taken, cwd
            if before and before[0] in ("echo", "printf") and piped and words and words[0] in INTERPRETERS:
                inner.append(" ".join(before[1:]))
            if words and words[0] in ("echo", "printf") and any(t.endswith("sh") for t in written):
                inner.append(" ".join(words[1:]))
            if words and words[0] in ("cd", "pushd") and len(words) > 1:
                cwd = os.path.normpath(os.path.join(cwd, os.path.expanduser(words[-1])))
            before, piped = words, token.strip() in ("|", "|&")
            words, written, taken = [], [], []
            continue
        token = re.sub(r"\$\{?(\w+)\}?", lambda m: values.get(m.group(1), os.environ.get(m.group(1), UNKNOWN)), token)
        if pending:
            (written if ">" in pending else words if "<<<" in pending else taken).append(token)
            pending = ""
            continue
        brace = re.search(r"\{([^{}]*,[^{}]*)\}", token)
        words += [token[:brace.start()] + b + token[brace.end():] for b in brace.group(1).split(",")] if brace else [token]
    if depth < 5:
        for piece in inner:
            yield from commands(piece, cwd, depth + 1)


def found_by(words):
    """The files a command such as find or ls hands on."""
    plain = [w for w in words[1:] if not w.startswith("-")]
    if not words or words[0] != "find":
        return plain
    starts, names = [], [re.sub(r"^[*?]", UNKNOWN, b) for a, b in zip(words, words[1:]) if a in ("-name", "-iname", "-path")]
    for word in words[1:]:
        if word.startswith("-"):
            break
        starts.append(word)
    return ["%s/**/%s" % (s, n.lstrip("/")) for s in starts or ["."] for n in names] or starts or ["."]


def every_command(text, cwd, depth=0):
    for words, written, taken, where in commands(text, cwd):
        yield words, written, taken, where
        first = os.path.basename(words[0]) if words else ""
        if depth > 4:
            continue
        if first in INTERPRETERS:
            for word in words[1:]:
                file = Path(where, word)
                if first == "eval" or re.search(r"\s", word):
                    yield from every_command(" ".join(words[1:]) if first == "eval" else word, where, depth + 1)
                elif file.is_file() and file.stat().st_size < 200000:
                    yield from every_command(file.read_text(encoding="utf-8", errors="replace"), where, depth + 1)
        elif first and "/" in words[0] and Path(where, words[0]).is_file() and Path(where, words[0]).stat().st_size < 200000:
            script = Path(where, words[0]).read_text(encoding="utf-8", errors="replace")
            if re.match(r"#!.*\b(?:ba|z|da|k)?sh\b", script):
                yield from every_command(script, where, depth + 1)


def runs(words, wanted):
    """Is this the command the lock names? Options before the subcommand do not hide it."""
    if not words or not fnmatch.fnmatchcase(os.path.basename(words[0]), wanted[0]) and words[0] != UNKNOWN:
        return False
    args, rest = words[1:], [w for w in wanted[1:] if not w.startswith("-")]
    short = {c for a in args if re.fullmatch(r"-[A-Za-z]+", a) for c in a[1:]}
    for option in (w for w in wanted[1:] if w.startswith("-")):
        if not any(a.split("=")[0] == option for a in args) and not (
                re.fullmatch(r"-[A-Za-z]+", option) and set(option[1:]) <= short):
            return False
    after_option = False
    for arg in args:
        if not rest:
            break
        if fnmatch.fnmatchcase(arg, rest[0]) or arg == UNKNOWN:
            rest, after_option = rest[1:], False
        elif arg.startswith("-"):
            after_option = True
        elif after_option:
            after_option = False  # may be the value of the option before it
        else:
            return False
    return not rest


def exists_below(call, folder, pattern, cwd):
    base = os.path.normpath(os.path.join(cwd, os.path.expanduser(folder)))
    wanted = os.path.expanduser(pattern)
    look = wanted if wanted.startswith("/") else os.path.join(
        call.root, wanted if "/" in wanted.strip("/") else "**/" + wanted)
    return any(p == base or p.startswith(base.rstrip("/") + "/") for p in glob.iglob(look, recursive=True))


def named(first, second, words):
    """Every path a command names, without the words that only look like one."""
    if first == "find":
        return found_by(words)
    out = []
    for word in words[1:]:
        bits = {word.split("=", 1)[-1]} if word.startswith("-") and "=" in word else set() if word.startswith("-") else {
            word, word.split("=", 1)[-1]}
        bits |= {b.rsplit("@", 1)[-1] for b in bits} | ({b.rsplit(":", 1)[-1] for b in bits} if first == "git" else set())
        out.append([b for b in bits if b and b != UNKNOWN])
    if (first in ("grep", "egrep", "fgrep", "rg", "ag") or second == "grep") and not {"-e", "-f"} & set(words):
        plain = [i for i, bits in enumerate(out) if bits and not (second and bits == [second])]
        out = [bits for i, bits in enumerate(out) if not plain or i != plain[0]]  # the first one is what it looks for
    return [b for bits in out for b in bits if b != second]


def shell_breaks(call, rule):
    text = next((call.input[k] for k in ("command", "cmd", "script") if k in call.input), "")
    text = " ".join(shlex.quote(t) for t in text) if isinstance(text, list) else str(text)
    text = text.replace("\\", "/") if call.tool.lower() == "powershell" else text
    kind, match = rule["kind"], rule["match"]
    cwd = os.path.join(call.cwd, str(call.input.get("workdir") or call.input.get("dir_path") or ""))
    try:
        found = list(every_command(text, cwd))
    except ValueError:  # unbalanced quotes: fall back to a plain look
        return match.strip("*/").lower() in text.lower()
    for words, written, taken, where in found:
        if kind == "run":
            if runs(words, match.split()):
                return True
            continue
        first = os.path.basename(words[0]) if words else ""
        second = next((w for w in words[1:] if not w.startswith("-")), "") if first == "git" else ""
        paths = named(first, second, words)
        if CODE.match(first):  # a program written on the command line: look at every name in it
            paths += [t for w in words[1:] if re.search(r"[\s('\"]", w) for t in re.findall(r"[\w.~/*-]+", w)]
        if kind == "change":
            if any(call.inside(t, match, where) for t in written):
                return True
            acting = first == "find" and bool({"-delete", "-exec", "-execdir", "-ok"} & set(words))
            edits = CODE.match(first) and first[:3] in ("sed", "awk", "gaw") and not any(w.startswith(("-i", "--in-place")) for w in words)
            if first in SAFE or second in SAFE_GIT or edits or first == "find" and not acting:
                continue
            if first in COPIES and "-t" not in words:
                paths = paths[-1:]  # copying from it is only reading
            if any(call.inside(p, match, where) for p in paths):
                return True
            whole = second == "clean" or second == "reset" and "--hard" in words
            if (first in SWEEPING or second in SWEEPING_GIT or acting) and any(
                    call.above(p, match, where) for p in (paths or ["."] if whole else paths) if "**" not in p):
                return True
            if whole and second == "reset":
                return True
            continue
        if any(call.inside(t, match, where) for t in taken):
            return True
        if first in NAMES_ONLY or second in NAMES_ONLY_GIT:
            continue
        if any(call.inside(p, match, where) for p in paths) and not (first == "find" and "-exec" not in words):
            return True
        deep = first in ("rg", "ag", "tar", "zip") or second == "grep" or first == "find" and "-exec" in words or (
            first in COPIES | {"grep", "egrep"} and any(re.fullmatch(r"-[A-Za-z]*[rRa][A-Za-z]*|--recursive", w) for w in words))
        if deep and any(call.above(p, match, where) and exists_below(call, p, match, where) for p in paths or ["."]):
            return True
    return False


def search_breaks(call, rule):
    """A search over a wider folder is fine unless it would show lines from the locked file."""
    where = next((s for s in call.paths()), ".")
    if call.inside(where, rule["match"]):
        return True
    shows = call.input.get("output_mode", "files" if call.host == "claude" and call.tool == "Grep" else "content") == "content"
    only = call.input.get("glob") or call.input.get("include_pattern")
    if not shows or only and not meets([str(only).lower().split("/")[-1]], parts(rule["match"])[-1:]):
        return False
    return call.above(where, rule["match"]) and exists_below(call, where, rule["match"], call.cwd)


def breaks(call, rule):
    tool, kind = call.tool.lower(), rule["kind"]
    if kind == "tool":
        return fnmatch.fnmatchcase(tool, rule["match"].lower())
    if tool in SHELLS:
        return shell_breaks(call, rule)
    if kind == "run" or tool in QUIET or tool in LISTERS:
        return False
    if tool in SEARCHERS:
        return kind == "read" and search_breaks(call, rule)
    if tool in READERS:
        return kind == "read" and any(call.inside(p, rule["match"]) for p in call.paths())
    if tool in WRITERS:
        return any(call.inside(p, rule["match"]) for p in call.paths())
    return any(call.inside(s, rule["match"]) for s in call.strings() if len(s) < 1000 and "\n" not in s)


def main():
    host = sys.argv[1] if len(sys.argv) > 1 else ""
    here = Path(__file__).resolve()
    root = os.path.normpath(sys.argv[2]) if len(sys.argv) > 2 else str(here.parents[2])
    data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    call = Call(data, root, host)
    caller = str(data.get("agent_type") or "").split(":")[-1]
    own = [{"kind": "change", "match": m, "say": "The files that hold these locks are changed by hand, not by an agent."}
           for m in (".agents/guards", ".claude/settings.json", ".claude/settings.local.json", ".gemini/settings.json",
                     ".codex/hooks.json", ".github/hooks/crib-*", ".cursor/hooks.json")]
    told = host in ("claude", "codex")  # only these say which agent is calling; elsewhere a lock holds for everyone
    bound = {r.get("agent", "") for r in RULES}
    if told and "" not in bound and caller not in bound:
        own = []
    for rule in RULES + own:
        if told and rule.get("agent") and caller != rule["agent"]:
            continue
        if breaks(call, rule):
            hint = {"change": "Reading it is fine, with a plain command such as cat. ", "read": "Its name is fine to use, its content is not. "}
            print("Blocked by a lock this project agreed on (%s): %s %sDo not look for another way to do it. "
                  "Tell the developer what you wanted to do." % (NAME, rule["say"], hint.get(rule["kind"], "")), file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except BaseException as error:  # when in doubt, block
        print("Blocked: the lock %s could not check this call (%s)." % (NAME, type(error).__name__), file=sys.stderr)
        sys.exit(2)
