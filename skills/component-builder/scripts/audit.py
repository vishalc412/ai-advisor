#!/usr/bin/env python3
"""Review the skills, agents and instruction files a project already has. Free, offline, changes nothing."""
import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402
from common import HOME, OLD_NAMES, Problem, home, read_json, lines_outside_code, run, split_frontmatter  # noqa: E402

SKILL_HOMES = (".claude/skills", ".agents/skills", ".github/skills", ".cursor/skills", ".gemini/skills", "skills")
AGENTS = (".claude/agents/**/*.md", ".github/agents/*.md", ".cursor/agents/*.md", ".gemini/agents/*.md",
          ".codex/agents/*.toml")
INSTRUCTIONS = (".claude/CLAUDE.md", ".github/copilot-instructions.md", ".github/instructions/**/*.instructions.md",
                ".claude/rules/**/*.md", ".cursor/rules/**/*.mdc", ".cursorrules", ".windsurf/rules/*.md")
ANYWHERE = ("CLAUDE.md", "AGENTS.md", "GEMINI.md")
SKIP = {".git", "node_modules", "vendor", "dist", "build", ".venv", "venv", HOME, *("." + n for n in OLD_NAMES)}
SKILL_LIMITS = (500, 5000)  # the Agent Skills guidance; this tool's own builds stay under 100 lines
INSTRUCTION_LINES = 200     # Claude Code's guidance for CLAUDE.md
VAGUE = re.compile(r"best practices?|(?:clean|readable|maintainable|robust) code|step by step|be thorough|attention to detail|high[- ]quality|production[- ]ready|world[- ]class|be careful|"
                   r"as appropriate|handle errors properly", re.I)
PATH = re.compile(r"`((?:[\w.-]+/)+[\w-]+\.\w{1,5})`")
IMPORT = re.compile(r"(?:^|\s)@((?:\.{0,2}/)?[\w./-]+\.md)\b")
NPM = re.compile(r"\b(npm|pnpm|yarn|bun) run (?:--?[\w=-]+ )*((?!-)[\w:.-]*\w)(?![\w:.*/-])|\b(pnpm|yarn|bun) ([\w-]+:[\w:-]*\w)(?![\w:.*/@-])")
RUNS = re.compile(r"\b(?:python3?|node|bash|sh|ruby|tsx|ts-node|php|perl|bun run)(?: --?[\w=-]+)* (?:\./)?((?:[\w.-]+/)*[\w.-]+\.(?:py|sh|[mc]?js|ts|rb|php|pl))(?![\w/])")
MAKE = re.compile(r"(?:^|`)\s*(?:\$ )?make ([a-z][\w-]*)(?=`|\s*$|\s+#)")
CREATES = re.compile(r"\b(?:create|write|generate|add|new)\b", re.I)
PRODUCED = {"dist", "build", "out", "target", "node_modules", "vendor"}
LOCKFILES = {"package-lock.json": "npm", "pnpm-lock.yaml": "pnpm", "yarn.lock": "yarn", "bun.lock": "bun", "bun.lockb": "bun"}
MANAGER = re.compile(r"\b(npm|pnpm|yarn|bun)(?= (?:install|i|ci|add|run|test|remove)\b)|\b[Uu]se (npm|pnpm|yarn|bun)\b")
REFUSES = re.compile(r"\b(?:never|not|don't|instead|no)\b", re.I)
# What a coding agent reads for every task. Copilot and Cursor combine their files, so a repeated rule is paid for twice.
ALWAYS = (("GitHub Copilot", (".github/copilot-instructions.md", "AGENTS.md")),
          ("Cursor", (".cursorrules", ".cursor/rules/", "AGENTS.md")), ("Claude Code", ("CLAUDE.md", ".claude/CLAUDE.md", ".claude/rules/")),
          ("Gemini CLI", ("GEMINI.md",)), ("Windsurf", (".windsurf/rules/", "AGENTS.md")), ("AGENTS.md alone", ("AGENTS.md",)))
ELSEWHERE = re.compile(r"--(?:prefix|workspaces?|filter|cwd|dir|recursive)\b|\s-[wCFr]\b|\bcd ")  # another package.json counts
RISK, FIX, IMPROVE = "RISK", "FIX", "IMPROVE"


def risks(text):
    found = [(RISK, why) for why in check.dangers(text)]
    return found + ([(RISK, "contains hidden Unicode characters")] if check.HIDDEN.search(text) else [])


