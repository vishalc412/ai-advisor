#!/usr/bin/env python3
"""Blocks what this project agreed an AI agent must never do. Written by AI Advisor.

The coding agent runs it before each tool call. Exit code 2 blocks the call, 0 lets it through.
To change a lock, change it in AI Advisor and build again. To switch it off, a person runs that build with --unlock.
"""
import faulthandler
import fnmatch
import json
import os
import re
import subprocess
import sys
from pathlib import Path

NAME = ""
RULES = []
SHELLS = {"bash", "powershell", "run_shell_command", "shell", "execute", "exec_command", "local_shell", "unified_exec", "monitor"}
READERS = {"read", "read_file", "view", "read_many_files", "notebookread"}
SEARCHERS = {"grep", "grep_search", "search", "rg", "search_file_content"}
LISTERS = {"glob", "ls", "list_directory"}
WRITERS = {"edit", "write", "notebookedit", "multiedit", "replace", "write_file", "create", "apply_patch", "delete"}
QUIET = {"websearch", "webfetch", "web_search", "web_fetch", "google_web_search", "todowrite", "askuserquestion", "skill"}
PROSE = {"content", "text", "body", "message", "description", "prompt", "title", "query", "old_string", "new_string", "comment"}
NAMES = {"repo", "repository", "owner", "branch", "label", "labels", "assignee", "subagent_type", "agent_type"}  # what these hold is no path
REMOVES = re.compile(r"delete|remove|move|rename|trash|rmdir|unlink")
TWINS = {"--force": "f", "--recursive": "rR", "--delete": "d", "--all": "a", "--yes": "y"}  # the short form most programs have for it
PATH_KEYS = ("file_path", "filePath", "path", "notebook_path", "dir_path", "absolute_path", "paths", "include", "target_file", "target_notebook",
             "relative_workspace_path", "target_directory")
UNKNOWN = "\x06"  # stands for text only the shell will know, such as an unset variable
WILD = re.compile(r"\[[^\]]*\]|[*?\x06]")
CODE = re.compile(r"(?:python|pypy|node|deno|bun|perl|ruby|php|osascript|awk|gawk|mawk)[\d.]*$")
STARTS_OTHERS = re.compile(r"system|popen|subprocess|exec|spawn|child_process|Open3|shell|passthru|readpipe|getoutput|pexpect|invoke|"
                           r"Deno\.Command|\$`", re.I)
# A Python program that uses nothing but these cannot start another program, so a sentence in it is only text
PLAIN_IMPORTS = {"re", "json", "sys", "pathlib", "io", "csv", "textwrap", "datetime", "collections", "string", "math", "itertools"}
DESTROYS = re.compile(r"rmtree|remove|unlink|rename|move|delete|rmdir|rmSync|\brm\b|rm_r|truncate|FileUtils|copytree", re.I)
COPIES = {"cp", "scp", "rsync", "install", "ditto", "ln", "mv"}
SAFE = {"cat", "ls", "head", "tail", "less", "more", "wc", "diff", "grep", "egrep", "fgrep", "rg", "ag", "stat", "file", "echo",
        "printf", "cd", "pwd", "test", "[", "[[", "tree", "cut", "sort", "uniq", "jq", "cmp", "which", "true", "nl", "tac", "od",
        "xxd", "hexdump", "strings", "du", "df", "readlink", "realpath", "dirname", "basename", "column", "lsattr", "getfacl",
        "comm", "paste", "fold", "bat", "zcat", "md5", "md5sum", "shasum", "sha1sum", "sha256sum", "sha512sum", "cksum",
        "base64", "psql", "read", "export", "curl"}
SAFE_GIT = {"log", "diff", "show", "status", "blame", "grep", "ls-files", "ls-tree", "add", "commit", "check-ignore", "cat-file"}
SWEEPING = {"rm", "rmdir", "unlink", "shred", "chmod", "chown", "truncate", "trash"}
SWEEPING_GIT = {"checkout", "restore", "clean", "rm", "mv", "reset"}
NAMES_ONLY_GIT = {"add", "commit", "tag", "branch", "checkout", "switch", "push", "pull", "fetch", "status", "merge", "rebase", "rm",
                  "check-ignore", "ls-files", "ls-tree", "clean", "reset", "restore", "rev-parse", "config", "remote", "init"}
NAMES_ONLY = {"ls", "echo", "printf", "cd", "pwd", "test", "[", "[[", "tree", "stat", "file", "which", "true", "rm", "touch", "mkdir",
              "rmdir", "unlink", "chmod", "chown", "du", "df", "readlink", "realpath", "dirname", "basename", "lsattr", "getfacl", "read"}
WRAPPERS = {"sudo": "ugChprtTURD", "env": "uC", "xargs": "ILnPsdEa", "nice": "n", "timeout": "sk", "stdbuf": "", "watch": "n",
            "time": "fo", "ionice": "cnp", "doas": "uC", "exec": "a", "caffeinate": "tw", "command": "", "nohup": "", "builtin": "",
            "setsid": "", "coproc": "", "then": "", "do": "", "else": "", "elif": "", "if": "", "while": "", "until": "", "!": "", "{": "", "}": ""}
LONG_VALUES = {"--user", "--group", "--chdir", "--signal", "--kill-after", "--interval", "--max-args", "--max-procs", "--adjustment",
               "--unset", "--delimiter", "--arg-file", "--host", "--prompt"}
LAUNCHERS = {"uv": ("run",), "npm": ("exec", "x"), "pnpm": ("exec", "dlx"), "yarn": ("exec", "dlx"), "bun": ("x",), "poetry": ("run",), "pipenv": ("run",)}
ALONE = {"--", "-y", "--yes", "-q", "--quiet", "--silent", "--no-install", "--no-sync", "--frozen", "--locked", "--isolated", "-n", "-x", "-s", "-e"}
STARTERS = {"taskset", "ssh-agent", "unshare", "chronic", "strace", "ltrace", "dbus-run-session", "setpriv", "numactl", "chrt", "runuser", "gosu",
            "unbuffer", "rlwrap", "busybox", "pkexec", "systemd-run", "fakeroot", "xvfb-run", "hyperfine", "entr", "prlimit", "faketime", "dotenv"}
RUNS_OTHERS = {"bundle", "mise", "direnv", "rye", "hatch", "pdm", "conda", "asdf", "rbenv", "pyenv", "rtx", "nix", "op", "doppler", "infisical",
               "aws-vault", "volta", "devbox", "opam", "cargo"}
FIND_RUNS = {"-exec", "-execdir", "-ok", "-okdir"}
NAMES_THINGS = {  # programs whose words are scripts, targets, services and packages
    "npm", "npx", "yarn", "pnpm", "bun", "bunx", "uv", "uvx", "poetry", "pipenv", "pip", "pip3", "cargo", "go", "make", "gradle", "gradlew", "mvn", "mvnw",
    "turbo", "nx", "docker", "docker-compose", "podman", "kubectl", "helm", "vault", "heroku", "systemctl", "service", "brew", "gh", "glab", "ssh"}
REFS_GIT = {"branch", "tag", "push", "fetch", "switch", "merge", "rebase", "pull", "cherry-pick", "revert"}  # their plain words are not files
WRITES_TO = {  # command -> (options that name a file it writes, options that take a value)
    "curl": ("ocD", "AbcCdDeEFhHKmoPQrtTuUwxXyYz"), "wget": ("Ooa", "OoaPeitTwQDARIUlB"), "sort": ("o", "ktSTo"), "tree": ("o", "LPIHTo"),
    "psql": ("oL", "cdfFhLopPRTUv"), "less": ("oO", "bhjkoOpPtTxyz")}
