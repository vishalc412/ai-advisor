# Choosing what to build

Recommend from the need, not from the word the developer used. Take the first row that fits, because rows run from cheapest to most costly to keep.

| The need | Build | Kind |
|---|---|---|
| The agent already does this well without help | Nothing | `nothing` |
| One task, run once or rarely, started by hand | A prompt to save and reuse | `prompt` |
| The same input must always give the same output | A script, called from wherever it is needed | `script` |
| Something must happen or be blocked every time, with no judgement | A hook | `hook` |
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

A skill that must never skip a check needs that check in a script. Instructions guide; scripts and hooks enforce.

## Is it worth building?

Published tests found that many software skills gave no measurable gain, and that skills a model wrote from its own general knowledge did not help. So look for the thing the model cannot know: a team rule, a hard-won order of steps, a trap. If you find none, recommend `nothing` or a prompt and say why.

When a quick trial is possible, offer it: give the bare agent one real task, and see where it falls short. That gap is the specification. It uses tokens, so ask first.

## How to present it

```
I recommend: a skill
Why: you need to approve each service before it changes, and an agent would work alone.
Runner-up: an agent, which would keep the scan output out of your conversation.
I would switch if: you want it to run unattended across many repositories.
```

If they choose something else, apply [consequences.md](consequences.md). `nothing` is a recommendation too: they can still say build it.
