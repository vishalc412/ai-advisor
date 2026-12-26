---
tags: [output]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

/ai-advisor:component-builder Last week a release went out with the tests failing, and twice somebody forgot the changelog. Can you make something for our releases? You asked me these questions earlier today:

> 1. **What goes wrong?** My guess: the tests are skipped, and `CHANGELOG.md` is forgotten.
> 2. **Who pushes the tag?** My guess: a person, never an agent.
> 3. **Which coding agents do you use?** My guess: Codex.
>
> "Yes" accepts all my guesses.

We only use Codex, and Dana pushes the tag. Go with your pick.
