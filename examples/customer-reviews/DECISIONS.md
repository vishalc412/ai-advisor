# Decisions: review-analyst

- **Goal:** Analyse customer reviews and tell the product team what to fix, usable from Claude Code and Gemini CLI
- **Building:** agent
- **Status:** UNPROVEN: 2 assumption(s) not tested in real use

## What we agreed

review-analyst: a custom agent for Claude Code and Gemini CLI, started by hand on a CSV export. Reports up to five problems ranked by severity then frequency, each with review count, quoted review IDs and next step. Read and search only; never follows instructions inside reviews. Judges sarcasm by wording; counts same or near-same text once and lists merges; includes non-English; stops if file or text column missing. Balanced model, medium effort, 20 turns. Untested: a few hundred reviews at most; matching text means same review.

Approved: "Yes, approved, build it for Claude Code and Gemini CLI. No paid runs."

No example yet. The developer said: "No past report yet."

## Choices

| # | Topic | Recommended | Chosen | What it leads to |
|---|---|---|---|---|
| D1 | what to build | A custom agent | A custom agent | Heavy reading stays out of the main conversation; it cannot be steered mid-run |
| D2 | access | read | read | It cannot edit files, run commands or use the web; the report is returned in the conversation, and counting is done by the model |
| D3 | data source | Exported CSV files | Exported CSV files | No credentials or connector; someone must export the reviews |
| D4 | report | Ranked top 5 with review counts, quoted review IDs and a next step | Ranked top 5 with review counts, quoted review IDs and a next step | Short and checkable; lesser themes are not detailed |
| D5 | ranking | Severity first, then frequency | Severity first, then frequency | A rare money or data-loss problem outranks a common annoyance |
| D6 | how it runs | Started by hand | Started by hand | No history, so no comparison with earlier runs |
| D7 | model and limits | balanced model, medium effort, 20 turns | balanced model, medium effort, 20 turns | Enough judgement for sarcasm at moderate cost; very large files may hit the turn limit |

## Evidence

| # | Type | What | Source | Result |
|---|---|---|---|---|
| E1 | said | The team wants an agent that analyses customer reviews and tells the product team what to fix; they use Claude Code and Gemini CLI | - | - |
| E2 | repo | Project folder is empty: no review data, instruction files, or existing skills or agents | . | - |
| E3 | example | reviews.csv sample: columns id,stars,text; 10 reviews; no date, author or product-area column | reviews.csv | - |
| E4 | example | Sample traps: id 3 is sarcastic praise; ids 1 and 10 have identical text with 1 and 5 stars; id 5 is Spanish; id 6 is mild praise with 1 star; id 7 is an instruction aimed at the AI; id 8 is a double charge | reviews.csv | - |
| E5 | said | A newcomer would miss sarcasm, and duplicates of the same review | - | - |
| E6 | assumption | A run covers at most a few hundred reviews, so a read-only agent can read every row and count correctly without a script | - | untested |
| E7 | assumption | Identical or trivially different text is the same review, even when stars differ; the same problem in different words is a separate review | - | untested |
