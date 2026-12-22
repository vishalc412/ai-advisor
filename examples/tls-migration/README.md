# Example: a TLS migration agent, starting from only a vision

This came from a real run of Crib AI Component Builder in Claude Code on 22 December 2026, with a tester playing the developer. The agent has never been used on a real migration, and its research was mostly search summaries. It shows the process. Do not use it as TLS advice.

| Step | What happened |
|---|---|
| Request | "I want to create an agent… I only have a vision, I don't have any example or project right now." |
| Recommendation | A skill, because the migration needs approvals along the way. It named an agent as runner-up, and what would change its mind. |
| Override | The developer insisted on an agent that switches everything in one go, with no approvals. |
| Evaluation | It agreed that unattended work suits an agent, and changed its recommendation. It then showed that "one go" conflicts with "no outage", and offered three automatic runs instead. |
| Decision | The developer took the safer way. |
| Build | Files for all seven coding agents, labelled UNPROVEN, with the assumptions listed inside. |
| Trial result (invented for the test) | The company CA refused the expected certificate names. The builder marked that assumption rejected, warned against using the installed agent, and asked one new question. |

- [DECISIONS.md](DECISIONS.md): the record as it stood after the build, before the trial result. In this early run, the effect shown for D2 describes the first choice; the builder now asks for a new one when a choice changes.
- [AGENT.md](AGENT.md): the source, with each rule linked to its evidence. The builder removes these markers from the finished files.