FILE_TOOLS = SAFE | SWEEPING | COPIES | WRITES_TO.keys() | {  # for others, a single word such as db or build is a subcommand or a server
    "touch", "mkdir", "tar", "zip", "unzip", "gzip", "bzip2", "xz", "7z", "dd", "split", "sed", "awk", "gawk", "perl", "ruby", "find", "tee", "patch",
    "vi", "vim", "nvim", "nano", "ed", "ex", "emacs", "code", "black", "ruff", "isort", "autopep8", "yapf", "prettier", "eslint", "biome", "gofmt",
    "rustfmt", "clang-format", "sqlfluff", "gsed", "srm", "ack", "fd", "rimraf", "chgrp", "trash-put", "gio", "gpg", "zstd", "cpio", "pax", "dos2unix",
    "mogrify", "setfacl", "chattr", "sqlite3", "git"}
SED_PLACE = r"(?:\d+|\$|/(?:[^/\\]|\\.)*/[IM]*)"
SED_WRITES = re.compile(r"(?:^|[;\n{}])\s*(?:%s(?:\s*,\s*%s)?\s*!?)?\s*(s([^\w\s\\])(?:(?!\2)[^\\]|\\.)*\2(?:(?!\2)[^\\]|\\.)*\2[a-vxzA-Z0-9]*)?\s*[wW]\s+([^\n;}]+)"
                        % (SED_PLACE, SED_PLACE), re.S)
DECODERS = {"base64", "xxd", "openssl", "rev", "tr", "gunzip", "zcat", "gzip"}
INTERPRETERS = {"sh", "bash", "zsh", "dash", "ksh", "eval", "source", "."}
DOCUMENT = re.compile(r"<<(-?)[ \t]*((?:'[^']*'|\"[^\"]*\"|\\.|[^\s;|&<>()'\"\\])+)")
VARIABLE = re.compile(r"\$(?:\{[!#]?(\w+|[@*#?!$-])([^}]*)\}|([A-Za-z_]\w*|\d|[@*#?!$-]))")
SPLIT = re.compile(r"&>>?|<<<|>>|>\||>&|<&|<>|[<>]|[;&|()]+")


OWN_GIT = SAFE_GIT | SWEEPING_GIT | NAMES_ONLY_GIT | {"stash", "apply", "am", "clone", "cherry-pick", "revert", "worktree", "submodule",
                                                      "describe", "archive", "bisect", "notes", "gc", "send-pack", "format-patch"}  # git ignores an alias for these


class Unclear(Exception):
    """The command cannot be read, so nobody can say what it would do."""


def parts(path):
    return [p for p in path.replace("\\", "/").lower().split("/") if p not in ("", ".")]


def like(name, pattern):
    try:
        return fnmatch.fnmatchcase(name, pattern)
    except re.error:  # older versions of Python fail on brackets that are not a wildcard, such as [::-1]
        return name == pattern


def meets(path, pattern):
    """Is this path what the lock names, or something inside it?"""
    if not pattern:
        return True
    if pattern[0] == "**":
        return any(meets(path[i:], pattern[1:]) for i in range(len(path) + 1))
    return bool(path) and (path[0] == pattern[0] or like(path[0], pattern[0])) and meets(path[1:], pattern[1:])


def picks(words, found, deep):
    """Would a path from a command, wildcards included, reach this existing file?"""
    if not words:
        return deep or not found
    if words[0] == "**":
        return any(picks(words[1:], found[i:], deep) for i in range(len(found) + 1))
    if not found or words[0][0] in "*?" and found[0][0] == ".":  # a shell wildcard skips names that start with a dot
        return False
    return (words[0] == found[0] or like(found[0], words[0].replace(UNKNOWN, "*"))) and picks(words[1:], found[1:], deep)


def touched(patch):
    """The files in a patch of the *** Begin Patch kind."""
    return re.findall(r"^\s*\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+?)\s*$", patch, re.M)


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
        self.links, self.homes, self.seen, self.line, self.aliases, self.borrows = {}, {}, {}, None, {}, False
        self.lists, self.found, self.reals = {}, {}, {}

    def strings(self, *given, skip=()):
        value = given[0] if given else self.input
        if isinstance(value, str):
            return [value]
        inner = [v for k, v in value.items() if k.lower() not in skip] if isinstance(value, dict) else value if isinstance(value, list) else []
        return [s for v in inner for s in self.strings(v, skip=skip)]

    def paths(self):
        found = [s for k in PATH_KEYS if k in self.input for s in self.strings(self.input[k])]
        for text in self.strings():
            if "*** Begin Patch" in text:
                found += touched(text)
        # A coding agent may rename its fields; then every short text counts as a path
        return found or [s for s in self.strings(skip=PROSE) if len(s) < 1000 and "\n" not in s]

    def full(self, path, cwd):
        path = os.path.normpath(os.path.join(cwd or self.cwd, os.path.expanduser(re.sub(r"^file://", "", path))))
        for link, target in self.links.items():  # links made earlier in the same command
            if path == link or path.startswith(link + "/"):
                path = target + path[len(link):]
        return path

    def real(self, path):
        """The path with its links followed. It remembers folders: a long list of files means the same lookups again and again."""
        if path not in self.reals:
            up, name = os.path.split(path)
            if not name or not os.path.isabs(path) or os.path.normpath(path) != path or path.count("/") > 100:
                self.reals[path] = os.path.realpath(path)
            else:
                here = os.path.join(self.real(up), name)
                self.reals[path] = os.path.realpath(here) if os.path.islink(here) else here
        return self.reals[path]

    def home(self, folder):
        """The top of the git checkout around a folder. A worktree or a nested copy has its own."""
        if folder not in self.homes:
            up = os.path.dirname(folder)
            git = os.path.join(folder, ".git")  # a file in a worktree; an empty folder is no checkout, and git skips it too
            real = os.path.isfile(git) or os.path.lexists(os.path.join(git, "HEAD"))
            self.homes[folder] = folder if real else None if up == folder else self.home(up)
        return self.homes[folder]

    def inside(self, path, pattern, cwd=None):
        """Is this one path, taken literally, covered by the lock?"""
        full, pattern = self.full(path, cwd), os.path.expanduser(pattern)
        for place in {full, self.real(full)}:
            raw = place
            place = WILD.sub("\0", place)
            if pattern.startswith("/"):
                if meets(parts(raw), parts(pattern)) or meets(parts(place), parts(pattern)):
                    return True
                continue
            wanted = parts(pattern) if "/" in pattern.strip("/") else ["**"] + parts(pattern)
            for root in {self.root, self.real(self.root), self.home(os.path.dirname(raw)) or self.root}:
                if raw == root or raw.startswith(root.rstrip("/") + "/"):
                    if any(meets(parts(p[len(root):]), wanted) for p in (raw, place) if p.startswith(root)):
                        return True
        return False

    def present(self, pattern):
        """What the lock covers and really exists, as full paths."""
        if pattern not in self.seen:
            found, wide = [], "/" not in pattern.strip("/")
            for root in {self.real(self.root), self.real(self.home(self.real(self.cwd)) or self.root)}:
                top, wanted = root, os.path.expanduser(pattern)
                if wanted.startswith("/"):
                    top = "/"
                wanted = (["**"] if wide else []) + [p for p in wanted.split("/") if p not in ("", ".")]
                while wanted and not WILD.search(wanted[0]):
                    top, wanted = os.path.join(top, wanted[0]), wanted[1:]
                if not os.path.lexists(top):
                    continue
                wanted = [w.lower() for w in wanted]
                if not wanted or wanted == ["**"]:
                    found.append(top)
                for folder, folders, files in os.walk(top):
                    if wide:
                        folders[:] = [f for f in folders if f not in (".git", "node_modules", ".venv")]
                    rest = parts(folder[len(top):])
                    if len(wanted) == 2 and wanted[0] == "**":  # the same answer as below, and much faster in a large project
                        every = meets(rest, wanted)
                        found += [os.path.join(folder, n) for n in folders + files if every or meets([n.lower()], wanted[1:])]
                        continue
                    found += [os.path.join(folder, n) for n in folders + files if meets(rest + [n.lower()], wanted)]
            self.seen[pattern] = found
        return self.seen[pattern]

    def reaches(self, path, pattern, cwd=None, deep=False, keep=None):
        """Would this path of a command, wildcards and folders included, reach a file the lock covers?"""
        if self.inside(path, pattern, cwd):
            return True
        if not deep and not WILD.search(path):
            return False
        if path.startswith(UNKNOWN) and not re.sub(r"[*?/.\x06]", "", path):
            return False  # nothing is known about it
        target = parts(self.real(self.full(path, cwd)))
        if pattern not in self.found:
            self.found[pattern] = set()
            for file in self.present(pattern):
                words = tuple(parts(file))
                while words and words not in self.found[pattern]:
                    self.found[pattern].add(words)
                    words = words[:-1]
        if not any(WILD.search(w) for w in target) and tuple(target) not in self.found[pattern]:
            return False
        return any(picks(target, parts(f), deep) and (keep is None or keep(f)) for f in self.present(pattern))

    def listed(self, top, *options):
        """The files git lists in a folder, and the folders they are in. None when git cannot say."""
        if (top, options) not in self.lists:
            try:
                done = subprocess.run(["git", "-C", top, "ls-files", "-z", *options], capture_output=True, timeout=5)
            except OSError:  # no git here
                done = None
            names = None
            if done and done.returncode == 0:
                names = set()
                for name in done.stdout.decode("utf-8", "surrogateescape").split("\0"):
                    while name and name not in names:
                        names.add(name)
                        name = os.path.dirname(name)
            self.lists[top, options] = names
        return self.lists[top, options]

    def tracked(self, path, nested=False):
        """Is it in git? With nested, in the repository right around it, such as a submodule."""
        top = nested and self.home(os.path.dirname(path)) or self.root
        names = self.listed(top)
        return names is None or os.path.relpath(path, self.real(top)) in names

    def ignored(self, path):
        names = self.listed(self.root, "--others", "--ignored", "--exclude-standard")
        return names is not None and os.path.relpath(path, self.real(self.root)) in names

    def alias(self, name, cwd):
        """What git runs for a word that is no command of its own."""
        if name.lower() in self.aliases or name in OWN_GIT or not re.fullmatch(r"[\w-]+", name):
            return self.aliases.get(name.lower(), "")
        for folder in (cwd, self.root):
            try:
                done = subprocess.run(["git", "-C", folder, "config", "--get", "alias." + name], capture_output=True, text=True, timeout=5)
            except OSError:
                return ""
            if done.stdout.strip():
                return done.stdout.strip()
        return ""

    def shell_text(self):
        """The command line in this call, if there is one."""
        name, given = self.tool.lower(), self.input
        text = next((given[k] for k in ("command", "cmd", "script") if isinstance(given.get(k), (str, list)) and given[k]), None)
        if text is None and re.search(r"process|stdin|terminal|shell|exec|repl|bash|command|tmux|send_", name):
            text = next((given[k] for k in ("input", "chars", "keys", "code", "value") if isinstance(given.get(k), str)), None)
            text = text and re.sub(r"(?i)\{(?:enter|return)\}", "\n", text)
        args = given.get("args")
        if isinstance(args, list) and name not in SHELLS:
            text = (text if isinstance(text, list) else [text] if text else []) + args
        if isinstance(text, list):
            words = [str(t) for t in text]
            text = " ".join("'%s'" % w.replace("'", "'\\''") if n or re.search(r"[^\w ./-]", w) else w for n, w in enumerate(words))
        return text

    def commands(self):
        if self.line is None:
            text = self.shell_text() or ""
            if len(text) > 200000:
                raise Unclear("it is too long to check; put it in a file with your editing tool, or split it")
            where = os.path.join(self.cwd, str(self.input.get("workdir") or self.input.get("working_directory") or self.input.get("dir_path") or self.input.get("directory") or self.input.get("cwd") or ""))
            shell = Shell(self)
            shell.run(text.replace("\\", "/") if self.tool.lower() == "powershell" else text, where)
            self.line = shell.done
        return self.line


