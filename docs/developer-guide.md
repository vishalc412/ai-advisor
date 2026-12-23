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
  A[Conversation<br>SKILL.md, references/] --> B[record.py<br>decisions and approval]
  B -->|gate says READY| C[src/<br>source with markers]
  C --> D[build.py<br>checks and writes]
  D --> E[Native files]
  D --> F[locks.py<br>attacks the locks]
  E --> G[prove.py<br>with and without]
  G --> H[retro.py<br>improves in rounds]
  H --> C
```

Three ideas explain most of the code:

1. **The agent is not trusted to remember.** Every choice goes into a record, and `build.py` refuses to write while something is open.
2. **Every rule has a source.** Each listed rule in the source names the evidence behind it. The build checks the markers, then removes them.
3. **No dependencies.** Python 3.9 standard library only, because the scripts run on other people's machines.

| Path | Purpose |
|---|---|
| `.claude-plugin/` | the plugin and its marketplace |
| `hooks/hooks.json` | one reminder per Claude Code session, so that this skill starts and not another one |
| `skills/component-builder/SKILL.md` | the nine steps |
| `skills/component-builder/references/` | detail, read only when a step needs it |
| `skills/component-builder/scripts/` | everything below |
| `tests/` | the automated tests, and the live check |
| `own-evals/` | does the skill start when it should? Named so that the demo's `evals/` are not run with them |
| `examples/` | three components made with it |

| Script | What it does |
|---|---|
| `common.py` | shared names, the record's file, frontmatter, markers |
| `record.py` | the decision record and its gate |
| `formats.py`, `hosts.json` | how each coding agent wants its files, and what it supports |
| `check.py` | free checks of one skill or agent file |
| `build.py` | source to native files |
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

This sequence builds a skill with one lock for Claude Code and Codex. `S` stands for the scripts folder.

```
S=/path/to/ai-advisor/skills/component-builder/scripts

python3 -I $S/record.py start release-notes --goal "Write release notes in our house format"
python3 -I $S/record.py evidence release-notes --type said --text "Breaking changes always come first"
python3 -I $S/record.py evidence release-notes --type assumption --text "Every pull request has a label"
python3 -I $S/record.py decide release-notes --topic "what to build" --recommended skill --chosen skill \
  --effect "It runs in the main conversation" --builds skill
python3 -I $S/record.py no-example release-notes --words "none yet"
python3 -I $S/record.py lock release-notes --rule "Never change the production database files" \
  --blocks change --match "db/prod/**"
```

Write the test cases in `.ai-advisor/release-notes/evals/` as shown in [testing.md](../skills/component-builder/references/testing.md).

Next comes the trial without help. The first command only prints the size of the run; add `--yes` to run it. The second is for when you skip the trial, as here.

```
python3 -I $S/prove.py release-notes --before
python3 -I $S/record.py no-trial release-notes --words "skip it for now"
```

Save the approval and check the gate, which must print READY:

```
python3 -I $S/record.py review release-notes --summary "Release notes, breaking changes first." --words "yes, build it"
python3 -I $S/record.py gate release-notes
```

Write `.ai-advisor/release-notes/src/SKILL.md`:

```markdown
---
name: release-notes
description: "Use when someone asks for release notes or a changelog entry. Puts breaking changes first, in our house format."
---

# Release notes

