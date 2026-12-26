# Live recordings

Five real Claude Code sessions with AI Advisor 0.9.0 on Northwind Freight, an invented project, recorded on 24 December 2026 with `../cast.py` and live Claude Sonnet 5.6. AI Advisor's replies are as they came. Each session is `<name>.json` (the recording) and `<name>-transcript.jsonl`.

| Session | The request | What was built |
|---|---|---|
| `1-skill` | "Every month someone spends an hour writing our partner release notes. Can you make something for it?" A person asks for the draft and checks it | A `partner-release-notes` skill |
| `2-script` | The same request, but it must run on a build server without AI | `scripts/release_notes.py` and its tests |
| `3-agent` | "I want an agent that reviews our database migrations before they merge." | A read-only `migration-reviewer` agent, tried on the project's two migrations. The new agent was not loaded yet, so a general agent followed its instructions |
| `4-lock` | "Our coding agents must never push to main, change db/prod, or read .env." | Locks for Claude Code and Codex. A real `git push --dry-run` was blocked in the session |
| `5-instructions` | "Our team uses Claude Code, Cursor and Copilot. Clean up our instructions so all three follow the same rules." | An audit, then one shared `AGENTS.md` that `CLAUDE.md` imports, a safer reviewer, and a risky skill removed |

- **Written in advance:** only the developer's lines. The recorder types "Yes, build it." when nothing has been built yet; it did so in 3 and 5. It accepts trust and permission prompts by itself, but none came up in these five.
- **Recorded twice:** `3-agent`. The first recording stopped while a background agent was still working; `cast.py` now waits for it. In the one kept, the conversation ends after about 117 seconds, and the recorder then waited until its time limit, so its last mark says 934 seconds and `"ok": false`.
- **Format:** the recordings are the terminal output with times (`events`, base64), marks for what happened (`marks`), and the files the session built or changed (`built`).
- **Left out of the transcripts:** Claude Code's internal records, account ids, thinking blocks and the separate logs of background agents. The Mac's username is replaced by `user`.
