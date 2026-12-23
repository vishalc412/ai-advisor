# Skill

Use this to fill in the draft. Ask only what nobody but the developer can answer, and offer options from their own situation.

## 1. Purpose

- What will someone have at the end that they do not have now?
- Who runs it, and how well do they know the subject?
- What does the agent get wrong today without it?

## 2. Trigger

- What would they actually type? Collect three phrasings.
- Which similar requests must **not** start it?
- Should the agent start it alone, or only when asked by name? Choose by name for anything costly or hard to undo.

## 3. Input and output

- What must exist before it starts, and what if that is missing?
- What exactly comes out: which file, format and place?
- Can they show one output they would be proud of, and one they would reject?

## 4. The work

- What are the steps, and which order really matters?
- Where does judgement come in, and what does an expert look at?
- Which steps must come out identical each time? Those become scripts.
- Where must it stop and ask?

## 5. Limits

- What must it never touch, change or reveal?
- What does it do when it is unsure, or halfway through a failure?
- Can it be run twice safely?

## 6. Done

- What check proves each step worked?
- Who accepts the result, and on what basis?

## 7. Shape

- Which know-how is needed in every run? It goes in `SKILL.md`. The rest goes in `references/`, one file per situation.
- How big is it? Start with `SKILL.md` alone. Add `references/` when some know-how is needed only sometimes, `scripts/` when a step must be exact, and `assets/` for their own templates.
- Which tools or access does it need, and do all their coding agents have them?
- Who keeps it up to date, and what would make it wrong?

Frontmatter: `name` and `description`. `invocation: manual` if it should start only when called by name.

## Traps to raise early

| You hear | Raise this |
|---|---|
| "It should handle everything about X" | Wide skills trigger wrongly and stay shallow. Which part hurts most? |
| "Follow best practices" | The agent already tries. Which practice does it miss here? |
| "Make it fully automatic" | Which step would you want to see before it happens? |
| "Same as our wiki page" | Pages go stale. Can it read the page, or do we copy only the parts that rarely change? |
| "Always double-check everything" | Extra checking is a common cause of slow, costly runs. Which single check catches the most? |
