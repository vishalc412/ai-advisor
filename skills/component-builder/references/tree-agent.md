# Question tree: custom agent

An agent works alone in its own context and returns one report. Every question below follows from that. Skip whatever the evidence already answers.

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
| `edit` | the above, and change files |
| `run` | the above, and run commands |
| `all` | use everything the session has |

Add outside access by name with `connections: web, github`, instead of choosing `all`.

- What is the worst thing it could do with this access, and with each connection?
- Which actions need a person's yes first? An agent cannot ask, so it should return those as proposals.
- What must it never do? Each answer becomes a lock ([locks.md](locks.md)).

Record the answer with `--topic "access"`. The builder refuses an access level the developer never agreed to.

## Persona and budget

- Who does it work for, and what do they already know? This sets the wording of the report.
- Which expert's habits should it have? Write down what that expert checks and refuses, because a job title alone changes little.
- `model`: start with `balanced`, or `fast` for simple, repeated work. A job that matters is not a reason for `strongest`; a trial in which `balanced` missed something is. Record that as a decision with `--topic "model"`.
- `effort`: `medium` unless a trial shows more is needed. `max-turns`: a hard stop, about twice what a normal run needs, which is often 15 to 40.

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