def closing(text, i):
    """The place of the bracket that closes a $( opened just before i."""
    depth, quote = 1, False
    while i < len(text):
        c = text[i]
        if c == "\\":
            i += 1
        elif c == '"':
            quote = not quote
        elif quote:
            if text.startswith("$(", i):
                i = closing(text, i + 2)
        elif c == "'":
            i = text.find("'", i + 1)
            if i < 0:
                break
        elif c == "#" and text[i - 1] in " \t\n;(":
            i = text.find("\n", i)
            if i < 0:
                break
        elif text.startswith("<<", i) and not text.startswith("<<<", i) and DOCUMENT.match(text, i):
            mark = re.sub(r"['\"\\]", "", DOCUMENT.match(text, i).group(2))
            end = re.compile(r"\n[ \t]*%s[ \t]*(?=\n|\)|$)" % re.escape(mark)).search(text, i)
            if not end:
                break
            i = end.end() - 1
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if not depth:
                return i
        i += 1
    raise Unclear("a bracket or quote in it is never closed")


def tokens(text):
    """Split a shell line the way a shell does. Returns the tokens and the commands hidden inside others.

    Inside a word, \x01name\x02 is a bare variable, \x05name\x02 a quoted one, and \x03n\x02 the output of hidden command n.
    """
    text = re.sub("[\0-\6]", "?", text)
    out, inner, waiting, word, quote, i = [], [], [], None, False, 0

    def finish():
        nonlocal word
        if word is not None:
            out.append(["word", word])
        word = None

    while i < len(text):
        c, two = text[i], text[i:i + 2]
        if c == "\\":
            if two != "\\\n":
                word = (word or "") + ("\\" if quote and two[1:] not in '$`"\\' else "") + two[1:]
            i += 2
        elif c == '"' or two == '$"' and not quote:
            word, quote, i = word or "", not quote, i + (1 if c == '"' else 2)
        elif c == "'" and not quote:
            end = text.find("'", i + 1)
            if end < 0:
                raise Unclear("a quote in it is never closed")
            word, i = (word or "") + text[i + 1:end], end + 1
        elif two == "$'" and not quote:
            found = re.compile(r"((?:[^'\\]|\\.)*)'", re.S).match(text, i + 2)
            if not found:
                raise Unclear("a quote in it is never closed")
            word = (word or "") + re.sub(r"\\(x[0-9a-fA-F]{1,2}|[0-7]{1,3}|.)", lambda m: chr(int(m[1][1:], 16)) if m[1][0] == "x" and m[1][1:]
                                         else chr(int(m[1], 8) % 256) if m[1].isdigit() else {"n": "\n", "t": "\t"}.get(m[1], m[1]), found[1])
            i = found.end()
        elif two == "$(" or two in ("<(", ">(") and not quote:
            end = closing(text, i + 2)
            word = (word or "") + "\3%d\2" % len(inner)
            inner.append(text[i + 2:end])
            i = end + 1
        elif c == "`":
            found = re.compile(r"((?:[^`\\]|\\.)*)`", re.S).match(text, i + 1)
            if not found:
                raise Unclear("a quote in it is never closed")
            word = (word or "") + "\3%d\2" % len(inner)
            inner.append(found[1].replace("\\`", "`"))
            i = found.end()
        elif c == "$" and VARIABLE.match(text, i):
            found = VARIABLE.match(text, i)
            fallback = re.match(r":?[-=](.*)", found[2] or "", re.S)
            inner += [a or b for a, b in re.findall(r"\$\(([^()]*)\)|`([^`]*)`", found[2] or "")]
            word = (word or "") + ("\5" if quote else "\1") + (found[1] or found[3]) + ("=" + fallback[1] if fallback else "") + "\2"
            i = found.end()
        elif quote:
            word, i = (word or "") + c, i + 1
        elif c in " \t\r":
            finish()
            i += 1
        elif c == "#" and word is None:
            i = text.find("\n", i) if "\n" in text[i:] else len(text)
        elif c == "\n":
            finish()
            out.append(["op", "\n"])
            i += 1
            for mark, plain, token in waiting:
                lines = []
                while i < len(text):
                    end = text.find("\n", i) if "\n" in text[i:] else len(text)
                    line, i = text[i:end], end + 1
                    if line.strip() == mark:
                        break
                    lines.append(line)
                token[1] = "\n".join(lines)
                if plain:
                    inner += [a or b for a, b in re.findall(r"\$\(([^()]*)\)|`([^`]*)`", token[1])]
            waiting = []
        elif two == "<<" and not text.startswith("<<<", i) and DOCUMENT.match(text, i):
            finish()
            found = DOCUMENT.match(text, i)
            out.append(["doc", ""])
            waiting.append((re.sub(r"['\"\\]", "", found[2]), not re.search(r"['\"\\]", found[2]), out[-1]))
            i = found.end()
        elif c in ";&|()<>":
            found = SPLIT.match(text, i)
            if c in "<>" and word and word.isdigit():
                word = None
            finish()
            out.append(["op", found[0]])
            i = found.end()
        else:
            word, i = (word or "") + c, i + 1
    if quote:
        raise Unclear("a quote in it is never closed")
    finish()
    return out + [["op", "\n"]], inner


