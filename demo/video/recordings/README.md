# Live recordings

Two real Claude Code sessions with AI Advisor on Northwind Freight, an invented project, recorded on 23 December 2026 with `../cast.py` and live Claude Sonnet 5.6. Nothing in the replies was written in advance or edited. Both sessions start with the same request.

| Session | Recording | Transcript | What happens |
|---|---|---|---|
| 1 | `session-1.json` | `session-1-transcript.jsonl` | A person asks for the notes and checks them, so AI Advisor stays with a skill and asks four questions. It ends by asking whether to run its trial; the skill is not built in this recording |
| 2 | `session-2.json` | `session-2-transcript.jsonl` | It must run on a build server without AI, so AI Advisor changes to a plain script. After "Yes, build it." it writes the script and its tests |

Only the developer's typed lines were written in advance. The recorder took the first choice in every question menu, and accepts trust and permission prompts by itself. Session 1 was recorded a second time, because the recorder stopped at a tick-box menu; `cast.py` now handles those.

The recordings are complete terminal output with times (`events`, base64) and marks for what happened (`marks`). The transcripts are Claude Code's own logs, cut down to messages, tool calls and results: internal records, account ids and thinking blocks are left out, and the Mac's username is replaced by `user`.
