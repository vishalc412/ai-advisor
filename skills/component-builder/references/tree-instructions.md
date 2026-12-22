# Question tree: instruction files

These load in every task, so each line costs something every time. Published tests found that long, AI-written instruction files made results slightly worse and runs more expensive. Aim for the shortest file that prevents real mistakes.

Read the project first: package files, build settings, CI, existing instruction files. Bring a draft of what you found, and ask only for what the files cannot tell you.

## 1. Need

- What did an agent last get wrong here that one line would have prevented?
- What do you repeat to it in nearly every session?

## 2. Content

Offer a line for each of these only when the project has something unusual:

- **Commands**: the exact build, test and check commands, above all where the obvious one is wrong.
- **Traps**: files that are generated, folders nobody may touch, steps that must happen in order.
- **Conventions**: only those no formatter enforces and no file shows.
- **Finish line**: what must pass before work counts as done.
- **Ask first**: actions that need a person's approval.

## 3. Reach

- Which coding agents does the team use? One shared text is written once, and the others import it.
- Does a rule matter only for some files, such as `src/api/**`? Put it in its own part with `applies-to`.
- Is it for the whole team, or one person's taste? Personal rules belong in their own user settings.

## 4. Strength

- What happens if the agent ignores this line? If the answer is "damage", it needs a hook or a permission rule as well.

## Writing it

`src/INSTRUCTIONS.md` is a heading and a few lines. To limit it to some files, start it with:

```
---
applies-to: src/api/**, tests/api/**
---
```

The builder writes one marked section and leaves the rest of the file alone:

| Situation | Where it goes |
|---|---|
| Several coding agents | `AGENTS.md`, imported by `CLAUDE.md` and `GEMINI.md` |
| Claude Code, Gemini CLI or Copilot alone, with no `AGENTS.md` | that agent's own file |
| Limited to some files | a path rule for Claude Code, Copilot and Cursor; the others load it every time |

## Traps to raise early

| You hear | Raise this |
|---|---|
| "Write clean, high-quality code" | It changes nothing. What did it write last time that you had to redo? |
| "Describe the whole architecture" | The agent can read the code. Which part misleads it? |
| "Never do X, ever" | Text can be missed. Should a hook block it? |
| "Copy our style guide in" | Can a formatter do it? Otherwise, which three rules get broken? |
