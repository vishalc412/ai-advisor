# Bob, the AI component builder

Tell Bob what you need. It interviews you, recommends what to build, shows you where each choice leads, and writes it for seven coding agents.

Part of the Knowledge Crib family.

## What it does

1. **Recommends the right thing.** A skill, custom agent, instruction file, prompt, hook, MCP server, script, or nothing at all. You can overrule it.
2. **Evaluates every choice.** If you go against its recommendation, it shows what you gain, what could go wrong, how hard it is to undo, and a safer way to get what you want. You decide.
3. **Works from a vision.** With no example or project yet, it builds from documentation, marks each guess, and plans the trial that will test them.
4. **Traces every rule.** Each rule links to something you said, a source, or an assumption. When a trial disproves an assumption, it names the lines to change.
5. **Keeps files small.** Every file stays under 100 lines and 900 words, with detail loaded only when needed.

## Install

It needs Python 3.9 or later, and nothing else.

**Claude Code**

```
/plugin marketplace add vishalc412/bob-the-ai-component-builder
/plugin install bob@knowledge-crib
```

**Other coding agents**: copy `skills/component-builder` into `.agents/skills/` in your project, or run `npx skills add vishalc412/bob-the-ai-component-builder`.

## Use

Ask in your own words:

- "Create a skill for reviewing our SQL migrations"
- "I want an agent that checks API changes. I only have a rough idea."
- "Should this be a skill or an agent?"
- "I'm back with the results of the TLS trial"

If another skill answers instead, call this one by name: `/bob:component-builder` in Claude Code.

## What it writes

| Coding agent | Skill | Custom agent |
|---|---|---|
| Claude Code | `.claude/skills/` | `.claude/agents/*.md` |
| GitHub Copilot | `.agents/skills/` | `.github/agents/*.agent.md` |
| Cursor | `.agents/skills/` | `.cursor/agents/*.md` |
| Gemini CLI | `.agents/skills/` | `.gemini/agents/*.md` |
| OpenAI Codex | `.agents/skills/` | `.codex/agents/*.toml` |
| Windsurf, Pi | `.agents/skills/` | written as a skill, which cannot limit tools |

Your decisions stay in `.bob-builder/<name>/`. Commit that folder: it explains why each rule exists. It holds your own words, so check it before making a repository public.

See a [full example](examples/tls-migration/README.md).

## What has been tested

- The scripts have automated tests.
- The conversation was tried in Claude Code only. The other formats follow each product's documentation or source, listed in `skills/component-builder/scripts/hosts.json`, but have not been loaded in those products yet.
- No comparison with other skill builders has been run. There is no evidence yet that skills made with this are better.

## Check a skill you already have

```
python3 -I skills/component-builder/scripts/check.py path/to/skill
```

It is free, runs offline, and changes nothing.

## Develop

`python3 -m unittest discover -s tests`

## Credits

The interview method is adapted from [grilling](https://github.com/mattpocock/skills) by Matt Pocock, MIT licence. The research behind the design is in [docs/market-research.md](docs/market-research.md).

MIT licence.
