# Testing and proving

Free checks run in every build. They show that the files are well formed and traceable, not that they help. Only use shows that.

## Write the cases

Skills and agents ship with their tests. Write three to six in `.crib-ai-component-builder/<name>/evals/<case-name>/`, from the interview. The build stops until each of these tags appears:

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
focus: trace
weight: 1
---

The report names the service that still accepts plain HTTP.
```

For `should-trigger`, add a grader with `type: tool_used`, `tool: Skill` and `input_match: <name>`. For `should-not-trigger`, use the same with `min: 0`, `max: 0` and `arm: both`. For an agent, the tool is `Agent`, with `arm: with-only` on `should-trigger`.

Test the result the developer wants, not whether the steps were followed. A grader that repeats wording from the skill only proves that the skill was read. If a case needs files, `case.yaml` can name a setup script; read it before you run it.

## The paid comparison

`prove.py <name>` runs each case with and without what you built, using Claude Code's own eval runner. Without `--yes` it only prints how many agent runs that takes. Show that number and wait for a yes.

| Result | Say |
|---|---|
| `HELPED` | It did better than no help on these cases, with this model. |
| `HURT` | It did worse. Read the failing runs, and cut or fix before sharing. |
| `INCONCLUSIVE` | The runs do not settle it. This is common with few runs. Never call it a pass. |

If results without it are already good, recommend removing it. That is a useful finding, not a failure.

No Claude Code? The build writes `TESTS.md`, the same cases as a checklist for any coding agent. To compare, give the same request to two fresh sessions, with and without it, and let the developer compare them without knowing which is which. Call that an impression, not proof.

## The first real trial

1. Use the target and the restore plan agreed in the final review.
2. For each assumption the trial touched, record `confirmed` or `rejected`, with what was seen. One success confirms it for that kind of system only; say which in the note.
3. If something was rejected, record what is true instead as a `failure` with its source. Rewrite the lines the builder names, repeat the final review, and build again.
4. Turn each surprise into a new test case.

Results come from real runs or from the developer. Never record a result you expect.

## Status

- **UNPROVEN**: some assumptions are untested, or nothing comes from real use yet. Fine for a trial; say so when sharing it.
- **GROUNDED**: based on real use, with nothing left untested. This is about evidence; `HELPED` is about benefit.
- **NEEDS REWORK**: real use rejected something it relies on.