def vague(text):
    found = ["line %d" % n for n, line in lines_outside_code(text) if VAGUE.search(line)]
    return [(IMPROVE, "general advice the model already has (%s); replace it with your own rule or delete it"
             % ", ".join(found[:5]))] if found else []


def audit_skill(root, folder):
    files = check.read_folder(folder)
    errors, warnings = check.lint_skill(files, folder.name, limits=SKILL_LIMITS)
    texts = [t for t in map(check.as_text, files.values()) if t]
    found = [f for t in texts for f in risks(t)]
    found += [(FIX, e) for e in errors if not any(e.endswith(why) for _, why in found)]
    found += [(IMPROVE, w) for w in warnings] + vague(check.as_text(files.get("SKILL.md", b"")) or "")
    if not (folder / "evals").is_dir() and not any(
            p.is_dir() for p in (root / HOME / folder.name / "evals", root / "evals")):
        found.append((IMPROVE, "has no test cases, so nobody can tell whether a change helps or hurts"))
    return found


def audit_agent(path, text):
    found = risks(text)
    if path.suffix == ".toml":
        try:
            import tomllib  # Python 3.11 and later
            tomllib.loads(text)
        except ImportError:
            pass
        except ValueError as error:
            found.append((FIX, "is not valid TOML, so Codex cannot load it: %s" % error))
        if not re.search(r"^description\s*=", text, re.M):
            found.append((FIX, "has no description, so nothing says when to use it"))
        if not re.search(r"^sandbox_mode\s*=", text, re.M):
            found.append((IMPROVE, "sets no sandbox_mode, so it gets the session's access"))
        return found + vague(text)
    fields, body = split_frontmatter(text)
    description = fields.get("description", "")
    if not description:
        found.append((FIX, "has no description, so nothing says when to use it"))
    elif not check.TRIGGER.search(description):
        found.append((IMPROVE, "description never says when to use it"))
    if fields.get("permissionMode") == "bypassPermissions":
        found.append((RISK, "runs with permission checks switched off"))
    if ".cursor" in path.parts:
        if fields.get("readonly") != "true":
            found.append((IMPROVE, "is not read-only; add readonly: true if it only reviews"))
    elif fields.get("tools", "*").strip("[]\"' ") == "*" and not fields.get("disallowedTools"):
        found.append((IMPROVE, "can use every tool; list only the ones this job needs"))
    if not body.strip():
        found.append((FIX, "has no instructions"))
    elif not re.search(r"\b(report|return|output|respond)", body, re.I):
        found.append((IMPROVE, "never says what to report back"))
    return found + vague(body)


def commands(root, path, text, source=None):
    """Commands that cannot work here: a script or a file that is not there, or another package manager than the project uses."""
    found, known = [], scripts(root, path)
    targets = make_targets(root)
    for number, line in enumerate(text.splitlines(), 1):
        if ELSEWHERE.search(line):
            continue
        for tool, name, short, direct in NPM.findall(line) if known is not None else ():
            if (name or direct) not in known[0] and not ((tool or short) in ("yarn", "bun") and (name or direct) in known[1]) and not (
                    tool == "bun" and re.search(r"\.[mc]?[jt]sx?$", name)):
                found.append((FIX, "line %d runs the script %s, which is not in package.json" % (number, name or direct)))
        for file in RUNS.findall(line) if not CREATES.search(line) else ():
            if not PRODUCED & set(file.split("/")) and not (Path(root) / file).exists() and not (path.parent / file).exists() and not any(
                    p.as_posix().endswith("/" + file) for p in (source.rglob("*") if source else ())):
                found.append((FIX, "line %d runs %s, which does not exist" % (number, file)))
        for name in MAKE.findall(line):
            if targets and name not in targets:
                found.append((FIX, "line %d runs make %s, which is not in the Makefile" % (number, name)))
            elif targets is not None and source and not targets:
                found.append((IMPROVE, "line %d runs make %s, but there is no Makefile here; is that right?" % (number, name)))
    locks = {tool for name, tool in LOCKFILES.items() if (Path(root) / name).is_file()}
    for number, line in enumerate(text.splitlines(), 1):
        used = {a or b for a, b in MANAGER.findall(line)}
        if len(locks) == 1 and used and not used & locks and not REFUSES.search(line):
            found.append((FIX, "line %d says %s, but the project uses %s" % (number, "/".join(sorted(used)), *locks)))
    return found


