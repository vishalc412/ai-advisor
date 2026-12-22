# Crib AI Component Builder

Tell Crib AI Component Builder what you need. It interviews you, recommends what to build, shows you where each choice leads, and writes it for seven coding agents.

Part of the Knowledge Crib family.

## What it does

1. **Interviews you first.** It asks for real examples, your own templates and sample data, and builds only after you approve a short summary of what you both agreed. A clear request gets a short interview, and a rough idea gets a longer one.
2. **Recommends the right thing.** A skill, custom agent, instruction file, prompt, hook, MCP server, script, a bundle of several, or nothing at all. You can overrule it.
3. **Evaluates every choice.** If you go against its recommendation, it shows what you gain, what could go wrong, how hard it is to undo, and a safer way to get what you want. You decide.
4. **Designs agents in full.** Job, inputs, limits, report, model, effort, turn limit and connections. An agent gets only the access you agreed to.
5. **Knows what each coding agent supports.** It tells you early when something you want will not carry over.
6. **Ships tests with every skill and agent.** When it should start, when it should not, and what good output looks like.
7. **Audits what you already have.** It reviews your instruction files, skills and agents, and changes nothing without a yes.
8. **Works from a vision.** With no example yet, it builds from documentation, marks each guess, and plans the trial that will test them.
9. **Traces every rule.** Each rule links to something you said, a source, or an assumption. When a trial disproves an assumption, it names the lines to change.

It has starting points for common jobs: code review, migrations, tests, incidents, technical documents, release notes, SQL, slides from a template, email replies, meeting notes, customer reviews, research, and a personal assistant.

## Install

It needs Python 3.9 or later, and nothing else.

**Claude Code**

```
/plugin marketplace add vishalc412/crib-ai-component-builder
/plugin install crib-ai-component-builder@knowledge-crib
```

**Other coding agents**: copy `skills/component-builder` into `.agents/skills/` in your project, or run `npx skills add vishalc412/crib-ai-component-builder`.

## Use

Call `/crib-ai-component-builder:component-builder` in Claude Code and Crib AI greets you with a menu: create a skill, an agent or instructions, audit what you have, continue earlier work, or describe something else.

Or skip the menu and ask in your own words:

- "Create a skill that turns my notes into a deck on our template"
- "I want an agent that checks API changes. I only have a rough idea."
- "Create an AGENTS.md for this project"
- "Audit my skills and agents"
- "Should this be a skill or an agent?"
- "I'm back with the results of the TLS trial"

If your coding agent starts without it, call it by name: `/crib-ai-component-builder:component-builder` in Claude Code. In our trials this was needed most often for "write a CLAUDE.md".

## What it writes

| Coding agent | Skill | Custom agent | Instructions |
|---|---|---|---|
| Claude Code | `.claude/skills/` | `.claude/agents/*.md` | `CLAUDE.md`, `.claude/rules/` |
| GitHub Copilot | `.agents/skills/` | `.github/agents/*.agent.md` | `AGENTS.md`, `.github/instructions/` |
| Cursor | `.agents/skills/` | `.cursor/agents/*.md` | `AGENTS.md`, `.cursor/rules/` |
| Gemini CLI | `.agents/skills/` | `.gemini/agents/*.md` | `GEMINI.md` |
| OpenAI Codex | `.agents/skills/`, with `openai.yaml` | `.codex/agents/*.toml` | `AGENTS.md` |
| Windsurf, Pi | `.agents/skills/` | written as a skill, which cannot limit tools | `AGENTS.md` |

Shared instructions are written once in `AGENTS.md`, and `CLAUDE.md` and `GEMINI.md` import them. Hooks, MCP servers and scripts are designed with you, but made by hand rather than generated for each coding agent.

Your decisions stay in `.crib-ai-component-builder/<name>/`. Commit that folder: it explains why each rule exists. It holds your own words, so check it before making a repository public.

Full examples: [an agent for customer reviews](examples/customer-reviews/README.md), and [a TLS migration with no example to learn from](examples/tls-migration/README.md).

## What has been tested

- The scripts have automated tests.
- The conversation was tried in Claude Code only: an agent for customer reviews, a skill that fills a PowerPoint template, an audit, and a TLS migration. The first two were then used once each in a fresh session, on small sample data. The deck skill did its job. The review agent found the right problems but failed one of its own tests, on their order.
- The other formats follow each product's documentation or source, listed in `skills/component-builder/scripts/hosts.json`, but have not been loaded in those products yet.
- No comparison with other skill builders has been run. There is no evidence yet that skills made with this are better.

## Audit from the command line

```
python3 -I skills/component-builder/scripts/audit.py path/to/project
```

It is free, runs offline, and changes nothing. It also takes one skill folder or one file. The conversation goes further and looks for conflicts and stale facts.

## Develop

`python3 -m unittest discover -s tests`

## Credits

The interview method is adapted from [grilling](https://github.com/mattpocock/skills) by Matt Pocock, MIT licence. The research behind the design is in [docs/market-research.md](docs/market-research.md).

MIT licence.
