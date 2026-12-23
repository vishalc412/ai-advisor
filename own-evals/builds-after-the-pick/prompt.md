---
tags: [output]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

/ai-advisor:component-builder You asked your questions earlier today and showed me the options for our release steps. Here is your draft again:

> **A. Skill `release` (my pick)**: starts when someone asks for a release. **B. A line in CLAUDE.md**: read in every task, needed once a month. **C. Nothing.**
>
> **Draft of A.** It checks that `main` is clean, runs `pnpm test`, sets the version in `package.json`, moves the lines under "Unreleased" in `CHANGELOG.md` to the new version, commits as `release: vX.Y.Z` and creates the tag. **Never:** pushes the tag; Dana does that. **Why:** last month a tag was pushed while the tests failed, and twice the changelog was forgotten. **I assumed** that a breaking change is marked with "BREAKING" in the changelog and means a new major version.

I pick A. We only use Codex.
