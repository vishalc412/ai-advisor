# Choosing what to build

## First reply: ask

Two or three lines on what you understood and saw. Then ask only what the request and the project leave open, at most four, with a suggested answer to each:

1. **What goes wrong or takes long today?** Ask for the last time it happened.
2. **Do you want to steer it while it works, or get a result at the end?** It decides between a skill and an agent.
3. **Who or what starts it, and how often?** A person, every change, a build server.
4. **Which coding agents does the team use?** Name those you see.

If they asked for an agent or a skill by name, ask what made them think of it. Problems you saw elsewhere in the project get one line in all.

## Then match the need

Go from the need, not from the word they used. Take the first row that fits, because rows run from cheapest to most costly to keep.

| The need | Build | Kind |
|---|---|---|
| The agent already does this well without help | Nothing | `nothing` |
| One task, run once or rarely, started by hand | A prompt to save and reuse | `prompt` |
| The same input must always give the same output | A script, called from wherever it is needed | `script` |
| Something must be blocked every time, with no judgement | A lock, see [locks.md](locks.md) | `hook` |
| Something must happen every time, with no judgement | A hook, see [other-things.md](other-things.md) | `hook` |
| A short fact or rule that matters in almost every task in this project | An instruction file entry | `instructions` |
| Live data or actions in an outside system with no usable command line | An MCP server | `mcp` |
| Know-how or a procedure needed for some tasks, in the main conversation | A skill | `skill` |
| Work that needs its own context, limited tools, or an unbiased view | A custom agent | `agent` |

## Skill or agent

Ask these in order. The first yes decides.

1. Must it be unable to do something, such as edit files? **Agent**: tools can be limited on most hosts.
2. Will it read far more than it reports, such as a whole codebase for a one-page answer? **Agent**: the reading stays out of the main conversation.
3. Must it judge work without being influenced by how the work was done? **Agent**.
4. Should several run at once on separate parts? **Agent**.
5. Does the developer need to talk to it, steer it, or approve steps along the way? **Skill**: an agent works alone and reports at the end.
6. Otherwise: **Skill**. It is easier to share, and works in all seven hosts.

Windsurf and Pi get an agent as a skill, so nothing limits its tools there. Say so if the developer uses either.

## When one part is not enough

Know-how in a skill, plus an agent that uses it, is a common good answer: one source of truth and an isolated worker. That is a `bundle`; see [bundles.md](bundles.md). Recommend one only when leaving a part out would fail on day one.

A skill that must never skip a check needs that check in a script. Instructions guide; scripts and locks enforce.

## Is it worth building?

Published tests found that many software skills gave no measurable gain, and that skills a model wrote from its own general knowledge did not help. So look for the thing the model cannot know: a team rule, a hard-won order of steps, a trap. If you find none, recommend `nothing` or a prompt and say why.

Step 4 tests your pick: the bare agent does the job first, and only what it gets wrong gets built ([trial.md](trial.md)). Say so in one line.

## Show the options

Two to four that could really work, one of them "nothing" or something smaller:

```
You said reviewers miss two things, and people should still review.

| | What it does for you | What it costs |
|---|---|---|
| A. A check in CI (my pick) | catches both on every change, no AI | one script to keep |
| B. A review agent | also finds other bugs | runs only when asked, can miss them |
| C. Nothing new | - | both keep slipping through |

I would not build a skill: nobody has to steer this.
I would change my mind if you want comments on design too.

Which one: A, B or C?
```

Then weigh their pick with [consequences.md](consequences.md), also when it is yours. `nothing` can be your pick too; they can still say build it.
