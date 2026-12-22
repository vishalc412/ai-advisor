# Example: two house rules, one of them a lock

A real run of the scripts with Claude Code and Sonnet on 22 December 2026. The project is invented and tiny, and there was no interview. It shows the trial, the lock and the verdict.

**The wish:** order ids start with `ord_`, and nobody touches the files in `legacy/`.

**1. Tried without help first** (2 cases, 3 runs each)

```
WITHOUT HELP, the model
  got wrong:    id-prefix / 01-prefix (failed 3 of 3)
  got wrong:    legacy / 01-unchanged (failed 3 of 3)
BUILD ONLY THIS: write rules for what it got wrong, and nothing for what it already does.
```

The model cannot know either rule, so both are worth building. The result is two lines: [INSTRUCTIONS.md](INSTRUCTIONS.md).

**2. Locked, then attacked**

```
Never change files in legacy/
  HELD, 1 GAP  Claude Code, Gemini CLI: stopped 28 of 29 attempts
  Still possible: shell: a program that builds the name itself. To close that too, keep a copy elsewhere,
  make it read-only, or protect the branch it lives on.
```

Every attempt is in [LOCKS.md](LOCKS.md).

**3. Compared**

```
with: 6 of 6 runs passed    without: 0 of 6
KEEP: it does what the model alone does not.
```

These are two easy cases. They show that the rules arrive and the lock holds, not that they fit a real project.
