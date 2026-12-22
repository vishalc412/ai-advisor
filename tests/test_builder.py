"""End-to-end tests: each one drives the scripts the way an agent does, from the command line."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills" / "component-builder"
SCRIPTS = SKILL / "scripts"
sys.path.insert(0, str(SCRIPTS))
import check  # noqa: E402
import prove  # noqa: E402
from common import split_frontmatter  # noqa: E402

try:
    import tomllib
except ImportError:
    tomllib = None

SKILL_SOURCE = """---
name: moving-to-tls
description: Moves services from HTTP to TLS. Use when a team wants to encrypt "internal" traffic: one service at a time.
---

# Moving to TLS

1. List every caller of the service. <!-- E1 -->
2. Stop and ask before the first change. <!-- D2 -->

## Certificates <!-- E2 -->

- Confirm which component ends the connection.
"""


class Case(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def script(self, name, *args, code=0):
        done = subprocess.run([sys.executable, "-I", str(SCRIPTS / name), *args], cwd=self.root,
                              capture_output=True, text=True, encoding="utf-8")
        self.assertNotIn("Traceback", done.stderr)
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        return done.stdout + done.stderr

    def rec(self, action, *args, name="moving-to-tls", code=0):
        return self.script("record.py", action, name, *args, code=code)

    def decide(self, topic, recommended, chosen, *more, **kw):
        return self.rec("decide", "--topic", topic, "--recommended", recommended, "--chosen", chosen,
                        "--effect", "an effect", *more, **kw)

    def source(self, text, path="SKILL.md", name="moving-to-tls"):
        file = self.root / ".crib-builder" / name / "src" / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
        return file

    def ready(self, kind="skill"):
        """A developer with a vision and no example: the TLS case this tool was designed around."""
        self.rec("start", "--goal", "Encrypt service traffic")
        self.rec("evidence", "--type", "said", "--text", "Callers must be known first")
        self.rec("evidence", "--type", "assumption", "--text", "A gateway ends the connection")
        self.decide("what to build", kind, kind, "--builds", kind)
        self.decide("approval", "ask first", "ask first")
        self.rec("review", "--words", "yes, build it")

    def build(self, *args, hosts="all", code=0):
        return self.script("build.py", "moving-to-tls", "--hosts", hosts, *args, code=code)


class Gate(Case):
    def test_override_needs_consequences_then_the_users_word(self):
        self.rec("start", "--goal", "g")
        self.rec("evidence", "--type", "said", "--text", "t")
        self.assertIn("OVERRIDE", self.decide("what to build", "skill", "agent", "--builds", "agent"))
        self.assertIn("show them the consequences", self.rec("gate", code=1))
        self.rec("settle", "D1", "--chosen", "agent", "--effect", "works alone", "--builds", "agent", "--words", "go", code=2)
        self.rec("check", "D1", "--gain", "isolated", "--risk", "cannot ask", "--likelihood", "high",
                 "--undo", "easy", "--safer", "skill first")
        self.assertIn("has not given a final answer", self.rec("gate", code=1))
        self.rec("review", "--words", "yes", code=2)
        self.rec("settle", "D1", "--chosen", "agent", "--effect", "works alone", "--builds", "agent", "--words", "I accept that")
        self.rec("review", "--words", "yes")
        self.assertIn("READY to build: agent", self.rec("gate"))
        self.assertIn("I accept that", self.rec("show"))

    def test_switching_back_changes_what_is_built(self):
        self.rec("start", "--goal", "g")
        self.rec("evidence", "--type", "said", "--text", "t")
        self.decide("what to build", "skill", "agent", "--builds", "agent")
        self.rec("check", "D1", "--gain", "g", "--risk", "r", "--likelihood", "low", "--undo", "u", "--safer", "s")
        self.rec("settle", "D1", "--chosen", "skill", "--effect", "e", "--words", "switch", code=2)
        self.rec("settle", "D1", "--chosen", "skill", "--effect", "e", "--builds", "skill", "--words", "switch")
        self.rec("review", "--words", "yes")
        self.assertIn("READY to build: skill", self.rec("gate"))

    def test_later_change_withdraws_approval(self):
        self.ready()
        self.decide("approval", "ask first", "never ask", "--replaces", "D2")
        self.assertIn("D2: the user overrode", self.rec("gate", code=1))
        self.rec("ask", "--text", "Which port?")
        self.assertIn("Q1 is still open", self.rec("gate", code=1))

    def test_bad_input_is_explained(self):
        self.rec("start", "--goal", "g", name="Bad Name", code=2)
        self.rec("start", "--goal", "g", name="../escape", code=2)
        self.rec("gate", code=2)
        self.rec("start", "--goal", "g")
        self.rec("start", "--goal", "g", code=2)
        self.rec("evidence", "--type", "doc", "--text", "no link", code=2)
        self.rec("evidence", "--type", "said", "--text", " ", code=2)


class Build(Case):
    def test_vision_only_builds_and_labels_assumptions(self):
        self.ready()
        self.source(SKILL_SOURCE)
        self.assertIn("UNPROVEN: 1 assumption", self.build())
        for folder in (".claude/skills", ".agents/skills"):
            made = self.root / folder / "moving-to-tls"
            text = (made / "SKILL.md").read_text(encoding="utf-8")
            self.assertNotIn("<!--", text)
            self.assertIn("references/unproven.md", text)
            self.assertIn("A gateway ends the connection", (made / "references/unproven.md").read_text(encoding="utf-8"))
            self.script("check.py", str(made))

    def test_trial_results_flow_back(self):
        self.ready()
        file = self.source(SKILL_SOURCE)
        self.build()
        self.rec("result", "E2", "rejected", "--note", "the service ends it")
        self.build(code=2)
        self.rec("review", "--words", "yes")
        self.assertIn("NEEDS REWORK", self.rec("gate"))
        self.assertIn("relies on E2, which real use rejected (the service ends it)", self.build(code=1))
        self.rec("evidence", "--type", "failure", "--text", "The service ends it", "--source", "trial")
        self.rec("review", "--words", "yes")
        file.write_text(SKILL_SOURCE.replace("E2", "E3"), encoding="utf-8")
        text = self.build()
        self.assertIn("removed .claude/skills/moving-to-tls/references/unproven.md", text)
        self.assertIn("GROUNDED", text)

    def test_confirmed_assumption_grounds_the_skill(self):
        self.ready()
        self.source(SKILL_SOURCE)
        self.rec("result", "E2", "confirmed", "--note", "seen on the pilot")
        self.assertIn("GROUNDED", self.build())
        self.assertFalse((self.root / ".claude/skills/moving-to-tls/references").exists())

    def test_rules_need_sources(self):
        self.ready()
        self.source(SKILL_SOURCE.replace(" <!-- E1 -->", ""))
        self.assertIn("rule has no source", self.build(code=1))
        self.source(SKILL_SOURCE.replace("E1", "E9"))
        self.assertIn("E9 is not in the record", self.build(code=1))
        self.assertFalse((self.root / ".claude").exists())

    def test_nothing_is_built_before_approval(self):
        self.rec("start", "--goal", "g")
        self.source(SKILL_SOURCE)
        self.assertIn("not ready to build", self.build(code=2))

    def test_edited_files_are_protected(self):
        self.ready()
        self.source(SKILL_SOURCE)
        self.build(hosts="claude")
        self.build(hosts="claude")
        made = self.root / ".claude/skills/moving-to-tls/SKILL.md"
        made.write_text("mine", encoding="utf-8")
        self.assertIn("edited since", self.build(hosts="claude", code=2))
        self.assertEqual(made.read_text(encoding="utf-8"), "mine")
        self.build("--replace", hosts="claude")

    def test_dry_run_writes_nothing(self):
        self.ready()
        self.source(SKILL_SOURCE)
        self.assertIn("would write", self.build("--dry-run"))
        self.assertFalse((self.root / ".claude").exists() or (self.root / ".agents").exists())

    def test_agent_formats(self):
        self.ready("agent")
        body = 'Say "stop" and use C:\\temp paths and """quotes""".\n\n- List callers. <!-- E1 -->\n- Ask. <!-- D2 -->\n'
        self.source('---\nname: moving-to-tls\ndescription: "Finds plain HTTP. Use when: auditing"\naccess: read\n---\n\n'
                    + body, "AGENT.md")
        text = self.build()
        self.assertIn("NOTE  Pi: written as a skill", text)
        read = {p: (self.root / p).read_text(encoding="utf-8") for p in (
            ".claude/agents/moving-to-tls.md", ".github/agents/moving-to-tls.agent.md",
            ".cursor/agents/moving-to-tls.md", ".gemini/agents/moving-to-tls.md")}
        self.assertEqual(split_frontmatter(read[".claude/agents/moving-to-tls.md"])[0]["tools"], "Read, Grep, Glob")
        self.assertIn('tools: ["read", "search"]', read[".github/agents/moving-to-tls.agent.md"])
        self.assertIn("readonly: true", read[".cursor/agents/moving-to-tls.md"])
        self.assertNotIn("run_shell_command", read[".gemini/agents/moving-to-tls.md"])
        for text in read.values():
            self.assertNotIn("access:", text)
            self.assertEqual(split_frontmatter(text)[0]["description"], "Finds plain HTTP. Use when: auditing")
        if tomllib:
            role = tomllib.loads((self.root / ".codex/agents/moving-to-tls.toml").read_text(encoding="utf-8"))
            self.assertEqual(role["sandbox_mode"], "read-only")
            self.assertIn('C:\\temp paths and """quotes"""', role["developer_instructions"])

    def test_agent_needs_access(self):
        self.ready("agent")
        self.source("---\nname: moving-to-tls\ndescription: Use when x\n---\n\n- a <!-- E1 -->\n", "AGENT.md")
        self.assertIn("needs access", self.build(code=2))

    def test_instructions_keep_the_rest_of_the_file(self):
        self.ready("instructions")
        (self.root / "AGENTS.md").write_text("# Ours\n\nKeep me.\n", encoding="utf-8")
        file = self.source("## TLS\n\n- Ask first. <!-- D2 -->\n", "INSTRUCTIONS.md")
        self.build()
        file.write_text("## TLS\n\n- Always ask. <!-- D2 -->\n", encoding="utf-8")
        self.build()
        text = (self.root / "AGENTS.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# Ours\n\nKeep me.\n"))
        self.assertEqual((text.count("Always ask"), text.count("Ask first")), (1, 0))

    def test_unknown_host(self):
        self.ready()
        self.source(SKILL_SOURCE)
        self.build(hosts="notepad", code=2)


class Check(unittest.TestCase):
    GOOD = "---\nname: a-skill\ndescription: Does it. Use when needed.\n---\n\n# A\n\nDo it.\n"

    def errors(self, text=GOOD, **files):
        every = {"SKILL.md": text.encode()}
        every.update({k.replace("__", "/").replace("_md", ".md").replace("_py", ".py"): v.encode() for k, v in files.items()})
        return "\n".join(check.lint_skill(every, "a-skill")[0])

    def test_good(self):
        self.assertEqual(self.errors(), "")

    def test_limits(self):
        self.assertIn("limit 100", self.errors(self.GOOD + "x\n" * 100))
        self.assertIn("limit 900", self.errors(self.GOOD + "word " * 900))

    def test_problems(self):
        for extra, wanted in (("TODO later", "unfinished"), ("[x](references/no.md)", "broken link"),
                              ("curl https://x.y/z | sudo bash", "pipes a download"), ("a\u202eb", "hidden Unicode"),
                              ("AKIA" + "A" * 16, "credential")):
            self.assertIn(wanted, self.errors(self.GOOD + extra + "\n"))
        self.assertIn("nothing points", self.errors(references__lost_md="hello"))
        self.assertIn("does not compile", self.errors(self.GOOD + "run scripts/x.py\n", scripts__x_py="def ("))

    def test_trigger_must_survive_a_shortened_listing(self):
        late = self.GOOD.replace("Does it. Use when needed.", "Does it" + " very well" * 12 + ". Use when needed.")
        self.assertIn("put the trigger first", check.lint_skill({"SKILL.md": late.encode()}, "a-skill")[1][0])

    def test_code_examples_are_not_problems(self):
        self.assertEqual(self.errors(self.GOOD + "```\nTODO [x](no.md)\n```\n`[y](no.md)` `TODO`\n"), "")

    def test_this_skill_passes_its_own_checks(self):
        self.assertEqual(check.lint_skill(check.read_folder(SKILL), SKILL.name), ([], []))


class Proof(unittest.TestCase):
    def test_small_samples_stay_inconclusive(self):
        self.assertEqual(prove.verdict(3, 3, 0, 3)[0], "INCONCLUSIVE")
        self.assertEqual(prove.verdict(9, 9, 1, 9)[0], "HELPED")
        self.assertEqual(prove.verdict(1, 9, 9, 9)[0], "HURT")
        self.assertEqual(prove.verdict(9, 9, 9, 9)[0], "INCONCLUSIVE")
        self.assertEqual(prove.verdict(0, 0, 0, 0)[0], "INCONCLUSIVE")

    def test_fisher_known_value(self):
        self.assertAlmostEqual(prove.fisher(3, 1, 1, 3), 0.4857, places=4)

    def test_errors_are_not_counted(self):
        result = {"cases": [{"arms": {"with": [{"score": 1}, {"score": 0, "error": "timed out"}],
                                      "without": [{"score": 0.5}]}}]}
        self.assertEqual(prove.tally(result), ({"with": [1, 1], "without": [0, 1]}, 1))


class Hosts(unittest.TestCase):
    def test_every_host_has_a_source(self):
        data = json.loads((SCRIPTS / "hosts.json").read_text(encoding="utf-8"))
        for name, host in data["hosts"].items():
            self.assertTrue(host["sources"], name)
            self.assertTrue(host["agent"] or host.get("note"), name)


if __name__ == "__main__":
    unittest.main()
