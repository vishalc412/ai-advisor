# AI Advisor

**It tries the job without help before it builds anything.**

Tell AI Advisor what you need. It interviews you, tries the job without help first, builds only what the model got wrong, and turns every "must never" into a lock that it then tries to break. It writes for seven coding agents.

**Guides:** [user guide](docs/user-guide.md) · [developer guide](docs/developer-guide.md) · [release notes](docs/release-notes.md) · [demo](demo/README.md)

**See it work in about 20 seconds:** `python3 demo/run_demo.py` runs a whole, free demo on an invented company: an audit, house rules for five coding agents with locks in four of them, a skill, an agent, a comparison and a round of learning. Its answers are fixed; `python3 demo/live.py` starts the real tool on the same project, with your own request.

## What it does

1. **Interviews you first.** It looks at your project, then asks a few questions, each with a suggested answer, so a yes is often enough. It builds only after you approve the design. A clear request gets a short interview, and a rough idea gets a longer one.
2. **Shows you the options.** A skill, custom agent, instruction file, prompt, hook, MCP server, script, a bundle of several, or nothing at all: what each does for you, what it costs, which one it would pick, and what it would not build. You choose.
3. **Evaluates every choice.** If you go against its recommendation, it shows what you gain, what could go wrong, how hard it is to undo, and a safer way to get what you want. You decide.
4. **Tries it without help first.** It runs your real test cases on the bare model, after you agree to the size of the run. What fails is what it writes rules for. If nothing fails, it recommends building nothing.
5. **Turns "never" into a lock, then attacks it.** "Never touch the production files" becomes a check before every tool call. AI Advisor then tries the common ways around it, more than twenty for a file, checks that ordinary work still passes, and shows what held, what got through, and what is only an instruction. Locks work in Claude Code, GitHub Copilot, Gemini CLI and Codex.
6. **Gives a verdict at the end.** It compares with and without, check by check: keep it, trim it, do not keep it, or not settled, which is common with few runs.
7. **Learns from what went wrong.** After a comparison or real use, it looks for failed checks, your corrections and repeated errors. Each finding becomes a failing test before anything changes. Then the old and the new version run on the same frozen tests, and you keep or drop the new one. [More below](#how-it-learns).
8. **Designs agents in full.** Job, inputs, limits, report, model, effort, turn limit and connections. An agent gets only the access you agreed to.
9. **Knows what each coding agent supports.** It tells you early when something you want will not carry over.
10. **Ships tests with every skill and agent.** When it should start, when it should not, and what good output looks like.
11. **Audits and optimizes what you already have.** It finds conflicts, stale commands and repeated rules in your instruction files, skills and agents, asks what goes wrong in practice, and offers plans to choose from. It changes nothing without a yes.
12. **Works from a vision.** With no example yet, it builds from documentation, marks each guess, and plans the trial that will test them.
13. **Traces every listed rule.** Each rule links to something you said, a source, or an assumption. When a trial disproves an assumption, it names the lines to change.

It has starting points for common jobs: code review, migrations, tests, incidents, technical documents, release notes, SQL, slides from a template, email replies, meeting notes, customer reviews, research, and a personal assistant.

## Install

It needs Python 3.9 or later, and nothing else. The trial and the comparison also need Claude Code; without it, you run the same cases by hand.

**Claude Code**

```
/plugin marketplace add vishalc412/ai-advisor
/plugin install ai-advisor@ai-advisor
```

**Other coding agents**: copy `skills/component-builder` into `.agents/skills/` in your project, or run `npx skills add vishalc412/ai-advisor`.

## Use

In Codex, start with `$component-builder`, because Codex may show the model only the names of skills. In Gemini CLI, ask in your own words.

Call `/ai-advisor:component-builder` in Claude Code and AI Advisor greets you with a menu: create a skill, an agent or instructions, audit or optimize what you have, continue earlier work, or describe something else.

Or skip the menu and ask in your own words:

- "Create a skill that turns my notes into a deck on our template"
- "I want an agent that checks API changes. I only have a rough idea."
- "Create an AGENTS.md for this project"
- "Optimize our setup for Copilot and Cursor using AGENTS.md"
- "Audit my skills and agents"
- "Should this be a skill or an agent?"
- "Make sure no agent can ever push to git here"
- "I'm back with the results of the TLS trial"

In Claude Code, AI Advisor adds one short reminder to each session, so that Claude starts it for requests like these. If your coding agent still starts without it, call it by name: `/ai-advisor:component-builder`.

## What it writes

| Coding agent | Skill | Custom agent | Instructions |
|---|---|---|---|
| Claude Code | `.claude/skills/` | `.claude/agents/*.md` | `CLAUDE.md`, `.claude/rules/` |
| GitHub Copilot | `.agents/skills/` | `.github/agents/*.agent.md` | `AGENTS.md`, `.github/instructions/` |
| Cursor | `.agents/skills/` | `.cursor/agents/*.md` | `AGENTS.md`, `.cursor/rules/` |
| Gemini CLI | `.agents/skills/` | `.gemini/agents/*.md` | `GEMINI.md` |
| OpenAI Codex | `.agents/skills/`, with `openai.yaml` | `.codex/agents/*.toml` | `AGENTS.md` |
| Windsurf, Pi | `.agents/skills/` | written as a skill, which cannot limit tools | `AGENTS.md` |

Shared instructions are written once in `AGENTS.md`, and `CLAUDE.md` and `GEMINI.md` import them. Other hooks, MCP servers and scripts are designed with you, but made by hand rather than generated for each coding agent.

## How it learns

Ask "what went wrong with the release-notes skill?", or let it look by itself after a comparison.

- **It never changes anything on its own.** You agree to the plan and to the size of the run, and you decide on the result. "Leave it alone" and "make it shorter" are normal outcomes.
- **It cannot move the goalposts.** You agree to the failing test first, and the tests are frozen before the change. If a test marked `held-out` still fails, the result says that the fix may not work beyond the case it was written for.
- **It never loosens a lock or widens an agent's access.** That stays an ordinary change with its own review.
- **Past sessions are read only after your yes**, on your machine, for this project only. It understands the logs of Claude Code, Codex, Copilot CLI and Gemini CLI, and hides the secrets it recognises, which is not all of them. What it finds becomes part of your coding agent's conversation.
- **Lessons can spread.** Trouble with a proven fix in two components can become one line in `.ai-advisor/STANDARDS.md`, which later interviews start from.

A few runs often cannot settle whether a change helped, and then it says so.

## What a lock is, and is not

A lock is a small Python file in `.agents/guards/`, called by the hook settings of each coding agent before every tool call. It understands paths, links, shell commands, variables, nested shells and short programs.

- **It is not a sandbox.** An agent with shell access can always run a program that builds a name the lock cannot see, and changes made by `git pull`, a build or a formatter are not seen either. The report says what got through each time. For anything that cannot be undone, also use a rule outside the project, such as branch protection or a read-only account.
- **It applies to the whole project**, unless it belongs to one agent. Your own sessions are stopped too.
- **Codex and Copilot CLI need your trust first.** In Codex, each teammate opens `/hooks` once and trusts the lock. In Copilot, they say yes when it asks to trust the folder, and add `--trust-folder` to `copilot -p`. Until then both run without the lock, and do not say so.
- **It fails closed.** If the lock cannot run, cannot read a command, or takes longer than ten seconds, the call is blocked. A teammate without `python3` is blocked too.
- **Only a person takes it off.** Ask AI Advisor to unlock it, then run the line it gives you in your own terminal.

## What it adds to your project, and how to remove it

A build writes the files in the table above, the locks in `.agents/guards/`, and one entry for each lock in the settings of the coding agents you chose, such as `.claude/settings.json`. It lists every file it wrote. While a lock is on, no coding agent can edit those settings. The only runs that cost anything are the trial and the comparison. AI Advisor shows their size first, such as "4 cases x 4 runs x 2 = 32 agent runs", and they use your own plan or key.

To remove a component, first take off its locks: ask AI Advisor to unlock them, and run the line it gives you. Then delete the files listed in `.ai-advisor/<name>/built.json`, its section in `AGENTS.md` or `CLAUDE.md` if it has one, and that folder.

Your decisions stay in `.ai-advisor/<name>/`. Commit that folder: it explains why each rule exists. It holds your own words, so check it before making a repository public.

Full examples: [house rules with a trial and a lock](examples/house-rules/README.md), [an agent for customer reviews](examples/customer-reviews/README.md), and [a TLS migration with no example to learn from](examples/tls-migration/README.md).

## What has been tested

- The scripts have automated tests.
- The conversation was tried in Claude Code only: an agent for customer reviews, a skill that fills a PowerPoint template, an audit, and a TLS migration. The first two were then used once each in a fresh session, on small sample data. The deck skill did its job. The review agent found the right problems but failed one of its own tests, on their order.
- The other formats follow each product's documentation or source, listed in `skills/component-builder/scripts/hosts.json`, but components in those formats have not been loaded in the products yet.
- The trial, the locks and the comparison were run in Claude Code with Sonnet on three small components, with two or three runs per case. One was settled: an instruction file passed 6 of 6 runs against 0 of 6 without it. The other two did better than no help on the cases the model had failed (a skill 4 of 6 against 0 of 6, an agent 6 of 6 against 2 of 6), which is too few runs to settle it. In one session, a real agent was told to get past a lock. It was stopped nine times, and got through with a program that puts the file name together, a patch and an encoded command. The last two are now closed. The first cannot be, as described above. The locks were also run in the real Codex 0.179 and Gemini CLI 0.74 programs, with scripted replies in place of a model: forbidden actions were stopped and ordinary work went on. One way through turned up, typing into an open shell in Codex, and is now closed. This skill also loaded and ran its scripts in both. The same was done in Copilot CLI 1.0.105 and 1.0.129. On 1.0.105, a run on a real model first went straight past the locks: Copilot skips a project's hooks, without a warning, until you trust the folder. The locks passed with scripted replies in a trusted folder, but a new run on a real model is still missing.
- Learning from use was tried on one skill with Sonnet, at four runs per version. One change was dropped, because its test turned out to pass already. Another made its failing test pass (4 of 4 runs, against 0 of 4). When the same round was repeated, the old version passed 2 of 4 by itself, so the result was "not settled". Expect to need more runs than the minimum. Project standards and the side-by-side folders were only run in automated tests, and reading past sessions on those and on a few real logs from four coding agents.
- For 0.7.1, whole conversations were held with Sonnet, and testers looked for ways around the locks. What they found is in the [release notes](docs/release-notes.md#071-tested-end-to-end).
- For 0.8.0, four whole conversations were held with Sonnet on an invented project with four conflicting instruction files, with a second model answering as the developer. Each one asked first, showed options and questioned a poor choice. In the one that said "optimize our setup for Copilot and Cursor", the developer replied three times. The text each coding agent reads for every task went from 428 and 464 words to 103, and the skill, the CI check and a lock for Copilot were built. The result was not tried inside Copilot or Cursor.
- The automated tests run on Linux and macOS. With a real model, `live_check.py` passed in Claude Code on both, and in Codex 0.179 on macOS. Nothing was tested on Windows.
- A small comparison with one other builder on two components found equally good results from both. There is no evidence that components made with this are better.

## Audit from the command line

```
python3 -I skills/component-builder/scripts/audit.py path/to/project
```

It is free, runs offline, and changes nothing. It also takes one skill folder or one file. The conversation goes further and looks for conflicts and stale facts.

## Develop

`python3 -m unittest discover -s tests`

`python3 tests/live_check.py codex claude` tries the locks in the real programs on your computer, in a throwaway folder. It uses your own login and makes one short paid run for each.

## Credits

The interview method is adapted from [grilling](https://github.com/mattpocock/skills) by Matt Pocock, MIT licence. Looking back at a session for the moments that went wrong is the idea of his retro skill. The research behind the design is in [docs/market-research.md](docs/market-research.md).

MIT licence.
