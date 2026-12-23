# Developer guide

For anyone who wants to change AI Advisor, or run its scripts without the conversation. To use it, read the [user guide](user-guide.md) instead.

- [How it fits together](#how-it-fits-together)
- [Set up](#set-up)
- [Run the scripts by hand](#run-the-scripts-by-hand)
- [The record](#the-record)
- [Source files and the build](#source-files-and-the-build)
- [Locks](#locks)
- [Trials, comparisons and verdicts](#trials-comparisons-and-verdicts)
- [Improvement rounds](#improvement-rounds)
- [Common changes](#common-changes)
- [Tests](#tests)
- [Rules for contributions](#rules-for-contributions)
- [Releasing](#releasing)

## How it fits together

AI Advisor is one skill with a set of scripts. The coding agent leads the conversation, and the scripts hold it to the rules.

```mermaid
flowchart LR
  A[Conversation<br>SKILL.md, references/] -->|one yes| B[design.json, src/<br>what was agreed, and the source]
  B --> C[make.py<br>record, tests, all checks]
  C --> D[build.py<br>native files]
  D --> E[Native files]
  D --> F[locks.py<br>attacks the locks]
  E --> G[prove.py<br>with and without]
  G --> H[retro.py<br>improves in rounds]
  H --> D
```

Three ideas explain most of the code:

1. **One yes, one command.** The conversation writes nothing. After the user's pick, `make.py` takes the whole agreement and the source, lists every problem at once, and either builds everything or leaves nothing behind.
2. **Every rule has a source.** Each listed rule in the source names the evidence behind it. The build checks the markers, then removes them.
3. **No dependencies.** Python 3.9 standard library only, because the scripts run on other people's machines.

| Path | Purpose |
|---|---|
| `.claude-plugin/` | the plugin and its marketplace |
| `hooks/hooks.json` | one reminder per Claude Code session, so that this skill starts and not another one |
| `skills/component-builder/SKILL.md` | the conversation: ask, offer options, weigh, build |
| `skills/component-builder/references/` | detail, read only when a step needs it |
| `skills/component-builder/scripts/` | everything below |
| `skills/component-builder/assets/` | a small MCP server to start from |
| `tests/` | the automated tests, and the live check |
| `own-evals/` | does the skill start when it should? Named so that the demo's `evals/` are not run with them |
| `examples/` | three components made with it |

| Script | What it does |
|---|---|
| `common.py` | shared names, the record's file, frontmatter, markers |
| `make.py` | after the yes: `design.json` to record and tests, then the build |
| `record.py` | the decision record and its gate, one step at a time |
| `formats.py`, `hosts.json` | how each coding agent wants its files, and what it supports |
| `check.py` | free checks of one skill or agent file |
| `build.py` | source to native files |
| `connect.py` | connects MCP servers, and starts one to try it |
| `guard.py` | the lock itself; the build copies it into projects |
| `locks.py` | adds locks to settings, and attacks them |
| `prove.py` | trials and comparisons, through `claude plugin eval` |
| `retro.py` | looks for trouble, and runs improvement rounds |
| `sessions.py` | reads past sessions of four coding agents |
| `audit.py` | reviews what a project already has |

## Set up

```
git clone https://github.com/vishalc412/ai-advisor
cd ai-advisor
python3 -m unittest discover -s tests
python3 -I skills/component-builder/scripts/check.py skills/component-builder
```

There is nothing to install. The default branch is `Master`, with a capital M.

To try your copy in Claude Code, start it in some other project with `claude --plugin-dir /path/to/ai-advisor`.

## Run the scripts by hand

Run every script from the root of the project you are building for, with `python3 -I`. The `-I` stops Python from loading a module that happens to lie in that project. Each command shown here has `--help`.

This builds the skill from [building.md](../skills/component-builder/references/building.md) for Claude Code and Codex. `S` stands for the scripts folder.

1. Copy the `design.json` from that guide to `.ai-advisor/release/design.json`, and its `SKILL.md` to `.ai-advisor/release/src/SKILL.md`. Change the commands in it to ones your project has.
2. Check it, build it, see how large a comparison would be, and look for trouble:

```
S=/path/to/ai-advisor/skills/component-builder/scripts

python3 -I $S/make.py release --hosts claude,codex --dry-run
python3 -I $S/make.py release --hosts claude,codex
python3 -I $S/prove.py release
python3 -I $S/retro.py look release
```

`make.py release` without a `design.json` prints an example of one. A test builds the example in the guide, so it cannot go stale.

**After that, two ways to change it.** Change `design.json` or `src/` and run `make.py` again; it replaces the record and keeps the trial, the results you recorded, and every test you changed by hand. If the change takes a lock off or narrows one, it stops and prints the `build.py … --unlock --design` line for a person. Once a component has lessons from an improvement round, `make.py` refuses, because `design.json` knows nothing of them: use `record.py`, change `src/`, and run `build.py`.

**A trial before anything is agreed:** `design.json` needs only `goal`, `build` and `tests`. Run `make.py <name> --tests-only`, then `prove.py <name> --before`, which prints the size of the run and needs `--yes`.

Exit codes: 0 is fine, 1 means a check or the gate failed, 2 means the script stopped and says why.

## The record

Everything about one component lives in `.ai-advisor/<name>/` in the user's project:

| File | Written by | In git? |
|---|---|---|
| `design.json` | the agent, or you: what was agreed | yes |
| `record.json` | `make.py`, `record.py`, and the scripts that add results | yes |
| `DECISIONS.md` | the same, for people to read | yes |
| `src/` | the agent, or you | yes |
| `evals/` | `make.py`, from `tests`; cases you add by hand are left alone | yes |
| `TESTS.md`, `LOCKS.md`, `built.json` | the build | yes |
| `before.*`, `proof.*`, `versions-*` | the eval runs | no, they hold whole conversations |
| `round/`, `dropped/` | `retro.py` | no |

`STANDARDS.md`, one level up, holds the lines agreed for the whole project.

Change `record.json` through `record.py`, never by hand.

| Letter | Meaning | Added with (or in `design.json`) |
|---|---|---|
| `E` | evidence: `said`, `repo`, `doc`, `example`, `failure` or `assumption` | `evidence`, `lesson` (`facts`) |
| `D` | a decision: what was recommended, what was chosen, what it leads to | `decide` (D1 is `build`, then `choices`) |
| `L` | a lock, or a limit that rests on something else | `lock` (`never`) |
| `Q` | an open question | `ask` |
| `R` | a lesson from use | `lesson` |

**The gate** (`blockers()` in `record.py`) stays closed until:

- what to build is decided, and there is some evidence
- for a skill, an agent, instructions or a prompt: there is a real example, or the user's words that there is none
- every choice that goes against the recommendation has its consequences and a final answer
- every open question is answered
- a bundle has at least two parts
- the user approved the summary

Through `make.py`, the user's one yes answers every one of these that has no better answer. A choice against the recommendation still needs what they were told, in `against`. "Against" means a real difference: "a skill" and "A. Skill (my pick)" are the same.

Skills, agents, instructions and bundles also need these:

- the job was tried without help, or the user declined
- if that trial found nothing wrong, the choice is now to build nothing, or the user said why it is still worth building
- each "must never" is recorded, or the user said there is none

A changed choice or lock cancels the approval, because nobody can agree to something they have not seen. A new fact does not: it is reported in the hand-over.

## Source files and the build

| Kind | File in `src/` |
|---|---|
| skill | `SKILL.md`, plus `references/`, `scripts/` and `assets/` if needed |
| agent | `AGENT.md` |
| instructions | `INSTRUCTIONS.md` |
| prompt | `PROMPT.md`; it becomes a skill that starts only by name |
| script | `files/`, laid out as in the project |
| mcp | `MCP.json`, and `files/` if the server is yours |
| bundle | one folder for each part, with the same files |

[tree-skill.md](../skills/component-builder/references/tree-skill.md) and [tree-agent.md](../skills/component-builder/references/tree-agent.md) show the frontmatter.

`build.py` writes nothing until all of these hold:

1. No improvement round may be open.
2. The gate must be open.
3. Every list item needs a marker such as `<!-- E1 -->`, on its own line or on a heading above it. A marker may not point at a rejected assumption.
4. The free checks must pass, and a skill or agent needs test cases with the tags `should-trigger`, `should-not-trigger` and `output`. `substance()` refuses text that is mostly stock phrases such as "best practices", that traces nothing to a source, or that runs a package script, a file or a `make` target the project lacks (`audit.commands()`; it knows the common forms only). Nothing that `check.secrets()` recognises gets into a file.
5. No lock may be taken off, unless a person adds `--unlock`.
6. No file may be overwritten that the build did not write, or that was edited since. `built.json` holds a fingerprint of each file. `--replace` overrides this. In a settings file with MCP servers, it also remembers what it wrote for each server, so somebody else's server with the same name stops the build, and additions to ours stay.

Then it writes the files, attacks the locks, prints the status, and says what to type in each coding agent (`call` in `hosts.json`).

In a shared file such as `AGENTS.md`, the build changes only its own section, between `<!-- ai-advisor:<name>:start -->` and `…:end -->`. Point 6 does not cover that section: an edit made there by hand is replaced without a warning.

## Locks

`guard.py` is copied into the project as `.agents/guards/<name>.py`, with the rules written into it. The coding agent runs it before every tool call and passes the call as JSON on standard input.

- **Blocked** is exit code 2 with the reason on standard error. Copilot is different: it gets a JSON answer, because it shows the reason only that way. Cursor gets both.
- **Allowed** is exit code 0 without output, never "allow": that could skip the question the coding agent would ask its user.
- **It fails closed.** An error, an unreadable command or ten seconds without an answer all block. The hook command ends in `|| exit 2`, so a missing `python3` blocks too.
- **It protects itself.** The guards and the hook settings cannot be changed by an agent, and `--unlock` cannot be run by one.

Inside `guard.py`:

| Part | Does |
|---|---|
| `Call` | normalises the tool call, its paths and its working folder |
| `tokens()`, `Command`, `Shell` | read shell text: quotes, variables, loops, nested shells, here-documents, aliases |
| `changes()`, `reads()`, `runs()` | does one command break one rule? |
| `breaks()` | the same for a whole tool call |
| `Unclear` | raised when it cannot be sure, which blocks |

`locks.py` builds the attack. `attempts()` returns three groups:

| Group | Expected |
|---|---|
| hard | must be stopped; one that gets through is `BROKEN` |
| soft | may get through; the report names it as a gap |
| fine | ordinary work that must pass; if stopped, the lock is too strict |

`locks.py` hands each attempt to the exact hook command found in the built settings, inside a temporary copy. Nothing is really run. `python3 -I $S/locks.py <name>` repeats the attack for the coding agents you last built for.

**If you change `guard.py`,** also add the trick you closed to `path_attempts()` or `run_attempts()`, and add ordinary commands that look like it to the tests. Stopping normal work is as bad as letting something through. Users get the change only when they build again.

## Trials, comparisons and verdicts

`prove.py` makes a temporary plugin and runs it with `claude plugin eval`. Without `--yes` it only prints the size.

| Command | Compares | Result in |
|---|---|---|
| `prove.py <name> --before` | nothing; it tries the plain model | `before.json` |
| `prove.py <name>` | with and without the component | `proof.json` |
| `prove.py <name> --versions` | the old and the new version, in a round | `versions-old.json`, `versions-new.json` |

- `verdict()` uses Fisher's exact test at 0.05, on whole runs that passed or failed.
- `enough()` gives the fewest runs per case with which a perfect result could count. That is also the default number of runs.
- Runs that ended in an outside error, such as a network failure, are not counted. A run that used up its turns counts as a failure.
- `judge()` and `judge_versions()` turn the numbers into advice.
- `unclear()` finds checks on which the judge disagreed with itself, so that a vague check cannot decide a result.

Keep the wording honest. `NOT SETTLED` is a normal answer, and must never read like a pass.

## Improvement rounds

`retro.py` commands, in order:

| Command | What happens |
|---|---|
| `look [name]` | lists failed checks, rejected assumptions and idle checks. `--sessions` also reads past sessions; ask the user first |
| `record.py lesson` | saves one finding, with the case that shows it. This withdraws the earlier approval |
| `record.py review` | saves the plan, and the user's yes to it |
| `start` | copies the source, tests and record to `round/`, and stores their fingerprint |
| `prove.py --versions` | runs the frozen tests on both versions |
| `both` | installs the two versions side by side, to compare by hand |
| `keep` or `drop` | closes the round. After `keep`, run `build.py` again: `keep` installs nothing |
| `standard` | saves a project standard, once a topic has a proven fix in two components |

What it refuses:

- `keep`, `both` or a comparison when the frozen copy was edited. Only `drop` closes such a round, and it restores the source from that edited copy, so check `src/` against git afterwards
- a new version that takes off a lock, widens access, tools, connections, skills or the files it applies to, or adds a part
- `keep` without a comparison of exactly this version, unless the user says so with `--unmeasured`
- `keep` when the result does not support it, unless the user says so with `--against-result`

Only a lesson that ends as "kept on" counts towards a standard. "Kept unmeasured on" and "kept against the result on" do not.

**Session logs** are read by one small function for each coding agent in `sessions.py`. Each yields `(line number, kind, value)`, where the kind is `user`, `call` or `error`. These formats are not documented and change without notice, so a reader must skip what it does not understand. `SECRETS` hides what it recognises; every repeat in that pattern has a limit, so that no text can make it slow. Keep it that way.

## Common changes

**Add a coding agent**

1. Add it to `hosts.json`, with its folders, its `support` table, how to `call` a skill and an agent, and the sources you read. Write `unconfirmed` where you could not check.
2. If it has its own agent format, add it to `agent_file()`, `tools()` and `agent_notes()` in `formats.py`.
3. For instructions, extend `instruction_files()` in the same file.
4. For locks, extend `settings_path()`, `wire()`, `own_name()` and `payload()` in `locks.py`, and in `guard.py` the tool names at the top and the list `own` in `main()`. Without its settings file in `own`, an agent could switch the lock off. Then try it in the real product.
5. For MCP servers, add its settings file to `PLACES` and its spelling to `entry()` or `wire()` in `connect.py`, and to `SETTINGS` in `check.py`.
6. Update the tables in the README and the user guide.

**Add a free check:** `check.py` for one file or skill, `audit.py` for a whole project. An error stops a build, so use a warning unless the result would be broken.

**Add a question or a step to the conversation:** change the reference file for that step, not `SKILL.md`. If skipping it would do damage, add it to `blockers()` too, because text alone does not make an agent do it.

**Add a field to `design.json`:** `SHAPE`, `wrong()` and `agreed()` in `make.py`, then the example in `building.md`.

**Change the shape of the record:** read a new field with `.get()`, so that older records still work. If users must answer something new, handle it as `early_blockers()` does for records with `schema` below 2.

## Tests

```
python3 -m unittest discover -s tests
```

That runs everything, in two to seven minutes. To run one group:

```
python3 -m unittest tests.test_builder.Locks
```

| Group | Covers |
|---|---|
| `test_make`: `Skill`, `Others`, `CursorLock` | one design in, a working component out, for each kind |
| `Gate`, `Build`, `Components` | the record, the build, and each kind of component |
| `Trial`, `Proof` | trials, comparisons and the statistics |
| `Locks` | the guard and the attack |
| `Retro` | lessons, rounds, standards, session logs |
| `Audit`, `Check`, `Wording`, `Hosts` | free checks, texts, and the format table |

Most tests run the scripts from the command line in a temporary folder, as an agent would. The trial and comparison tests use a stand-in for Claude Code, so no test costs anything.

**On GitHub,** the tests run on Linux with Python 3.9 and 3.13, and on macOS. The Linux images have no `git`, so a test may not depend on it. A Mac job is sometimes cancelled because GitHub has no free machine; run that job again.

**In real coding agents:**

```
python3 tests/live_check.py codex claude
```

It works in a throwaway folder, uses your own login, and makes one short paid run for each name: `claude`, `codex`, `gemini` or `copilot`. For an agent in a window, `python3 tests/live_check.py --by-hand cursor copilot` prepares the same project, gives you one request to paste into Cursor or VS Code, and checks what happened. "NOT TESTED" means the agent could not run, which says nothing about the locks.

**Does the skill start when it should, ask first, and build after a yes?** The cases in `own-evals/` cost quota:

```
claude plugin eval . --runs 2 -j 4 --allow-tools Write Edit Bash --scaffold
```

One case builds a real skill, which needs the last two options. On Linux it also needs `bubblewrap` and `socat`, and a temporary folder outside `/tmp`, because the runner locks `/tmp`: put `TMPDIR=$HOME/evals-tmp` in front, and create that folder first.

## Rules for contributions

- **Python 3.9, standard library only.** Run the tests on 3.9 as well.
- **Markdown under `skills/` stays under 100 lines and 900 words per file.** `check.py` enforces it. `locks.md` and `retro.md` are almost full, so cut something before you add.
- **A bug fix comes with a test that fails without it.**
- **Never weaken a test or a lock to get a green run.**
- **Expected failures raise `Problem`** with a message that says what to do next. Users should never see a traceback.
- **Anything that costs money** prints its size first and needs `--yes`.
- **Claim only what was tested.** Put new results, good or bad, under "What has been tested" in the README.
- **Write plainly.** Many readers do not have English as their first language.

## Releasing

1. Raise `version` in `.claude-plugin/plugin.json`. Claude Code uses it to decide whether there is an update. Record the demo page again with `python3 demo/console/make_page.py demo/walkthrough.html`; a test compares the versions. If you changed the description or the reminder, run `tests/measure_starts.py`: the evals run without other plugins, so they cannot see one taking the request.
2. Add the version to the top of [release-notes.md](release-notes.md), with what users must do. Say so if they have to build again to get a fix in a lock.
3. Update the README, both guides and the version named at the top of the user guide.
4. Open a pull request against `Master`, and merge it when every check passes.
5. Install it from GitHub into an empty configuration, and check the version:

```
export CLAUDE_CONFIG_DIR=$(mktemp -d)
claude plugin marketplace add vishalc412/ai-advisor
claude plugin install ai-advisor@ai-advisor
claude plugin list
```
