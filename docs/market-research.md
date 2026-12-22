> Market research from 22 December 2026: Haiku searched, Sonnet consolidated, Opus analysed. Study figures come mostly from abstracts, and items marked *snippet* were not opened. Treat it as a dated snapshot.

# Lead analysis: open toolkit for creating skills, agents, instruction files and MCP servers (2026-12-22)

**Tags**
- **read**: I opened the source in this pass.
- **snippet**: search summary only.
- **dossier**: an earlier dossier marked it as opened; I did not re-open it.
- **inference**: my judgement, not a sourced fact.

## 0. Verdict

- **The idea is useful but not novel.** Interview, generation, lint, with/without evals, trigger tests, security scans, drift checks and multi-host install all exist already. Several come from Google, NVIDIA, Microsoft and Anthropic.
- **The dossiers missed four strong tools:** NVIDIA SkillEvaluator, Google skill-reach, Agent Skills Platform, and VS Code's bundled `agent-customization` skill.
- **What survives is an integration gap.** I found no tool that takes one interview, picks the right artifact (including "build nothing"), and writes it in the native format of all seven hosts with no setup.
- **Do not claim** "best", "first", "only", or "fewer tokens because files are under 100 lines". The evidence does not support any of these.

## 1. Competitor matrix

"-" means not seen in the files read. It does not prove absence.

| Tool | Interview | Artifact decision | Generates | Lint | With/without eval | Security | Multi-host | Drift |
|---|---|---|---|---|---|---|---|---|
| **BMad Toolsmith + bmad-eval** [B1-B5] read | Yes. Mines context first, pushes back, has a fast path | Partial. Can say "no skill", "instructions file" or "script" | Skills, persona agents, modules, templates. Its "agent" is a `SKILL.md`, not a native subagent file | Yes | Baseline, variant, trigger, matrix; several harnesses per run | - | Yes, via skills | - |
| **Agent Skills Platform** [F1-F3] read | Yes. A script blocks generation until a named human confirms the decisions | Skill only | Skills, scripts, evals | Yes | Evals plus repeated runs in the real agent (README claim) | Yes | "17 platforms" (its claim) | Marketplace versioning |
| **VS Code `agent-customization`** [V1] read | Yes, via the ask-questions tool | **Yes.** Instructions, MCP, hooks, agents, prompts, skills | All except MCP config, which it excludes | Light checklist | - | - | Copilot layout | - |
| **MetaPrompts `ai-builder`** [J1-J2] read | Yes, "NEVER Assume" | Agent, skill, prompt or instruction | Those four | Format and overlap | - | - | Claims Copilot, Claude, Codex, OpenCode | - |
| **Anthropic skill-creator** [A1] dossier | Yes | Skill only | Skills | Yes | Yes | - | Claude products | - |
| **claude-automation-recommender** [A2] read | No; scans the codebase | Hooks, subagents, skills, plugins, MCP | Nothing (read-only) | - | - | - | Claude Code | - |
| **NVIDIA SkillEvaluator** [N1-N2] read | - | - | Eval datasets only | 500+ static rules, load check for 7 harnesses | Yes, sandboxed agent runs | Yes | Yes | CI per change |
| **Google skill-reach** [G1] read | - | - | Rewrites descriptions | Yes, plus offline overlap | Routing and A/B, not task benefit | - | Live on Antigravity, Claude Code, Goose, Pi | Regression gate |
| **Microsoft APM** [M1-M2] read | - | - | Installs and converts, does not author | Yes | - | Hidden-Unicode scan, executable approval | All 7 target hosts | **Yes**, lockfile hashes and `apm audit --ci` |
| **`claude plugin eval`** [C1] read | Its eval-authoring session asks what a good result is | - | Eval cases | - | Yes, with-minus-without delta | Isolated runs | Claude Code | CI threshold |
| **grilling (Pocock)** [P1] read | **The reference design** | - | - | - | - | - | Portable text | - |
| **rulesync** [R1] read | - | - | Converts between tools | - | - | - | Very broad | Regenerates |

