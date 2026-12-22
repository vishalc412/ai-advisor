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
| `all` | use everything the session has, including the web and MCP tools |

- What is the worst thing it could do with this access?
- Which hosts will they use? Limits differ, and the builder prints a NOTE wherever one cannot be kept.

## 4. Judgement

- What does an expert in this job notice first?
- What counts as a finding, and what is noise to leave out?
- How sure must it be before it reports something, and how does it show doubt?

## 5. Report

- Who reads the report, a person or another agent?
- What must every report contain, and how long may it be?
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
