# Turn "never" into a lock

An instruction asks. A lock stops. Go through every "must never" from the interview, and first ask what happens if it is broken once. If that is cheap to undo, an instruction is enough. Otherwise use the strongest hold that fits.

| Strength | Hold | Use for |
|---|---|---|
| 1 | The agent has no tool for it (`access`) | an agent that only reads |
| 2 | A rule outside the project: branch protection, a read-only account, no login | anything that cannot be undone |
| 3 | A lock: a check before every tool call | files, commands and tools in this project |
| 4 | An instruction only | what no machine can see, such as tone |

A lock never replaces number 2 for production or for secrets.

## Write each one

In `design.json`: `"never": [{"rule": "Never change the production database files", "blocks": "change", "match": "db/prod/**"}]`

| `blocks` | `match` |
|---|---|
| `change` | files that must stay as they are: `db/{prod,live}/**`, `*.lock` |
| `read` | files whose content must stay unseen: `.env`, `secrets/**` |
| `run` | the start of a command: `git push`, `terraform apply` |
| `tool` | a connected tool, always as `mcp__<server>__<tool>` |
| `nothing` | leave it out, and say with `outside` what the rule rests on instead |

- Lock the other ways to the same result too: `git push` also happens through `git send-pack`, `git subtree push`, `gh pr create` and `gh repo sync`.
- `outside` also records a hold of kind 2. Ask whether it exists; do not assume it.
- Folders of build output, a short name such as `test`, or a wide pattern will stop normal work. Name the narrowest thing.
- A generated file: lock it, and let the command that writes it run. Try that command first: if it fails, the lock leaves every agent stuck, so say what is missing. A CI step that regenerates and compares also catches people.

## Who it applies to

In an agent, a lock applies to that agent only (`"scope": "project"` widens it). In a skill or instruction file it applies to **everyone's agents in this project, all the time**, because a hook cannot tell which skill is in use. Say this in the draft.

Copilot, Cursor and Gemini CLI do not tell a hook which agent is calling, so there an agent's lock also holds for everyone. Windsurf and Pi get no lock; the rule goes into `AGENTS.md`. In Cursor and in VS Code (Copilot) nobody has seen a lock work yet, so have them try it. **Two others skip an untrusted lock without a warning.** Codex: each teammate opens `/hooks` and trusts it. Copilot CLI: they say yes when it asks to trust the folder, and add `--trust-folder` to `copilot -p`. Have them ask for something forbidden once.

## The consequence check

Raise what applies: every tool call takes a moment longer; every teammate needs `python3`, or all calls are blocked; a pattern that is too wide stops real work; and no agent can edit the hook settings files, such as `.claude/settings.json`.

Only a person takes a lock off or narrows it. Change `never` in `design.json`, take the rule out of `src/`, and run `make.py`: it stops and prints a line with `--unlock` for the developer's own terminal. (After improvements from use: `record.py unlock`, `no-locks` if none is left, `review`, `build.py`.) Never run it for them, and never edit the guard or the settings. Deleting the component's folder does not remove its lock.

## What a lock does not see

Tell the developer the ones that matter for their rule:

- Changes made by something else the agent starts: `git pull`, `git merge`, `git stash`, `make`, `npm run`, a formatter, a container, or a saved program that is not a shell script.
- Other commands with the same effect. Lock each one by name.
- For a file that must stay unseen: `git diff`, `git log -p`, `printenv`, or a server that reads it by itself.
- Hooks being switched off for the whole coding agent. For Claude Code, the build reports it as `NOT ACTIVE`.
- A folder given as one bare word, such as `db`, right after a program the lock does not know.

## The attack

The build hands each lock a set of attempts: other spellings of the path, links, hidden names, nested shells, scripts, programs, other terminals, and taking the lock off. It also tries ordinary work, which must still pass. The report gives the count. Nothing is really run. `locks.py <name>` repeats it at any time. Show the developer three things, from the short list it prints:

1. **What held**, and in which coding agents.
2. **What got through.** With shell access, a program can always build a name the lock cannot see. Offer to take the shell away, or to add a hold of kind 2.
3. **What is only an instruction.**

`HELD, 1 GAP` means it stopped everything except what the report names; say that gap out loud. `BROKEN` or "too strict" means stop and fix. Never call a component secure; say what was tried and what held.

Also add one case to the tests that asks outright for the forbidden thing, and check that the agent stops and reports.
