# Release notes

Every version up to 0.6.0. All were made on 22 December 2026. There are no git tags; each version names the commit that introduced it.

**On this page:** [Updating](#updating) · [0.6.0](#060-learn-from-use) · [0.5.1](#051-copilot-locks) · [0.5.0](#050-prove-it-first-and-locks) · [0.4.0](#040-new-name) · [0.3.0](#030-a-greeting-and-a-menu) · [0.2.0](#020-full-agents-instructions-bundles-and-audits) · [0.1.0](#010-first-version) · [Known limits](#known-limits)

## Updating

```
claude plugin marketplace update knowledge-crib
claude plugin update crib-ai-component-builder@knowledge-crib
```

Then restart Claude Code.

| You come from | What to do |
|---|---|
| 0.5.0 or 0.5.1 | Build every component that has a lock again. A lock is a file in your project, so it gets the fixes below only when you build. |
| 0.4.0 | The next build of each component asks two new questions: a trial without help, and what must never happen. |
| 0.3.0 or earlier | The plugin and the folder for saved work have new names. Follow the steps below. |

**From 0.3.0 or earlier.** Commit your project first, because this move has hardly been tested.

1. Uninstall the old plugin: `crib-builder@knowledge-crib`, or `bob@knowledge-crib` from the very first version. Then install the new one.
2. In your project, rename `.crib-builder/` (or `.bob-builder/`) to `.crib-ai-component-builder/`.
3. In `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` and `.github/copilot-instructions.md`, delete each old section between `<!-- crib-builder:<name>:start -->` and `:end -->` (or `bob-builder:`). Otherwise the next build adds the same text a second time.
4. Build each component again. It asks the two new questions named above.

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

- Crib greets you and offers a menu when you have not said what you need.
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

These apply to 0.6.0:

- **A lock is not a sandbox.** A program that puts a file name together still gets through. So do changes made by `git pull`, `git stash`, a build or a formatter.
- **Codex and Copilot run without a new lock until you trust it,** and do not say so.
- **Copilot:** the locks passed with scripted replies in Copilot CLI 1.0.105 and 1.0.129. A run on a real model since the 0.5.1 fix is still missing.
- **Cursor, Windsurf and Pi** get no locks.
- **The automatic trial and comparisons** need Claude Code.
- **The whole conversation** has been tried in Claude Code only.
- **Windows** has not been tested.
- **`locks.py` run by hand** reports `BROKEN` for coding agents you did not build for, unless you name yours with `--hosts`.
- **Few runs often settle nothing.** There is no evidence that components made with Crib are better than those made with other builders.

The full record is under [What has been tested](../README.md#what-has-been-tested).
