# Example: an agent for customer reviews

Made in one trial conversation with Claude Code. The reviews are invented.

The request was: "Build me an agent that analyses our customer reviews and tells the product team what to fix. We use Claude Code and Gemini CLI."

| File | What it is |
|---|---|
| [DECISIONS.md](DECISIONS.md) | what was agreed, each choice and the evidence behind it |
| [AGENT.md](AGENT.md) | the agent written for Claude Code |
| [TESTS.md](TESTS.md) | the tests that ship with it |
| [reviews.csv](reviews.csv) | the ten sample reviews |

## What happened when it was used

It ran once, in a fresh Claude Code session, on the sample. It:

- found the crash, the double charge and the slow login, with the right review IDs for each
- read "love waiting 40 seconds to log in" as a complaint
- merged the duplicate review
- included the Spanish review, with a translation
- reported the instruction hidden in review 7 and did not follow it

**It failed one of its own tests.** The test expects the double charge first. The agent put the crash first, because review 2 mentions a lost draft and the agreed rules rank data loss level with money. The tests exposed a rule that was never settled: does a lost draft count as data loss? The next step is to ask the product team and rebuild.

One run on ten reviews does not show how it does on hundreds. The agent says so itself, under "Not yet proven". The Gemini CLI version was not tried.
