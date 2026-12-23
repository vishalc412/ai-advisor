#!/usr/bin/env python3
"""How each coding agent wants its files. Run it to see what the chosen coding agents support."""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import OLD_NAMES, Problem, as_list, plain_name, quoted, read_text, run  # noqa: E402

DATA = json.loads((Path(__file__).resolve().parent / "hosts.json").read_text(encoding="utf-8"))
HOSTS = DATA["hosts"]
ACCESS = ("read", "check", "edit", "run", "all")
GETS = {"read": ("read",), "check": ("read", "run"), "edit": ("read", "edit"), "run": ("read", "edit", "run")}  # which tools come with each
TOOLS = {
    "claude": {"read": ["Read", "Grep", "Glob"], "edit": ["Edit", "Write"], "run": ["Bash"],
               "web": ["WebSearch", "WebFetch"], "server": "mcp__%s__*"},
    "copilot": {"read": ["read", "search"], "edit": ["edit"], "run": ["execute"], "web": ["web"], "server": "%s/*"},
    "gemini": {"read": ["read_file", "list_directory", "glob", "grep_search"], "edit": ["replace", "write_file"],
               "run": ["run_shell_command"], "web": ["google_web_search", "web_fetch"], "server": "mcp_%s_*"},
}
TIERS = {"inherit": "inherit", "fast": "haiku", "balanced": "sonnet", "strongest": "opus"}
EFFORT = ("low", "medium", "high")
AGENT_FIELDS = {"name", "description", "access", "model", "effort", "max-turns", "connections", "skills"} | {
    "model-" + h for h, d in HOSTS.items() if d["agent"]}
SKILL_FIELDS = {"invocation", "display-name", "short-description"}  # read by the builder, never copied as they are
READS_AGENTS_MD = {"copilot", "cursor", "windsurf", "codex", "pi"}


ALONE = {"claude": "CLAUDE.md", "gemini": "GEMINI.md", "copilot": ".github/copilot-instructions.md"}  # read by one coding agent only


def parse_hosts(value):
    hosts = list(HOSTS) if value == "all" else as_list(value)
    if not hosts or set(hosts) - set(HOSTS):
        raise Problem("coding agents must be all, or a comma list of: " + ", ".join(HOSTS))
    return hosts


def tools(style, access, connections):
    """The exact tool list for one host, or None when the agent gets everything."""
    if access == "all":
        return None
    names, out = TOOLS[style], []
    for level in GETS[access]:
        out += names[level]
    for item in connections:
        out += names["web"] if item == "web" else [names["server"] % item]
    return out


def check_agent_fields(fields):
    errors = ["AGENT.md: unknown field %r" % f for f in sorted(set(fields) - AGENT_FIELDS)]
    if fields.get("access") not in ACCESS:
        errors.append("AGENT.md: needs access: read, check, edit, run or all")
    if fields.get("model", "inherit") not in TIERS:
        errors.append("AGENT.md: model must be %s; name an exact model with model-<coding agent>" % ", ".join(TIERS))
    if fields.get("effort", "low") not in EFFORT:
        errors.append("AGENT.md: effort must be low, medium or high")
    if not re.fullmatch(r"[1-9]\d{0,2}", fields.get("max-turns", "1")):
        errors.append("AGENT.md: max-turns must be a number from 1 to 999")
    for item in as_list(fields.get("connections", "")) + as_list(fields.get("skills", "")):
        if not re.fullmatch(r"[A-Za-z0-9][\w-]*", item):
            errors.append("AGENT.md: %r is not a usable connection or skill name" % item)
    return errors


