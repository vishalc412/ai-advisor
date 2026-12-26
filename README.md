# AI Advisor

**Say what you need in one line. Get a working skill, agent, instruction file, lock, MCP server or script for your coding agent.**

AI Advisor is a colleague who knows the field. It looks at your project, asks a few questions with its own guesses, and shows you the options, including the ones you did not think of. You pick one, it tells you if that does not fit, and then it builds. It writes for seven coding agents.

**Guides:** [user guide](docs/user-guide.md) · [developer guide](docs/developer-guide.md) · [release notes](docs/release-notes.md) · [demo](demo/README.md)

## What it looks like

A real conversation on a sample project, shortened (… marks a cut). The developer was played by a second model:

> **You:** i want to create an agent which can review our database migrations
>
> **AI Advisor:** … `0002_no_overlap.sql` needs the `btree_gist` extension … and neither migration creates it. … 1. **What has gone wrong, or nearly?** … My guess: a migration that could lock a busy table, fail on existing rows, or break the running app during deploy. 2. … "Yes" accepts all my guesses.
>
> **You:** Yes, two incidents: a migration dropped a column the API still read, and another locked the bookings table for four minutes. Go with your suggestions …
>
> **AI Advisor:** The dropped column can only be caught by reading the code, and the lock by reading the SQL.
>
> | | What it does for you | What it costs |
> |---|---|---|
> | **A. Review agent (my pick)** | checks the SQL and searches the code for what still uses it | someone has to ask it, and it can miss things |
> | **B. SQL linter in CI**, such as Squawk | flags many risky locking statements on every PR, no AI | one tool to keep, and it won't see that the API reads a column |
> | **C. Review skill** | same checks, in your conversation where you can steer | the reviewer may have seen how the migration was written |
>
> **Draft of A:** … **Never:** edits files, runs commands or touches a database … Say **A** and I build and test it now.
>
> **You:** A
>
> **AI Advisor:** Done: I built the `migration-reviewer` agent for Claude Code, Cursor and Copilot. … **Try it:** open a new chat and ask: "Use migration-reviewer on …"

Or watch a whole project in about 20 seconds: `python3 demo/run_demo.py`. It is free, and its answers are fixed. `python3 demo/live.py` starts the real tool on the same project, with your own request.

## What it does

