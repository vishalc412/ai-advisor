"""The one-command build: design.json in, a working component out. python3 -m unittest tests.test_make"""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_builder import SCRIPTS, Case  # noqa: E402

sys.path.insert(0, str(SCRIPTS))
import guard  # noqa: E402
import record as records  # noqa: E402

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
        self.assertIn("WORKS", self.script("connect.py", "try", "release", "--part", "bookings"))

    def test_lock_only_component_tells_the_others_in_words(self):
        self.design("no-push", build="hook", tests=None, never=[{"rule": "Never push", "blocks": "run", "match": "git push"}])
        self.make("no-push", "copilot,cursor")
        self.assertFalse((self.root / "AGENTS.md").exists())  # both are held by the lock
        self.make("no-push", "copilot,windsurf")
        self.assertIn("- Never push.", self.read("AGENTS.md"))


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


if __name__ == "__main__":
    unittest.main()
