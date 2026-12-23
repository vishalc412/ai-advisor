# Custom agent

An agent works alone in its own context and returns one report. Everything below follows from that. Use it to fill in the draft; ask only what nobody but the developer can answer.

## The file

`src/AGENT.md`, where only the first three lines are required:

```
---
name: migration-reviewer
description: "Use when a pull request adds a database migration. Reports what would lock a table or break the running version."
access: read
connections: github
model: balanced
effort: medium
max-turns: 25
---
```

Then its job and who it works for in two sentences, and these headings: **Input**, **How**, **Limits**, **Report**. Show one finished report of three to six lines, because that shapes the output more than any rule. An exact model needs its coding agent: `model-gemini: <model id>`.

## 1. Job

- What one job does it have? Two jobs usually means two agents.
- Why should this run apart from the main conversation: limited tools, heavy reading, an unbiased view, or parallel work?
- What does the main agent do badly without it?

## 2. Hand-over

- What will it be told when it starts? It cannot see the conversation, so name every input it needs.
- What does it do when an input is missing? It cannot ask the developer, so it should say what is missing and stop.
- When should the main agent call it, and when not?

## 3. Access

Give it the least that does the job:

| `access` | It can |
|---|---|
| `read` | read and search files |
| `check` | read, and run commands such as `git diff` or the tests, but not edit |
| `edit` | read, and change files |
| `run` | read, change files and run commands |
| `all` | use everything the session has |

Add outside access by name with `connections: web, github`, instead of choosing `all`.

- What is the worst thing it could do with this access, and with each connection?
- Which actions need a person's yes first? An agent cannot ask, so it should return those as proposals.
- What must it never do? Settle each one with [locks.md](locks.md).

Name the access in the draft, and put it in `choices` with the topic `access`. The build refuses an access level the developer never saw. In Cursor only `read` and `check` can be limited. A command can still change a file, so with `check` name the commands it may run.

## Persona and budget

- Who does it work for, and what do they already know? This sets the wording of the report.
- Which expert's habits should it have? Write down what that expert checks and refuses, because a job title alone changes little.
- `model`: start with `balanced`, or `fast` for simple, repeated work. A job that matters is not a reason for `strongest`; a trial in which `balanced` missed something is. Record that as a choice with the topic `model`.
- `effort`: `medium` unless a trial shows more is needed. `max-turns`: about twice what a normal run needs, which is often 15 to 40. Only Claude Code and Gemini CLI enforce it, so for the others also write the limit under **Limits**.

## 4. Judgement

- What does an expert in this job notice first?
- What counts as a finding, and what is noise to leave out?
- How sure must it be before it reports something, and how does it show doubt?

## 5. Report

- Who reads the report, a person or another agent?
- What must every report contain, and what earns a place in it? "Only what would change the decision; fewer is better, none is fine" works. "Up to five findings" gets filled with five.
- What evidence goes with each claim, such as a file and line?
- What does it say when it finds nothing?

## 6. Stop

- When is the job finished?
- What limit stops it going on for ever: files, time or attempts?
- What does it do with half-finished work?

## Traps to raise early

| You hear | Raise this |
|---|---|
| "A senior architect agent" | A title adds little. Which decisions should it make differently? |
| "Give it all the tools" | Which one does the job need? The others only add ways to fail. |
| "It should ask me if unsure" | It cannot in most hosts. Should it stop and report, or should this be a skill? |
| "A team of agents" | Each hand-over loses detail. Which split is needed on day one? |
| "It should fix what it finds" | Then nothing independent has checked the fix. Report first, and fix separately? |