class Command:
    """One simple command: its words, the files it writes to and reads from, its folder and what is fed to it."""

    def __init__(self, words, written, taken, cwd, fed):
        if words and re.match(r"git-[a-z]", os.path.basename(words[0])):  # git-push is git push
            words = ["git", os.path.basename(words[0])[4:]] + words[1:]
        self.words, self.written, self.taken, self.cwd, self.fed = words, written, taken, cwd, fed
        self.first = os.path.basename(words[0]).lower() if words else ""
        self.aliases = {k.lower(): v for a, b in zip(words, words[1:]) if self.first == "git" for k, v in (
            re.findall(r"(?is)^alias\.([\w-]+)=(.*)", b) if a == "-c" else [(a[6:], b)] if a.lower().startswith("alias.") else [])}
        self.borrows = self.first == "git" and any(  # settings that only git will read
            w.startswith("--config-env") or re.match(r"(?i)include(?:if\..*)?\.path", w) for w in words[1:])
        while self.first == "git" and len(words) > 1 and words[1].startswith("-"):
            valued = words[1] in ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path")
            if words[1] in ("-C", "--work-tree") and len(words) > 2 or words[1].startswith("--work-tree="):
                self.cwd = os.path.normpath(os.path.join(self.cwd, os.path.expanduser(words[1].split("=", 1)[1] if "=" in words[1] else words[2])))
            words = words[:1] + words[3 if valued else 2:]
        self.words = words
        self.second = words[1] if self.first == "git" and len(words) > 1 else ""
        self.top, self.program = self.cwd, None

    def says(self):
        """What it prints, when that can be known."""
        args = self.words[2:] if self.words[1:2] == ["--"] else self.words[1:]
        if self.first == "printf" and args:
            form, rest = args[0], args[1:]
            args = [form.replace("%s", a, 1) for a in rest] if "%" in form and rest else args[:1]
        if self.first == "printf" or self.first == "echo" and args and re.fullmatch(r"-\w*e\w*", args[0]):
            text = "".join(args) if self.first == "printf" else " ".join(args[1:])
            return text.replace("\\n", "\n").replace("\\t", "\t")
        return " ".join(args) if self.first == "echo" else "\n".join(self.fed) if self.first in ("cat", "tee") else ""

    def lists(self):
        """The files a command such as find or ls hands on, or None when nobody can know."""
        plain = [w for w in self.words[1:] if not w.startswith("-")]
        if self.first == "printf" and "%" in "".join(plain[:1]):
            return self.says().split()
        if self.first in ("echo", "printf"):
            return plain
        if self.first == "find":
            starts = []
            for word in self.words[1:]:
                if word.startswith("-"):
                    break
                starts.append(word)
            names = [re.sub(r"^[*?]", UNKNOWN, b) for a, b in zip(self.words, self.words[1:]) if a in ("-name", "-iname", "-path")]
            return ["%s/**/%s" % (s, n.lstrip("/")) for s in starts or ["."] for n in names or [UNKNOWN]]
        if self.first == "ls":
            return [p if WILD.search(p) else p + "/" + (UNKNOWN if any(re.match(r"-\w*[aA]", w) for w in self.words) else "*") for p in plain or ["."]] + plain
        if self.second == "ls-files":
            return ["./**/" + p.lstrip("*/") if p.startswith("*") else p + "/**" for p in plain[1:]] or ["./**"]
        if self.first in ("grep", "egrep", "rg", "ag") and any(re.match(r"-\w*l|--files", w) for w in self.words):
            only = [w.split("=", 1)[1] for w in self.words if w.startswith(("--include=", "--glob="))]
            files = plain if "--files" in self.words else plain[1:]
            return ["%s/**/%s" % (p, re.sub(r"^[*?]", UNKNOWN, o)) for p in files or ["."] for o in only or [UNKNOWN]] + files
        return None