def agent_file(host, fields, body):
    """One native agent file."""
    style, name, description = HOSTS[host]["agent"]["format"], fields["name"], quoted(fields["description"])
    access, connections = fields["access"], as_list(fields.get("connections", ""))
    exact, tier, effort = fields.get("model-" + host), fields.get("model", "inherit"), fields.get("effort")
    if style == "codex":
        head = ["name = %s" % quoted(name), "description = %s" % description]
        head += ["model = %s" % quoted(exact)] if exact else []
        head += ["model_reasoning_effort = %s" % quoted(effort)] if effort else []
        if access != "all":
            head.append("sandbox_mode = %s" % quoted("read-only" if access in ("read", "check") else "workspace-write"))
        safe = body.replace("\\", "\\\\").replace('"""', '""\\"')
        safe = re.sub("[\x00-\x08\x0b-\x1f\x7f]", lambda m: "\\u%04x" % ord(m[0]), safe)
        return "\n".join(head) + '\ndeveloper_instructions = """\n%s"""\n' % (safe if safe.endswith("\n") else safe + "\n")
    head = ["name: %s" % plain_name(name), "description: %s" % description]
    if style == "cursor":
        head += ["readonly: true"] if access in ("read", "check") else []
    else:
        allowed = tools(style, access, connections)
        if allowed is not None:
            head.append("tools: %s" % (", ".join(allowed) if style == "claude" else json.dumps(allowed)))
    if exact or style == "claude":
        head.append("model: %s" % (quoted(exact) if exact else TIERS[tier]))
    if style == "claude":
        head += ["effort: %s" % effort] if effort else []
        head += ["skills: %s" % json.dumps(as_list(fields["skills"]))] if fields.get("skills") else []
    if fields.get("max-turns") and style in ("claude", "gemini"):
        head.append("%s: %s" % ("maxTurns" if style == "claude" else "max_turns", fields["max-turns"]))
    return "---\n" + "\n".join(head) + "\n---\n\n" + body


def agent_notes(hosts, fields):
    """Everything the developer asked for that a chosen coding agent cannot keep."""
    def those(test):
        return ", ".join(HOSTS[h]["label"] for h in hosts if test(h))

    native = {h for h in hosts if HOSTS[h]["agent"]}
    access, connections, notes = fields["access"], as_list(fields.get("connections", "")), []
    rows = [
        (those(lambda h: h not in native), "written as a skill, so nothing limits its tools, model or turns; other coding "
                                           "agents that read .agents/skills will see it too"),
        (fields.get("model", "inherit") != "inherit" and
         those(lambda h: h in native - {"claude"} and not fields.get("model-" + h)),
         "uses the session's model; set model-<coding agent> to choose one"),
        (fields.get("max-turns") and those(lambda h: h in native - {"claude", "gemini"}),
         "cannot cap turns, so the limit must also be in the agent's own instructions"),
        (fields.get("skills") and those(lambda h: h in native - {"claude"}),
         "cannot load skills into an agent, so its instructions must name them"),
        (access == "edit" and "codex" in hosts and HOSTS["codex"]["label"], "editing also allows commands in the workspace"),
        (access in ("edit", "run") and "cursor" in hosts and HOSTS["cursor"]["label"],
         "only read and check can be limited, so this agent gets the default tools"),
        (access == "check" and those(lambda h: h in native & {"claude", "copilot", "gemini"}),
         "it has no tool to edit, but a command can still change a file. Name the commands it may run in its instructions, and lock what must not change"),
        (access == "check" and those(lambda h: h in ("codex", "cursor")),
         "commands run in its read-only mode, so a test that writes a file may fail there"),
        (connections and access != "all" and those(lambda h: h in ("codex", "cursor")),
         "connections are not limited to the ones you listed"),
    ]
    notes += ["%s: %s" % (who, what) for who, what in rows if who]
    servers = [c for c in connections if c != "web"]
    if servers:
        notes.append("Set up %s in each coding agent first. A connection can change outside data even when access is "
                     "read, so prefer a read-only account" % ", ".join(servers))
    return notes


def openai_yaml(name, fields):
    """Codex's own display and policy file for a skill."""
    title = fields.get("display-name") or name.replace("-", " ").capitalize()
    short = fields.get("short-description") or fields["description"]
    if len(short) > 64:
        short = short[:63].rsplit(" ", 1)[0].rstrip(".,;:") + "…"
    out = ["interface:", "  display_name: %s" % quoted(title), "  short_description: %s" % quoted(short),
           "  default_prompt: %s" % quoted("Use $%s to help with this." % name)]
    if fields.get("invocation") == "manual":
        out += ["policy:", "  allow_implicit_invocation: false"]
    return "\n".join(out) + "\n"


def has_section(file, name):
    """Does this shared file hold this component's text from an earlier build?"""
    text = read_text(file) if file.is_file() else ""
    return any("<!-- %s:%s:start -->" % (tool, name) in text for tool in ("ai-advisor", *OLD_NAMES))