def audit_instructions(root, path, text):
    found, lines = risks(text), len(text.splitlines())
    if lines > INSTRUCTION_LINES:
        found.append((IMPROVE, "%d lines, loaded again and again; keep what most tasks need (under %d) and move the rest to "
                               "skills or path-scoped rules" % (lines, INSTRUCTION_LINES)))
    found += commands(root, path, text)
    for number, line in lines_outside_code(text):
        for target in PATH.findall(line):
            if not (root / target).exists() and not (path.parent / target).exists():
                found.append((FIX, "line %d mentions %s, which does not exist" % (number, target)))
        for target in IMPORT.findall(re.sub(r"`[^`]*`", "", line)):
            if not (path.parent / target).exists():
                found.append((FIX, "line %d imports %s, which does not exist" % (number, target)))
    return found + vague(text)


def scripts(root, path):
    """The scripts of the nearest package.json, and the programs of its packages. None when that cannot be told."""
    for folder in path.parents:
        if (folder / "package.json").is_file():
            try:
                data = json.loads((folder / "package.json").read_text(encoding="utf-8"))
                packages = [p for key in ("dependencies", "devDependencies", "optionalDependencies") for p in data.get(key, {})]
                programs = {p.split("/")[-1] for p in packages} | ({"tsc"} if "typescript" in packages else set())
                programs |= {"playwright"} if "@playwright/test" in packages else set()
                programs |= {p.name for p in (folder / "node_modules/.bin").glob("*")}
                return set(data.get("scripts", {})) | {"start"}, programs
            except (AttributeError, TypeError, ValueError):
                return None
        if folder == root:
            return None
    return None


def make_targets(root):
    """The targets of the Makefile, or None when they cannot be told."""
    file = next((Path(root) / n for n in ("GNUmakefile", "makefile", "Makefile") if (Path(root) / n).is_file()), None)
    text = file.read_text(encoding="utf-8", errors="replace") if file else ""
    if not file:
        return set()
    if re.search(r"^\s*-?include\b|^[^\t#=]*%[^=]*:|^\$\(", text, re.M):
        return None
    return {t for line in re.findall(r"^([^\s#:=][^#:=\n]*):(?!=)", text, re.M) for t in line.split()}


def rules(text):
    """Lines long enough that seeing them twice means a copy. What a build of this tool wrote is a copy on purpose."""
    text = re.sub(r"(?s)<!-- (ai-advisor:[\w-]+):start -->.*?<!-- \1:end -->", "", text)
    return {line.strip(" -*#").casefold() for _, line in lines_outside_code(text) if len(line.split()) >= 6}


def discover(root):
    skills = [p.parent for home in SKILL_HOMES for p in sorted((root / home).glob("*/SKILL.md"))]
    agents = sorted({p for pattern in AGENTS for p in root.glob(pattern) if p.is_file()})
    texts = {p for pattern in INSTRUCTIONS for p in root.glob(pattern) if p.is_file()}
    for folder, names, files in os.walk(root):
        names[:] = [n for n in names if n not in SKIP]
        texts |= {Path(folder) / f for f in files if f in ANYWHERE}
    return skills, agents, sorted(texts)


def read(path):
    text = check.as_text(path.read_bytes())
    if text is None:
        raise Problem("is not UTF-8 text")
    return text.replace("\r\n", "\n")


def across(root, skills, texts):
    """Problems no single file shows: copies that drifted, rival descriptions, repeated rules."""
    found, seen = [], {}
    for folder in skills:
        seen.setdefault(folder.name, []).append(folder)
    for name, folders in seen.items():
        contents = [{k: v for k, v in check.read_folder(f).items() if k != "agents/openai.yaml"} for f in folders]
        if any(c != contents[0] for c in contents[1:]):
            found.append((FIX, "the copies of skill %s differ: %s" % (
                name, ", ".join(f.relative_to(root).as_posix() for f in folders))))
    described = {}
    for name, folders in seen.items():
        described[name] = check.descriptions(folders[0].parent).get(name, "")
    names = sorted(described)
    for i, one in enumerate(names):
        for two in names[i + 1:]:
            score = check.overlap(described[one], described[two])
            if score >= 0.4:
                found.append((IMPROVE, "skills %s and %s have similar descriptions (%d%% shared words); an agent may pick "
                                       "the wrong one" % (one, two, score * 100)))
    ours = {root / p for state in home(root).glob("*/built.json") for p in read_json(state)}
    items = sorted((p, rules(t)) for p, t in texts.items() if p not in ours)
    for i, (one, a) in enumerate(items):
        for two, b in items[i + 1:]:
            if len(a & b) >= 3:
                found.append((IMPROVE, "%s and %s repeat %d rules; keep one copy and import it" % (
                    one.relative_to(root).as_posix(), two.relative_to(root).as_posix(), len(a & b))))
    return found