1. Group the merged pull requests by their label. <!-- E2 -->
2. Put breaking changes first. <!-- E1 -->
3. Leave `db/prod/` alone; a lock stops changes there. <!-- L1 -->
```

Check it, build it, see how large the comparison would be, and look for trouble:

```
python3 -I $S/build.py release-notes --hosts claude,codex --dry-run
python3 -I $S/build.py release-notes --hosts claude,codex
python3 -I $S/prove.py release-notes
python3 -I $S/retro.py look release-notes
```

Exit codes: 0 is fine, 1 means a check or the gate failed, 2 means the script stopped and says why.

## The record

Everything about one component lives in `.ai-advisor/<name>/` in the user's project:

| File | Written by | In git? |
|---|---|---|
| `record.json` | `record.py`, and the scripts that add results | yes |
| `DECISIONS.md` | the same, for people to read | yes |
| `src/` | the agent, or you | yes |
| `evals/` | the agent, or you | yes |
| `TESTS.md`, `LOCKS.md`, `built.json` | the build | yes |
| `before.*`, `proof.*`, `versions-*` | the eval runs | no, they hold whole conversations |
| `round/`, `dropped/` | `retro.py` | no |

`STANDARDS.md`, one level up, holds the lines agreed for the whole project.

Change `record.json` through `record.py`, never by hand.

| Letter | Meaning | Added with |
|---|---|---|
| `E` | evidence: `said`, `repo`, `doc`, `example`, `failure` or `assumption` | `evidence`, `lesson` |
| `D` | a decision: what was recommended, what was chosen, what it leads to | `decide` |
| `L` | a lock, or a limit that rests on something else | `lock` |
| `Q` | an open question | `ask` |
| `R` | a lesson from use | `lesson` |

**The gate** (`blockers()` in `record.py`) stays closed until:

- what to build is decided, and there is some evidence
- there is a real example, or the user's words that there is none
- every choice that goes against the recommendation has its consequences and a final answer
- every open question is answered
- a bundle has at least two parts
- the user approved the summary

Skills, agents, instructions and bundles also need these:

- the job was tried without help, or the user declined
- if that trial found nothing wrong, the choice is now to build nothing, or the user said why it is still worth building
- each "must never" is recorded, or the user said there is none

Most changes to the record cancel the approval. That is intended: nobody can agree to something they have not seen.

## Source files and the build

| Kind | File in `src/` |
|---|---|
| skill | `SKILL.md`, plus `references/`, `scripts/` and `assets/` if needed |
| agent | `AGENT.md` |
| instructions | `INSTRUCTIONS.md` |
| prompt | `PROMPT.md` |
| bundle | one folder for each part, with the same files |

[writing.md](../skills/component-builder/references/writing.md) lists the frontmatter fields.

`build.py` writes nothing until all of these hold:

1. No improvement round may be open.
2. The gate must be open.
3. Every list item needs a marker such as `<!-- E1 -->`, on its own line or on a heading above it. A marker may not point at a rejected assumption.
4. The free checks must pass, and a skill or agent needs test cases with the tags `should-trigger`, `should-not-trigger` and `output`.
5. No lock may be taken off, unless a person adds `--unlock`.
6. No file may be overwritten that the build did not write, or that was edited since. `built.json` holds a fingerprint of each file. `--replace` overrides this.

Then it writes the files, attacks the locks, and prints the status.

In a shared file such as `AGENTS.md`, the build changes only its own section, between `<!-- ai-advisor:<name>:start -->` and `…:end -->`. Point 6 does not cover that section: an edit made there by hand is replaced without a warning.

## Locks

`guard.py` is copied into the project as `.agents/guards/<name>.py`, with the rules written into it. The coding agent runs it before every tool call and passes the call as JSON on standard input.

- **Blocked** is exit code 2 with the reason on standard error. Copilot is different: it gets a JSON answer, because it shows the reason only that way.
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

1. Add it to `hosts.json`, with its folders, its `support` table and the sources you read. Write `unconfirmed` where you could not check.
2. If it has its own agent format, add it to `agent_file()`, `tools()` and `agent_notes()` in `formats.py`.
3. For instructions, extend `instruction_files()` in the same file.
4. For locks, extend `settings_path()`, `wire()`, `own_name()` and `payload()` in `locks.py`, and in `guard.py` the tool names at the top and the list `own` in `main()`. Without its settings file in `own`, an agent could switch the lock off. Then try it in the real product.
5. Update the tables in the README and the user guide.

**Add a free check:** `check.py` for one file or skill, `audit.py` for a whole project. An error stops a build, so use a warning unless the result would be broken.

**Add a question or a step to the conversation:** change the reference file for that step, not `SKILL.md`. If skipping it would do damage, add it to `blockers()` too, because text alone does not make an agent do it.

**Change the shape of the record:** read a new field with `.get()`, so that older records still work. If users must answer something new, handle it as `early_blockers()` does for records with `schema` below 2.

## Tests

```
python3 -m unittest discover -s tests
```

That runs everything, in one to three minutes. To run one group:

```
python3 -m unittest tests.test_builder.Locks
```

| Group | Covers |
|---|---|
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

It works in a throwaway folder, uses your own login, and makes one short paid run for each name: `claude`, `codex`, `gemini` or `copilot`. "NOT TESTED" means the agent could not run, which says nothing about the locks.

**Does the skill start when it should?** The cases in `own-evals/` run with `claude plugin eval .` and cost quota.

## Rules for contributions

- **Python 3.9, standard library only.** Run the tests on 3.9 as well.
- **Markdown under `skills/` stays under 100 lines and 900 words per file.** `check.py` enforces it. `SKILL.md` and `retro.md` are almost full, so cut something before you add.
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
