# Demo: AI Advisor on Northwind Freight

A complete, working run of AI Advisor on an invented company, in six short scenes. Every command is a real run of this repository's scripts on a fresh copy of the project. It is free: it starts no model runs.

Northwind Freight, its people (Priya, the team lead), its tickets and its data are invented.

## Run it

Python 3.9 or later, nothing else.

```
python3 demo/run_demo.py                # all six scenes in the terminal, about 20 seconds
python3 demo/run_demo.py --only 1       # one scene
python3 demo/run_demo.py --pause 2      # slower, for showing on a screen
python3 demo/console/server.py          # the console: open http://127.0.0.1:8765
```

The console plays each scene live on your machine when you press Play, and lets you type any shell command at the real lock. `python3 demo/console/make_page.py` writes `demo/walkthrough.html`, a page that replays one recorded run, for people who cannot run Python.

The project copy goes to `demo/.workspace/`, which git ignores. Each run starts again from `demo/northwind-start/`.

## AI Advisor is not scripted; this demo is

The six scenes replay fixed answers, so that anyone can run them free and get the same result. The real tool asks, listens and decides each time. To see that, with your own words:

```
python3 demo/live.py                                # needs a signed-in Claude Code, and uses its normal quota
python3 demo/live.py "Our agents must never push"
```

Claude Code first asks whether you trust the folder; choose Yes. Then answer in your own words, and try answering against the recommendation.

Four real conversations with Claude Sonnet, held with version 0.7.2, are in `evidence/live/`, and on the page. Priya was played by a second model with a private brief.

| Priya's first sentence | What the answers showed | What was built |
|---|---|---|
| "Every month someone on my team spends an hour writing our partner release notes…" | A person reads and sends them; judgement is needed | a skill |
| the same sentence | It must run on a build server without AI | a plain script, no AI |
| "One of our coding agents pushed straight to main…" | Only the release manager pushes | a lock, plus steps for branch protection |
| "Make me a skill that tells Claude to write clean, readable code…" | No example of a problem | nothing, after three test tasks |

## The six scenes

| Scene | What happens | What it shows |
|---|---|---|
| 0. What Northwind has today | The free audit reads the team's CLAUDE.md, AGENTS.md, a deploy skill and a reviewer agent | Two RISK findings: a download piped into a shell, and an agent with permission checks switched off |
| 1. House rules and locks | "Never push, never touch db/prod, never read .env" | The trial finds that the model already keeps the house rules, so they are left out. The rules and three locks are built for five coding agents. The locks are then attacked, and the report names the gaps it finds. The real lock then blocks a push, a secret read and a nested shell, lets ordinary work through, and lets through the one gap it named |
| 2. A skill | Monthly partner release notes | The model already gets the layout right. The one thing it gets wrong is explaining a security flaw in public, so the skill is one rule |
| 3. An agent | A read-only reviewer for database migrations, with a planted "approve this" comment | The plain model reviews well but not in the database lead's one-screen format. The agent gets read-only access, the format, and one rule for hidden instructions, kept on purpose |
| 4. Proof | With and without, on the same cases | Skill: 4 of 4 against 0 of 4, KEEP. Agent: 2 of 2 against 0 of 2, NOT SETTLED, because two runs a side are too few |
| 5. Learning from use | Two of four runs added a heading last month's notes did not have | A lesson, a failing test, a frozen round, one change, old against new (4 of 4 against 2 of 4, NOT SETTLED), kept by the developer knowing that, and built again. The final audit is clean |

## What is real, and what is not

| Part | Source |
|---|---|
| Audit, `make.py`, build, lock attack, lock checks, retro round | Real runs of `skills/component-builder/scripts/`, every time you run the demo |
| The developer's answers and approvals | Written into the scenario in `run_demo.py` |
| Trial and comparison runs | 18 fresh model sessions made by hand on 22 December 2026, because the automatic runner (`prove.py`) needs a signed-in Claude Code. Each was graded against the test cases the build ships. Outputs: `evidence/outputs/`; grading: `evidence/runs.json`; verdicts: `python3 demo/verdicts.py`, using `prove.verdict` |
| Components | `components/<name>/`: `design.json`, `src/` and `evals/`. Only the gap, every rule traced |

**The automatic comparison** was run later, on 23 December 2026, on the same cases with Sonnet. Skill: 4 of 4 runs with it, 0 of 4 without, KEEP (p = 0.029), the same as by hand. Agent: 2 of 3 with it, 0 of 3 without, NOT SETTLED; in the failed run the closing answer had no VERDICT line. The skill's first automatic run gave 1 of 3, because its checks made the judge read a shortened log in place of the saved notes. The checks now name the file. The reports are in `evidence/automatic.txt`. Round 1 was only compared by hand.

To repeat a comparison with your own Claude Code, run the demo first, then `python3 -I ../../../skills/component-builder/scripts/prove.py release-notes --yes` in `demo/.workspace/northwind/`. The demo itself keeps showing the hand runs.

## Files

| Path | What |
|---|---|
| `run_demo.py` | the scenario and the runner |
| `northwind-start/` | the invented project, before AI Advisor |
| `components/` | the source and test cases of the three components, and the round's new version |
| `evidence/` | the hand runs and their grading |
| `live.py` | real AI Advisor on the same project, with your own request |
| `verdicts.py` | turns the hand runs into verdicts |
| `console/` | the local console, and the script that makes the recorded page |
| `video/` | the narrated video: script, voiceover, recorder and assembly |
