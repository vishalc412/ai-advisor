"""The Northwind demo must keep running end to end on the real scripts. Free: it starts no model runs."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEMO = REPO / "demo"


class Demo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.work = Path(cls.tmp.name) / "northwind"
        out = Path(cls.tmp.name) / "t.json"
        cls.result = subprocess.run([sys.executable, "-I", str(DEMO / "run_demo.py"), "--workspace", str(cls.work),
                                  "--json", str(out)], capture_output=True, text=True, timeout=900)
        cls.transcript = json.loads(out.read_text()) if out.exists() else {"phases": []}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def output(self, phase):
        return "\n".join(t for p in self.transcript["phases"] if p["phase"] == phase for s in p["steps"]
                         for t in s["output"])

    def test_every_phase_runs(self):
        self.assertEqual(self.result.returncode, 0, self.result.stdout[-2000:] + self.result.stderr[-2000:])
        self.assertEqual([p["phase"] for p in self.transcript["phases"]], [0, 1, 2, 3, 4, 5])

    def test_first_audit_finds_the_risks(self):
        text = self.output(0)
        self.assertIn("pipes a download into a shell", text)
        self.assertIn("runs with permission checks switched off", text)

    def test_locks_stop_and_pass_what_they_should(self):
        steps = [s for p in self.transcript["phases"] if p["phase"] == 1 for s in p["steps"] if s["stdin"]]
        codes = {s["command"]: s["codes"][0] for s in steps}
        self.assertEqual(codes["lock check: git push origin main"], 2)
        self.assertEqual(codes["lock check: cat .env"], 2)
        self.assertEqual(codes["lock check: python3 -m unittest"], 0)
        self.assertNotIn("BROKEN", self.output(1))

    def test_the_recorded_page_is_of_this_version(self):
        """After a new version, record it again: python3 demo/console/make_page.py demo/walkthrough.html"""
        page = (DEMO / "walkthrough.html").read_text(encoding="utf-8")
        version = json.loads((REPO / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
        self.assertIn('"version": "%s"' % version, page)

    def test_the_live_demo_hands_the_request_to_claude_code(self):
        """With a stand-in for Claude Code, so it stays free. The project needs its own history, or the agent reads this repository's."""
        copy, tools = Path(self.tmp.name) / "copy", Path(self.tmp.name) / "tools"
        shutil.copytree(DEMO / "northwind-start", copy / "demo/northwind-start")
        shutil.copy(DEMO / "live.py", copy / "demo/live.py")
        tools.mkdir()
        (tools / "claude").write_text('#!/bin/sh\npwd\nprintf "%s|" "$@"\n')
        (tools / "claude").chmod(0o755)
        done = subprocess.run([sys.executable, str(copy / "demo/live.py"), "Our agents must never push"], capture_output=True, text=True,
                              env=dict(os.environ, PATH="%s%s%s" % (tools, os.pathsep, os.environ["PATH"])))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("|Our agents must never push|", done.stdout)
        project = copy / "demo/.workspace/live/northwind"
        self.assertTrue((project / "releases/2026-11.md").is_file())
        if shutil.which("git"):
            log = subprocess.run(["git", "log", "--format=%s"], cwd=project, capture_output=True, text=True).stdout
            self.assertEqual(log.strip(), "NWF-200 Start of the demo project")

    def test_the_real_conversations_are_on_the_page(self):
        page = (DEMO / "walkthrough.html").read_text(encoding="utf-8")
        self.assertIn("No skill. It has to run on the build server", page)
        same = [json.loads((DEMO / "evidence/live" / n).read_text(encoding="utf-8")) for n in ("same-a.json", "same-b.json")]
        self.assertEqual(same[0]["request"], same[1]["request"])
        self.assertNotEqual(same[0]["built"], same[1]["built"])

    def test_the_locks_on_the_page(self):
        sys.path.insert(0, str(DEMO / "console"))
        import data
        for command, code in (("git subtree push --prefix app origin main", 2), ("git status", 0)):
            self.assertEqual(data.check(self.work, command)["code"], code, command)

    def test_every_agent_gets_its_files(self):
        for path in (".claude/skills/release-notes/SKILL.md", ".agents/skills/release-notes/agents/openai.yaml",
                     ".claude/agents/migration-reviewer.md", ".codex/agents/migration-reviewer.toml",
                     ".github/agents/migration-reviewer.agent.md", ".agents/guards/house-rules.py"):
            self.assertTrue((self.work / path).is_file(), path)

    def test_round_kept_and_rebuilt(self):
        built = (self.work / ".claude/skills/release-notes/SKILL.md").read_text()
        self.assertIn("under Fixed", built)
        self.assertNotIn("<!--", built)

    def test_last_audit_is_clean(self):
        last = [s for s in self.transcript["phases"][-1]["steps"] if "audit.py" in s["command"]][0]
        self.assertNotIn("RISK", last["output"][0])
        self.assertNotIn("FIX ", last["output"][0])


if __name__ == "__main__":
    unittest.main()