Tessl also runs each scenario with and without the skill. Its evals need publisher-level workspace access (snippet: https://docs.tessl.io/improving-your-skills/evaluate-skill-quality-using-scenarios).

## 2. Already commoditised: reuse, do not rebuild

| Need | Reuse | Note |
|---|---|---|
| Interview method | `grilling` | MIT, so keep the notice. `grill-me` says "Call the Skill tool", so inline the text for other hosts (inference) |
| MCP server authoring | Anthropic `mcp-builder` [A3] read | 252 lines. Link or delegate; check its LICENSE.txt before copying |
| Installing | `npx skills` [S1]; APM for teams | `.agents/skills/` covers most hosts |
| Fan-out, sync, drift | APM, rulesync | APM already does this for all seven hosts |
| Load check | SkillEvaluator `harness-check` | No key and no agent run. Covers Claude Code, Codex, Copilot CLI, Hermes, OpenClaw, OpenCode, Pi |
| Spec, link and token lint | `skill-validator` [K1] read | Links, orphan files, token counts, many hosts |
| Routing and overlap | skill-reach `overlap` and `lint` | Offline, but needs Python 3.12+ and uv |
| Benefit evals | `claude plugin eval`; bmad-eval with `--harness <json>`; SkillEvaluator tier 3 | bmad-eval documents use without a BMad project. SkillEvaluator tier 3 uses Docker by default |
| Security | SkillEvaluator tier 1 and similar scanners | A clean scan is weak evidence. Cisco's own rules-only mode caught 7.7% of malicious skills (dossier: https://raw.githubusercontent.com/cisco-ai-defense/skill-scanner/main/README.md) |

## 3. Gaps, after trying to refute each

### Refuted: do not claim these

| Claim | Counterexample (read) |
|---|---|
| "Interview wired into generation is new" | Agent Skills Platform, BMad, skill-creator |
| "A primitive chooser is new" | VS Code `agent-customization`, `ai-builder` |
| "Only we can say don't build it" | BMad tries the bare model on one real input first, and proposes no skill if that is enough |
| "Host-independent trigger testing" | bmad-eval uses a canary token "on any CLI"; skill-reach |
| "Collision detection" | skill-reach, SkillEvaluator tier 2, bmad-eval matrix |
| "Drift detection" | APM |
| "Under 100 lines is unique" | Copies of Pocock's earlier `write-a-skill` say "SKILL.md under 100 lines" (snippet: https://skills.sh/evans-sam/skills/write-a-skill). Seven of the eight BMad files I read that sit beside its two main skills are at or under 99 lines |

### Survived

| Gap | Closest counterexample | Strength |
|---|---|---|
| **A. One interview, then an artifact choice (skill, agent, instruction, MCP, hook or nothing), then native files for all 7 hosts** | VS Code's skill chooses but is Copilot-only and excludes MCP. `ai-builder` applies one folder shape to every tool, including Codex, whose agents are TOML. APM converts but does not author | **Medium-strong**, as a combination |
| **B. Native custom agents written from an interview** | APM and rulesync convert existing agents. BMad writes personas as skills. `universal-creator` on PyPI claims agents for four tools (snippet: https://pypi.org/project/universal-creator/) and was not opened | **Medium** |
| **C. Static load check for Cursor, Windsurf and Gemini CLI, and for agent and instruction files** | SkillEvaluator's seven profiles omit these three hosts. APM's docs track the paths | **Medium**; could be contributed upstream instead |
| **D. Line-level provenance: each rule traces to an interview answer, a repo file or an observed failure** | Agent Skills Platform records evidence per decision field, not per generated line. COLLEAGUE.SKILL keeps provenance from traces (snippet: https://arxiv.org/html/2605.31264) | **Medium**; two searches only |
| **E. No setup: Markdown plus standard-library scripts** | BMad needs uv; SkillEvaluator needs Python 3.12+; skill-reach needs uv | **Real but copyable** |

## 4. Evidence that should change the design

**1. Shorter files probably will not cut total cost.**
- arXiv 2607.03048 ran 1,200 rollouts over 40 tasks. Skills up to 54% shorter left cost per task the same or slightly higher (snippet: https://arxiv.org/abs/2607.03048).
- Evidence the other way: SkillReducer cut skill bodies by 39% with a 2.8% quality gain (snippet: https://arxiv.org/abs/2603.29919).
- Conclusion: cut lines that do nothing, but do not promise token savings.

**2. The 100-line cap is a house style, not a finding.**
- Claude Code's docs say to keep `SKILL.md` under 500 lines [C2] read. I found no study that tests 100.
- In SkillsBench, "Detailed" skills (+18.8pp) beat "Compact" (+17.1pp), and "Comprehensive" hurt (-2.9pp) (dossier: https://huggingface.co/papers/2602.12670).
- Line caps are easy to game. Pocock's `writing-for-agents` is 81 lines but 1,775 words. BMad's `canon.md` is 99 lines and 1,685 words (both read, measured).
- BMad's canon advises "Carve by relevance, not size" (read).
- **Keep the cap, because the user asked for it.** Add a word budget, and split only where a branch needs its own file. A starting point is about 900 words per file (inference).

**3. A model writing skills from its own knowledge does not help.**
- SkillsBench: self-generated skills scored -1.3pp against curated +16.2pp (dossier). A snippet of the same paper gives -8.1 to -11.5pp on one diagnostic, so the size varies by version. The direction does not.
- That test was cold start, with no attempt or feedback first (snippet: https://arxiv.org/pdf/2605.24117).
- Generation must therefore start from the developer's expertise, real examples, repo facts and an observed failure. **If the interview yields none of these, stop.**

**4. Many software skills add nothing.**
- 39 of 49 gave no pass-rate gain, and token overhead reached +451% (dossier: https://huggingface.co/papers/2603.15401).
- SkillsBench's gain in software engineering was only +4.5pp (dossier).
- "Do not build this" must be a normal outcome.

**5. Generated instruction files can hurt.** LLM-written context files lowered success by 0.5-2% and raised cost by 20-23% (dossier: https://huggingface.co/papers/2602.11988). Instruction mode should write only facts the repo cannot reveal, and default to a few lines.

**6. Too much procedure is the main efficiency failure.** 62.6% of efficiency regressions came from "excessive procedure" (dossier: https://huggingface.co/papers/2608.11888). Limit mandatory steps and verification loops, not only length.

**7. Small evals mislead.** Three or fewer runs per condition only detect losses above about 24-30pp (dossier: https://huggingface.co/papers/2611.33943). Report "helped", "hurt" or **"inconclusive"**, with run counts.

**8. Deep interviews have a cost.**
- Kiro users complained about minor questions where they nearly always accept the default (dossier: https://github.com/kirodotdev/Kiro/issues/12891).
- Agent Skills Platform argues for building at "60% understanding" so the user can react to something concrete (read).
- Keep grilling, but look up facts first, ask only decisions that change the output, and offer an early exit.

## 5. Positioning and minimal features

**Suggested positioning:**
> "Interviews you, tells you what to build (or not to), and writes it natively for seven coding agents. Every rule traces to something you said or something in your repo. Free checks always; paid proof only when you agree."

**Build, in priority order**

1. **Interview skill**, inheriting `grilling` with attribution. It reads the repo first and asks in rounds with recommended answers. Before generating it must have a real example, a failure case, a definition of done, and near-miss requests. It saves a short decision record.
2. **Two modes plus the smart check.** The modes are "skill" and "agent". The check can redirect to an instruction file, MCP server, hook or nothing, with one line of reasoning.
3. **Bare-model check before building**, offered with consent because it costs tokens. BMad already does this, so credit the idea.
4. **Portable skill output**: spec-only frontmatter, `name` equal to the folder, in `.agents/skills/` with a real copy in `.claude/skills/`.
5. **Native agent emitters** from one neutral definition: Claude, Copilot, Cursor and Gemini Markdown, plus Codex TOML. For Pi and Windsurf, emit a persona skill and say so.
6. **Free linter**, standard library only: spec limits, 100 lines plus word budget, links, orphans, leftover TODOs, rules without a source, per-host path checks, simple description overlap.
7. **Eval cases from interview answers**, exported to formats existing runners accept. Run them only after showing the expected number of model runs.
8. **Host table as data**, with source URL and check date per row, so stale entries are visible.

**Prove it before announcing it.** Create 5-10 skills with this toolkit and with Anthropic's skill-creator, run both against no skill, and publish all results, including losses.

**Do not build**
- An installer, package manager, sync engine, marketplace or registry.
- A new eval framework, LLM judge or security scanner.
- An automatic description optimizer. Anthropic's has open recall bugs (dossier: https://github.com/anthropics/skills/issues/1721).
- A full MCP framework. Help design the tools, then hand over to `mcp-builder`.
- Personas, memory systems, or long always-loaded instruction files.
- Scores out of 100 that imply measured quality.

## 6. Host path and format table (project level)

| Host | Skills | Custom agents | Instructions | MCP |
|---|---|---|---|---|
| **Claude Code** | `.claude/skills/<n>/SKILL.md` [C2, S1] read. `.agents/skills` is not scanned [N1] read | `.claude/agents/*.md`; needs `name`, `description` [C3] dossier | `CLAUDE.md`. `AGENTS.md` is read when no `CLAUDE.md` or `CLAUDE.local.md` exists there or above [C4] read | `.mcp.json`, `mcpServers` [C5] dossier |
| **Copilot** | `.github/skills/`, `.agents/skills/`, `.claude/skills/` [V1] read | `.github/agents/*.agent.md`; needs `description`; body max 30,000 characters [H1] read | `.github/copilot-instructions.md`, `.github/instructions/*.instructions.md`, `AGENTS.md` [V1] read | Root `.mcp.json`, `mcpServers`; `.vscode/mcp.json` is the deprecated format [V2] read. Cloud agent uses repo settings [H2] dossier |
| **Cursor** | `.agents/skills/` [S1] read; `.cursor/skills/` [U1] snippet | `.cursor/agents/*.md` [M1] read; Cursor's own scaffold uses `name`, `description` [U2] read | `.cursor/rules/*.mdc` [M1] read; `AGENTS.md` [U3] snippet | `.cursor/mcp.json` [M1] read; `mcpServers` key [U4] snippet |
| **Windsurf / Devin Desktop** | `.agents/skills/` [S1, M1] read; `.windsurf/skills/` [W1] snippet | **Conflict.** APM writes none [M1] read; rulesync lists support [R1] read; `.devin/agents/<n>/AGENT.md` in CLI docs [W2] snippet | `.windsurf/rules/*.md` [M1] read; `.devin/rules/` and `AGENTS.md` [W3] snippet | **Conflict.** User-level `~/.codeium/windsurf/mcp_config.json` only [M1] read; `.devin/mcp_config.json` in CLI docs [W4] snippet |
| **Gemini CLI** | `.agents/skills/` (wins) or `.gemini/skills/` [G2] read | `.gemini/agents/*.md`; needs `name`, `description` [G3] read | `GEMINI.md`; `AGENTS.md` through `context.fileName` [G4] dossier | `.gemini/settings.json`, `mcpServers` [G5] dossier |
| **Codex** | `.agents/skills/` [M1, S1] read | `.codex/agents/*.toml` [M1] read; needs `name`, `description`, `developer_instructions` [X1] dossier | `AGENTS.md` [M1] read | `.codex/config.toml` [M2] read; `[mcp_servers.<n>]` [X2] dossier |
| **Pi** | `.agents/skills/` [I1] read; `.pi/skills/` [I1] dossier | **None built in** [I2] read | `AGENTS.md` or `CLAUDE.md` [I3] dossier | `.pi/mcp.json`, `mcpServers` [M1] read |

**Portable limits:** `name` 1-64 lowercase letters, digits and hyphens, matching the folder; `description` 1-1,024 characters (dossier: https://raw.githubusercontent.com/agentskills/agentskills/main/docs/specification.mdx). Copilot CLI drops a skill whose description is over 1,024 UTF-16 units, and Codex skips a symlinked `SKILL.md` [N2] read. So write copies, not symlinked files.

## 7. Risks and unverified items

**Risks**
- **Thin advantage.** BMad could add native subagent output, or VS Code's skill could go multi-host, and close gap A.
- **Host churn.** Windsurf is becoming Devin Desktop, and Gemini CLI's free access moved to Antigravity (dossier: https://raw.githubusercontent.com/google-gemini/gemini-cli/main/README.md). Consider Antigravity as a target.
- **Weaker models** can skip the grilling confirmation gate (dossier: https://raw.githubusercontent.com/mattpocock/skills/main/docs/productivity/grilling.md). A small script gate, as in Agent Skills Platform, is safer than prose.
- **Security.** Skills with scripts were 2.12 times more likely to be vulnerable (dossier: https://huggingface.co/papers/2601.10338). Generate scripts only when needed.
- **Licensing.** `grilling` is MIT. BMad's code is MIT but its names are trademarked. SkillEvaluator and skill-reach are Apache-2.0 (all read).

**Not verified**
- huggingface.co, docs.devin.ai, cursor.com, docs.tessl.io, docs.rs and google.github.io were blocked for me. I did not re-read any paper; those rest on the dossiers or snippets. Allowing these hosts in the session's network settings would settle most of this list.
- Windsurf agent format, project MCP path and rule size limits.
- Cursor's official required fields for subagents.
- Which VS Code release ships the `agent-customization` skill; I read it on `main`.
- Real-world quality or adoption of Agent Skills Platform, MetaPrompts and `universal-creator`.
- No independent head-to-head comparison of skill creators was found.
- "Survived" means I found no counterexample in a limited search, not that none exists.

## Sources

- B1 https://raw.githubusercontent.com/bmad-code-org/BMAD-METHOD/main/skills/toolsmith/bmad-toolsmith/SKILL.md
- B2 https://raw.githubusercontent.com/bmad-code-org/BMAD-METHOD/main/skills/toolsmith/bmad-toolsmith/discover.md (also `canon.md` and `shapes/agent/shape.md` beside it)
- B3 https://raw.githubusercontent.com/bmad-code-org/BMAD-METHOD/main/skills/toolsmith/bmad-eval/SKILL.md
- B4 https://raw.githubusercontent.com/bmad-code-org/BMAD-METHOD/main/skills/toolsmith/bmad-eval/references/harness.md
- B5 https://raw.githubusercontent.com/bmad-code-org/BMAD-METHOD/main/README.md
- F1 https://raw.githubusercontent.com/FrancyJGLisboa/agent-skill-creator/main/README.md
- F2 https://raw.githubusercontent.com/FrancyJGLisboa/agent-skill-creator/main/SKILL.md
- F3 https://raw.githubusercontent.com/FrancyJGLisboa/agent-skill-creator/main/references/structured-interview.md
- V1 https://raw.githubusercontent.com/microsoft/vscode/main/extensions/copilot/assets/prompts/skills/agent-customization/SKILL.md
- V2 https://raw.githubusercontent.com/microsoft/vscode-docs/main/docs/agents/reference/mcp-configuration.md
- J1 https://raw.githubusercontent.com/jburlison/metaprompts/main/README.md
- J2 https://raw.githubusercontent.com/jburlison/metaprompts/main/.github/agents/ai-builder.md
- A1 https://raw.githubusercontent.com/anthropics/skills/main/skills/skill-creator/SKILL.md
- A2 https://raw.githubusercontent.com/anthropics/claude-plugins-official/main/plugins/claude-code-setup/skills/claude-automation-recommender/SKILL.md
- A3 https://raw.githubusercontent.com/anthropics/skills/main/skills/mcp-builder/SKILL.md
- N1 https://raw.githubusercontent.com/NVIDIA/skillevaluator/main/README.md
- N2 https://raw.githubusercontent.com/NVIDIA/SkillEvaluator/main/docs/harness-check.mdx
- G1 https://raw.githubusercontent.com/google/skill-reach/main/README.md
- G2 https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/cli/skills.md
- G3 https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/core/subagents.md
- G4 https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/cli/gemini-md.md
- G5 https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/tools/mcp-server.md
- M1 https://raw.githubusercontent.com/microsoft/apm/main/docs/src/content/docs/reference/targets-matrix.md
- M2 https://raw.githubusercontent.com/microsoft/apm/main/README.md (drift: https://raw.githubusercontent.com/microsoft/apm/main/docs/src/content/docs/enterprise/drift-detection.md)
- C1 https://code.claude.com/docs/en/plugin-evals.md
- C2 https://code.claude.com/docs/en/skills.md
- C3 https://code.claude.com/docs/en/sub-agents
- C4 https://code.claude.com/docs/en/memory.md
- C5 https://code.claude.com/docs/en/mcp
- P1 https://raw.githubusercontent.com/mattpocock/skills/main/skills/productivity/grilling/SKILL.md (licence: https://raw.githubusercontent.com/mattpocock/skills/main/LICENSE ; `writing-for-agents`: https://raw.githubusercontent.com/mattpocock/skills/main/skills/productivity/writing-for-agents/SKILL.md)
- R1 https://raw.githubusercontent.com/dyoshikawa/rulesync/main/README.md
- S1 https://raw.githubusercontent.com/vercel-labs/skills/main/docs/agents.md
- K1 https://raw.githubusercontent.com/agent-ecosystem/skill-validator/main/README.md
- H1 https://raw.githubusercontent.com/github/docs/main/content/copilot/reference/custom-agents-configuration.md
- H2 https://raw.githubusercontent.com/github/docs/main/content/copilot/how-tos/copilot-on-github/customize-copilot/configure-mcp-servers.md
- U1 https://cursor.com/docs/skills
- U2 https://raw.githubusercontent.com/cursor/plugins/main/create-plugin/skills/create-plugin-scaffold/SKILL.md
- U3 https://cursor.com/docs/context/rules
- U4 https://www.spotdev.co.uk/blog/cursor-rules-skills-subagents-hooks
- W1 https://docs.devin.ai/desktop/cascade/skills.md
- W2 https://docs.devin.ai/cli/subagents
- W3 https://docs.devin.ai/desktop/devin-local/customizations
- W4 https://docs.devin.ai/cli/extensibility/configuration.md
- X1 https://raw.githubusercontent.com/openai/codex/main/codex-rs/agent-roles/src/agent_role_config.rs
- X2 https://raw.githubusercontent.com/openai/codex/main/codex-rs/config/src/config_toml.rs
- I1 https://raw.githubusercontent.com/earendil-works/pi/main/packages/coding-agent/docs/skills.md
- I2 https://raw.githubusercontent.com/earendil-works/pi/main/packages/coding-agent/README.md
- I3 https://raw.githubusercontent.com/earendil-works/pi/main/packages/coding-agent/docs/configuration.md