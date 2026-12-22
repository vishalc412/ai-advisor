# Writing the source

You are writing for an agent that is capable but has never seen this project. Give it what it cannot work out alone.

## Files

| Building | Write in `src/` |
|---|---|
| skill | `SKILL.md`, plus `references/`, `scripts/` and `assets/` only when needed |
| agent | `AGENT.md` |
| instructions | `INSTRUCTIONS.md`: a heading and a few lines, with `applies-to` if limited to some files |
| prompt | `PROMPT.md`: the text to paste, with gaps shown as `{input}` |

Frontmatter for a skill: `name` and `description`. Add `invocation: manual` if it should start only when called by name. `display-name` and `short-description` (up to 64 characters) set how Codex lists it; the builder writes the `openai.yaml` for it.

Frontmatter for an agent, where only the first three are required:

```
name: review-reader
description: "Use when…"
access: read
connections: web
model: balanced
effort: medium
max-turns: 25
skills: our-tone
```

An exact model needs its coding agent, such as `model-gemini: <model id>`.

Give every agent these headings: its job and who it works for, **Input**, how it works, **Limits**, and **Report**.

## Say where each rule comes from

End each list item with its source: `- Keep the old port open until every client has moved <!-- E4 -->`. Use `<!-- L1 -->` for the line that tells the agent about a lock. A marker on a heading covers everything beneath it. The builder removes the markers, so they cost the finished file nothing.

If you cannot name a source, the rule is either general advice to delete or a guess to record as an assumption. Never attach an ID that does not support the rule.

## Description

This is all the agent sees when deciding whether to use the skill or agent, and some coding agents cut it off after about 100 characters when many are installed. So **put the trigger first**: "Use when a team moves a service from HTTP to TLS. Lists callers, then…". Use the developer's own words for the situations, give each one once, and name a near miss only if confusion is likely. Codex may show only the name, so the name must say the job by itself: `release-notes`, not `helper`.

## Body

- Write steps as actions, in order. End each with a check that has a clear yes or no.
- State what to do rather than what to avoid. Keep prohibitions for real dangers, and pair each with the right action.
- Give the reason when a rule looks odd, so that the agent can apply it to a case you did not foresee.
- Show one short, real example where format matters.
- Say each thing once, in one place.
- Set a bar, not a quota: "only what would stop the release; none is a good answer", not "up to five findings". A number gets filled.
- Never write record codes such as E4 or D2 where the reader sees them. They belong only inside the markers, which the build removes.

Then read each line and ask: would the agent do anything different without this? If not, delete it.

## Splitting

Keep what every run needs in the main file. Move what only some runs need into `references/`, and say when to read it: `If the service uses mutual TLS, read [references/mutual-tls.md](references/mutual-tls.md).` Point to every file from `SKILL.md`.

Under 100 lines and 900 words per file is the limit, not the target. Splitting one topic in two only to pass the check makes it worse; cut instead.

## Scripts

Write one when the result must be the same every time, or when the agent would otherwise rewrite the same code in each run. Otherwise leave it out, because each script is something to maintain and secure.

- Use what the project already has; otherwise the Python standard library.
- Print a short result, say what failed and how to fix it, and use exit codes.
- Preview by default. Require a flag for anything that changes or deletes.
- Run it yourself once, including on bad input, before you build. Keep trial output in a temporary folder, because `.crib-ai-component-builder/` gets committed.