def every_task(root, texts):
    """Files and words each coding agent loads before it starts, in the project's top folder."""
    out, here = [], {p.relative_to(root).as_posix(): t for p, t in texts.items()}
    for agent, homes in ALWAYS:
        mine = []
        for name, text in here.items():
            if name in homes or any(h.endswith("/") and name.startswith(h) for h in homes):
                meta = split_frontmatter(text)[0] if name.endswith((".mdc", ".md")) else {}
                scoped = str(meta.get("alwaysApply", "")).lower() != "true" if name.endswith(".mdc") else bool(meta.get("paths"))
                if not scoped:
                    mine.append((name, text))
        if not mine or agent != "AGENTS.md alone" and all(n == "AGENTS.md" for n, _ in mine):
            continue
        for name, text in list(mine):  # one level of imports, as in CLAUDE.md with @AGENTS.md
            mine += [(t, here[t]) for t in IMPORT.findall(text) if t in here and t not in dict(mine)]
        lines = [r for _, t in mine for r in rules(t)]
        out.append("  %-15s %5d words in %d file(s)%s: %s" % (
            agent, sum(len(t.split()) for _, t in mine), len(mine),
            ", %d rule(s) read twice" % (len(lines) - len(set(lines))) if len(lines) > len(set(lines)) else "", ", ".join(n for n, _ in mine)))
    return out


def show(title, found):
    levels = {level for level, _ in found}
    verdict = "RISKY" if RISK in levels else "NEEDS WORK" if FIX in levels else "COULD BE BETTER" if found else "NOTHING FOUND"
    print("\n%s: %s" % (title, verdict))
    for level in (RISK, FIX, IMPROVE):
        for text in dict.fromkeys(t for l, t in found if l == level):
            print("  %-7s %s" % (level, text))
    return bool(levels & {RISK, FIX})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path", nargs="?", default=".", help="a project (default), one skill folder, or one file")
    path = Path(p.parse_args().path).resolve()
    if not path.exists():
        raise Problem("%s does not exist" % path)
    if path.name == "SKILL.md":
        path = path.parent
    root, whole = path if path.is_dir() else path.parent, False
    if (path / "SKILL.md").is_file():
        skills, agents, instructions = [path], [], []
    elif path.is_file():
        agent = path.parent.name == "agents" or bool(re.search(r"/\.(claude|github|cursor|gemini|codex)/agents/", path.as_posix()))
        skills, agents, instructions = [], [path] if agent else [], [] if agent else [path]
    else:
        whole = True
        skills, agents, instructions = discover(root)
    print("Found %d skill(s), %d agent(s), %d instruction file(s)" % (len(skills), len(agents), len(instructions)))
    bad, texts = False, {}
    jobs = [("skill", p, lambda p: audit_skill(root, p)) for p in skills]
    jobs += [("agent", p, lambda p: audit_agent(p, read(p))) for p in agents]
    jobs += [("instructions", p, lambda p: audit_instructions(root, p, texts.setdefault(p, read(p)))) for p in instructions]
    for kind, item, job in jobs:
        try:
            found = job(item)
        except (Problem, OSError) as error:
            found = [(FIX, str(error))]
        title = item.relative_to(root).as_posix() if item != root else item.name
        bad |= show("%s %s" % (kind, title), found)
    if whole and skills + agents + instructions:
        try:
            together, loaded = across(root, skills, texts), every_task(root, texts)
        except Problem as error:
            together, loaded = [(FIX, str(error))], []
        bad |= show("between files", together)
        if loaded:
            print("\nread for every task (Copilot, Cursor and Windsurf also read AGENTS.md):\n" + "\n".join(loaded))
    print("\nThese checks read form, not meaning. Judge conflicts, stale facts and usefulness yourself.")
    return 1 if bad else 0


if __name__ == "__main__":
    run(main)