class Shell:
    """Reads a shell line and collects every command in it, also those in scripts, nested shells and $( )."""

    def __init__(self, call):
        self.call, self.values, self.made, self.done, self.read = call, {"IFS": " "}, {}, [], set()

    def fields(self, word, inner, cwd, depth):
        """Put in the values the shell would. One word can become several."""
        done, out, bare = [], [""], False
        for piece in re.split(r"([\x01\x03\x05][^\x02]*\x02)", word):
            if piece[:1] in ("\1", "\5"):
                name, _, fallback = piece[1:-1].partition("=")
                value = self.values.get(name, os.environ.get(name, fallback or UNKNOWN))
                bare = bare or piece[0] == "\1"
                values = value if isinstance(value, list) else value.split() if piece[0] == "\1" else [value]
                if piece[0] == "\1" and isinstance(value, str) and value[:1] == " ":
                    values = [""] + values + ([""] if not value.strip() else [])
            elif piece[:1] == "\3":
                values, bare = self.output(inner[int(piece[1:-1])], cwd, depth), True
            else:
                values = [piece]
            if piece[:1] in ("\1", "\5") and isinstance(self.values.get(piece[1:-1]), list):  # a loop variable: one word for each turn
                out = [o + v for o in out for v in values]
            elif len(values) > 1:
                done, out = done + [o + values[0] for o in out] + values[1:-1], values[-1:]
            else:
                out = [o + v for o in out for v in values or [""]]
            if sum(map(len, out)) + sum(map(len, done)) > 100000:
                raise Unclear("it grows too large to check")
        out = done + out
        for _ in range(4):  # {a,b}
            pairs = [(w, re.search(r"\{([^{}\s]*,[^{}\s]*)\}", w)) for w in out]
            if not any(p for _, p in pairs) or len(out) > 200:
                break
            out = [x for w, p in pairs for x in ([w[:p.start()] + b + w[p.end():] for b in p[1].split(",")] if p else [w])]
        return [w for w in out if w or not bare]

    def output(self, text, cwd, depth):
        start = len(self.done)
        self.run(text, cwd, depth + 1)
        last = self.done[-1] if len(self.done) > start else None
        if last and last.first == "pwd":
            return [last.cwd]
        if last and last.second == "rev-parse" and "--show-toplevel" in last.words:
            return [self.call.home(last.cwd) or self.call.root]
        return (last.lists() if last else None) or [UNKNOWN]

    def script(self, path, cwd):
        """The text of a script, whether it exists or is written earlier in the same command."""
        full = self.call.full(path, cwd)
        if full in self.made:
            return self.made[full]
        if full in self.read or not os.path.isfile(full) or os.path.getsize(full) > 200000:
            return None
        self.read.add(full)
        return Path(full).read_text(encoding="utf-8", errors="replace")

    def run(self, text, cwd, depth=0):
        if depth > 8 or len(self.done) > 5000:
            raise Unclear("it is too deeply nested to check")
        found, inner = tokens(text)
        used = set()
        words, written, taken, fed, pending, before, piped = [], [], [], [], "", None, False
        for kind, token in found:
            if kind == "doc":
                fed.append(token)
            elif kind == "word":
                used |= {int(n) for n in re.findall(r"\x03(\d+)\x02", token)}
                got = [token] if pending == "<<<" and "\2" not in token else self.fields(token, inner, cwd, depth)
                if pending:
                    (fed if pending == "<<<" else written if ">" in pending else taken).extend(got)
                    pending = ""
                elif not words and re.match(r"\w+=", token):
                    key, value = (got or [token])[0].split("=", 1)
                    self.values[key] = " ".join([value] + got[1:])
                else:
                    words += got
            elif "<" in token or ">" in token:
                pending = token
            else:
                pending = ""
                if words or written or taken or fed:
                    before, cwd = self.finish(words, written, taken, fed, cwd, before if piped else None, depth)
                words, written, taken, fed, piped = [], [], [], [], token in ("|", "|&")
        for n, piece in enumerate(inner):
            if n not in used:
                self.run(piece, cwd, depth + 1)

    def finish(self, words, written, taken, fed, cwd, source, depth):
        while words and words[0] in WRAPPERS:
            name, words = words[0], words[1:]
            while words and (words[0].startswith("-") and len(words[0]) > 1 or name == "env" and re.match(r"\w+=", words[0]) or
                             name == "timeout" and re.fullmatch(r"\d+(?:\.\d+)?[smhd]?", words[0])):
                option, words = words[0], words[1:]
                if name == "xargs" and re.match(r"-a|--arg-file", option):
                    taken = taken + ([re.sub(r"^(?:-a|--arg-file=)", "", option)] if len(option) > 2 and option != "--arg-file" else words[:1])
                if option.startswith("GIT_CONFIG"):
                    self.values.update([option.split("=", 1)])
                if name == "env" and option in ("-S", "--split-string") and words:
                    words = words[0].split() + words[1:]
                elif words and (option in LONG_VALUES or len(option) == 2 and option[1] in WRAPPERS[name]):
                    words = words[1:]
            if name == "xargs":
                files = [self.script(w, cwd) for w in taken + (source.words[1:] if source and source.first == "cat" else []) if not w.startswith("-")]
                told = " ".join(fed + [t for t in files if t] + ([source.says()] if source and not source.lists() else [])).split()
                words = words + ((source.lists() if source else None) or []) + told[:2000]
        first = words[0] if words else ""
        if first in ("export", "declare", "local", "readonly", "typeset"):
            for word in words[1:]:
                if re.match(r"\w+=", word):
                    self.values.update([word.split("=", 1)])
        if first == "for" and "in" in words[2:3]:
            self.values[words[1]] = words[3:]
            return None, cwd
        if first == "read" and source:
            for word in words[1:]:
                self.values[word] = source.lists() or [UNKNOWN]
        if source:
            sent = [self.script(w, cwd) for w in source.words[1:] if not w.startswith("-")] if source.first == "cat" else []
            sent = [t for t in [source.says()] + sent if t]
            alone = first and os.path.basename(first) in INTERPRETERS and not [w for w in words[1:] if not w.startswith("-") or w == "-c"]
            if alone and not sent and not fed:
                raise Unclear("what it sends to the shell cannot be seen; save it as a script first, so that it can be checked")
            fed = fed + sent
        if first == "eval" and any(UNKNOWN in w for w in words) and any(c.first in DECODERS for c in self.done):
            raise Unclear("what it hands to eval cannot be seen")
        command = Command(words, written, taken, cwd, fed)
        self.done.append(command)
        command.top = (self.call.home(command.cwd) if first == "git" else None) or self.call.root
        cwd = command.cwd if first != "git" else cwd
        name, args = command.first, words[1:]
        for target in written + (args if name == "tee" else []):
            self.made[self.call.full(target, cwd)] = command.says()
        if first in ("cd", "pushd") and args:
            cwd = self.call.full(args[-1], cwd)
        if name == "ln" and any(re.match(r"-\w*s", a) for a in args):
            plain = [a for a in args if not a.startswith("-")]
            link = self.call.full(plain[-1], cwd) if len(plain) > 1 else os.path.join(cwd, os.path.basename(plain[0])) if plain else ""
            if os.path.isdir(link) and len(plain) > 1:
                link = os.path.join(link, os.path.basename(plain[0]))
            if link:
                self.call.links[link] = self.call.full(plain[0], os.path.dirname(link))
        texts = []
        self.call.aliases.update(command.aliases)
        self.call.borrows |= command.borrows
        if command.second and command.second not in OWN_GIT and (
                self.call.borrows or any(re.match(r"GIT_CONFIG_(?:COUNT|KEY_|VALUE_|GLOBAL|SYSTEM$|PARAMETERS)", k) for k in self.values) or any(
                    re.search(r"(?:^|/)(?:\.gitconfig|\.?git/config)$", p) for p in self.made) or any(
                    re.search(r"\.gitconfig|\.git/config", w) for c in self.done if c.first not in SAFE | {"git"} for w in c.words[1:])):
            raise Unclear("it changes git's settings and then uses a word that they may define; write the git command in full")
        meant = self.call.alias(command.second, command.cwd) if command.second else ""
        if meant:
            rest = " ".join("'%s'" % w.replace("'", "'\\''") for w in command.words[2:])
            texts.append("%s %s" % (meant[1:] if meant.startswith("!") else "git " + meant, rest))
        if self.call.host == "codex" and (name in INTERPRETERS - {"eval", "source", "."} or CODE.match(name)) and not (
                fed or taken or source) and all(re.fullmatch(r"-[ilquI]+|--login|--norc|--noprofile", a) for a in args):
            raise Unclear("Codex does not check what is typed into an open shell; run each command by itself")
        if name == "patch" or command.second in ("apply", "am"):
            if source and source.second in ("diff", "show", "format-patch"):
                fed = fed + ["+++ b/" + w for w in source.words[2:] if not w.startswith("-")]
            command.fed = fed + [t for t in (self.script(a, cwd) for a in args + taken if not a.startswith("-")) if t]
        for text in launched(command):
            try:
                self.run(text, cwd, depth + 1)
            except Unclear:  # often only an apostrophe in a message, so look at it without the quotes
                self.run(re.sub(r"['\"`]", "", text), cwd, depth + 1)
        if name in INTERPRETERS:
            texts += fed if name != "eval" else [" ".join(args)]
            for n, word in enumerate(args if name != "eval" else []):
                if n and re.fullmatch(r"-\w*c", args[n - 1]):
                    texts.append(word)
                elif not word.startswith("-"):
                    texts.append(self.script(word, cwd))
        elif CODE.match(name):
            command.fed = fed + [self.made[p] for p in (self.call.full(a, cwd) for a in args) if p in self.made]
        elif "/" in first:
            text = self.script(first, cwd) or ""
            texts.append(text if re.match(r"#!.*\b(?:ba|z|da|k)?sh\b", text) else None)
        for text in texts:
            if text:
                self.run(text, cwd, depth + 1)
        return command, cwd


def launched(command):
    """The commands that this one was told to start, as shell text."""
    first, second, words = command.first, command.second, command.words
    out = [b for a, b in zip(words[1:], words[2:]) if first in ("su", "script", "npx", "npm", "flock", "fish") and re.fullmatch(r"-\w*c|--call|--command", a)]
    if second == "rebase":
        out += [b for a, b in zip(words, words[1:]) if a in ("-x", "--exec")] + [w.split("=", 1)[1] for w in words if w.startswith("--exec=")]
    rest = []
    if first == "trap":
        out += words[1:2]
    elif first == "ssh":
        out += [" ".join(words[n:]) for n in range(2, min(len(words), 6))]
    if second == "submodule" and "foreach" in words:
        rest = words[words.index("foreach") + 1:]
        out += rest[-1:]
    elif words[2:3] == ["run"] and second == "bisect":
        rest = words[3:]
    elif first in ("npx", "bunx", "uvx", "parallel", "flock"):
        rest = [w for w in words[1:] if w not in (":::", ":::+")]
    elif words[1:2] and words[1] in LAUNCHERS.get(first, ()):
        rest = words[2:]
    elif first == "find":
        end = 0
        for n, word in enumerate(words):
            if word in FIND_RUNS and n >= end:
                end = next((i for i in range(n + 1, len(words)) if words[i] in (";", "+")), len(words))
                out.append(quote(words[n + 1:end]))
    if first in STARTERS or words[1:2] and words[1] in ("exec", "run", "x") and first in RUNS_OTHERS:
        out += [quote(words[n:]) for n in [i for i, w in enumerate(words) if i and not w.startswith("-")][:5]]
    if "--" in words[1:-1] and first not in FILE_TOOLS and first not in ("kubectl", "docker", "podman"):
        out.append(quote(words[words.index("--") + 1:]))
    for n, word in enumerate(rest):  # its own options come first, and each may have a value
        if not word.startswith("-"):
            out.append(quote(rest[n:]))
            if len(out) > 20:
                raise Unclear("it has too many options before the command it starts")
            if not (n and rest[n - 1].startswith("-") and rest[n - 1] not in ALONE) and not (first == "flock" and n + 1 < len(rest) and len(out) < 2):
                break
    return out


