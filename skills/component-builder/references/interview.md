# Interview

Adapted from the `grilling` skill by Matt Pocock, MIT licence. The notice is in [grilling-LICENSE.txt](grilling-LICENSE.txt).

Most jobs need no more than the first questions and the draft in [choosing.md](choosing.md). Use this when a wrong guess does damage that nobody can undo, the job is large, or they ask to be grilled.

Be persistent about gaps, and quick about the rest. Treat the design as a **tree**: every decision opens the decisions that hang off it.

## Rounds

The **frontier** is every decision whose prerequisites are settled: what you can ask now without guessing an answer you have not heard.

1. Ask the frontier in one round, at most four questions, starting with those whose answers remove the most others.
2. If one question's answer could change another's options, move the second to a later round.
3. Wait for the answers. Silence, a timeout or a preselected option leaves a question open.
4. Weigh each answer with [consequences.md](consequences.md), then work out the new frontier.

If the agent has a question tool (`AskUserQuestion` in Claude Code, `request_user_input` in Codex, `ask_user` in Gemini CLI, or similar), use it. Otherwise use this form:

```
**Q3. How should it handle a service it cannot reach?**
- A) Stop and report it (recommended): nothing is half-migrated
- B) Skip it and list it at the end: finishes in one run, but is easy to overlook
```

Every option says what it leads to. Word the question so that "yes" accepts your recommendation.

## Short or long

Let the gaps set the length, not a fixed number of questions. Before each round, check what you know for sure about these six:

| Know | Enough when |
|---|---|
| Goal | you can say who gets what at the end |
| Trigger | you can tell a request that should start it from one that should not |
| Input | you know what it receives, and what to do when that is missing |
| Output | you have seen an example, or agreed on one |
| Limits | you know what it must never do (see [locks.md](locks.md)), and what needs a yes first |
| Proof | you know how they will judge that it worked |

Once you can fill in all six, or suggest an answer, stop asking and show the draft. Until then say how much is left, such as "Two things are still open."

## Facts are yours, decisions are theirs

- Look up anything the repository, documentation or web can answer. Ask only what lives in the developer's head.
- When a choice rests on a disputed fact, settle the fact first with the most direct test available.
- Ask only when the answer changes what gets built. Settle small details yourself, and list them in the draft under "I assumed".

## Dig for what a model cannot know

General advice is already in the model, so a skill made of it adds nothing. Push for:

- **A real case**: "Tell me about the last time you did this. What happened first?"
- **The surprise**: "What does a new team member get wrong here?"
- **The hidden rule**: "What do you check that nobody wrote down?"
- **The finish line**: "What would you look at to say this is done?"
- **The near miss**: "What sounds similar but should be handled differently?"

If an answer is vague ("handle errors properly"), ask for one instance. If two answers conflict, show both and ask which one wins.

## Ask for the real thing

Files beat descriptions. Ask for whichever of these the job has, and go on without them if there are none:

- **A finished example**, good or bad. It becomes an `example` in `facts`.
- **Their own files**: template, brand guide, sample output. Copy the ones it needs at run time into `src/assets/`.
- **Where the data lives**, and how to reach it: a file, a command, an existing connector, or an MCP server.
- **Sample inputs** for the tests. Swap personal data for made-up data first, and ask before copying anything confidential.

Follow the answer, not the list. Each round should build on something they just said.

## Early exit

They may say "enough, build it" at any point. Take your suggested answers, save each as an `assumption`, build, and list them in the hand-over.
