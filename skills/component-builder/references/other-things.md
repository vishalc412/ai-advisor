# Building something else

Use the same interview and consequence checks. Only the questions and the last steps differ.

## Prompt

- Ask what changes between uses, and show each as a `{gap}`.
- Write `src/PROMPT.md`. The builder saves it to `prompts/`.
- If they keep adding steps or files to it, it wants to be a skill.

## Hook

A hook that **blocks** something is a lock, and has a builder: record it with [locks.md](locks.md), decide `--builds hook`, and build. It needs no source files.

A hook that **does** something, such as formatting after each edit, is made by hand:

1. Settle which event starts it, what it does, and what happens when it fails.
2. Raise these in the consequence check: a slow hook delays every action, and it runs for the whole team. Agree how to switch it off.
3. Open the current hook documentation for their coding agent, write the script and its settings, and try one case that should start it and one that should not.

## MCP server

First look for an official server or a command-line tool that already does it. Either costs less than building one.

1. Settle which tasks it serves, which two to five tools those need, what each returns, who may use it, and where its secrets live.
2. Raise these: every tool description takes up context, and a tool that writes can do damage without being asked twice. Suggest starting read-only.
3. Hand the record to a dedicated MCP building skill if one is installed, such as `mcp-builder` from Anthropic. Otherwise use the official MCP SDK documentation.

## Script

1. Settle the inputs, the output, what happens on bad input, and whether it changes anything.
2. Write it into the project where similar tools live, with a preview by default if it changes things, and a test.

## Nothing

Tell the developer what you found, and what would change the answer. Save the record: if the need returns, the reasoning is there.

## Before finishing any of these

Record the choices, pass the final review, and finish with `record.py show`. For kinds without a builder, list in your message the files you made and how you tested them.