def quote(words):
    return " ".join("'%s'" % w.replace("'", "'\\''") for w in words)


def letters(words):
    """The short form of every option in use, whichever way it was written."""
    args, out = words[1:], set()
    longs = [a.split("=")[0] for a in args if a.startswith("--") and len(a) > 4]
    for arg in args:
        out |= set(arg[1:]) if re.fullmatch(r"-[A-Za-z]+", arg) else set()
    out |= {c for name, short in TWINS.items() if any(name.startswith(a) for a in longs) for c in short}
    if os.path.basename(words[0]) in ("git", UNKNOWN):
        if "push" in args and any(a.startswith(("+", "--force", "--mirror")) for a in args):
            out.add("f")  # +main and --force-with-lease also write over what is there
        if "push" in args and any(a.startswith(("--mirror", "--prune")) or a.startswith(":") and len(a) > 1 for a in args):
            out.add("d")
        if "commit" in args and any(len(a) > 6 and "--no-verify".startswith(a) for a in longs):
            out.add("n")
        if "branch" in args:
            out |= {"d", "f"} if "D" in out else {"D"} if {"d", "f"} <= out else set()
    elif "R" in out:
        out.add("r")
    return out


def uses(words, option):
    """Is this option in use, in its long, its short or a shortened form?"""
    name = option.split("=")[0]
    if any(a.split("=")[0] == name or len(a) > 4 and a.startswith("--") and name.startswith(a.split("=")[0]) for a in words[1:]):
        return True
    if not name.startswith("--"):
        return re.fullmatch(r"-[A-Za-z]+", name) is not None and set(name[1:]) <= letters(words)
    short = "n" if name == "--no-verify" and "commit" in words else TWINS.get(name, "")
    return bool(set(short) & letters(words))


def runs(words, wanted):
    """Is this the command the lock names? Options before the subcommand do not hide it."""
    if not words or words[0] == UNKNOWN and len(wanted) < 2:
        return False
    name = os.path.basename(wanted[0]).lower()  # ./scripts/deploy.sh is also started as deploy.sh, or by its full path
    if words[0] != UNKNOWN and not like(os.path.basename(words[0]).lower(), name if name.strip("*") else wanted[0].lower()):
        return False
    args, rest = [re.sub(r"^\./", "", w) for w in words[1:]], [re.sub(r"^\./", "", w) for w in wanted[1:] if not w.startswith("-")]
    if not all(uses(words, w) for w in wanted[1:] if w.startswith("-")):
        return False
    if words[0] in ("git", UNKNOWN) and "push" in args:
        args = [a.lstrip("+") for a in args]
    after_option = False
    for arg in args:
        if not rest:
            break
        if like(arg, rest[0]) or arg == UNKNOWN:
            rest, after_option = rest[1:], False
        elif arg.startswith("-"):
            after_option = True
        elif after_option:
            after_option = False  # may be the value of the option before it
        else:
            return False
    return not rest


def named(command):
    """Every path a command names, without the words that only look like one."""
    first, second, words = command.first, command.second, command.words
    if first == "find":
        return command.lists()
    out = []
    for word in words[2 if second else 1:]:
        bits = {word.split("=", 1)[-1]} if word.startswith("-") and "=" in word else set() if word.startswith("-") else {
            word, word.split("=", 1)[-1]}
        bits |= {b.rsplit("@", 1)[-1] for b in bits} | ({b.rsplit(":", 1)[-1] for b in bits} if first in ("git", "docker") else set())
        out.append([b for b in bits if b and b != UNKNOWN and "\n" not in b])
    if first not in FILE_TOOLS and not CODE.match(first) and not first.endswith(".sh"):
        plain = [i for i, w in enumerate(words[1:]) if not w.startswith("-")]
        if first not in NAMES_THINGS or {"cp", "sync", "upload", "put", "--from-file"} & set(words):  # then only a subcommand or a script name is no path
            plain = [i for n, i in enumerate(plain) if not n or words[1 + plain[n - 1]] in ("run", "run-script")]
        out = [[b for b in bits if i not in plain or re.search(r"[/.]", b) or WILD.search(b) or os.path.isfile(os.path.join(command.cwd, b))]
               for i, bits in enumerate(out)]
    if second in REFS_GIT:
        return []
    if second == "checkout":  # the name of a new branch
        out = [bits for i, bits in enumerate(out) if words[1 + i] not in ("-b", "-B", "--orphan")]
    if second:
        top = lambda b: re.sub(r"^:(?:/|\(top\))", "", b)
        out = [[command.top + "/" + top(b) if top(b) != b else "./**/" + b if second in SWEEPING_GIT and b[:1] == "*" else b for b in bits] for bits in out]
    pattern_first = first in ("grep", "egrep", "fgrep", "rg", "ag", "sed", "jq") or second == "grep"
    if pattern_first and not {"-e", "-f", "--files"} & set(words):
        plain = [i for i, word in enumerate(words[2 if second else 1:]) if not word.startswith("-")]
        out = [bits for i, bits in enumerate(out) if not plain or i != plain[0]]  # the first one is what it looks for
    return [b for bits in out for b in bits]


def patched(command):
    """The files a patch would change."""
    if command.first in ("apply_patch", "applypatch"):
        return touched("\n".join(command.fed + command.words[1:]))
    text = "\n".join(command.fed).replace("\\n", "\n") if command.first == "patch" or command.second in ("apply", "am") else ""
    names = re.findall(r"^(?:---|\+\+\+|rename to|rename from) (?:\"?)([^\t\n\"]+)", text, re.M)
    return [n for name in names for n in (name, name.split("/", 1)[-1]) if n != "/dev/null"]


def program(command):
    """The text of a program written on the command line or fed to an interpreter."""
    if not CODE.match(command.first):
        return ""
    return "\n".join([w for w in command.words[1:] if re.search(r"[\s('\"]", w)] + command.fed)


def program_names(command):
    """What a program may use as a path: every string in it, and every word with a slash, but no words from the middle of a sentence."""
    if command.program is None:
        command.program = list(dict.fromkeys(find_names(program(command), command.first.startswith("python"))))
    return command.program


def find_names(text, python):
    strings = re.compile(r"(['\"`])((?:(?!\1)[^\n]){1,300})\1")
    quoted = [m[1] for m in strings.findall(text)]
    imports = {n.split(".")[0] for a, b in re.findall(r"\bfrom\s+([\w.]+)|\bimport\s+([\w., ]+)", text) for n in re.split(r"[\s,]+", a or b) if n}
    if python and imports <= PLAIN_IMPORTS and not STARTS_OTHERS.search(text) and not re.search(r"split|eval|compile|import_|__|modules", text):
        text = strings.sub(lambda m: " " if re.search(r"\w \w+ \w", m[2]) else m[0], text)
    bare = [t for t in re.findall(r"[\w.~/*@-]+", text) if ("/" in t or t[0] == ".") and re.search(r"[a-zA-Z]", t)]
    return [t for t in quoted + bare if re.search(r"\w", t)]


