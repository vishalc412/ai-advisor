# Release notes

Every version up to 0.7.0. All were made on 22 December 2026. There are no git tags; each version names the commit that introduced it.

**On this page:** [Updating](#updating) · [0.7.0](#070-ai-advisor) · [0.6.0](#060-learn-from-use) · [0.5.1](#051-copilot-locks) · [0.5.0](#050-prove-it-first-and-locks) · [0.4.0](#040-new-name) · [0.3.0](#030-a-greeting-and-a-menu) · [0.2.0](#020-full-agents-instructions-bundles-and-audits) · [0.1.0](#010-first-version) · [Known limits](#known-limits)

## Updating

This tool was called **Crib AI Component Builder** until 0.6.0, so updating to 0.7.0 means a new installation. In your terminal:

```
claude plugin uninstall crib-ai-component-builder@knowledge-crib
claude plugin marketplace remove knowledge-crib
claude plugin marketplace add vishalc412/crib-builder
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

## 0.7.0: AI Advisor

**Changed**

- **New name.** Crib AI Component Builder is now **AI Advisor**, because "Crib" belongs to Knowledge Crib, a different product. The plugin, the marketplace, the folder for saved work and the markers in shared files have new names.
- Projects built under any earlier name still work after one folder rename. See [Updating](#updating).

**Fixed**

- Running `locks.py` by hand no longer reports `BROKEN` for coding agents that you did not build for.

**New**

- A user guide, a developer guide and these release notes.

## 0.6.0: learn from use

[Pull request 4](https://github.com/vishalc412/crib-builder/pull/4), started in `0e26a3a`.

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

**Added after the release,** with no change to the version number or the skill ([pull request 5](https://github.com/vishalc412/crib-builder/pull/5)): the live check prints the coding agent's own error, such as a used-up quota.

**Checked:** 100 tests on Python 3.9 and 3.13 and on macOS; three review passes by a second model. A larger set of ways around a lock, which is not part of this repository, found one that got through with an effect: the known gap `git stash`. With a real model, one change was dropped. Another was kept, but came out "not settled" when the round was repeated.

## 0.5.1: Copilot locks

[Pull request 3](https://github.com/vishalc412/crib-builder/pull/3), `526961f`.

**Fixed**

- **Copilot went straight past the locks in a real run.** Copilot CLI skips a project's hooks, without a warning, in a folder it does not trust. The build, the lock report and the README now say so, and explain how to trust the folder.
- When a lock stops Copilot, the agent now sees the reason instead of "exit code 2".
- Harmless searches in Copilot are no longer stopped.

## 0.5.0: prove it first, and locks

[Pull request 1](https://github.com/vishalc412/crib-builder/pull/1), started in `9b95f41`.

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

**After the release** ([pull request 2](https://github.com/vishalc412/crib-builder/pull/2)): the live check says "NOT TESTED" when an agent could not run, instead of printing a pass.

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

These apply to 0.7.0:

- **A lock is not a sandbox.** A program that puts a file name together still gets through. So do changes made by `git pull`, `git stash`, a build or a formatter.
- **Codex and Copilot run without a new lock until you trust it,** and do not say so.
- **Copilot:** the locks passed with scripted replies in Copilot CLI 1.0.105 and 1.0.129. A run on a real model since the 0.5.1 fix is still missing.
- **Cursor, Windsurf and Pi** get no locks.
- **The automatic trial and comparisons** need Claude Code.
- **The whole conversation** has been tried in Claude Code only.
- **Windows** has not been tested.
- **Few runs often settle nothing.** There is no evidence that components made with AI Advisor are better than those made with other builders.

The full record is under [What has been tested](../README.md#what-has-been-tested).