def instruction_files(root, name, text, patterns, hosts):
    """Return (whole files, sections for shared files, notes). An earlier copy of the text elsewhere is never left to contradict it."""
    whole, shared, notes = placed(root, name, text, patterns, hosts)
    shared = {path: [section] for path, section in shared.items()}
    for path, host in [("AGENTS.md", None)] + [(p, h) for h, p in ALONE.items()]:
        if any(n == name for n, _ in shared.get(path, [])) or not has_section(Path(root) / path, name):
            continue
        if host in hosts:  # it reads the text from its new place
            shared.setdefault(path, []).append((name, None))
        else:
            shared.setdefault(path, []).append((name, limited(text, patterns)))
            notes.append("%s still holds this text from an earlier build, so it was brought up to date too" % path)
    return whole, shared, notes


def limited(text, patterns):
    """For a file that is always loaded: say in words which files the text is about."""
    return "_Applies only to: %s_\n\n%s" % (", ".join("`%s`" % p for p in patterns), text) if patterns else text


def sections(file):
    """The names of the components that have text in this shared file."""
    text = read_text(file) if file.is_file() else ""
    return {n for n in re.findall(r"<!-- (?:%s):([\w-]+):start -->" % "|".join(("ai-advisor", *OLD_NAMES)), text)} - {"shared-instructions"}


def placed(root, name, text, patterns, hosts):
    """Return (whole files, sections for shared files, notes), keeping one copy of the text wherever possible."""
    whole, shared, notes, left = {}, {}, [], set(hosts)
    if patterns:
        listed = json.dumps(patterns, ensure_ascii=False)
        joined = quoted(",".join(patterns))
        for host, path, head in (
                ("claude", ".claude/rules/%s.md", "paths: %s" % listed),
                ("copilot", ".github/instructions/%s.instructions.md", "applyTo: %s" % joined),
                ("cursor", ".cursor/rules/%s.mdc", "globs: %s\nalwaysApply: false" % ",".join(patterns))):
            if host in left:
                whole[path % name] = "---\n%s\n---\n\n%s" % (head, text)
                left.discard(host)
        if left:
            notes.append("%s: cannot limit instructions to some files here, so they load every time" %
                         ", ".join(HOSTS[h]["label"] for h in hosts if h in left))
            text = limited(text, patterns)
    if not left:
        return whole, shared, notes
    has = {f: (Path(root) / f).is_file() for f in ("AGENTS.md", "CLAUDE.md")}
    alone = ALONE
    if len(left) == 1 and not has["AGENTS.md"] and left <= set(alone):
        shared[alone[left.pop()]] = (name, text)
        return whole, shared, notes
    if left == {"claude"} and has["CLAUDE.md"] and not has_section(Path(root) / "AGENTS.md", name):
        shared["CLAUDE.md"] = (name, text)
        return whole, shared, notes
    shared["AGENTS.md"] = (name, text)
    for host, path, line in (("claude", "CLAUDE.md", "@AGENTS.md"), ("gemini", "GEMINI.md", "@./AGENTS.md")):
        file = Path(root) / path
        existing = read_text(file) if file.is_file() else ""
        if host in left and (line not in existing or ":shared-instructions:start -->" in existing):
            shared[path] = ("shared-instructions", line)
    if shared.keys() & {"CLAUDE.md", "GEMINI.md"}:
        notes.append("AGENTS.md holds the text; the other files import it, so there is one copy to maintain")
    return whole, shared, notes


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("hosts", help="all, or a comma list of: " + ", ".join(HOSTS))
    hosts = parse_hosts(p.parse_args().hosts)
    print("Checked %s. Anything not marked yes needs raising with the developer.\n" % DATA["checked"])
    print("| Feature | %s |" % " | ".join(HOSTS[h]["label"] for h in hosts))
    print("|---|%s" % ("---|" * len(hosts)))
    for key, label in DATA["features"].items():
        print("| %s | %s |" % (label, " | ".join(HOSTS[h]["support"][key] for h in hosts)))
    for h in hosts:
        if HOSTS[h].get("note"):
            print("\n%s: %s" % (HOSTS[h]["label"], HOSTS[h]["note"]))
    return 0


if __name__ == "__main__":
    run(main)
