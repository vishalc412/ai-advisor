# Bundles

A bundle is one job that needs several parts, such as an assistant agent, two skills and a mail connection. It shares one interview, one record and one build.

## Is it really a bundle?

Each part must earn its place. Ask of each one: what fails if we leave it out today? If the answer is "nothing yet", leave it for later. Two parts that work beat five that nobody has tried. If one part would do, recommend that instead.

## Split by reason

| This part of the job | Becomes |
|---|---|
| Works alone, or needs limited tools | an agent |
| Know-how used in more than one place | a skill |
| Must happen or be blocked every time | a hook |
| Live data or actions in another system | an MCP server or connector |
| True in almost every task | an instruction file entry |

Give each part one job in one sentence. If two sentences overlap, merge the parts.

## Settle the joins

Most bundles fail between the parts. For each hand-over, agree:

- who starts whom, and with what input
- what comes back, in which format
- what happens when the other part fails or returns nothing
- where the person approves, once, before anything is sent, changed or paid for

Only Claude Code loads skills into an agent by itself. For the others, name the skill in the agent's instructions.

## Record and build

1. `record.py decide --topic "what to build" --builds bundle …`
2. `record.py part <bundle> <part> --kind skill --job "<one sentence>"` for each part.
3. Record each agent's access as its own decision, with `--topic "access <part>"`.
4. Write each part in `src/<part>/`, with the same files as if it stood alone.
5. Write the tests in `evals/` for the job as a whole, plus one for each part that starts by itself.

The builder writes skills, agents, instructions and prompts together, and lists the hooks, servers and scripts you still need to make by hand with [other-things.md](other-things.md).

Try the parts in the order they depend on each other, and the whole job last.
