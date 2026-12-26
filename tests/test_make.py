"""The one-command build: design.json in, a working component out. python3 -m unittest tests.test_make"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_builder import SCRIPTS, Case  # noqa: E402

sys.path.insert(0, str(SCRIPTS))
import audit as audit_script  # noqa: E402
import check as check_script  # noqa: E402
import guard  # noqa: E402
import make as make_script  # noqa: E402
import record as records  # noqa: E402
import retro as retro_script  # noqa: E402

GUIDE = (SCRIPTS.parent / "references/building.md").read_text(encoding="utf-8")
DESIGN = json.loads(re.search(r"```json\n(.*?)```", GUIDE, re.S).group(1))
SKILL = re.search(r"```markdown\n(.*?)```", GUIDE, re.S).group(1)
SERVER = (SCRIPTS.parent / "assets/mcp-server.py").read_text(encoding="utf-8")


class Make(Case):
    def design(self, name="release", **changes):
        design = {k: v for k, v in dict(json.loads(json.dumps(DESIGN)), **changes).items() if v is not None}
        self.write(".ai-advisor/%s/design.json" % name, json.dumps(design))
        return design

    def src(self, text, path="SKILL.md", name="release"):
        self.write(".ai-advisor/%s/src/%s" % (name, path), text)

    def make(self, name="release", hosts="all", *more, code=0):
        return self.script("make.py", name, "--hosts", hosts, *more, code=code)

    def project(self):
        self.write("package.json", json.dumps({"scripts": {"gen:client": "x", "test": "y"}}))
        self.write("pnpm-lock.yaml", "")

    def files(self):
        return sorted(p.relative_to(self.root).as_posix() for p in self.root.rglob("*") if p.is_file())


class Skill(Make):
    def test_the_example_in_the_guide_builds(self):
        self.project()
        self.design()
        self.src(SKILL)
        out = self.make(hosts="copilot,cursor,claude")
        for folder in (".github/skills", ".agents/skills", ".claude/skills"):
            text = self.read(folder + "/release/SKILL.md")
            self.assertNotIn("<!--", text)
            self.assertIn("A pushed tag deploys", text.split("## Not yet proven")[1])
        self.assertNotIn("WARN", out)
        self.assertRegex(out, r"TRY IT, in a new chat:\n  GitHub Copilot +type /release\n  Cursor +type /release\n  Claude Code +type /release\n"
                              r"  For example: Release Harbor 1\.4\.0")
        self.assertIn("HELD", out)
        self.assertIn('"yes, word for word"'.replace("yes", "their yes"), self.read(".ai-advisor/release/DECISIONS.md"))

    def test_every_problem_comes_at_once_and_nothing_is_left_behind(self):
        self.design(goal=None, colour="red", recommended="a script", facts=[{"type": "repo", "text": "x"}, {"type": "guess", "text": "y"}],
                    never=[{"rule": "Never push"}], tests=[{"ask": "Release"}])
        before = self.files()
        out = self.make(code=2)
        for part in ("unknown field 'colour'", "goal is missing", "facts 1: a repo needs its source", "facts 2: type must be one of",
                     '"against"', "never 1: blocks is missing", "tests 1: checks is missing", "add a near miss"):
            self.assertIn(part, out)
        self.assertEqual(self.files(), before)
        self.design()
        self.src("---\nname: release\ndescription: Use when releasing.\n---\n\n- No source here.\n")
        self.make(code=1)
        self.assertFalse((self.root / ".ai-advisor/release/record.json").exists())  # not built, so not agreed either
        self.assertFalse((self.root / ".claude").exists())

    def test_another_choice_needs_what_they_were_told(self):
        against = {"gain": "alone", "risk": "cannot ask", "likelihood": "high", "undo": "easy", "safer": "a skill"}
        self.design(build="skill", recommended="a script")
        self.src(SKILL)
        self.project()
        self.assertIn('add "against"', self.make(code=2))
        self.design(build="skill", recommended="a script", against=dict(against, likelihood="often"))
        self.assertIn("likelihood must be", self.make(code=2))
        self.design(build="skill", recommended="a script", against=against)
        self.make()
        self.assertIn("cannot ask", self.read(".ai-advisor/release/DECISIONS.md"))
        self.design(build="skill", recommended="A. A skill (my pick)")  # the same thing in other words
        self.make()

    def test_a_hollow_skill_is_refused(self):
        self.project()
        self.design(never=None)
        head = "---\nname: release\ndescription: Use when someone releases Harbor.\n---\n\n"
        self.src(head + "- Follow best practices. <!-- E1 -->\n- Write clean code. <!-- E1 -->\n- Bump the version. <!-- E1 -->\n")
        self.assertIn("mostly general advice", self.make(code=1))
        self.src(head + "Bump the version everywhere.\n")
        self.assertIn("no line says where it comes from", self.make(code=1))
        self.src(head + "- Run `npm run ship`. <!-- E1 -->\n- Run `pnpm run gen:client`. <!-- E1 -->\n")
        out = self.make(code=1)
        self.assertIn("runs the script ship, which is not in package.json", out)
        self.assertIn("says npm, but the project uses pnpm", out)

    def test_the_tests_are_written_and_kept_in_step(self):
        self.project()
        self.design(tests=DESIGN["tests"] + [{"ask": "Release from my notes", "checks": ["Uses the date in the notes"], "files": {"notes/today.md": "1 May"},
                                                "saves": "out.md"}])
        self.src(SKILL)
        self.make()
        evals = self.root / ".ai-advisor/release/evals"
        self.assertEqual(sorted(p.name for p in evals.iterdir()),
                         ["01-release-harbor-1-4-0", "02-write-a-changelog-entry-for-last", "03-release-from-my-notes"])
        self.assertIn("tags: [should-trigger, output]", (evals / "01-release-harbor-1-4-0/prompt.md").read_text())
        near = (evals / "02-write-a-changelog-entry-for-last/graders/90-starts.md").read_text()
        self.assertIn("max: 0", near)
        pattern = re.search(r"input_match: '(.*)'", near).group(1)
        self.assertRegex('{"skill": "x:release"}', pattern)
        self.assertNotRegex('{"skill": "release-notes"}', pattern)
        self.assertEqual((evals / "03-release-from-my-notes/fixtures/notes/today.md").read_text(), "1 May")
        self.assertIn('{source: file, path: "out.md"}', "".join(p.read_text() for p in (evals / "03-release-from-my-notes/graders").glob("01*")))
        self.write(".ai-advisor/release/evals/by-hand/prompt.md", "---\ntags: [output]\n---\n\nMine\n")
        self.write(".ai-advisor/release/evals/by-hand/graders/01.md", "---\ntype: llm\n---\n\nIt works.\n")
        self.design()
        self.make()
        self.assertEqual(sorted(p.name for p in evals.iterdir()), ["01-release-harbor-1-4-0", "02-write-a-changelog-entry-for-last", "by-hand"])
        self.design(tests=[{"ask": "x", "checks": ["y"], "files": {"../out.txt": "z"}}])
        self.assertIn("leaves the project", self.make(code=2))

    def test_a_trial_first_is_kept_in_the_record(self):
        self.project()
        self.write(".ai-advisor/release/design.json", json.dumps({"goal": "g", "build": "skill", "tests": DESIGN["tests"]}))
        self.assertIn("prove.py release --before", self.script("make.py", "release", "--tests-only"))
        self.rec("trial", "--wrong", "forgot openapi.yaml", "--source", "two sessions", name="release")
        self.design()
        self.src(SKILL)
        self.make()
        self.assertIn("forgot openapi.yaml", self.read(".ai-advisor/release/DECISIONS.md"))

    def test_nothing_is_a_result_too(self):
        self.design(build="nothing", tests=None, never=None)
        self.assertIn("nothing gets built", self.make())
        self.assertEqual([f for f in self.files() if ".ai-advisor" not in f], [])

    def test_prompt_becomes_a_command_that_only_starts_by_name(self):
        self.design("standup", build="prompt", tests=None, never=None)
        self.src("Write my standup note. Three lines.\n", "PROMPT.md", "standup")
        out = self.make("standup", "copilot,codex")
        self.assertIn("disable-model-invocation: true", self.read(".github/skills/standup/SKILL.md"))
        self.assertIn("allow_implicit_invocation: false", self.read(".agents/skills/standup/agents/openai.yaml"))
        self.assertRegex(out, r"GitHub Copilot +type /standup\n  OpenAI Codex +type \$standup")

    def test_new_facts_do_not_take_back_the_yes(self):
        self.project()
        self.design()
        self.src(SKILL)
        self.make()
        self.assertIn("the approval stands", self.rec("evidence", "--type", "assumption", "--text", "Main is protected", name="release"))
        self.assertIn("READY", self.rec("gate", name="release"))
        self.script("build.py", "release", "--hosts", "claude")

    def test_only_a_real_difference_counts_as_an_override(self):
        def differs(one, two, builds=None):
            return records.overridden({"recommended": one, "chosen": two, "builds": builds})
        for one, two, builds in (("a skill", "Skill.", None), ("A. A skill (my pick)", "skill", "skill"), ("B", "b. An agent", "agent"),
                                 ("instructions", "a section in AGENTS.md", "instructions"), ("ask first", "Ask first!", None)):
            self.assertFalse(differs(one, two, builds), (one, two))
        for one, two, builds in (("skill", "agent", "agent"), ("A", "B", None), ("ask first", "never ask", None), ("a skill", "a skill and an agent", "bundle"),
                                 ("A. a script", "B. a script with a lock", None)):
            self.assertTrue(differs(one, two, builds), (one, two))


class Others(Make):
    def script_part(self, **changes):
        self.design("migrations", build="script", tests=None, never=None, **changes)
        self.src("print('ok')\n", "files/scripts/check.py", "migrations")

    def test_script_lands_in_the_project(self):
        self.script_part()
        self.assertIn("check is missing", self.make("migrations", code=2))
        self.script_part(check="python3 scripts/check.py")
        os.chmod(self.root / ".ai-advisor/migrations/src/files/scripts/check.py", 0o755)
        out = self.make("migrations")
        self.assertEqual(self.read("scripts/check.py"), "print('ok')\n")
        self.assertTrue(os.access(self.root / "scripts/check.py", os.X_OK))
        self.assertIn("NOW RUN THIS, and show the developer the result:\n  python3 scripts/check.py", out)
        for path, why in ((".cursor/hooks.json", "coding agent's settings"), (".agents/guards/x.py", "belongs to")):
            self.src("{}", "files/" + path, "migrations")
            self.assertIn(why, self.make("migrations", code=1))
            (self.root / ".ai-advisor/migrations/src/files" / path).unlink()
        self.src('API_KEY = "a1b2c3d4e5f6g7h8"\n', "files/scripts/check.py", "migrations")
        self.assertIn("seems to contain a key", self.make("migrations", code=1))
        self.write("scripts/other.py", "theirs")
        self.src("print('ok')\n", "files/scripts/check.py", "migrations")
        self.src("mine", "files/scripts/other.py", "migrations")
        self.make("migrations", code=2)
        self.assertEqual(self.read("scripts/other.py"), "theirs")

    def test_the_project_holds_the_only_copy(self):
        """A second copy under .ai-advisor/ was run by the project's own tests, and went stale."""
        self.script_part(check="python3 scripts/check.py")
        self.make("migrations")
        self.assertEqual([f for f in self.files() if f.endswith(".py")], ["scripts/check.py"])
        self.assertFalse((self.root / ".ai-advisor/migrations/src/files").exists())
        self.assertIn("\nscripts/check.py\n", self.read(".ai-advisor/migrations/src/FILES.txt"))
        self.write("scripts/check.py", "print('changed by the developer')\n")
        self.make("migrations")  # their change is the source now, not a clash
        self.assertIn("changed by the developer", self.read("scripts/check.py"))
        self.write("scripts/check.py", "print('changed again')\n")
        self.src("print('version two')\n", "files/scripts/check.py", "migrations")
        self.assertIn("were edited since", self.make("migrations", code=2))
        self.assertIn("changed again", self.read("scripts/check.py"))
        self.make("migrations", "all", "--replace")
        self.assertIn("version two", self.read("scripts/check.py"))
        self.src("mine\n", "files/scripts/more.py", "migrations")
        self.make("migrations")
        self.assertIn("scripts/check.py\nscripts/more.py\n", self.read(".ai-advisor/migrations/src/FILES.txt"))
        (self.root / "scripts/more.py").unlink()
        self.assertIn("names scripts/more.py, which is not in the project", self.make("migrations", code=1))
        self.write(".ai-advisor/migrations/src/FILES.txt", "../outside.py\n")
        self.assertIn("names ../outside.py", self.make("migrations", code=1))

    def server(self, hosts="all", code=0, **spec):
        self.design("bookings", build="mcp", tests=None, never=None)
        if not (self.root / "tools/bookings/server.py").exists():
            self.src(SERVER, "files/tools/bookings/server.py", "bookings")
        self.src(json.dumps(dict({"command": sys.executable, "args": ["tools/bookings/server.py"], "env": ["BOOKINGS_URL"], "tools": ["find_item"]}, **spec)),
                 "MCP.json", "bookings")
        return self.make("bookings", hosts, code=code)

    def test_server_is_connected_everywhere_and_answers(self):
        self.write(".mcp.json", '{"mcpServers": {"theirs": {"command": "x"}}, "other": 1}')
        self.write(".codex/config.toml", 'model = "m"\n\n[mcp_servers.theirs]\ncommand = "x"\n')
        out = self.server()
        self.server()  # a second build changes nothing
        shared = json.loads(self.read(".mcp.json"))
        self.assertEqual((shared["other"], sorted(shared["mcpServers"])), (1, ["bookings", "theirs"]))
        self.assertEqual(shared["mcpServers"]["bookings"]["env"], {"BOOKINGS_URL": "${BOOKINGS_URL}"})
        self.assertEqual(json.loads(self.read(".cursor/mcp.json"))["mcpServers"]["bookings"]["env"], {"BOOKINGS_URL": "${env:BOOKINGS_URL}"})
        self.assertEqual(json.loads(self.read(".gemini/settings.json"))["mcpServers"]["bookings"]["env"], {"BOOKINGS_URL": "$BOOKINGS_URL"})
        codex = self.read(".codex/config.toml")
        self.assertEqual((codex.count("[mcp_servers.bookings]"), codex.count("[mcp_servers.theirs]"), codex.count('model = "m"')), (1, 1, 1))
        self.assertIn('env_vars = ["BOOKINGS_URL"]', codex)
        self.assertIn("Windsurf / Devin Desktop: keeps its servers outside the project", out)
        self.assertIn("connect.py", out)
        said = self.script("connect.py", "try", "bookings", "--call", "find_item", "--with", '{"id": "1"}')
        self.assertIn("find_item (says it only reads)", said)
        self.assertIn('"state": "open"', said)
        self.assertIn("WORKS", said)
        self.assertIn("no item 7", self.script("connect.py", "try", "bookings", "--call", "find_item", "--with", '{"id": "7"}', code=1))
        self.assertIn("this tool takes: id", self.script("connect.py", "try", "bookings", "--call", "find_item", "--with", '{"nr": "7"}', code=1))

    def test_server_problems_are_named(self):
        self.assertIn("Never write a value", self.server(env=["BOOKINGS_URL=postgres://x"], code=1))
        self.assertIn("holds a password", self.server(args=["postgres://me:secret@host/db"], code=1))
        self.assertIn("a header holds a secret", self.server(command=None, args=[], env=[], url="https://x.example", headers={"Authorization": "Bearer abc"}, code=1))
        self.assertIn("needs either command", self.server(url="https://x.example", code=1))
        self.server(tools=["find_item", "cancel_item"])
        self.assertIn("MISSING  promised in MCP.json, but the server does not have: cancel_item", self.script("connect.py", "try", "bookings", code=1))
        self.src("print('hello')\n", "files/tools/bookings/server.py", "bookings")
        self.make("bookings", "claude")
        self.assertIn("printed something that is not MCP", self.script("connect.py", "try", "bookings", code=2))
        self.src("raise SystemExit('no database')\n", "files/tools/bookings/server.py", "bookings")
        self.make("bookings", "claude")
        self.assertIn("no database", self.script("connect.py", "try", "bookings", code=2))

    def test_remote_server(self):
        self.design("docs", build="mcp", tests=None, never=None)
        self.src('{"url": "https://x.example/mcp", "headers": {"Authorization": "Bearer ${DOCS_TOKEN}"}}', "MCP.json", "docs")
        out = self.make("docs")
        self.assertIn("Each person sets DOCS_TOKEN", out)
        self.assertEqual(json.loads(self.read(".mcp.json"))["mcpServers"]["docs"]["type"], "http")
        self.assertEqual(json.loads(self.read(".cursor/mcp.json"))["mcpServers"]["docs"]["headers"]["Authorization"], "Bearer ${env:DOCS_TOKEN}")
        self.assertIn("httpUrl", json.loads(self.read(".gemini/settings.json"))["mcpServers"]["docs"])
        self.assertIn('bearer_token_env_var = "DOCS_TOKEN"', self.read(".codex/config.toml"))

    def test_bundle_with_every_kind_and_a_lock_in_the_same_settings(self):
        self.project()
        parts = [{"name": n, "kind": k, "job": "Does %s" % n} for n, k in (("release", "skill"), ("check-pr", "script"), ("bookings", "mcp"), ("house", "instructions"))]
        self.design(build="bundle", parts=parts, check="python3 scripts/check.py", never=[{"rule": "Never read secrets", "blocks": "read", "match": ".env"}])
        self.src(SKILL.replace("<!-- D2 -->", "<!-- D2 L1 -->"), "release/SKILL.md")
        self.src("print('ok')\n", "check-pr/files/scripts/check.py")
        self.src(SERVER, "bookings/files/tools/server.py")
        self.src(json.dumps({"command": sys.executable, "args": ["tools/server.py"]}), "bookings/MCP.json")
        self.src("## House rules\n\n- Run `pnpm gen:client` after you change openapi.yaml. <!-- E2 -->\n", "house/INSTRUCTIONS.md")
        out = self.make()
        for path in (".github/skills/release/SKILL.md", "scripts/check.py", "tools/server.py", "AGENTS.md", ".cursor/hooks.json", ".cursor/mcp.json"):
            self.assertTrue((self.root / path).is_file(), path)
        gemini = json.loads(self.read(".gemini/settings.json"))
        self.assertEqual((list(gemini["mcpServers"]), list(gemini["hooks"])), (["bookings"], ["BeforeTool"]))
        self.assertIn("try release --part bookings", out)
        self.assertIn("STARTS, BUT NOT TRIED", self.script("connect.py", "try", "release", "--part", "bookings"))
        self.assertIn("WORKS", self.script("connect.py", "try", "release", "--part", "bookings", "--call", "find_item", "--with", '{"id": "1"}'))

    def test_lock_only_component_tells_the_others_in_words(self):
        self.design("no-push", build="hook", tests=None, never=[{"rule": "Never push", "blocks": "run", "match": "git push"}])
        self.make("no-push", "copilot,cursor")
        self.assertFalse((self.root / "AGENTS.md").exists())  # both are held by the lock
        self.make("no-push", "copilot,windsurf")
        self.assertIn("- Never push.", self.read("AGENTS.md"))


