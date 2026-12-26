# Bundles

One job that needs several parts, such as a skill for the steps and a script for the check. One conversation, one `design.json`, one build.

## Is it really a bundle?

Ask of each part: what fails on day one without it? If the answer is "nothing yet", leave it for later. Two parts that work beat five that nobody has tried. One part plus a lock is no bundle: build that part, and add `never`.

| This part of the job | Becomes |
|---|---|
| Works alone, or needs limited tools | an agent |
| Steps or know-how, with a person nearby | a skill |
| Must come out the same every time | a script |
| Live data or actions in another system | an MCP server |
| True in almost every task | an instruction file entry |

Give each part one job in one sentence. If two sentences overlap, merge the parts.

## Settle the joins

Most bundles fail between the parts. Put in the draft: who starts whom and with what, what comes back, what happens when a part fails, and where a person approves, once, before anything is sent, changed or paid for.

Only Claude Code loads skills into an agent by itself. For the others, name the skill in the agent's instructions.

## Write and build

1. `design.json` with `"build": "bundle"` and `"parts": [{"name": "check-pr", "kind": "script", "job": "Fails a pull request that edits a merged migration"}, …]`.
2. An agent's access is a choice of its own, with the topic `access <part>`.
3. Each part goes in `src/<part>/`, with the same files as if it stood alone.
4. `tests` for the job as a whole. `"part": "<name>"` names the skill or agent that a request should start; leave it out for a server or a script.

A part of kind `hook` is only a reminder for one that does something: it has no builder, see [other-things.md](other-things.md).
