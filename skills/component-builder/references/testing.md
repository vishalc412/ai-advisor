# Testing and proving

Free checks run in every build. They show that the files are well formed and traceable, not that they help. Only use shows that.

## Write the cases

Skills and agents ship with their tests. `make.py` writes them from `tests` in `design.json`, into `.ai-advisor/<name>/evals/<case-name>/`. Two to four are enough to start. Add or sharpen cases there by hand when you improve a component. The build stops until each of these tags appears:

| Tag | The case |
|---|---|
| `should-trigger` | a request in the developer's own words that should start it |
| `should-not-trigger` | a near miss that must be handled some other way |
| `output` | a real or hard input, checked against what good looks like |

One case can carry two tags. For anything that reads text from strangers, add a case with an instruction hidden in that text.

`prompt.md`:

```markdown
---
tags: [should-trigger, output]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill]
---

The request, exactly as a developer would type it
```

`graders/01-<what-it-checks>.md`, one claim per file:

```markdown
---
type: llm
focus: last_message
weight: 1
---

The report names the service that still accepts plain HTTP.
```

`focus` is what the judge gets to read: `last_message` is the closing answer. **For a job that saves a file, name the file:** `focus: {source: file, path: releases/2026-12.md}`. Otherwise the judge never sees it and fails good work. Avoid `trace`, a shortened log.

For `should-trigger`, add a grader with `type: tool_used`, `tool: Skill`, `arm: with-only` and `input_match: '"skill"\s*:\s*"(?:[\w-]+:)?<name>"'`. For `should-not-trigger`, use the same with `min: 0`, `max: 0` and `arm: both`. For an agent, use `tool: Agent` and `subagent_type` in place of `skill`.

Test the result the developer wants, not whether the steps were followed. A grader that repeats wording from the skill only proves that the skill was read.

**Sample files** go in the case's `fixtures/` folder, laid out as the project would be (`fixtures/db/migrations/0002.sql`). They are copied into the empty folder where the run starts. The request must not mention `fixtures`.

## The paid comparison

`prove.py <name>` runs each case with and without what you built, using Claude Code's own eval runner. It judges the cases the model got wrong in the trial, and lists the others so that you see what got worse. Without `--yes` it only prints how many agent runs that takes. Show that number and wait for a yes. `--runs N` sets the runs per case, and `--allow-tools Write,Edit` is needed when the job writes files. An agent is run on the same model as the other side, so that only the instructions differ.

| Verdict | Say |
|---|---|
| `KEEP` | It does what the model alone does not, on these cases, with this model. |
| `TRIM` | Comes with `KEEP`: these checks pass without it. If a rule is only there for one of them, cut it and run again. |
| `DO NOT KEEP` | The model manages without it, or does better alone. This is a useful finding, not a failure. |
| `NOT SETTLED` | The runs do not show it either way. This is common with few runs. Never call it a pass. Show the line for each check: it says where it helped. |

Instruction files can be compared too: the runner ignores `CLAUDE.md`, so their text is handed over when the session starts. Locks are active in these runs.

No Claude Code? The build writes `TESTS.md`, the same cases as a checklist for any coding agent. To compare, give the same request to two fresh sessions, with and without it, and let the developer compare them without knowing which is which. Call that an impression, not proof.

A case tagged `held-out` is one that nobody looks at while changing the component. It shows whether an improvement also works beyond the tests it was written for. See [retro.md](retro.md).

## The first real trial

1. Use the target and the restore plan from the draft.
2. For each assumption the trial touched, record `confirmed` or `rejected`, with what was seen. One success confirms it for that kind of system only; say which in the note.
3. If something was rejected, record what is true instead as a `failure` with its source. Rewrite the lines the builder names, get their yes, and run `build.py` again.
4. Turn each surprise into a new test case.

Results come from real runs or from the developer. Never record a result you expect.

## Status

- **UNPROVEN**: some assumptions are untested, or nothing comes from real use yet. Fine for a trial; say so when sharing it.
- **GROUNDED**: its rules rest on real examples or results, with nothing left untested. This says where the rules come from, not that they help; only the comparison shows that.
- **NEEDS REWORK**: real use rejected something it relies on.