def outputs(command):
    """Files that a command which normally only reads was told to write."""
    words, plain = command.words, [w for w in command.words[1:] if not w.startswith("-")]
    out = [w.split("=", 1)[1] for w in words if w.startswith("--output=")]
    out += [b for a, b in zip(words, words[1:]) if a in ("--output", "--dump-header", "--cookie-jar", "--output-document", "-fprint", "-fprintf", "-fls")]
    out += [w.split("=", 1)[1] for w in words if w.startswith("--output-document=")]
    files, valued = WRITES_TO.get(command.first, ("", ""))
    for n, word in enumerate(words):  # -o file, -ofile and -so file
        letter = next((i for i, c in enumerate(word) if i and c in valued), 0) if re.match(r"-\w", word) else 0
        if letter and word[letter] in files:
            out += [word[letter + 1:]] if word[letter + 1:] else words[n + 1:n + 2]
    if command.first in ("curl", "wget"):  # the name comes from the address
        into = next((b for a, b in zip(words, words[1:]) if a in ("--output-dir", "-P", "--directory-prefix")), ".")
        out += [into + "/" + n for n in (out if into != "." else [])]
        if command.first == "wget" or any(re.fullmatch(r"-[a-zA-Z]*O[a-zA-Z]*|--remote-name(?:-all)?", w) for w in words):
            out += [into + "/" + os.path.basename(re.sub(r"[?#].*", "", w)) for w in plain if "/" in w]
    if command.first == "sed":
        for word in plain + [re.sub(r"^(?:-e|--expression=)", "", w) for w in words if w.startswith(("-e", "--expression="))]:
            out += [m[3].strip() for m in SED_WRITES.finditer(re.sub(r"[ \t]+", " ", word))]
    return out + (plain[1:2] if command.first in ("uniq", "xxd") else [])


def copy_ends(command):
    """What a copy reads, and where it writes."""
    words, paths = command.words, [w for w in command.words[1:] if not w.startswith("-")]
    given = [w.split("=", 1)[1] for w in words if w.startswith("--target-directory=")] + [b for a, b in zip(words, words[1:]) if a == "-t"]
    return ([p for p in paths if p not in given], given) if given else (paths[:-1], paths[-1:])


def lands(call, c):
    """Where a copy or a move puts things: the path it names, and the names it gets in a folder that exists."""
    sources, targets = copy_ends(c)
    if c.first == "ln" and not sources:
        sources, targets = targets, ["."]
    names = [os.path.basename(s.rstrip("/")) for s in sources if s.rstrip("/") not in ("", ".", "..")]
    return targets + [os.path.join(t, n) for t in targets if os.path.isdir(call.full(t, c.cwd)) for n in names if n]


def changes(call, c, match, own):
    where, words, first, second = c.cwd, c.words, c.first, c.second
    if any(call.reaches(t, match, where) for t in c.written + outputs(c) + patched(c)):
        return True
    text = program(c)
    if text and not (first.endswith("awk") and ">" not in text):
        deep = bool(DESTROYS.search(text))
        if any(call.reaches(n, match, where, deep) for n in program_names(c)):
            return True
    acting = first == "find" and bool(({"-delete"} | FIND_RUNS) & set(words))
    in_place = any(re.match(r"-\w*i|--in-place", w) for w in words)
    if first in SAFE or second in SAFE_GIT or first == "find" and not acting or (first == "sed" or first.endswith("awk")) and not in_place:
        return False
    if first == "sqlite3" and "-readonly" in words:
        return False
    if first == "find" and "-delete" not in words and all(os.path.basename(b) in SAFE for a, b in zip(words, words[1:]) if a in FIND_RUNS):
        return False
    paths = named(c)
    if first == "tar" and re.match(r"-?\w*[ct]|--create|--list", " ".join(words[1:2])):
        paths = [b for a, b in zip(words[1:], words[2:]) if re.match(r"-?\w*f$", a)]
    if first in ("unzip", "7z") and "-d" not in words and call.inside(".", match, where):  # it lands in the folder it runs in
        return True
    if first in COPIES:
        whole = any(re.match(r"-[a-zA-Z]*[rRa]|--recursive|--archive", w) for w in words[1:]) and first != "ln"
        lost = copy_ends(c)[1] if "--delete" in " ".join(words) else copy_ends(c)[0] if first == "mv" else []
        return any(call.reaches(p, match, where) for p in lands(call, c)) or any(call.reaches(p, match, where, True) for p in lost) or (
            whole and any(call.reaches(p, match, where, True) for p in lands(call, c)[len(copy_ends(c)[1]):]))
    keep = None
    if second == "clean":
        if any(re.match(r"-[a-zA-Z]*n|--dry-run", w) for w in words):
            return False
        ignored = any(re.match(r"-[a-zA-Z]*[xX]", w) for w in words)
        paths, keep = paths or ["."], lambda f: not call.tracked(f) and (ignored or not call.ignored(f))
    if second in ("reset", "checkout", "restore") and own:
        return False  # brings back the committed lock
    if second == "reset":
        return "--hard" in words and bool(call.present(match))
    if second in ("checkout", "switch") and any(re.fullmatch(r"-[a-zA-Z]*f[a-zA-Z]*|--force|--discard-changes", w) for w in words) and call.present(match):
        return True
    if any(call.inside(p, match, where) and keep is None for p in paths):
        return True
    deep = first in SWEEPING or second in SWEEPING_GIT or acting
    return any(call.reaches(p, match, where, deep, keep) for p in paths if deep or WILD.search(p))


def reads(call, c, match):
    where, words, first, second = c.cwd, c.words, c.first, c.second
    if any(call.reaches(t, match, where) for t in c.taken):
        return True
    if any(call.reaches(n, match, where) for n in program_names(c)):
        return True
    if first in NAMES_ONLY or second in NAMES_ONLY_GIT or first == "find" and not FIND_RUNS & set(words):
        return False
    if first in ("rg", "ag") and "--files" in words or first == "ln" and any(re.match(r"-\w*s", w) for w in words):
        return False
    left, without, skipping = [], [], False
    for n, word in enumerate(words):  # take out what the command was told to leave alone
        before = words[n - 1] if n else ""
        if first in ("grep", "egrep", "rg", "tar", "rsync", "zip", "ag") and re.match(r"--(?:exclude|exclude-dir|ignore)=", word):
            without.append(word.split("=", 1)[1])
        elif first in ("grep", "egrep", "rg", "tar", "rsync", "ag") and before in ("--exclude", "--exclude-dir", "--ignore"):
            without.append(word)
        elif first == "rg" and before in ("-g", "--glob") and word.startswith("!"):
            without.append(word[1:])
        elif first == "zip" and word in ("-x", "--exclude"):
            skipping = True
        elif skipping and not word.startswith("-"):
            without.append(word)
        else:
            skipping = False
            left.append(word)
    without = [w.strip("/")[:-2] if w.endswith("/*") else w.strip("/") for w in without]
    c = Command(left, c.written, c.taken, c.cwd, c.fed)
    paths = copy_ends(c)[0] if first in COPIES else named(c)
    recursive = any(re.fullmatch(r"-[A-Za-z]*[rRa][A-Za-z]*|--recursive|--archive", w) for w in words)
    deep = first in ("rg", "ag", "tar", "zip") or second == "grep" or first in COPIES | {"grep", "egrep"} and recursive
    if deep and first in ("rg", "ag", "grep", "egrep") or second == "grep":
        paths = paths or ["."]
    only = [w.split("=", 1)[1] for w in words if w.startswith(("--include=", "--glob="))] + [
        b for a, b in zip(words, words[1:]) if a in ("--include", "--glob", "-g")]
    only = [o for o in only if not o.startswith("!")]
    only += [n for a, b in zip(words, words[1:]) if first == "rg" and a in ("-t", "--type") for n in of_type(b)]
    hidden = first not in ("rg", "ag") or any(re.match(r"-\w*[u.]|--hidden|--no-ignore|--unrestricted", w) for w in words)

    def keep(file):
        rest = os.path.relpath(file, call.real(call.root))
        if any(like(p, w) for w in without for p in rest.split("/")) or any(like(rest, w) for w in without):
            return False
        if second == "grep" and not {"--no-index", "--untracked"} & set(words) and not call.tracked(file, True):
            return False  # git grep only looks at what is in git
        return (hidden or "/." not in "/" + rest) and (
            not only or any(like(os.path.basename(file), o.split("/")[-1]) for o in only))

    fed_by_git = any(o.second == "ls-files" for o in call.commands())
    return any(call.reaches(p, match, where, deep, keep if deep else lambda f: os.path.isfile(f) and (
        not fed_by_git or call.tracked(f))) for p in paths)


