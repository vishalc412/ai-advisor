#!/usr/bin/env python3
"""MCP servers: write the connection for each coding agent, and try a server for real.

`connect.py try <name>` starts the server of a component, lists its tools, and can call one. It runs the server's own program.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import threading
from pathlib import Path
from queue import Empty, Queue

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402
from common import Problem, load, quoted, read_json, read_text, run, workspace  # noqa: E402
from formats import HOSTS  # noqa: E402

FIELDS = {"command", "args", "env", "url", "headers", "tools"}
PLACES = {"claude": ".mcp.json", "copilot": ".mcp.json", "cursor": ".cursor/mcp.json", "gemini": ".gemini/settings.json",
          "codex": ".codex/config.toml"}
VARIABLE = re.compile(r"\$\{([A-Z][A-Z0-9_]*)\}")
SECRET_NAME = re.compile(r"auth|key|token|secret|password|cookie|credential", re.I)
FILLED_IN = re.compile(r"(?:(?:Bearer|Basic|Token|ApiKey|Key) )?(?:[\w.-]+=)?%s(?:; ?[\w.-]+=%s)*" % (VARIABLE.pattern, VARIABLE.pattern))
SERVERS = "#server:"  # built.json remembers what was written about a server as <settings file>#server:<name>
EXAMPLE = '{"command": "python3", "args": ["tools/bookings/server.py"], "env": ["BOOKINGS_URL"], "tools": ["find_booking"]}'


def read_spec(file):
    """The one description of a server, which holds names of secrets and never their values."""
    if not file.is_file():
        raise Problem("write %s first, such as %s" % (file, EXAMPLE))
    spec, errors = {k: v for k, v in read_json(file).items() if v is not None}, []
    errors += ["MCP.json: unknown field %r; the fields are: %s" % (k, ", ".join(sorted(FIELDS))) for k in spec if k not in FIELDS]
    if bool(spec.get("command")) == bool(spec.get("url")):
        errors.append("MCP.json: needs either command (a program on this computer) or url (a server somewhere else)")
    if not isinstance(spec.get("env", []), list) or any(not re.fullmatch(r"[A-Za-z_]\w*", str(v)) for v in spec.get("env", [])):
        errors.append("MCP.json: env is a list of variable names, such as [\"BOOKINGS_URL\"]. Never write a value: this file is committed")
    args, headers = spec.get("args", []), spec.get("headers", {})
    texts = [spec.get("command", ""), spec.get("url", ""), *(args if isinstance(args, list) else [0]), *(headers.values() if isinstance(headers, dict) else [0])]
    if not all(isinstance(t, str) for t in texts + (spec["tools"] if isinstance(spec.get("tools", []), list) and "tools" in spec else [])):
        errors.append("MCP.json: command and url are texts, args and tools are lists of texts, and headers is an object of texts. Put quotes around numbers")
        return spec, errors
    if [v for k, v in headers.items() if SECRET_NAME.search(k) and not FILLED_IN.fullmatch(v)]:
        errors.append("MCP.json: a header holds a secret itself; write it as ${NAME_OF_THE_VARIABLE}, such as Bearer ${DOCS_TOKEN}")
    given = [(a.partition("=")[0], a.partition("=")[2] or b) for a, b in zip(args, args[1:] + [""])]  # --token=x and --token x
    if [v for option, v in given if re.fullmatch(r"-.*(?:key|token|secret|password)", option, re.I) and v and not (
            v.startswith("-") or VARIABLE.search(v) or re.fullmatch(r"[\w./~-]+\.\w{2,5}", v))]:
        errors.append("MCP.json: an argument holds a secret itself; let the server read it from an environment variable, and name that in env")
    if re.search(r"://[^/\s:@]+:[^/\s@$]+@", json.dumps(spec)) or re.search(r"[?&][^=&]*(?:key|token|secret|password)[^=&]*=(?!\$\{)[^&]", spec.get("url", ""), re.I):
        errors.append("MCP.json: an address holds a password or a key; pass it in an environment variable")
    return spec, errors or ["MCP.json: %s" % why for why in check.secrets(json.dumps(spec))]


def entry(host, spec):
    """One server in the words of one coding agent."""
    mark = {"cursor": "${env:%s}", "gemini": "$%s"}.get(host, "${%s}")

    def said(text):
        return VARIABLE.sub(lambda m: mark % m[1], text)

    if spec.get("url"):
        url = said(spec["url"])
        out = {"httpUrl": url} if host == "gemini" else {"url": url} if host == "cursor" else {"type": "http", "url": url}
        if spec.get("headers"):
            out["headers"] = {k: said(v) for k, v in spec["headers"].items()}
    else:
        out = {} if host in ("cursor", "gemini") else {"type": "stdio"}
        out.update({"command": said(spec["command"]), "args": [said(a) for a in spec.get("args", [])]})
        if spec.get("env"):
            out["env"] = {v: mark % v for v in spec["env"]}
    return out


def codex_lines(name, spec):
    """The same server in the settings of Codex, which fills in a variable only as a whole header."""
    if VARIABLE.search(json.dumps([spec.get("url", ""), spec.get("command", ""), spec.get("args", [])])):
        raise Problem("Codex does not fill in ${NAME} in a command, its arguments or an address. Let the server read the variable itself, and name it in env")
    lines = ["[mcp_servers.%s]" % name]
    if not spec.get("url"):
        lines += ["command = %s" % quoted(spec["command"]), "args = %s" % json.dumps(spec.get("args", []))]
        return lines + (["env_vars = %s" % json.dumps(spec["env"])] if spec.get("env") else [])
    lines.append("url = %s" % quoted(spec["url"]))
    fixed, filled = {}, {}
    for key, value in spec.get("headers", {}).items():
        whole, token = VARIABLE.fullmatch(value), re.fullmatch(r"Bearer %s" % VARIABLE.pattern, value)
        if token and key.lower() == "authorization":
            lines.append("bearer_token_env_var = %s" % quoted(token[1]))
        elif VARIABLE.search(value) and not whole:
            raise Problem("Codex cannot send the header %s: it takes a variable only as the whole value, or as Bearer ${NAME} in Authorization. "
                          "Put the whole value in the variable" % key)
        else:
            (filled if whole else fixed)[key] = whole[1] if whole else value
    for field, values in (("http_headers", fixed), ("env_http_headers", filled)):
        lines += ["%s = { %s }" % (field, ", ".join("%s = %s" % (quoted(k), quoted(v)) for k, v in values.items()))] if values else []
    return lines


def edited(there, mine):
    """Did somebody change what this tool wrote? What they added, and a shorter list of tools, is theirs to keep."""
    return any(there.get(k) != v if not isinstance(v, dict) else not isinstance(there.get(k), dict) or any(there[k].get(x) != y for x, y in v.items())
               for k, v in mine.items() if k != "tools")


def wire(text, host, name, spec, both=False, was=None, replace=False):
    """Return (the settings file with this server in it and everything else as it was, what was written). Without spec, take the server out."""
    clash = Problem("%s already has a server named %s that this build did not write, or that somebody changed since. Show the user: rename one of "
                    "them, or use --replace if they agree" % (PLACES[host], name))
    if host == "codex":
        text, start, end = text.replace("\r\n", "\n"), "# ai-advisor:%s:start" % name, "# ai-advisor:%s:end" % name
        block = re.compile(r"\n*%s\n(.*?)\n%s\n?" % (re.escape(start), re.escape(end)), re.S)
        there = block.search(text)
        if there and was and there[1] != was and not replace:
            raise clash
        text = block.sub("\n", text)
        if spec and re.search(r"^\[mcp_servers\.\"?%s\"?\]" % re.escape(name), text, re.M):
            raise clash
        lines = codex_lines(name, spec) if spec else []
        added = "\n".join([start, *lines, end]) + "\n" if spec else ""
        return (text.strip("\n") + "\n\n" if text.strip() and spec else text.strip("\n") + "\n" if text.strip() else "") + added, "\n".join(lines)
    try:
        data = json.loads(text) if text.strip() else {}
        servers = data.setdefault("mcpServers", {})
        there, mine = servers.get(name), json.loads(was) if was else None
        if there is not None and not isinstance(there, dict):
            raise TypeError
    except (ValueError, AttributeError, TypeError):
        raise Problem("%s is not plain JSON in the shape its coding agent expects, so the server cannot be added safely; tidy it by hand first" % PLACES[host])
    new = dict(entry(host, spec), **({"tools": ["*"]} if both else {})) if spec else {}
    if there is not None and not replace and (edited(there, mine) if mine else there != new):
        raise clash
    if spec:
        kept = {k: v for k, v in (there or {}).items() if k not in (mine or {}) or k == "tools"} if mine else {}
        extra = {k: v for k, v in ((there or {}).get("env") or {}).items() if k not in mine.get("env", {})} if mine else {}
        servers[name] = dict(new, **dict(kept, **({"env": dict(new.get("env", {}), **extra)} if extra else {})))
    else:
        servers.pop(name, None)
        if not servers:
            data.pop("mcpServers")
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n" if data else "", json.dumps(new, sort_keys=True)


def connected(root, servers, hosts, pending, built, replace=False):
    """Return (settings files, notes, what to remember). Another part of the same build may already have changed a file: that text is in pending."""
    out, notes, known = dict(pending), [], {}

    def text(path):
        file = Path(root) / path
        return out[path] if path in out else read_text(file) if file.is_file() else ""

    for name, spec in servers:
        for host in hosts:
            path = PLACES.get(host)
            if not path:
                notes.append("%s: keeps its servers outside the project, so each person adds %s there" % (HOSTS[host]["label"], name))
            elif not (host == "claude" and "copilot" in hosts):  # they share a file
                key = path + SERVERS + name
                out[path], known[key] = wire(text(path), host, name, spec, host == "copilot", built.get(key), replace)
        wanted = spec.get("env", []) + VARIABLE.findall(json.dumps([spec.get(k) for k in ("command", "args", "url", "headers")]))
        if wanted:
            notes.append("Each person sets %s in their own environment before starting the coding agent. Never commit the value" % ", ".join(dict.fromkeys(wanted)))
        notes.append("The coding agent asks each person once whether to trust the new server %s; it does nothing until then" % name)
    for key, was in built.items():  # a server that is gone or has another name now
        path, _, name = key.partition(SERVERS)
        if not name or key in known:
            continue
        if name in [n for n, _ in servers]:  # still connected for a coding agent that this build leaves alone
            known[key] = was
            continue
        host = next(h for h, p in PLACES.items() if p == path)
        try:
            out[path] = wire(text(path), host, name, None, was=was, replace=replace)[0]
            notes.append("%s: took out the connection to %s, which is not part of this any more" % (path, name))
        except Problem:
            known[key] = was
            notes.append("%s still connects to %s, which is not part of this any more. Somebody changed that entry, so take it out by hand" % (path, name))
    return out, notes, known


class Server:
    """A running server that speaks MCP on its input and output."""

    def __init__(self, spec, root):
        lacking = [v for v in spec.get("env", []) if v not in os.environ]
        if lacking:
            print("NOTE  not set here: %s. The server may refuse to start" % ", ".join(lacking))
        try:
            line = [VARIABLE.sub(lambda m: os.environ.get(m[1], m[0]), a) for a in (spec["command"], *spec.get("args", []))]
            self.run = subprocess.Popen(line, cwd=root, text=True, encoding="utf-8", stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except OSError as error:
            raise Problem("cannot start %s: %s" % (spec["command"], error))
        self.lines, self.said, self.number = Queue(), [], 0
        threading.Thread(target=lambda: [self.lines.put(x) for x in self.run.stdout] + [self.lines.put(None)], daemon=True).start()
        threading.Thread(target=lambda: [self.said.append(x) for x in self.run.stderr], daemon=True).start()

    def send(self, method, params=None, answer=True):
        message = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        if answer:
            self.number += 1
            message["id"] = self.number
        try:
            self.run.stdin.write(json.dumps(message) + "\n")
            self.run.stdin.flush()
        except OSError:
            raise Problem("the server stopped.\n%s" % "".join(self.said[-8:]))
        while answer:
            try:
                line = self.lines.get(timeout=60)
            except Empty:
                raise Problem("no answer to %s within a minute.\n%s" % (method, "".join(self.said[-8:])))
            if line is None:
                self.run.wait(5)
                raise Problem("the server stopped before it answered %s.\n%s" % (method, "".join(self.said[-8:])))
            try:
                got = json.loads(line)
            except ValueError:
                raise Problem("the server printed something that is not MCP, which breaks the connection: %s" % line.strip()[:200])
            if got.get("id") == self.number and "method" not in got:
                if "error" in got:
                    raise Problem("%s failed: %s" % (method, got["error"].get("message", got["error"])))
                return got.get("result", {})


def attempt(spec, root, call, given):
    """Start it, ask what it can do, call a tool if wanted, and stop it."""
    if spec.get("url"):
        print("This server runs somewhere else, so try it from the coding agent: ask for one of its tools by name")
        return 0
    server = Server(spec, root)
    try:
        hello = server.send("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "ai-advisor", "version": "1"}})
        server.send("notifications/initialized", answer=False)
        print("STARTED  %s" % hello.get("serverInfo", {}).get("name", "the server"))
        tools = server.send("tools/list").get("tools", [])
        for tool in tools:
            hints = tool.get("annotations") or {}
            kind = "says it only reads" if hints.get("readOnlyHint") else "may change things" if hints else "does not say whether it changes things"
            print("  TOOL   %s (%s): %s" % (tool["name"], kind, " ".join(tool.get("description", "NO DESCRIPTION, so no agent knows when to use it").split())[:160]))
        lacking = [t for t in spec.get("tools", []) if t not in [x["name"] for x in tools]]
        if lacking:
            print("MISSING  promised in MCP.json, but the server does not have: %s" % ", ".join(lacking))
        bad = bool(lacking) or not tools
        if call:
            result = server.send("tools/call", {"name": call, "arguments": given})
            print("CALLED   %s: %s\n%s" % (call, "error" if result.get("isError") else "ok", "\n".join(
                c.get("text", "[%s]" % c.get("type")) for c in result.get("content", []))[:3000]))
            bad = bad or bool(result.get("isError"))
        reads = [t["name"] for t in tools if (t.get("annotations") or {}).get("readOnlyHint")] or [t["name"] for t in tools]
        print("PROBLEM: see above" if bad else "WORKS" if call else "STARTS, BUT NOT TRIED: nothing was looked up yet. Add --call %s --with '{…}' with real "
              "values" % reads[0])
        return 1 if bad else 0
    finally:
        server.run.stdin.close()
        try:
            server.run.wait(5)
        except subprocess.TimeoutExpired:
            server.run.kill()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("action", choices=("try",))
    p.add_argument("name", help="the component")
    p.add_argument("--part", help="which part of a bundle")
    p.add_argument("--call", metavar="TOOL", help="also call this tool")
    p.add_argument("--with", dest="given", default="{}", metavar="JSON", help="what to give the tool, such as '{\"id\": 42}'")
    p.add_argument("--root", default=".", help="project folder (default: current folder)")
    args = p.parse_args()
    record, source = load(args.root, args.name), workspace(args.root, args.name) / "src"
    parts = [x["name"] for x in record.get("parts", []) if x["kind"] == "mcp"]
    part = args.part or (parts[0] if parts else None)
    spec, errors = read_spec((source / part if part else source) / "MCP.json")
    if errors:
        raise Problem("\n".join(errors))
    try:
        given = json.loads(args.given)
    except ValueError as error:
        raise Problem("--with is not JSON: %s" % error)
    return attempt(spec, Path(args.root).resolve(), args.call, given)


if __name__ == "__main__":
    run(main)
