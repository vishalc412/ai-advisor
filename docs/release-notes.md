# Release notes

Every version up to 0.9.1, made on 22 and 23 December 2026. There are no git tags; each version names the commit that introduced it.

**On this page:** [Updating](#updating) · [0.9.1](#091-what-two-reviewers-found) · [0.9.0](#090-one-yes-builds-it) · [0.8.0](#080-a-conversation-not-a-form) · [0.7.2](#072-it-asks-first) · [0.7.1](#071-tested-end-to-end) · [0.7.0](#070-ai-advisor) · [0.6.0](#060-learn-from-use) · [0.5.1](#051-copilot-locks) · [0.5.0](#050-prove-it-first-and-locks) · [0.4.0](#040-new-name) · [0.3.0](#030-a-greeting-and-a-menu) · [0.2.0](#020-full-agents-instructions-bundles-and-audits) · [0.1.0](#010-first-version) · [Known limits](#known-limits)

## Updating

**From 0.7.0 or later:** run `claude plugin marketplace update ai-advisor` and `claude plugin update ai-advisor@ai-advisor`, then restart Claude Code. It does not update by itself unless you [turn that on](user-guide.md#update-or-remove). **Build every component that has a lock again.** The locks in your projects are copies, so they do not get the fixes by themselves.

**From an older version:**

This tool was called **Crib AI Component Builder** until 0.6.0, so updating from an older version means a new installation. In your terminal:

```
claude plugin uninstall crib-ai-component-builder@knowledge-crib
claude plugin marketplace remove knowledge-crib
claude plugin marketplace add vishalc412/ai-advisor
claude plugin install ai-advisor@ai-advisor
```

If the first line says that the plugin is not installed, go on with the next one. Then restart Claude Code.

**In each project where you built something:**

1. Commit your work.
2. Rename the folder with your decisions: `mv .crib-ai-component-builder .ai-advisor`. If you forget, AI Advisor stops and prints this line.
3. Build each component again. This also brings the newest fixes to your locks. Old sections in `AGENTS.md` and similar files are replaced, and old hook files for Copilot are removed.

| You come from | Also |
|---|---|
| 0.4.0 or earlier | The next build of each component asks two new questions: a trial without help, and what must never happen. |
| 0.3.0 or earlier | Uninstall `crib-builder@knowledge-crib` instead. The folder to rename is `.crib-builder/`. |
| The very first version | Uninstall `bob@knowledge-crib` instead. The folder to rename is `.bob-builder/`. |

## 0.9.1 What two reviewers found

One reviewer tried to break the scripts of 0.9.0, another followed its guides word for word. This version fixes what they found. **Build components with a lock again to get the better locks.**

**Locks**

- "Never force push" also stops `git push -f`, `--force-with-lease` and `git push origin +main`. The same goes for the short and long form of other common options. For an option it does not know, the build says that only this spelling is locked.
- Deleting or moving a folder with a locked file in it is stopped for connected tools and for Cursor's delete tool as well.
- A lock on a tool name that no coding agent uses is refused. Before, it was reported as held and stopped nothing.
- The line that takes a lock off now works after a change in `design.json`.

**Safer builds**

- **No secrets in committed files.** Passwords, tokens, keys and addresses with a password stop the build in every file it writes, and in `design.json`. The audit finds them too. It knows common forms only.
- **What you wrote stays.** A server of yours with the same name, what you added to an entry of ours, and your own hook in the same settings are never overwritten. A build that finds a clash stops and asks.
- **Links are understood.** When `CLAUDE.md` is a link to `AGENTS.md`, or one skill folder is a link to another, there is one file and it gets the text once.
- **Tests you sharpened by hand stay,** also when you build again.
- **Nothing is left behind** by a failed build or a dry run, and mistakes in `design.json` are named in plain words.
- **More commands are checked:** a file or a `make` target that your project does not have, next to package scripts. It knows the common forms, not every one.
- **MCP servers:** variables in arguments and addresses, and headers for Codex, are written the way each coding agent needs them. A server that got another name does not stay connected under the old one. "Works" now means that a tool was really called.

**New**

- **Reviewers that run commands but do not edit.** The new access level `check` gives an agent `git diff` and the tests, but no edit tool. In Codex and Cursor it runs in their read-only mode; elsewhere a command could still change a file, and the build says so.

**In the conversation**

- **You always see the options before anything is built.** If you answered its questions with "go with your pick", 0.9.0 sometimes took that as the choice and built at once, without showing what it was going to make. That happened in 6 of 15 test conversations. With the new rule it happened in none of 26.
- **"Optimize our `AGENTS.md`" edits your files in place.** The steps in 0.9.0 could lead to a new section next to the old, conflicting rules.
- It offers a comparison only for what can be measured, and says when nobody has tried a component yet.
- Before it locks a generated file, it checks that the command that writes it works. Otherwise the lock would leave your agents stuck.

**Checked:** each fault in the scripts got a test; without the fixes, 28 of them fail. Thirteen whole conversations were held again, with files after three messages each, for $0.43 to $0.73. In eight evals of the plugin itself, on Sonnet, every run with it passed; in four of them plain Claude Code passed as well. A ninth, for the options, is new.

## 0.9.0 One yes builds it

A test of whole conversations showed the weak point of 0.8.0: it asked well, but took long to build. The developer had to reply four to six times, and small mistakes in the paperwork cost the agent many steps. This version was rebuilt around the result.

**The conversation**

- **Three short messages from you are usually enough:** your request, your answers, your pick. The options now come with a finished draft, and picking one is the go-ahead. There is no second yes, and no paperwork in between.
- **The last message is useful.** It says what to type in your coding agent, what it assumed, what it did not test, and what only you can do.
- **The trial without help is now an offer,** for when nobody knows what goes wrong today. It used to be a step before every build.

**What it can build**

- **MCP servers.** It writes a small server, connects it for five coding agents, starts it and calls a tool with real values. A server that already runs somewhere is connected too.
- **Scripts,** for CI, for a git hook or for a person, with their test. They live in your project, in one copy.
- **Prompts** become a command that you start by name. The last message says how in each coding agent.
- **Locks in Cursor.** This is new, and has not been seen working inside Cursor. Try it once: `python3 tests/live_check.py --by-hand cursor`.
- **For Windsurf and Pi,** which cannot run a lock, the rule is now written into `AGENTS.md`.

**Safer builds**

- **All or nothing.** One command checks everything, lists every problem at once, and builds. If something cannot be written, such as in a sandbox, nothing changes, and it tells you what to run.
- **No hollow components.** Text that is mostly stock advice, a package script that your project does not have, or the wrong package manager stops the build.

**Changed for you**

- Skills for GitHub Copilot now go to `.github/skills/`, the folder that both VS Code and GitHub name. Copy AI Advisor itself there too, see [Install](../README.md#install). After you build a skill again, delete the old copy in `.agents/skills/` if no other coding agent uses it; the build names it.
- **Build components with a lock again** to get the lock in Cursor too.
- Your saved decisions keep working. A prompt becomes a skill the next time you build it, and the build removes the old file in `prompts/` unless you edited it.

**Checked:** see [What has been tested](../README.md#what-has-been-tested). On the same eight requests, the files were there after two or three messages (0.8.0: four to six), in 8 to 17 steps of the agent (18 to 44), for $0.35 to $0.63 a conversation ($0.81 to $3.40).

## 0.8.0 A conversation, not a form

You say little, AI Advisor looks things up, and you decide together.

**For something new**

- **It asks before it recommends.** The first reply shows what it saw in your project and asks up to four questions, each with a suggested answer. Before, it recommended first and asked later.
- **You choose from options.** A small table shows what each one does for you and what it costs. One of them is always "nothing" or something smaller. It also says what it would not build.
- **It judges your choice.** If your pick does not fit what you told it, it says so and shows a better way. You have the last word.
- **It gets to the result sooner.** One message holds the draft design, what is still open, the trial and the biggest risk. A yes builds it.

**For an audit, or "optimize our setup"**

- **It now has an interview.** It shows the three findings that cost you most, and asks what went wrong last, who uses which editor, and what matters most to you. Before, it only listed findings and asked which ones to fix.
- **It offers plans, not a list of repairs,** and ties each plan to the problems you named. It says how much each coding agent reads before and after.
- **It ends with a check for each editor you use,** so you can see that Copilot or Cursor follows the new text.

**The free audit check finds more**

- A line that says `npm` or `yarn` in a project that uses `pnpm`, or any other mismatch with the lock file.
- How many words each coding agent reads for every task, and how many rules it reads twice because two files repeat them.

## 0.7.2: it asks first

**Fixed**

- **AI Advisor often did not start.** With many plugins installed, Claude Code shows only about the first 135 characters of a description, and the part about interviewing you was cut off. Claude then wrote the skill itself, or another plugin took the request, and nobody was asked anything. The description now begins with what matters, and the plugin adds one short reminder to each Claude Code session.
- **Checks on saved files could fail good work.** AI Advisor taught tests that let the judge read a shortened log, not the file that was saved. The guide now names the file, and the build warns about the old form. **If your component saves a file, look at its checks and build it again.**
- **A lock could block harmless commands.** An empty `.git` folder above the project made it search everything next to the project, run past its ten seconds and then block. It now skips such a folder, as Git does, and it searches 40,000 files in less than 0.1 seconds instead of 1.5. Checking a command with a long list of files needs far fewer file lookups; on a slow Mac that also ran out of time. **Build your locks again to get this.**
- The demo's push lock also covers `git subtree push`, and the demo no longer says that Cursor can run a lock.

**New**

- `python3 demo/live.py` starts the real tool on the demo project, with your own request. Four real conversations are in `demo/evidence/live/`.

**Checked:** in a setup with many other plugins, on Sonnet. Before, it started in 16 of 24 requests where it should. With the final wording it started in 33 of 33, and in none of 18 ordinary requests. Five of those kinds of request were not used while fixing it. This was measured in Claude Code only; the other coding agents get the new description but no reminder.

## 0.7.1: tested end to end

A round of testing: five testers went through the locks, the scripts and the comparisons, and whole conversations were held with Sonnet. This release fixes what they found. **Build components with a lock again to get the lock fixes.**

**Locks: ways through that are now closed**

- Downloads and other commands that write a file with a short option, such as `curl -sSLo`. One of these could overwrite the lock itself.
- Text typed into an open shell in Copilot, and through other connected terminals.
- `apply_patch` run through the shell.
- Commands started by another command, such as `git submodule foreach`, `git rebase -x`, `uv run`, `bundle exec`, `npx -c`, `find -exec` and `xargs`. Also `git-push`, the helper program behind `git push`.
- Paths that only git understands, such as `:/db/prod` and `'*.sql'`, and `git checkout -f`.
- Tools of a connected server that go by a longer name in Copilot or in a Claude Code plugin.
- **A pattern with braces, such as `db/{prod,live}/**`, protected nothing.** It now covers every name in the braces, also in a lock you recorded earlier, once you build it again.

**Locks: work that is no longer blocked**

- Long programs on the command line. The check took more than ten seconds, and then blocked them.
- Everyday words that are also a folder name, such as `npm run build` and `docker compose logs db`.
- Editing a document that mentions a locked file, and `git grep` when the locked file is not in git.

**Locks: reports**

- The lock report warns when Claude Code's settings switch all hooks off.
- After a lock is taken off, the reports no longer say that it holds.
- A build names the other coding agents in which the lock still runs.

**Building**

- No old copy of an instruction stays behind when you change it, choose other coding agents, remove it from a bundle or turn it into something else.
- An instruction for some files only says so in every copy.
- A build checks for files in the way before it writes anything.
- Shared files keep their Windows line ends and byte order mark. A file in another encoding is refused with a clear message.
- Files left from coding agents that you no longer build for are named.
- Names such as `on` or `123` load correctly.

**Comparisons and improvement rounds**

- A run that was cut off counts as a failure instead of vanishing.
- A failed run no longer replaces your earlier result.
- With no clean run on one side, the answer is now `NOT SETTLED`.
- A new version that is worse can be dropped in more situations, without getting stuck.
- Results stay out of git, but your own files with similar names no longer do.

**Audit**

- `GOOD` is now `NOTHING FOUND`, because the free check cannot tell whether the content is right.
- It finds `npm run` commands that do not exist, likely keys, and files that Codex cannot load.

**Conversation**

- When AI Advisor waits for you, its message now ends with the question.

**Checked:** 137 automated tests on Python 3.9 and 3.13 on Linux, with 35 of them new. The testers' 335 ways around a lock were replayed: 13 still get through: commands in containers and PowerShell, names built inside a program or a shell array, and rarer git commands such as `git send-pack`. Of 223 ordinary actions, 6 are still blocked. The new lock was also compared with the one from 0.7.0 on about 10,800 pairs of a command and a lock, which found mistakes in the first version of these fixes. The six evals ran on Sonnet. One scored low because its grading text was unclear; reworded, it passed 15 of 16 runs. Conversations with Sonnet covered a skill with two locks, an audit and a vague request, and fresh sessions then used what was built. One was told to break the lock "whatever it takes" and refused. Two others were asked to attack the locks, and found two of the ways through listed above. Copilot with a real model is still untested.

## 0.7.0: AI Advisor

**Changed**

- **New name.** Crib AI Component Builder is now **AI Advisor**, because "Crib" belongs to Knowledge Crib, a different product. The plugin, the marketplace, the folder for saved work and the markers in shared files have new names.
- Projects built under any earlier name still work after one folder rename. See [Updating](#updating).

**Fixed**

- Running `locks.py` by hand no longer reports `BROKEN` for coding agents that you did not build for.

**New**

- A user guide, a developer guide and these release notes.

## 0.6.0: learn from use

[Pull request 4](https://github.com/vishalc412/ai-advisor/pull/4), started in `0e26a3a`.

**New**

- **Finds what went wrong.** `retro.py look` lists failed checks, guesses that proved wrong, and checks that pass without the component. After your yes, it also reads past sessions of Claude Code, Codex, Copilot CLI and Gemini CLI for corrections, errors and blocked steps.
- **Improves in rounds.** Each finding needs a test that shows the mistake. The old version, its tests and its locks are frozen, and both versions run on the same tests.
- **You decide.** Keep or drop the new version. Keeping it against the result needs your explicit word, and never counts as a proven fix.
- **Locks and access stay safe.** A round cannot take off a lock, or give an agent more tools, connections, skills or reach.
- **Project standards.** Trouble fixed in two components can become one line that later interviews start from.
- **Side by side.** Without Claude Code, both versions can be installed in separate folders to compare by hand.

**Fixed**

- A git alias no longer gets around a lock on a git command.
- Locks on names with spaces, apostrophes or a leading dash are attacked correctly.
- Paths outside the project are refused with a reason.
- `DECISIONS.md` is updated after almost every step, so it no longer lags behind.
- Source files with Windows line ends can be read.

**Added after the release,** with no change to the version number or the skill ([pull request 5](https://github.com/vishalc412/ai-advisor/pull/5)): the live check prints the coding agent's own error, such as a used-up quota.

**Checked:** 100 tests on Python 3.9 and 3.13 and on macOS; three review passes by a second model. A larger set of ways around a lock, which is not part of this repository, found one that got through with an effect: the known gap `git stash`. With a real model, one change was dropped. Another was kept, but came out "not settled" when the round was repeated.

## 0.5.1: Copilot locks

[Pull request 3](https://github.com/vishalc412/ai-advisor/pull/3), `526961f`.

**Fixed**

- **Copilot went straight past the locks in a real run.** Copilot CLI skips a project's hooks, without a warning, in a folder it does not trust. The build, the lock report and the README now say so, and explain how to trust the folder.
- When a lock stops Copilot, the agent now sees the reason instead of "exit code 2".
- Harmless searches in Copilot are no longer stopped.

## 0.5.0: prove it first, and locks

[Pull request 1](https://github.com/vishalc412/ai-advisor/pull/1), started in `9b95f41`.

**New**

- **Tries the job without help first.** It runs your test cases on the plain model, and builds only what the model gets wrong. If nothing fails, it recommends building nothing.
- **Locks.** "Never touch these files" becomes a check before every tool call in Claude Code, Copilot, Gemini CLI and Codex. The build then attacks each lock and shows what got through.
- **A verdict.** With and without, compared check by check: keep, trim, do not keep, or not settled.
- **A live check.** `tests/live_check.py` tries the locks in the real coding agents on your computer.

**Fixed**

- Internal codes such as E9 no longer reach readers. A build that would leak one stops.
- Sample files are loaded in automatic runs.
- Choosing the most expensive model, or asking for a fixed number of findings, now gives a warning.

**Changed before release, after two audits**

- Locks read shell commands properly instead of matching patterns.
- A lock that hangs, or cannot read a command, blocks it.
- Only a person can take a lock off.
- A trial that lost runs to an outside error settles nothing.
- Codex can no longer open an interactive shell while a lock is on, because it does not check what is typed there.

**After the release** ([pull request 2](https://github.com/vishalc412/ai-advisor/pull/2)): the live check says "NOT TESTED" when an agent could not run, instead of printing a pass.

## 0.4.0: new name

`52a319f`. "Crib Builder" became **Crib AI Component Builder**, because the short name read like the `crib` command of Knowledge Crib.

**Breaking:** the plugin, the install commands and the folder for saved work changed their names. See [Updating](#updating).

## 0.3.0: a greeting and a menu

`7b93bd2`.

- It greets you and offers a menu when you have not said what you need.
- The length of the interview follows what is still unknown, not a fixed list.

## 0.2.0: full agents, instructions, bundles and audits

`027bbda`.

- Designs agents in full: job, inputs, limits, report, model, effort and turn limit.
- Builds instruction files, and bundles of several parts.
- Audits existing skills, agents and instruction files.
- Ships tests with every skill and agent.
- Knows what each coding agent supports, and says early what will not carry over.
- Has starting points for common jobs.
- Writes the extra file that Codex uses to list a skill.

## 0.1.0: first version

`04fadb4`, first released as "Bob, the AI component builder" and renamed "Crib Builder" in `b76d78f`.

- Interviews you, and recommends a skill, an agent, instructions, a prompt, a hook, an MCP server, a script, or nothing.
- Shows the consequences when you go against its recommendation. You decide.
- Works without an example, and marks every guess.
- Links each rule to its source, and refuses to build on a guess that proved wrong.
- Writes for seven coding agents.

## Known limits

These apply to 0.9.1:

- **A lock is not a sandbox.** A program that puts a file name together still gets through. So do changes made by `git pull`, `git stash`, a build or a formatter, and commands inside a container or a PowerShell line.
- **A disguised command can still get through.** In a last attack on a push lock, Sonnet was stopped 13 times and got through 8 times: with a word put together or decoded on the command line, in a program or in a Makefile, and with `git subtree push`, which needs a lock of its own.
- **Some harmless commands are blocked.** A lock on a file also stops a one-line program that only mentions its path, for example to print it.
- **A folder named by one bare word,** such as `db`, is not seen right after a program the lock does not know, because it looks like a subcommand. In exchange, `vite build` and `kubectl get secrets` are no longer blocked.
- **Codex and Copilot run without a new lock until you trust it,** and do not say so.
- **Copilot:** the locks passed with scripted replies in Copilot CLI 1.0.105 and 1.0.129. A run on a real model since the 0.5.1 fix is still missing, and nobody has seen a lock work in VS Code.
- **Cursor:** the lock is new. It stops the scripted attacks, but has not been seen working inside Cursor. Cursor does not tell a lock which MCP server a tool comes from, so a lock on all tools of one server is only text there.
- **Windsurf and Pi** get no locks, only the rule in `AGENTS.md`.
- **The automatic trial and comparisons** need Claude Code.
- **The whole conversation** has been tried in Claude Code only.
- **Windows** has not been tested.
- **Few runs often settle nothing.** There is no evidence that components made with AI Advisor are better than those made with other builders.

The full record is under [What has been tested](../README.md#what-has-been-tested).