def shell_breaks(call, rule):
    kind, match = rule["kind"], rule["match"]
    links, found = call.links, call.commands()
    for c in found:
        call.links = {} if c.first == "ln" else links or call.links  # a new link must not hide what it replaces
        if kind == "unlock":
            if any(w.endswith("build.py") for w in c.words) and any(
                    len(w) > 2 and "--unlock".startswith(w.split("=")[0]) for w in c.words):
                return True
        elif kind == "run":
            text = program(c)
            others = STARTS_OTHERS.search(re.sub(r"/[a-z]*\.exec\(", "", text)) or "`" in text and re.match(r"perl|ruby|php", c.first)
            bits = re.findall(r"[\w./*-]+", text) if others else []
            file = match.split()[0]
            if runs(c.words, match.split()) or ("/" in file or "." in file) and (c.first in INTERPRETERS or CODE.match(c.first)) and runs(
                    [w for n, w in enumerate(c.words) if n and (n > 1 or not w.startswith("-"))], match.split()) or any(runs(bits[i:], match.split()) for i in range(len(bits))):
                return True
        elif (changes(call, c, match, rule.get("own")) if kind == "change" else reads(call, c, match)):
            return True
    return False


def of_type(name):
    """The files a search for one language looks at."""
    return ["*." + e for e in {"rust": "rs", "ruby": "rb", "markdown": "md", "python": "py", "py": "py pyi", "js": "js jsx mjs cjs", "ts": "ts tsx",
                               "yaml": "yaml yml", "kotlin": "kt", "cpp": "cpp cc h hpp"}.get(name, name).split()]


def search_breaks(call, rule):
    """A search over a wider folder is fine unless it would show lines from the locked file."""
    places = next((call.strings(call.input[k]) for k in ("path", "paths", "dir_path", "file_path") if call.input.get(k)), ["."])
    return any(search_shows(call, rule, where) for where in places)


def search_shows(call, rule, where):
    if call.inside(where, rule["match"]):
        return True
    shows = call.input.get("output_mode", "files" if call.host == "claude" and call.tool == "Grep" else "content") == "content"
    only = next((str(call.input[k]) for k in ("glob", "include_pattern", "include") if call.input.get(k)), "")
    names = re.sub(r"[{}]", "", only).split(",") if only else []
    names += of_type(str(call.input["type"])) if call.input.get("type") else []
    return shows and call.reaches(where, rule["match"], None, True, lambda f: not names or any(
        like(os.path.basename(f), n.split("/")[-1]) for n in names) or "{" in only and only.count(".") == 1 and
        os.path.splitext(f)[1][1:] in re.findall(r"\w+", only))


def tool_name(name):
    """One spelling for a tool: mcp__github__merge, mcp_github_merge and github/merge are the same."""
    return re.sub(r"^mcp|[_/.:-]", "", name.lower())


def same_tool(tool, match):
    """Also the longer names that a server gets when a plugin or the coding agent itself brings it."""
    named, server = tool_name(match), re.fullmatch(r"mcp__(.+?)__(.+)", match)
    if tool.startswith("mcp:"):  # Cursor names the tool and not its server, so the same name on another server counts too
        return bool(server) and server[2].strip("*") != "" and like(tool[4:], server[2])
    longer = ["mcp__plugin_*_%s__%s" % server.groups(), "%s-mcp-server-%s" % server.groups()] if server else []
    return like(tool, match) or like(tool_name(tool), named) or any(like(tool, m) for m in longer)


def breaks(call, rule):
    tool, kind = call.tool.lower(), rule["kind"]
    short = re.split(r"__|[/:]", tool)[-1]
    if kind == "tool":
        return same_tool(tool, rule["match"].lower())
    known = READERS | SEARCHERS | LISTERS | WRITERS | QUIET
    if tool not in known and call.shell_text():
        try:
            if shell_breaks(call, rule):
                return True
        except Unclear:
            if tool in SHELLS and tool != "powershell":
                raise
            if rule["match"].strip("*/").lower() in call.shell_text().lower():
                return True
    if tool in SHELLS or kind in ("run", "unlock") or tool in QUIET or short in LISTERS:
        return False
    if kind == "change" and REMOVES.match(short) and any(  # a folder goes with everything in it
            call.reaches(s, rule["match"], None, True) for s in call.strings(skip=PROSE | NAMES) if len(s) < 1000 and "\n" not in s):
        return True
    if tool in SEARCHERS:
        return kind == "read" and search_breaks(call, rule)
    if tool in READERS:  # read_many_files takes folders and wildcards
        many = tool == "read_many_files"
        return kind == "read" and any(call.reaches(re.sub(r"(^|/)\*(?!\*)", lambda m: m[1] + UNKNOWN, p) if many else p, rule["match"], None, many)
                                      for p in call.paths())
    if tool in WRITERS:
        return any(call.inside(p, rule["match"]) for p in call.paths())
    if kind == "change" and (short in READERS | SEARCHERS or re.match(r"(?:read|get|list|search|view)(?:_|$)", short)):
        return False
    return any(call.inside(s, rule["match"]) for s in call.strings(skip=PROSE | NAMES) if len(s) < 1000 and "\n" not in s)


def main():
    host = sys.argv[1] if len(sys.argv) > 1 else ""
    here = Path(__file__).resolve()
    root = os.path.normpath(sys.argv[2]) if len(sys.argv) > 2 else str(here.parents[2])
    data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    call = Call(data, root, host)
    caller = str(data.get("agent_type") or "").split(":")[-1]
    own = [{"kind": "change", "match": m, "own": True, "say": "The files that hold these locks are changed by hand, not by an agent."}
           for m in (".agents/guards", ".claude/settings.json", ".claude/settings.local.json", ".gemini/settings.json",
                     ".codex/hooks.json", ".github/hooks/ai-advisor-*", ".github/hooks/crib-*", ".cursor/hooks.json")]
    own.append({"kind": "unlock", "match": "--unlock", "say": "Only a person takes a lock off, in their own terminal."})
    told = host in ("claude", "codex")  # only these say which agent is calling; elsewhere a lock holds for everyone
    for rule in RULES + own:
        if told and rule.get("agent") and caller != rule["agent"]:
            continue
        if breaks(call, rule):
            hint = {"change": "Reading it is fine, with a plain command such as cat. ", "read": "Its name is fine to use, its content is not. "}
            return stop("Blocked by a lock this project agreed on (%s): %s %sDo not look for another way to do it. "
                        "Tell the developer what you wanted to do." % (NAME, rule["say"], hint.get(rule["kind"], "")))
    return 0


def stop(why):
    """Block the call. Copilot shows the agent a reason only when it comes as this answer; the others read stderr and exit code 2."""
    if sys.argv[1:2] == ["copilot"]:
        no = {"permissionDecision": "deny", "permissionDecisionReason": why}
        print(json.dumps(dict(no, hookSpecificOutput=dict(no, hookEventName="PreToolUse"))), flush=True)
        return 0
    if sys.argv[1:2] == ["cursor"]:
        print(json.dumps({"permission": "deny", "user_message": why, "agent_message": why}), flush=True)
    print(why, file=sys.stderr)
    return 2


if __name__ == "__main__":
    faulthandler.dump_traceback_later(10, exit=True)  # a check that hangs must block: this ends with an error, and the hook turns that into 2
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Unclear as error:
        sys.exit(stop("Blocked: the lock %s cannot read this command: %s. Write it more simply." % (NAME, error)))
    except BaseException as error:  # when in doubt, block
        sys.exit(stop("Blocked: the lock %s could not check this call (%s)." % (NAME, type(error).__name__)))
