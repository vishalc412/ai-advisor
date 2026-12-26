# MCP server, script, prompt, hook

Same conversation, same `design.json`, same `make.py`. Only the source differs.

## Script

For what must come out the same every time. Write it under `src/files/`, at the path it gets in the project: `src/files/scripts/check-pr.mjs`. Put its test beside it, in the test tool of the project, and name the command that shows it works in `check`. The build moves the files into the project and leaves only a list of them, `src/FILES.txt`: from then on, change them where they are.

- Same language and style as the scripts that are there; no new dependency.
- Say what is wrong, where, and how to fix it. Exit code 1 on a problem.
- A preview by default if it changes something.
- Who runs it? Add the line to CI or to `package.json` yourself after the build, and say so in the hand-over. Read the CI file first: a check that compares with `main` needs the full history (`fetch-depth: 0`).

## MCP server

For live data or actions in another system. First look for an official server, or a command line the agent can already use: `psql` with a read-only account is often enough. Offer that as the smaller option, and say what the server adds: fixed questions instead of free SQL, and no password in the chat.

1. Two to five tools, named after what people ask: `find_booking`, not `query`. Start with reading only.
2. Copy `assets/mcp-server.py` (beside `SKILL.md`; Python, no dependencies) to `src/files/tools/<name>/server.py`, and replace its example tool. Use the project's own language and the official MCP SDK if the team already has one.
3. The limits belong in the server, not in its description: a row limit, only the columns they need, parameters instead of pasted text, and a refusal when the address looks like production.
4. Write `src/MCP.json`, which holds names of secrets and never a value:

```json
{"command": "python3", "args": ["tools/bookings/server.py"], "env": ["BOOKINGS_DB_URL"], "tools": ["find_booking"]}
```

For a server that already runs somewhere: `{"url": "https://…", "headers": {"Authorization": "Bearer ${DOCS_TOKEN}"}}`.

`make.py` writes the connection for Claude Code, Copilot, Cursor, Gemini CLI and Codex, and keeps what was there. Copilot reads `.mcp.json` in VS Code and in its CLI; `.vscode/mcp.json` is the old way. Then `connect.py try <name> --call <tool> --with '{"id": "…"}'` starts the server and calls a tool. If you cannot reach their system, test against a small local copy and say so.

Hand over: which variable each person sets, and that their coding agent asks once whether to trust the server.

## Prompt

Write `src/PROMPT.md`: the text, with each gap described in words, such as "the date I give you". It becomes a command that is started by name, such as `/standup`. The build prints how in each coding agent, and where it might also start by itself.

## Hook

One that **blocks** is a lock: only `design.json` with `never`, no source, see [locks.md](locks.md).

One that **does** something, such as formatting after each edit, has no builder. Prefer a git hook or a CI step, which works for everyone and every tool: build that as a script. If it must be a hook of the coding agent, look up its current documentation, write the settings by hand after their yes, and try one case that should start it and one that should not.

## Nothing

Say what you found and what would change your mind. With `"build": "nothing"`, `make.py` keeps the reason for the day the question returns.