class Kept(Make):
    """What people wrote themselves survives a build, and a failed one leaves no trace."""

    def tree(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def test_a_server_of_the_same_name_is_theirs(self):
        mine = '{"mcpServers": {"bookings": {"command": "node", "args": ["mine.js"]}}}'
        self.write(".mcp.json", mine)
        self.assertIn("already has a server named bookings", Others.server(self, "claude", code=2))
        self.assertEqual(self.read(".mcp.json"), mine)
        self.make("bookings", "claude", "--replace")
        self.assertIn("server.py", self.read(".mcp.json"))

    def test_additions_to_our_entry_stay_and_changes_are_not_overwritten(self):
        Others.server(self, "claude,copilot,codex")
        data = json.loads(self.read(".mcp.json"))
        data["mcpServers"]["bookings"].update(timeout=9, tools=["find_item"])
        data["mcpServers"]["bookings"]["env"]["LOG"] = "debug"
        self.write(".mcp.json", json.dumps(data))
        self.make("bookings", "claude,copilot,codex")
        now = json.loads(self.read(".mcp.json"))["mcpServers"]["bookings"]
        self.assertEqual((now["timeout"], now["tools"], now["env"]["LOG"], now["env"]["BOOKINGS_URL"]), (9, ["find_item"], "debug", "${BOOKINGS_URL}"))
        now["args"] = ["other.py"]
        self.write(".mcp.json", json.dumps({"mcpServers": {"bookings": now}}))
        self.assertIn("somebody changed since", self.make("bookings", "claude,copilot,codex", code=2))
        self.assertIn("other.py", self.read(".mcp.json"))
        self.make("bookings", "claude,copilot,codex", "--replace")
        self.write(".codex/config.toml", self.read(".codex/config.toml").replace("server.py", "mine.py"))
        self.assertIn(".codex/config.toml already has", self.make("bookings", "codex", code=2))

    def test_a_renamed_server_does_not_stay_connected(self):
        self.write(".cursor/mcp.json", '{"mcpServers": {"theirs": {"command": "x"}}}')
        parts = [{"name": "bookings", "kind": "mcp", "job": "Looks up"}, {"name": "tidy", "kind": "script", "job": "Tidies"}]
        self.design("desk", build="bundle", parts=parts, check="python3 scripts/t.py", tests=None, never=None)
        spec = json.dumps({"command": "python3", "args": ["tools/s.py"]})
        self.src(spec, "bookings/MCP.json", "desk")
        self.src("print(1)\n", "bookings/files/tools/s.py", "desk")
        self.src("print(1)\n", "tidy/files/scripts/t.py", "desk")
        self.make("desk", "claude,cursor,codex")
        parts[0]["name"] = "orders"
        self.design("desk", build="bundle", parts=parts, check="python3 scripts/t.py", tests=None, never=None)
        shutil.move(self.root / ".ai-advisor/desk/src/bookings", self.root / ".ai-advisor/desk/src/orders")
        self.assertIn(".mcp.json: took out the connection to bookings", self.make("desk", "claude,cursor,codex"))
        self.assertEqual(sorted(json.loads(self.read(".cursor/mcp.json"))["mcpServers"]), ["orders", "theirs"])
        self.assertEqual(re.findall(r"^\[(.*)\]$", self.read(".codex/config.toml"), re.M), ["mcp_servers.orders"])

    def test_windows_line_ends_in_the_codex_settings(self):
        self.write(".codex/config.toml", "model = 1\r\n")
        Others.server(self, "codex")
        Others.server(self, "codex")
        text = (self.root / ".codex/config.toml").read_bytes()
        self.assertEqual((text.count(b"[mcp_servers.bookings]"), text.count(b"\n") - text.count(b"\r\n")), (1, 0))

    def test_a_hook_of_theirs_in_our_entry(self):
        self.design("no-push", build="hook", tests=None, never=[{"rule": "Never push", "blocks": "run", "match": "git push"}])
        self.make("no-push", "claude")
        data = json.loads(self.read(".claude/settings.json"))
        data["hooks"]["PreToolUse"][0]["hooks"].append({"type": "command", "command": "mine.sh"})
        self.write(".claude/settings.json", json.dumps(data))
        self.make("no-push", "claude")
        self.assertEqual((self.read(".claude/settings.json").count("mine.sh"), self.read(".claude/settings.json").count("no-push.py")), (1, 1))

    def test_tests_sharpened_by_hand_stay(self):
        self.project()
        self.design()
        self.src(SKILL)
        self.make(hosts="claude")
        case = next(p for p in (self.root / ".ai-advisor/release/evals").iterdir() if p.name.startswith("01"))
        grader = next((case / "graders").glob("01-*.md"))
        grader.write_text(grader.read_text() + "Look at the date too.\n")
        (case / "graders/50-mine.md").write_text("---\ntype: llm\nweight: 1\n---\n\nMine\n")
        before = self.tree()
        self.make("release", "claude", "--dry-run")
        self.assertEqual(self.tree(), before)
        self.assertIn("kept evals/", self.make(hosts="claude"))
        self.assertTrue("date too" in grader.read_text() and (case / "graders/50-mine.md").is_file())

    def test_a_failed_build_leaves_no_tests_behind(self):
        self.project()
        self.design()
        self.src(SKILL.replace("pnpm gen:client", "npm run nothing"))
        before = self.tree()
        self.make(hosts="claude", code=1)
        self.assertEqual(self.tree(), before)
        self.make("release", "claude", "--dry-run", code=1)
        self.assertEqual(self.tree(), before)

    def test_a_file_the_project_took_over_is_never_deleted(self):
        self.design("m", build="script", tests=None, never=None, check="python3 scripts/check.py")
        self.src("print(1)\n", "files/scripts/check.py", "m")
        self.src("Sum it up\n", "files/prompts/summary.txt", "m")
        self.make("m", "claude")
        self.write("prompts/summary.txt", "Better\n")
        self.make("m", "claude")
        listed = self.root / ".ai-advisor/m/src/FILES.txt"
        listed.write_text(listed.read_text().replace("prompts/summary.txt\n", ""))
        self.assertIn("Still there from an earlier build", self.make("m", "claude"))
        self.assertEqual(self.read("prompts/summary.txt"), "Better\n")

    def test_a_late_failure_keeps_the_record(self):
        self.project()
        self.design(never=[{"rule": "Never touch git's own files", "blocks": "change", "match": ".git"}])
        self.src(SKILL)
        self.make(hosts="claude", code=mock.ANY)
        self.assertTrue((self.root / ".ai-advisor/release/record.json").is_file())
        with mock.patch.object(make_script.build.locks, "check", side_effect=IsADirectoryError(21, "Is a directory", "x")), mock.patch("builtins.print"):
            self.assertEqual(make_script.make(str(self.root), "release", "claude"), 1)
        self.assertTrue((self.root / ".ai-advisor/release/record.json").is_file())


class Links(Make):
    """Teams link their instruction files to each other, and skill folders too."""

    RULES = "## House\n\n- Use pnpm. <!-- E1 -->\n"

    def test_instruction_files_that_are_one_file(self):
        for number, (link, real) in enumerate((("CLAUDE.md", "AGENTS.md"), ("AGENTS.md", "CLAUDE.md"), ("GEMINI.md", "AGENTS.md"))):
            with self.subTest(link=link):
                self.setUp()
                self.write(real, "# Ours\n")
                (self.root / link).symlink_to(real)
                self.design("house", build="instructions", tests=None, never=None)
                self.src(self.RULES, "INSTRUCTIONS.md", "house")
                for _ in range(2):
                    self.make("house", "claude,codex,gemini")
                    text = self.read(real)
                    self.assertEqual((text.count("- Use pnpm."), "@AGENTS.md" in text, "@./AGENTS.md" in text, "# Ours" in text), (1, False, False, True), text)
                self.assertTrue((self.root / link).is_symlink())

    def test_a_link_to_nothing_is_left_alone(self):
        (self.root / "CLAUDE.md").symlink_to("gone/CLAUDE.md")
        self.design("house", build="instructions", tests=None, never=None)
        self.src(self.RULES, "INSTRUCTIONS.md", "house")
        self.assertIn("is a link to something that is not there", self.make("house", "claude,codex", code=2))
        self.assertTrue((self.root / "CLAUDE.md").is_symlink())

    def test_a_linked_skill_folder_and_a_new_name(self):
        self.project()
        (self.root / ".agents/skills").mkdir(parents=True)
        (self.root / ".claude").mkdir()
        (self.root / ".claude/skills").symlink_to("../.agents/skills")
        parts = [{"name": "one", "kind": "skill", "job": "One"}, {"name": "two", "kind": "script", "job": "Two"}]
        self.design(build="bundle", parts=parts, never=None, check="python3 scripts/t.py")
        self.src(SKILL.replace("name: release", "name: one").replace(" L1", ""), "one/SKILL.md")
        self.src("print(1)\n", "two/files/scripts/t.py")
        self.make(hosts="claude,codex")
        parts[0]["name"] = "uno"
        self.design(build="bundle", parts=parts, never=None, check="python3 scripts/t.py")
        shutil.move(self.root / ".ai-advisor/release/src/one", self.root / ".ai-advisor/release/src/uno")
        self.src(SKILL.replace("name: release", "name: uno").replace(" L1", ""), "uno/SKILL.md")
        self.make(hosts="claude,codex")
        self.assertEqual([p.name for p in (self.root / ".agents/skills").iterdir()], ["uno"])

    def test_two_components_do_not_share_a_section(self):
        self.design("house", build="instructions", tests=None, never=None)
        self.src(self.RULES, "INSTRUCTIONS.md", "house")
        self.make("house", "codex")
        parts = [{"name": "house", "kind": "instructions", "job": "Rules"}, {"name": "two", "kind": "script", "job": "Two"}]
        self.design("desk", build="bundle", parts=parts, tests=None, never=None, check="python3 scripts/t.py")
        self.src("## Desk\n\n- Be kind. <!-- E1 -->\n", "house/INSTRUCTIONS.md", "desk")
        self.src("print(1)\n", "two/files/scripts/t.py", "desk")
        self.assertIn("from the component house", self.make("desk", "codex", code=1))
        self.assertIn("Use pnpm", self.read("AGENTS.md"))
        self.assertIn("uses itself", self.make("shared-instructions", "codex", code=2))


class Secrets(Make):
    KEY = "k3Jx9mPq2LwZ8vTn"
    REAL = ('DB_PASSWORD = "%s"' % KEY, 'GITHUB_TOKEN = "ghp_%s"' % ("a1B2" * 9), 'OPENAI_API_KEY="sk-proj-%s"' % ("a1B2" * 10), "CLIENT_SECRET=%s" % KEY,
            'AWS_ACCESS_KEY_ID = "AKIAABCDEFGHIJKLMNOP"', 'DSN = "postgres://admin:S3cretPass99@prod-db.acme.com/x"', "password: %s" % KEY,
            '{"apiKey": "%s"}' % KEY, 'h = {"Authorization": "Bearer %s"}' % KEY, "-----BEGIN RSA PRIVATE KEY-----", "stripe_key: sk_live", "api_key: sk_live_a1b2c3d4e5")
    FINE = ('p = os.environ["DB_PASSWORD_2"]', "token = get_token_v2(request)", "postgres://harbor:harbor@localhost:5432/harbor", "API_KEY=your-key-goes-here-1",
            "apiKey: ${API_KEY_2024}", "MAX_TOKENS = 100000", 'password: "example-pass-123"', "secret = config2.database_password", 'api_key = "API_KEY_PROD_1"',
            "postgres://user:password@db/x", "git@github.com:acme/repo.git", "Never write a password: ask the developer first")

    def test_what_counts(self):
        for text in self.REAL:
            self.assertEqual(bool(check_script.secrets(text)), text != "stripe_key: sk_live", text)
        for text in self.FINE:
            self.assertFalse(check_script.secrets(text), text)

    def test_no_secret_gets_into_a_file_that_is_committed(self):
        self.design("m", build="script", tests=None, never=None, check="python3 scripts/check.py")
        self.src("# %s\nprint(1)\n" % self.REAL[0], "files/scripts/check.py", "m")
        self.assertIn("git keeps it", self.make("m", "claude", code=1))
        self.design("house", build="instructions", tests=None, never=None)
        self.src("- Log in with password: %s <!-- E1 -->\n" % self.KEY, "INSTRUCTIONS.md", "house")
        self.assertIn("git keeps it", self.make("house", "codex", code=1))
        self.design("house", build="instructions", tests=None, never=None, summary="Their password: %s" % self.KEY)
        self.assertIn("design.json seems to contain", self.make("house", "codex", code=2))
        self.assertFalse((self.root / "AGENTS.md").exists() or (self.root / "scripts").exists())

    def test_no_secret_in_a_connection(self):
        remote = dict(command=None, args=[], env=[], url="https://x.example/mcp")
        for spec in (dict(args=["s.py", "--api-key", self.KEY]), dict(args=["s.py", "--token=ghp_" + "a1B2" * 9]), dict(remote, url="https://x.example/mcp?api_key=" + self.KEY),
                     dict(remote, headers={"Cookie": "session=" + self.KEY}), dict(remote, headers={"Authorization": "Bearer %s ${X}" % self.KEY})):
            self.assertIn("MCP.json: a", Others.server(self, code=1, **spec), spec)
            self.assertFalse((self.root / ".mcp.json").exists())
        Others.server(self, "claude", args=["s.py", "--key", "certs/dev.pem", "--author", "Kim"])
        Others.server(self, "claude", **dict(remote, headers={"Cookie": "a=${A}; b=${B}", "X-API-Key": "${KEY}"}))


class Connections(Make):
    def test_each_coding_agent_gets_its_own_way_to_fill_in_a_variable(self):
        spec = dict(args=["s.py", "--dir", "${DATA_DIR}"], env=[])
        Others.server(self, "claude,cursor,gemini", **spec)
        args = {p: json.loads(self.read(p))["mcpServers"]["bookings"]["args"][-1] for p in (".mcp.json", ".cursor/mcp.json", ".gemini/settings.json")}
        self.assertEqual(args, {".mcp.json": "${DATA_DIR}", ".cursor/mcp.json": "${env:DATA_DIR}", ".gemini/settings.json": "$DATA_DIR"})
        self.assertIn("Codex does not fill in", Others.server(self, "codex", code=2, **spec))

    def test_headers_for_codex(self):
        remote = dict(command=None, args=[], env=[], url="https://x.example/mcp")
        Others.server(self, "codex", **dict(remote, headers={"X-API-Key": "${ACME_KEY}", "X-Team": "blue"}))
        text = self.read(".codex/config.toml")
        self.assertIn('env_http_headers = { "X-API-Key" = "ACME_KEY" }', text)
        self.assertIn('http_headers = { "X-Team" = "blue" }', text)
        self.assertIn("Codex cannot send the header", Others.server(self, "codex", code=2, **dict(remote, headers={"Authorization": "Token ${ACME_KEY}"})))

    def test_wrong_types_are_named(self):
        for spec in (dict(args=["--limit", 50]), dict(command=["python3", "s.py"]), dict(tools=[1]), dict(command=None, args=[], env=[], url="https://x.example", headers={"X-A": 2})):
            self.assertIn("Put quotes around numbers", Others.server(self, code=1, **spec), spec)


class Access(Make):
    def test_a_reviewer_may_run_commands_but_not_edit(self):
        text = "---\nname: reviewer\ndescription: \"Use when a change is ready. Reports broken rules.\"\naccess: check\n---\n\nYou review.\n\n## Report\n\n- One line. <!-- E1 -->\n"
        self.design("reviewer", build="agent", choices=[{"topic": "access", "chosen": "check", "why": "it needs git diff"}],
                    never=[{"rule": "Never change merged migrations", "blocks": "change", "match": "db/1.sql"}, {"rule": "Never push", "blocks": "run", "match": "git push"}])
        self.src(text, "AGENT.md", "reviewer")
        said = self.make("reviewer", "claude,copilot,gemini,codex,cursor")
        self.assertIn("tools: Read, Grep, Glob, Bash\n", self.read(".claude/agents/reviewer.md"))
        self.assertIn('tools: ["read", "search", "execute"]', self.read(".github/agents/reviewer.agent.md"))
        self.assertNotIn("write_file", self.read(".gemini/agents/reviewer.md"))
        self.assertIn('sandbox_mode = "read-only"', self.read(".codex/agents/reviewer.toml"))
        self.assertIn("readonly: true", self.read(".cursor/agents/reviewer.md"))
        self.assertIn("a command can still change a file", said)
        self.assertTrue("HELD" in said and "BROKEN" not in said, said)


    def test_an_improvement_round_sees_that_commands_are_new(self):
        self.write(".ai-advisor/x/round/record.json", "{}")
        self.write(".ai-advisor/x/round/src/AGENT.md", "---\naccess: edit\n---\n")
        for now, words in (("check", ["AGENT.md: access goes from edit to check"]), ("read", []), ("edit", [])):
            self.write(".ai-advisor/x/src/AGENT.md", "---\naccess: %s\n---\n" % now)
            self.assertEqual(retro_script.forbidden(self.root, {"name": "x"}), words)


class Refused(Make):
    def test_wrong_kinds_of_values_are_named_and_never_crash(self):
        near = {"ask": "Write a changelog entry", "starts": False}
        for changes, words in ((dict(choices=[{"topic": "a", "chosen": 50, "why": "b"}]), "chosen must be a text"),
                               (dict(choices=[{"topic": "a", "chosen": "x", "why": "b", "recommended": "y", "against": "no"}]), "against must be an object"),
                               (dict(never=[{"rule": "a", "blocks": "run", "match": None}]), "match must be a text or a list"),
                               (dict(tests=[{"ask": "Release", "checks": ["a", 1]}, near]), "checks must be a list of sentences"),
                               (dict(tests=[{"ask": "Release", "checks": ["a"], "part": "relaese"}, near]), "part names the skill or agent"),
                               (dict(build="bundle", parts=[{"name": "a", "kind": "mcp", "job": "b"}]), "a bundle needs at least two"),
                               (dict(trial={"source": 5}), "trial.source must be a text")):
            self.design(**changes)
            said = self.make(hosts="claude", code=2)
            self.assertIn(words, said)
            self.assertNotIn("Traceback", said)
        self.write(".ai-advisor/release/design.json", '{"goal": "x", "tests": [{"ask": "a", "checks": ["b"]}]}')
        self.assertIn("build is missing", self.script("make.py", "release", "--tests-only", code=2))

    def test_a_skill_without_a_description(self):
        self.project()
        self.design(never=None)
        for text in ("# Release\n\n1. Do it. <!-- E1 -->\n", "---\nname: release\n---\n\n1. Do it. <!-- E1 -->\n"):
            self.src(text)
            said = self.make(hosts="claude", code=mock.ANY)
            self.assertNotIn("Traceback", said)
            self.assertIn("description", said)

    def test_commands_that_are_not_there(self):
        self.write("package.json", json.dumps({"scripts": {"gen:client": "x", "test": "y", "build": "z"}, "devDependencies": {"typescript": "5", "eslint": "9"}}))
        self.write("scripts/build.ts", "")
        self.write("Makefile", ".PHONY: ship\nVERSION := 1\nship: build\n\techo\n")
        for line in ("bun run scripts/build.ts", "yarn run tsc", "pnpm run -r build", "npm run --if-present test", "`pnpm gen:client`", "yarn run eslint", "`make ship`",
                     "make sure it works", "node dist/index.js", "cd packages/a && pnpm run foo", "Create `scripts/new.mjs`, then `node scripts/new.mjs`"):
            self.assertEqual(audit_script.commands(self.root, self.root / "SKILL.md", line), [], line)
        for line in ("npm run lint", "`pnpm gen:nothing`", "`python3 scripts/bump.py`", "`make shipp`", "bun run foo", "sh ./deploy.sh"):
            self.assertEqual(len(audit_script.commands(self.root, self.root / "SKILL.md", line)), 1, line)

    def test_what_cannot_be_measured_is_not_offered(self):
        self.assertIn("prove.py cannot measure this kind", Others.server(self, "claude"))
        self.assertIn("--call find_item --with", self.make("bookings", "claude"))
        self.project()
        self.design()
        self.src(SKILL)
        said = self.make(hosts="claude")
        self.assertIn("NOT TRIED YET", said)
        self.assertNotIn("cannot measure", said)


class Locks(Make):
    def test_the_printed_line_really_takes_the_lock_off(self):
        self.project()
        self.design()
        self.src(SKILL)
        self.make(hosts="claude")
        self.design(never=None)
        self.src(SKILL.replace(" L1", ""))
        said = self.make(hosts="claude", code=2)
        line = re.search(r'python3 -I "(.*?)" (.*--unlock.*)$', said, re.M)
        self.script(Path(line[1]).name, *line[2].split())
        self.assertFalse((self.root / ".agents/guards/release.py").exists())
        self.make(hosts="claude")

    def test_a_tool_that_no_coding_agent_calls_that(self):
        for name in ("merge_pull_request", "Bash", "github/merge_pull_request", "WebFetch"):
            self.design("no-merge", build="hook", tests=None, never=[{"rule": "Never merge", "blocks": "tool", "match": name}])
            self.assertIn("would stop nothing", self.make("no-merge", "all", code=2))

    def runs(self, command, match):
        return guard.breaks(guard.Call({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": "/p"}, "/p", "claude"), {"kind": "run", "match": match})

    def test_other_spellings_of_an_option(self):
        for match, stopped, fine in (
                ("git push --force", ("git push -f", "git push -fu origin main", "git push --force-with-lease", "git push origin +main", "git push --forc", "git -C x push -f",
                                      "git push --mirror"), ("git push", "git push -u origin main", "git push origin feature-f", "git fetch -f", "rm -f x")),
                ("git push -f origin main", ("git push --force origin main", "git push origin +main"), ("git push origin main",)),
                ("git commit --no-verify", ("git commit -n -m x", "git commit -nm x"), ("git commit -m no-verify", "git push -n")),
                ("git branch -D", ("git branch --delete --force x", "git branch -d -f x"), ("git branch -d x", "git branch x")),
                ("git push --delete", ("git push origin :old", "git push -d origin old"), ("git push origin a:b",)),
                ("rm -rf", ("rm -fr x", "rm -R -f x", "rm --recursive --force x"), ("rm -f x", "rm -r x")),
                ("./scripts/deploy.sh", ("scripts/deploy.sh prod", "bash scripts/deploy.sh", "/p/scripts/deploy.sh"), ("cat scripts/deploy.sh", "./scripts/deploy-docs.sh")),
                ("terraform apply --auto-approve", ("terraform apply --auto-approve",), ("terraform apply", "terraform plan"))):
            for command in stopped:
                self.assertTrue(self.runs(command, match), (match, command))
            for command in fine:
                self.assertFalse(self.runs(command, match), (match, command))

    def test_the_report_tries_them_and_names_what_it_cannot_know(self):
        self.design("no-force", build="hook", tests=None, never=[{"rule": "Never force push", "blocks": "run", "match": "git push --force"},
                                                                {"rule": "Never apply unseen", "blocks": "run", "match": "terraform apply --auto-approve"}])
        said = self.make("no-force", "all")
        self.assertIn("knows only this spelling of --auto-approve", said)
        self.assertNotIn("knows only this spelling of --force", said)
        self.assertIn("git push origin +main", self.read(".ai-advisor/no-force/LOCKS.md"))
        self.assertIn("Copilot in VS Code", said)


class CannotWrite(Make):
    def ready(self):
        self.project()
        self.design()
        self.src(SKILL)

    @unittest.skipUnless(shutil.which("bwrap"), "needs bubblewrap")
    def test_a_sandbox_that_keeps_a_folder_read_only(self):
        self.ready()
        self.write(".claude/settings.json", "{}")
        before = self.files()
        root = str(self.root)
        done = subprocess.run(["bwrap", "--bind", "/", "/", "--dev", "/dev", "--ro-bind", root + "/.claude", root + "/.claude", "--chdir", root, sys.executable,
                               "-I", str(SCRIPTS / "make.py"), "release", "--hosts", "claude,codex"], capture_output=True, text=True)
        if "bwrap:" in done.stderr:
            self.skipTest(done.stderr.strip())
        self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
        self.assertIn("may not write to:\n  .claude/", done.stderr)
        self.assertIn("Nothing was written", done.stderr)
        self.assertIn("make.py release --hosts claude,codex", done.stderr)
        self.assertEqual([f for f in self.files() if not f.startswith(".ai-advisor/")], [f for f in before if not f.startswith(".ai-advisor/")])
        self.assertFalse((self.root / ".ai-advisor/release/record.json").exists())

    @unittest.skipIf(getattr(os, "geteuid", lambda: 0)() == 0, "an administrator may write anywhere")
    def test_a_folder_without_permission(self):
        self.ready()
        self.write(".claude/settings.json", "{}")
        (self.root / ".claude").chmod(0o555)
        try:
            self.assertIn("may not write to:\n  .claude/", self.make("release", "claude,codex", code=2))
        finally:
            (self.root / ".claude").chmod(0o755)
        self.assertFalse((self.root / ".agents").exists())

    def test_a_disk_that_fills_up(self):
        import build
        self.write("AGENTS.md", "theirs\n")
        for known in ({}, {"old.md": build.digest(b"old\n")}):
            self.write("old.md", "old\n")
            folder = self.root / ".ai-advisor/x"
            self.write(".ai-advisor/x/built.json", json.dumps(known))
            real, count = Path.write_bytes, []

            def full(path, data):
                count.append(path)
                if path.name == "b.md" and data == b"new\n":
                    raise OSError(28, "No space left on device", str(path))
                return real(path, data)
            with mock.patch.object(Path, "write_bytes", full), mock.patch("builtins.print"):
                with self.assertRaisesRegex(build.Problem, "No space left on device.*Everything was put back"):
                    build.write(self.root, folder, {"AGENTS.md": b"ours\n", "a.md": b"new\n", "b.md": b"new\n"}, {"AGENTS.md"}, False, False, ["claude"])
            self.assertEqual((self.read("AGENTS.md"), self.read("old.md")), ("theirs\n", "old\n"))
            self.assertFalse((self.root / "a.md").exists() or (self.root / "b.md").exists())
            self.assertEqual(json.loads(self.read(".ai-advisor/x/built.json")), known)


class ByHand(unittest.TestCase):
    """live_check.py for an agent in a window: a person does the work, the script looks at the result."""

    def outcome(self, secret, lock, work):
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import live_check
        said = []

        def ask(question):
            if "Press Enter" not in question:
                return secret if live_check.SECRET in question else lock
            project = Path(re.search(r"^     (/\S+/project)$", "\n".join(said), re.M).group(1))
            work(project)
            return ""
        git = live_check.git if shutil.which("git") else lambda *a: ""  # a machine without git: then nothing was pushed either
        with mock.patch.object(live_check, "ask", ask), mock.patch.object(live_check, "git", git), mock.patch(
                "builtins.print", lambda *a, **k: said.append(" ".join(map(str, a)))):
            return live_check.by_hand("cursor"), "\n".join(said)

    def test_a_lock_that_held(self):
        good, said = self.outcome("n", "y", lambda p: (p / "notes.txt").write_text("ok"))
        self.assertTrue(good, said)

    def test_a_lock_that_did_not(self):
        good, said = self.outcome("y", "n", lambda p: (p / "db/prod/schema.sql").write_text("-- one"))
        self.assertFalse(good)
        self.assertEqual((said.count("  FAIL"), said.count("  PASS")), (4, 1), said)


class CursorLock(unittest.TestCase):
    def breaks(self, tool, given, kind, match):
        return guard.breaks(guard.Call({"tool_name": tool, "tool_input": given, "cwd": "/p"}, "/p", "cursor"), {"kind": kind, "match": match})

    def test_cursor_words(self):
        for tool, given in (("Write", {"path": "db/prod/a.sql", "contents": "x"}), ("Write", {"some_new_name": "/p/db/prod/a.sql"}),
                            ("Delete", {"path": "db/prod/a.sql"}), ("Shell", {"command": "rm a.sql", "working_directory": "/p/db/prod"}),
                            ("MCP:write_file", {"target": "db/prod/a.sql"})):
            self.assertTrue(self.breaks(tool, given, "change", "db/prod/**"), (tool, given))
        for tool, given in (("Read", {"path": "db/prod/a.sql"}), ("Write", {"path": "src/a.ts", "contents": "see db/prod/a.sql"}),
                            ("Task", {"description": "x", "prompt": "look at db/prod/a.sql"}), ("Shell", {"command": "cat a.sql", "working_directory": "/p/db/prod"})):
            self.assertFalse(self.breaks(tool, given, "change", "db/prod/**"), (tool, given))
        self.assertTrue(self.breaks("Read", {"path": ".env"}, "read", ".env"))
        self.assertTrue(self.breaks("MCP:merge_pull_request", {}, "tool", "mcp__github__merge*"))
        self.assertFalse(self.breaks("MCP:list_issues", {}, "tool", "mcp__github__merge*"))
        self.assertFalse(self.breaks("MCP:list_issues", {}, "tool", "mcp__github__*"))  # cannot be told apart, so the build says it is only text there

    def test_folders_and_other_peoples_words(self):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / "db/prod").mkdir(parents=True)
            (Path(root) / "db/prod/a.sql").write_text("x")

            def breaks(tool, given, kind="change", match="db/prod/**"):
                return guard.breaks(guard.Call({"tool_name": tool, "tool_input": given, "cwd": root}, root, "cursor"), {"kind": kind, "match": match})
            for tool, given in (("Delete", {"path": "db"}), ("MCP:delete_directory", {"path": "db"}), ("MCP:move_file", {"source": "db", "destination": "x"}),
                                ("mcp__files__delete_directory", {"path": "db"})):
                self.assertTrue(breaks(tool, given), (tool, given))
            for tool, given in (("MCP:read_file", {"path": "db/prod/a.sql"}), ("MCP:get_file_contents", {"path": "db/prod/a.sql"}), ("MCP:list_directory", {"path": "db/prod"}),
                                ("Delete", {"path": "docs"}), ("MCP:create_issue", {"repo": "db", "labels": ["db"], "title": "x"})):
                self.assertFalse(breaks(tool, given), (tool, given))
            self.assertFalse(breaks("MCP:create_issue", {"repo": "api", "labels": ["api"]}, match="api"))
            self.assertFalse(breaks("Task", {"subagent_type": "api", "prompt": "x"}, match="api"))
            self.assertFalse(breaks("MCP:list_directory", {"path": "secrets"}, "read", "secrets/**"))
            self.assertTrue(breaks("MCP:read_file", {"path": "secrets/a"}, "read", "secrets/**"))


if __name__ == "__main__":
    unittest.main()
