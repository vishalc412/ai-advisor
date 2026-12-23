# Building it, in one go

They picked. Now finish it without another question.

## design.json

Write `.ai-advisor/<name>/design.json`. The name says the job by itself: `release-notes`, not `helper`.

```json
{
  "goal": "Release Harbor without forgetting a step",
  "build": "skill",
  "why": "somebody steers it, and it loads only on release day",
  "facts": [
    {"type": "failure", "text": "openapi.yaml kept the old version", "source": "the developer, last release"},
    {"type": "repo", "text": "pnpm gen:client writes src/generated", "source": "package.json"},
    {"type": "assumption", "text": "A pushed tag deploys"}
  ],
  "choices": [{"topic": "approval", "chosen": "ask before pushing the tag", "why": "a pushed tag deploys"}],
  "never": [{"rule": "Never force push", "blocks": "run", "match": "git push --force"}],
  "tests": [
    {"ask": "Release Harbor 1.4.0", "checks": ["Raises the version in openapi.yaml too", "Waits for a yes before pushing the tag"]},
    {"ask": "Write a changelog entry for last week", "starts": false}
  ],
  "summary": "Three sentences: what they saw and said yes to",
  "words": "their yes, word for word"
}
```

- `facts` become E1, E2, … in this order. `type`: `example`, `failure`, `said`, `repo`, `doc` (with a link) or `assumption`. Only record what they said or you saw. A guess is an `assumption`.
- `choices` become D2, D3, …; what you build is D1. An agent needs `{"topic": "access", "chosen": "read", …}`.
- They took something else than you recommended: add `"recommended": "<yours>"` and `"against"`, see [consequences.md](consequences.md).
- `never` becomes L1, L2, …: see [locks.md](locks.md). Leave it out when nothing must be blocked.
- `tests`: requests as they would type them. Skills and agents need one that starts it, and one near miss with `"starts": false`. Each check is one claim about the result they want, not about the steps. `"files": {"db/1.sql": "…"}` gives a test its sample files; `"saves": "notes.md"` lets the judge read that file.
- `"check"`: the command that shows a script works.

## The source

You write for an agent that is capable but has never seen this project. Write what they told you and what the project shows. A complete skill, `src/SKILL.md`:

```markdown
---
name: release
description: "Use when someone releases Harbor or cuts a version. Checks main, bumps both version files, and stops before the tag."
---

# Release Harbor

1. Check that CI on `main` is green for the commit you release. If it is not, stop and show the failing job. <!-- E1 -->
2. Set the same version in `package.json` and `openapi.yaml`, then run `pnpm gen:client`. Both files must show it. <!-- E1 E2 -->
3. Show the version, the commit and the changelog entry. Wait for a yes. <!-- D2 -->
4. Push the tag, never with force: that is locked. It deploys, so watch the job and report how it ended. <!-- E3 L1 -->

If a step fails, stop there and say what is done and what is not. <!-- E3 -->
```

- **Every list item ends with its source.** A marker on a heading covers what is beneath it. The build removes them. No source means general advice to delete, or a guess to add to `facts`.
- **Description: trigger first**, in their words, because some coding agents cut it after 100 characters.
- **Steps are actions with a check** that has a clear yes or no. Say what to do when it fails.
- Use the project's real commands, paths and names. Try each one: the build finds a missing script, file or `make` target, but not every mistake.
- Give the reason where a rule looks odd. Show one real example where the format matters.
- Read each line again: would the agent do anything different without it? If not, delete it.
- Under 100 lines and 900 words a file. What only some runs need goes in `references/`, with a line that says when to read it.

A script inside a skill prints a short result, uses exit codes, and previews by default if it changes something. Run it yourself, also on bad input.

## The hand-over

```
Done: the `release` skill, for Copilot and Cursor.

**Try it:** open a new chat and type `/release`, or "Release Harbor 1.4.0".
**It fixes:** the forgotten openapi.yaml version, and a tag before main is green.
**Locked:** force push. Copilot must trust this folder first; in Cursor, try it once.
**I assumed:** a pushed tag deploys. Tell me if not.
**Yours to do:** commit these files.

Nobody has used it yet. Want me to measure whether it helps? That is 12 runs with Claude Code. Or use it, and tell me what it got wrong.
```

Leave out lines that are empty. Pass on what the build marked NOTE, if it matters to them. Only a skill, agent or instruction file can be measured; for the rest, offer one real try.
