# User guide

For anyone who wants a skill, an agent, an instruction file or a lock for their coding agent. It covers version 0.9.1.

- [Install](#install)
- [Your first component](#your-first-component)
- [What AI Advisor can build](#what-ai-advisor-can-build)
- [How the conversation goes](#how-the-conversation-goes)
- [Locks: making "never" hold](#locks-making-never-hold)
- [Is it any good? Results and what they mean](#is-it-any-good-results-and-what-they-mean)
- [Improving something you built](#improving-something-you-built)
- [Checking what you already have](#checking-what-you-already-have)
- [What it costs](#what-it-costs)
- [Files, privacy and removal](#files-privacy-and-removal)
- [When something goes wrong](#when-something-goes-wrong)

## Install

You need Python 3.9 or later. The automatic trial and comparison also need Claude Code. With another coding agent, AI Advisor gives you the same test cases to run by hand. Linux and macOS are tested; Windows is not.

### Claude Code

In your computer's terminal, not in a chat:

```
claude plugin marketplace add vishalc412/ai-advisor
claude plugin install ai-advisor@ai-advisor
```

Or type the same thing inside Claude Code, one line at a time:

```
/plugin marketplace add vishalc412/ai-advisor
/plugin install ai-advisor@ai-advisor
```

Then restart Claude Code. To check it, run `claude plugin list` and look for `ai-advisor`, version 0.9.1, enabled.

### Other coding agents

Run this in your project folder. It needs Node.js, and installs into `.agents/skills/`:

```
npx skills add vishalc412/ai-advisor
```

**For GitHub Copilot in VS Code,** also copy it to the folder that VS Code reads:

```
mkdir -p .github/skills && cp -R .agents/skills/component-builder .github/skills/
```

Without Node.js, download [the repository](https://github.com/vishalc412/ai-advisor) and copy its folder `skills/component-builder` to the same place.

### Update or remove

In Claude Code, to update and then to remove:

```
claude plugin marketplace update ai-advisor
claude plugin update ai-advisor@ai-advisor
```

```
claude plugin uninstall ai-advisor@ai-advisor
```

Then restart Claude Code. It does not update by itself: to change that, type `/plugin`, open **Marketplaces**, select `ai-advisor` and turn auto-update on.

In other coding agents, copy the folder again, or delete it.

If you installed it under its old name, Crib AI Component Builder, follow the [release notes](release-notes.md#updating) instead.

After an update, build every component that has a lock again. Uninstalling does not touch what you built. A lock stays on until you [take it off](#taking-a-lock-off).

## Your first component

1. Open Claude Code in your project and type `/ai-advisor:component-builder`. In Copilot and Cursor, type `/component-builder`. In Codex, type `$component-builder`. In any other coding agent, say "use the component-builder skill".
2. Pick from the menu, or say what you need: "Create a skill that writes our release notes."
3. Answer its questions, or say "yes" to its guesses. A real example helps more than any description, such as last month's release notes.
4. Look at the options and the draft, and pick one. That is your go-ahead: it builds at once, and nothing before that.
5. Try the result in a new session. The last message says what to type.

You can skip the menu and simply ask. If your coding agent answers without AI Advisor, call it by name as in step 1.

## What AI Advisor can build

| You need | It builds |
|---|---|
| Know-how for some tasks, in your main conversation | a skill |
| A separate worker with limited access or its own context | an agent |
| A short rule that matters in almost every task | an instruction file entry |
| One task, now and then, started by hand | a prompt that you start by name; the last message says how |
| The same result every time, with no judgement | a script, for CI, a skill or a person |
| Live data or actions in another system | an MCP server, connected, and tried with one real question |
| Something that must never happen | a lock |
| One job that needs several of these | a bundle |
| Something the model already does well | nothing, and it tells you so |

A hook that *does* something, such as formatting after each edit, has no builder. AI Advisor suggests a git hook or a CI step instead, or writes it with you by hand.

You do not have to know which one you need. Describe the job, and AI Advisor shows the options side by side, says which one it would pick and what it would not build, and lets you choose.

### Which coding agents get what

| | Skill | Agent | Instructions | Locks |
|---|---|---|---|---|
| Claude Code | yes | yes | yes | yes |
| GitHub Copilot | yes | yes | yes | yes, after you trust the folder; not yet seen working in VS Code: try it once |
| OpenAI Codex | yes | yes | yes | yes, after you trust the lock |
| Gemini CLI | yes | yes | yes | yes |
| Cursor | yes | yes | yes | yes, but not yet seen working inside Cursor: try it once |
| Windsurf, Pi | yes | written as a skill, with no limits on tools | yes | no, the rule goes into `AGENTS.md` |

MCP servers are connected for the first five. Windsurf and Pi keep them outside the project, so there each person adds them.

## How the conversation goes

| | AI Advisor | You |
|---|---|---|
| 1 | reads your project, then asks at most four questions, each with its guess | "yes", or correct a guess |
| 2 | shows the options side by side, with a finished draft of its pick | pick one, or change the draft |
| 3 | builds your pick, or first tells you why it does not fit | have the last word |
| 4 | hands it over: what to type, what it assumed, what only you can do | try it |

Most jobs take two to four short replies. If your request already says everything, it goes straight to the options.

**The options** always hold something smaller, or nothing at all. The draft shows what starts it, what it does, what it never does, its biggest risk, and what AI Advisor assumed.

**When you disagree with it.** AI Advisor shows what you gain, what could go wrong, how hard it is to change later, and a safer way. Then you decide. It warns once per choice.

**When you are in a hurry.** Say "enough, build it". It takes its own answers for whatever is open, builds, and lists them so that you can correct one.

**When you are not sure you need anything.** Ask it to try the job without help first. It runs a few of your requests on the plain model, and builds only what goes wrong there. This costs agent runs, so it tells you how many before it starts.

**When you have no example yet.** That is fine. AI Advisor works from documentation, marks each guess, and plans a first trial that tests the guesses.

**Coming back later.** Start AI Advisor in the same project. It finds your earlier work and offers to continue.

## Locks: making "never" hold

An instruction asks; a lock stops. Say, for example:

> Make sure no agent can ever push to git, change `db/prod`, or read `.env`.

AI Advisor checks every tool call against the lock before it runs. A lock can hold:

| Kind | Example |
|---|---|
| a file that must not change | `db/prod/**`, or several at once: `db/{prod,live}/**` |
| a file that must stay unseen | `.env` |
| a command that must not run | `git push` |
| a tool that must not be used | `mcp__github__merge*` |

After the build, AI Advisor tries to break each lock and reports the result:

| Report | Meaning |
|---|---|
| `HELD` | It stopped every attempt. |
| `HELD, 1 GAP` | It stopped everything except what the report names. Read that gap. |
| `NO LOCK` | No machine can block this. The report names what the rule rests on instead. |
| `NOT ACTIVE UNTIL TRUSTED` | You still have to trust it, as described below. |
| `TRY IT ONCE` | It follows the documentation, but nobody has seen it work inside this program yet. Ask for one forbidden thing. |
| `NOT ACTIVE` | Claude Code's settings have `disableAllHooks`, so no lock runs. Take that line out. |
| `NOT LOCKED` | This coding agent cannot be locked by AI Advisor. There the rule is only an instruction. |
| `BROKEN` | Something got through that should not. Do not use it yet. |
| `too strict` | It stopped ordinary work. The pattern is probably too wide. |

### Know this before you rely on one

- **A lock is not a sandbox.** A program can always put a file name together in a way the lock cannot see. For anything you cannot undo, also use something outside the project: branch protection, or a read-only account.
- **It applies to everyone's agents in this project,** you included, unless it belongs to one agent. In Copilot, Cursor and Gemini CLI, a lock for one agent also holds for all of them.
- **Every teammate needs `python3`.** Without it, every tool call is blocked.
- **Nobody has seen a lock work inside Cursor or VS Code yet.** It stops the scripted attacks there. Try it once.
- **Codex and Copilot ignore a new lock until you trust it, and do not say so.** In Codex, open `/hooks` and trust it. In Copilot, say yes when it asks to trust the folder, and add `--trust-folder` to `copilot -p`.
- **Test it once yourself.** Ask your agent for the forbidden thing and see that it is stopped.

### Taking a lock off

Only a person can do this. Ask AI Advisor to unlock it. It gives you one command, ending in `--unlock`, to run in your own terminal.

## Is it any good? Results and what they mean

**The status after a build** says where the rules come from, not whether they help.

| Status | Meaning |
|---|---|
| `UNPROVEN` | Some rules are guesses that nobody has tested yet, or nothing comes from real use. Fine for a first trial. |
| `GROUNDED` | The rules rest on real examples or results. |
| `NEEDS REWORK` | Real use showed that something it relies on is wrong. |
| `LOCKS ONLY` | There are only locks, so there is nothing else to judge. |

**The verdict after a comparison** says whether it helped, on your cases, with that model.

| Verdict | What to do |
|---|---|
| `KEEP` | Use it. |
| `TRIM` | Some checks pass without it too. Cut the rules that exist only for those. |
| `DO NOT KEEP` | The model does as well, or better, without it. You have saved yourself some upkeep. |
| `NOT SETTLED` | Too few runs to tell. This is common. Run more, or treat it as unknown. |

## Improving something you built

Ask "what went wrong with the release-notes skill?" If the menu shows "Improve or continue earlier work", you can pick that instead.

1. **AI Advisor looks for trouble:** failed checks, and guesses that turned out wrong. It asks before reading your past sessions, because they can hold private text.
2. **It suggests at most three fixes.** Removing a rule is one of the possible fixes. So is leaving it alone.
3. **It writes a test that shows the mistake,** and you agree to the plan.
4. **It freezes the old version and its tests,** changes the source, and runs both versions on the same tests.
5. **You keep the new version or drop it.**

| Result | Meaning |
|---|---|
| `KEEP THE NEW VERSION` | It fixes what it was written for. Read any doubt it adds. |
| `KEEP THE SHORTER VERSION` | Nothing got worse with fewer words. |
| `NOT SETTLED` | The runs do not show a clear difference. |
| `DROP IT` | It is worse, or the old version already passed. |

It never changes anything on its own, and this route can never loosen a lock or give an agent more access.

If the same trouble is fixed in two components, AI Advisor offers to save one line in `.ai-advisor/STANDARDS.md`. Later interviews start from it.

## Checking what you already have

Say "audit our AGENTS.md" or "optimize our setup for Copilot and Cursor". AI Advisor then:

1. checks the files against your project, and shows the three findings that cost you most
2. asks what an agent last got wrong, who uses which editor, and what matters most to you
3. offers two or three plans, from repairing what is wrong to one short shared file with skills and locks, and shows how much each coding agent reads before and after
4. tells you if your choice leaves one of your problems unsolved
5. edits right after you pick, and lists every rule it removed and why
6. gives you one check to try in each editor

To run only the free check, use a copy of this repository:

```
python3 -I skills/component-builder/scripts/audit.py path/to/your/project
```

| Level | Meaning |
|---|---|
| `RISK` | could leak a secret, run a stranger's code, or hide text from you |
| `FIX` | broken: it will not load, or points at something missing |
| `IMPROVE` | works, but costs more or helps less than it could |
| `NOTHING FOUND` | the free check found no problem. It reads form, not meaning, so this does not say that the content is right |

It changes nothing. In a conversation, AI Advisor also looks for conflicting rules and facts that are out of date.

## What it costs

AI Advisor is free. The conversation uses your coding agent's normal quota. Three things start extra agent runs, and AI Advisor shows the number and waits for your yes each time:

- the comparison with and without
- the trial without help, if you want to know first whether you need anything
- the comparison of an old and a new version

For example, 3 cases x 3 runs x 2 = 18 agent runs, plus short calls to judge the answers. The build, the lock attack, the audit and looking for trouble start no agent runs.

## Files, privacy and removal

| Where | What |
|---|---|
| `.claude/`, `.agents/skills/`, `.github/`, `.cursor/`, `.gemini/`, `.codex/`, `.mcp.json` | the finished files, for the coding agents you chose |
| `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, `.github/copilot-instructions.md` | a marked section, if you built instructions. Your own text around it stays |
| where your project keeps them, such as `scripts/` or `tools/` | scripts and MCP servers |
| `.agents/guards/` | the locks |
| `.ai-advisor/<name>/` | your decisions, the source, the tests and the results |

**Commit `.ai-advisor/`.** Its `DECISIONS.md` explains why each rule exists. It holds your own words, so read it before you make a repository public.

**Privacy.** AI Advisor has no server and collects nothing. Its scripts make no network calls of their own, but the trial and the comparisons send your test cases to the model through Claude Code. Past sessions are read only after your yes, on your computer, for this project only. AI Advisor hides the secrets it recognises, which is not all of them, and what it finds becomes part of your conversation with your coding agent.

**To change a component,** ask AI Advisor, or edit its source in `.ai-advisor/<name>/src/` and build again. If you edit a finished file by hand, the next build stops and shows you the file. There is one exception: text inside AI Advisor's own section of a shared file, such as `AGENTS.md`, is replaced without a warning. Tests that you sharpened by hand in `evals/` stay as you left them.

**If you build for fewer coding agents than before,** the files for the others stay, and the build names them. Delete them if you no longer need them.

**To remove a component:**

1. Take off its locks first, as [described above](#taking-a-lock-off).
2. Delete the files listed in `.ai-advisor/<name>/built.json`.
3. Delete its section in `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` or `.github/copilot-instructions.md`, if it has one.
4. For an MCP server: delete its entry under `mcpServers` in `.mcp.json`, `.cursor/mcp.json` and `.gemini/settings.json`, and the block with its name in `.codex/config.toml`.
5. Delete `.ai-advisor/<name>/`.

## When something goes wrong

| What you see | What to do |
|---|---|
| `zsh: no such file or directory: /plugin` | `/plugin …` works only inside Claude Code. In a terminal, use `claude plugin …`. |
| `Operation not permitted` or `EPERM` during the install | The command ran inside a coding agent's sandbox. Run it in your own terminal. |
| The plugin is not found | Run `claude plugin marketplace update ai-advisor`, then install again. |
| It is installed, but nothing happens | Restart Claude Code, then call `/ai-advisor:component-builder`. |
| It behaves differently from this guide, or builds without showing options | You probably have an older version. Run `claude plugin list`, and [update](#update-or-remove). |
| Your agent does the job without AI Advisor | Update to 0.8.0 or later, which starts much more reliably in Claude Code. If it still happens, call it by name: `/ai-advisor:component-builder`. |
| Every tool call is blocked | `python3` is probably missing on this computer. A lock blocks when it cannot run. |
| `Blocked: the lock … cannot read this command` | The command was too complicated to check. Ask the agent to write it more simply. |
| `/component-builder` is unknown in Copilot | VS Code reads `.github/skills/`. Copy the folder there, as under [Install](#other-coding-agents). |
| A new MCP server does nothing | Your coding agent asks once whether to trust it. Also check that the variable it needs is set where you started the program. |
| A lock does nothing in Codex or Copilot | It is not trusted yet. See [Locks](#know-this-before-you-rely-on-one). |
| The build stops on a file it did not write | Look at that file. If you do not need your version, tell AI Advisor to replace it. |
| `this project's saved work is in .crib-ai-component-builder` | This tool had another name before 0.7.0. Run the `mv` line it prints, then go on. |
| `a round of improvement is open` | Finish it first: tell AI Advisor to keep or drop the new version. |
| `You have exceeded your monthly quota` | Your coding agent's plan is used up. Wait for it to reset, or use another agent. |

Still stuck? Open an issue at <https://github.com/vishalc412/ai-advisor/issues> with the message you saw. Remove anything private first.
