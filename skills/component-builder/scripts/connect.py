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
from common import Problem, load, quoted, read_json, read_text, run, workspace  # noqa: E402
from formats import HOSTS  # noqa: E402

FIELDS = {"command", "args", "env", "url", "headers", "tools"}
PLACES = {"claude": ".mcp.json", "copilot": ".mcp.json", "cursor": ".cursor/mcp.json", "gemini": ".gemini/settings.json",
          "codex": ".codex/config.toml"}
VARIABLE = re.compile(r"\$\{([A-Z][A-Z0-9_]*)\}")
EXAMPLE = '{"command": "python3", "args": ["tools/bookings/server.py"], "env": ["BOOKINGS_URL"], "tools": ["find_booking"]}'


def read_spec(file):
    """The one description of a server, which holds names of secrets and never their values."""
    if not file.is_file():
        raise Problem("write %s first, such as %s" % (file, EXAMPLE))
    spec, errors = read_json(file), []
    errors += ["MCP.json: unknown field %r; the fields are: %s" % (k, ", ".join(sorted(FIELDS))) for k in spec if k not in FIELDS]
    if bool(spec.get("command")) == bool(spec.get("url")):
        errors.append("MCP.json: needs either command (a program on this computer) or url (a server somewhere else)")
    if not isinstance(spec.get("env", []), list) or any(not re.fullmatch(r"[A-Za-z_]\w*", str(v)) for v in spec.get("env", [])):
        errors.append("MCP.json: env is a list of variable names, such as [\"BOOKINGS_URL\"]. Never write a value: this file is committed")
    if not isinstance(spec.get("args", []), list) or not isinstance(spec.get("headers", {}), dict):
        errors.append("MCP.json: args is a list and headers is an object")
    elif [v for k, v in spec.get("headers", {}).items() if re.search("auth|key|token|secret", k, re.I) and not VARIABLE.search(str(v))]:
        errors.append("MCP.json: a header holds a secret itself; write it as ${NAME_OF_THE_VARIABLE}")
    if re.search(r"://[^/\s:@]+:[^/\s@$]+@", json.dumps(spec)):
        errors.append("MCP.json: an address holds a password; pass it in an environment variable")
    return spec, errors


def entry(host, spec):
    """One server in the words of one coding agent."""
    mark = {"cursor": "${env:%s}", "gemini": "$%s"}.get(host, "${%s}")
    if spec.get("url"):
        out = {"httpUrl": spec["url"]} if host == "gemini" else {"url": spec["url"]} if host == "cursor" else {"type": "http", "url": spec["url"]}
        if spec.get("headers"):
            out["headers"] = {k: VARIABLE.sub(lambda m: mark % m[1], v) for k, v in spec["headers"].items()}
    else:
        out = {} if host in ("cursor", "gemini") else {"type": "stdio"}
        out.update({"command": spec["command"], "args": spec.get("args", [])})
        if spec.get("env"):
            out["env"] = {v: mark % v for v in spec["env"]}
    return out


def wire(text, host, name, spec, both=False):
    """The settings file with this server in it, and everything else as it was."""
    if host == "codex":
        start, end = "# ai-advisor:%s:start" % name, "# ai-advisor:%s:end" % name
        text = re.sub(r"\n*%s\n.*?%s\n?" % (re.escape(start), re.escape(end)), "\n", text, flags=re.S)
        if re.search(r"^\[mcp_servers\.%s\]" % re.escape(name), text, re.M):
            raise Problem(".codex/config.toml already has a server named %s; rename yours or take the old one out" % name)
        lines = [start, "[mcp_servers.%s]" % name]
        if spec.get("url"):
            lines.append("url = %s" % quoted(spec["url"]))
            token = re.fullmatch(r"Bearer \$\{(\w+)\}", spec.get("headers", {}).get("Authorization", ""))
            lines += ["bearer_token_env_var = %s" % quoted(token[1])] if token else []
        else:
            lines += ["command = %s" % quoted(spec["command"]), "args = %s" % json.dumps(spec.get("args", []))]
            lines += ["env_vars = %s" % json.dumps(spec["env"])] if spec.get("env") else []
        return (text.strip("\n") + "\n\n" if text.strip() else "") + "\n".join(lines + [end]) + "\n"
    try:
        data = json.loads(text) if text.strip() else {}
        servers = data.setdefault("mcpServers", {})
        servers[name] = dict(entry(host, spec), **({"tools": ["*"]} if both else {}))
    except (ValueError, AttributeError, TypeError):
        raise Problem("%s is not plain JSON in the shape its coding agent expects, so the server cannot be added safely; tidy it by hand first" % PLACES[host])
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def connected(root, name, spec, hosts, pending):
    """Return (settings files, notes). Another part of the same build may already have changed a file: that text is in pending."""
    out, notes = dict(pending), []
    for host in hosts:
        path = PLACES.get(host)
        if not path:
            notes.append("%s: keeps its servers outside the project, so each person adds %s there" % (HOSTS[host]["label"], name))
        elif not (host == "claude" and "copilot" in hosts):  # they share a file
            file = Path(root) / path
            out[path] = wire(out[path] if path in out else read_text(file) if file.is_file() else "", host, name, spec, host == "copilot")
    wanted = spec.get("env", []) + VARIABLE.findall(json.dumps(spec.get("headers", {})))
    if wanted:
        notes.append("Each person sets %s in their own environment before starting the coding agent. Never commit the value" % ", ".join(dict.fromkeys(wanted)))
    notes.append("The coding agent asks each person once whether to trust the new server %s; it does nothing until then" % name)
    return out, notes


class Server:
    """A running server that speaks MCP on its input and output."""

    def __init__(self, spec, root):
        lacking = [v for v in spec.get("env", []) if v not in os.environ]
        if lacking:
            print("NOTE  not set here: %s. The server may refuse to start" % ", ".join(lacking))
        try:
            self.run = subprocess.Popen([spec["command"], *spec.get("args", [])], cwd=root, text=True, encoding="utf-8",
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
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
        print("WORKS" if not bad else "PROBLEM: see above")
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