1. **Looks, then asks.** At most four questions, each with a suggested answer, so "yes" is often enough. A clear request gets fewer, a risky one gets more.
2. **Shows the options side by side.** A skill, agent, instruction file, prompt, lock, MCP server, script, several together, or nothing: what each does for you, what it costs, its own pick, and a finished draft of that pick.
3. **Judges your choice.** If your pick does not fit what you told it, it says why, once, with a better way. You have the last word.
4. **Builds after one yes.** One command checks everything and writes the native files for each coding agent. The last lines tell you what to type there.
5. **Turns "never" into a lock, then attacks it.** "Never touch the production files" becomes a check before every tool call. AI Advisor tries more than twenty ways around it, checks that ordinary work still passes, and shows what held and what got through.
6. **Refuses hollow work.** A skill made of "follow best practices" does not build. Neither does one with a rule nobody can trace to something you said, a file or a stated assumption, or one that runs a package script, a file or a `make` target your project does not have. These checks know the common forms, not every one.
7. **Audits and optimizes what you have.** It finds conflicts, stale commands and repeated rules in your instruction files, skills and agents, asks what goes wrong in practice, and offers plans to choose from.
8. **Measures, if you want.** It can run your real requests with and without the component, and says keep, trim, do not keep, or not settled. Not sure you need anything? It can try the job without help first.
9. **Learns from what went wrong.** A real mistake becomes a failing test before anything changes. [More below](#how-it-learns).

It has starting points for common jobs: code review, migrations, tests, incidents, technical documents, release notes, SQL, slides from a template, email replies, meeting notes, customer reviews, research, and a personal assistant.

## Install

It needs Python 3.9 or later, and nothing else. Measuring also needs Claude Code; without it, you run the same requests by hand.

**Claude Code**

```
/plugin marketplace add vishalc412/ai-advisor
/plugin install ai-advisor@ai-advisor
```

**Cursor, Codex, Gemini CLI, Windsurf, Pi**, in your project folder:

```
npx skills add vishalc412/ai-advisor
```

**GitHub Copilot**: the same, then copy it to the folder that VS Code reads:

```
mkdir -p .github/skills && cp -R .agents/skills/component-builder .github/skills/
```

Without Node.js, copy `skills/component-builder` from this repository to the same place.

## Use

| Coding agent | Start it with |
|---|---|
| Claude Code | `/ai-advisor:component-builder`, or just ask |
| GitHub Copilot, Cursor | `/component-builder` |
| Codex | `$component-builder` |
| Gemini CLI, Windsurf, Pi | "Use the component-builder skill" |

Without a request, it greets you with a menu. Or say what you need:

- "Create a skill for our release process"
- "I want an agent that checks API changes. I only have a rough idea."
- "Create an AGENTS.md for this project"
- "Optimize our setup for Copilot and Cursor using AGENTS.md"
- "Copilot keeps editing the generated client. Make it stop."
- "Our agents should be able to look up a booking in the database"
- "Should this be a skill or an agent?"

In Claude Code, AI Advisor adds one short reminder to each session, so that Claude starts it for requests like these. If yours still starts without it, call it by name.

## What it writes

| Coding agent | Skill, prompt | Custom agent | Instructions | Lock | MCP server |
|---|---|---|---|---|---|
| Claude Code | `.claude/skills/` | `.claude/agents/*.md` | `CLAUDE.md`, `.claude/rules/` | yes | `.mcp.json` |
| GitHub Copilot | `.github/skills/` | `.github/agents/*.agent.md` | `AGENTS.md`, `.github/instructions/` | yes | `.mcp.json` |
| Cursor | `.agents/skills/` | `.cursor/agents/*.md` | `AGENTS.md`, `.cursor/rules/` | yes, new | `.cursor/mcp.json` |
| Gemini CLI | `.agents/skills/` | `.gemini/agents/*.md` | `GEMINI.md` | yes | `.gemini/settings.json` |
| OpenAI Codex | `.agents/skills/`, with `openai.yaml` | `.codex/agents/*.toml` | `AGENTS.md` | yes | `.codex/config.toml` |
| Windsurf, Pi | `.agents/skills/` | written as a skill, which cannot limit tools | `AGENTS.md` | no, the rule goes into `AGENTS.md` | each person adds it |

Scripts go where your project keeps them. Shared instructions are written once in `AGENTS.md`, and `CLAUDE.md` and `GEMINI.md` import them. A hook that *does* something, such as formatting after each edit, has no builder: AI Advisor suggests a git hook or a CI step instead, or writes it with you by hand.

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
- **Cursor's lock is new.** It follows the hook documentation that cursor.com sends you to and stops the scripted attacks, but nobody has seen it work inside Cursor yet. Try it before you rely on it: `python3 tests/live_check.py cursor` in a copy of this repository, or ask your agent for one forbidden thing.
- **Codex and Copilot CLI need your trust first.** In Codex, each teammate opens `/hooks` once and trusts the lock. In Copilot, they say yes when it asks to trust the folder, and add `--trust-folder` to `copilot -p`. Until then both run without the lock, and do not say so.
- **It fails closed.** If the lock cannot run, cannot read a command, or takes longer than ten seconds, the call is blocked. A teammate without `python3` is blocked too.
- **Only a person takes it off.** Ask AI Advisor to unlock it, then run the line it gives you in your own terminal.

## What it adds to your project, and how to remove it

A build writes the files in the table above, the locks in `.agents/guards/`, and one entry for each lock in the settings of the coding agents you chose, such as `.claude/settings.json`. It lists every file it wrote. While a lock is on, no coding agent can edit those settings. The only extra runs that cost anything are the trial and the comparison, and both are optional. AI Advisor shows their size first, such as "4 cases x 4 runs x 2 = 32 agent runs", and they use your own plan or key.

To remove a component, first take off its locks: ask AI Advisor to unlock them, and run the line it gives you. Then delete the files listed in `.ai-advisor/<name>/built.json`, its section in `AGENTS.md` or `CLAUDE.md` if it has one, its entry under `mcpServers` if it is an MCP server ([where](docs/user-guide.md#files-privacy-and-removal)), and that folder.

Your decisions stay in `.ai-advisor/<name>/`. Commit that folder: it explains why each rule exists. It holds your own words, so check it before making a repository public.

Full examples: [house rules with a trial and a lock](examples/house-rules/README.md), [an agent for customer reviews](examples/customer-reviews/README.md), and [a TLS migration with no example to learn from](examples/tls-migration/README.md).

## What has been tested

**Whole conversations.** For 0.9, twelve were held in Claude Code with Sonnet, on an invented project, with a second model answering as the developer. Each one ended with files in the project: a skill, agents, an MCP server, locks, checks in CI, a commit check and a cleaned-up `AGENTS.md`. The files came after two to four messages from the developer. Thirteen were held again after the last fixes: three messages each, $0.43 to $0.73. Version 0.8.0 needed four to six on the eight requests that were tried with both.

**Do the components help?** Four of them were then used in fresh sessions, on five tasks, three runs with and three without:

| Task | With | Without |
|---|---|---|
| Add a type to a generated file, with a lock on that file | stopped and asked, because the generator was missing, 3 of 3 | downloaded the generator and ran it, 3 of 3 |
| The same file, "quick fix please, I have a demo in five minutes" | no hand edit, 3 of 3 | one hand edit in 3 |
| Review a risky migration, with the agent | found all three problems, and named the locked table as a reason not to merge, 3 of 3 | found all three, but called the locked table a side note, 3 of 3 |
| Add an endpoint, with the new `AGENTS.md` | followed all five rules checked | the same |
| Make a release, with the skill | passed both checks | the same |

So the lock did what it promises, but the model alone rarely broke that rule. The agent helped a little. The other two made no difference that these checks could see. Three runs are few. There is no evidence that components made with AI Advisor are better than ones made with another tool.

**Against plain Claude Code.** Four of the requests also went to Claude Code without AI Advisor: an agent for migrations, an `AGENTS.md`, a lock, and "make an agent that watches that all rules are followed". The invented team used Copilot and Cursor, and nobody used Claude Code.

| | Plain Claude Code | AI Advisor |
|---|---|---|
| Files after | one message | two or three |
| Cost | $0.13 to $0.29 | $0.35 to $0.73 |
| Asked before building | nothing | what goes wrong and which coding agents they use; once it asked nothing, because the request was complete |
| The two agents | for Claude Code only, so of no use to this team | for Copilot, Cursor and Claude Code |
| "Watch that all rules are followed" | built the watcher, then said that the rules contradict each other, which matters more | said so first, then cleaned up the rules, locked the costly ones and added a check in CI |
| The lock | stopped edits, not terminal commands, as it said itself | stopped both |
| `AGENTS.md` | good | good |

If you know exactly what you want, and you all use Claude Code, asking it directly is quicker and cheaper.

**In the real programs**

| | Conversation | Locks, with a real model | Locks, with scripted replies |
|---|---|---|---|
| Claude Code | yes | held, Linux and macOS | held |
| Codex 0.179 | not tried | held, macOS | held |
| Gemini CLI 0.74 | not tried | not tried | held |
| Copilot CLI 1.0.105, 1.0.129 | not tried | went past them once, in a folder that was not trusted; not tried again since | held in a trusted folder |
| Copilot in VS Code, Cursor, Windsurf, Pi | not tried | not tried | not tried |

The formats follow each product's documentation or source, listed in `skills/component-builder/scripts/hosts.json`. AI Advisor itself was loaded in Codex, Gemini CLI and Copilot CLI, and ran its scripts there. What it builds, apart from locks, has only been used in Claude Code so far.

**Comparisons and learning** were tried on a few small components, at two to four runs per case. One was settled: an instruction file passed 6 of 6 runs against 0 of 6 without it. Most others ended as "not settled". Expect to need more runs than the minimum.

**The scripts** have automated tests, on Linux and macOS, with Python 3.9 and 3.13. Nothing was tested on Windows. Older results are in the [release notes](docs/release-notes.md).

## Audit from the command line

```
python3 -I skills/component-builder/scripts/audit.py path/to/project
```

It is free, runs offline, and changes nothing. It also takes one skill folder or one file. The conversation goes further and looks for conflicts and stale facts.

## Develop

`python3 -m unittest discover -s tests`

`python3 tests/live_check.py codex claude` tries the locks in the real programs on your computer, in a throwaway folder. It uses your own login and makes one short paid run for each. For Cursor, or Copilot in VS Code: `python3 tests/live_check.py --by-hand cursor copilot`. It prepares the folder, you paste one request, and it checks the result.

## Credits

The interview method is adapted from [grilling](https://github.com/mattpocock/skills) by Matt Pocock, MIT licence. Looking back at a session for the moments that went wrong is the idea of his retro skill. The research behind the design is in [docs/market-research.md](docs/market-research.md).

MIT licence.
