# Try it without help first

An extra, for when nobody can say what goes wrong today, or they want proof before they build. It shows what the model already does, so that you build only the rest. It costs money and some minutes, so offer it in one line under the options, never as a condition:

> Not sure it is needed? I can first run 3 requests without it (9 runs, about 5 minutes) and build only what goes wrong.

Do not offer it when they told you what went wrong, for a lock or a script, or without Claude Code on this machine.

## Run it, after a yes

1. Write `design.json` with `goal`, `build` and `tests`: real or hard requests, as they would type them, without a word on how to do the job. A request that contains the rules hides the gap.
2. `make.py <name> --tests-only`, then `prove.py <name> --before --yes`. Add `--model` for the model they work with, because a stronger one hides gaps.
3. Open the failed runs before you trust them. A badly worded check fails good work.

`make.py` keeps the result when you build. Never fill in a result you expect.

## Read the gap

| The model got wrong | Build |
|---|---|
| nothing | say so, and suggest not building. If they still want it, build it |
| only the house format | a few lines: an instruction, a prompt or a very short skill |
| facts or rules only this team knows | those rules, in the smallest thing that carries them |
| the same step in different ways | a script for that step |
| the judgement itself | a skill or agent with the expert's checks and a real example |

Tell them in three lines: what it already does, what it gets wrong, what you therefore leave out. In the same message, show the draft again if it changed, and build after their word.

What it did right in every run needs no rule, unless a mistake there is costly. Call a clean trial "nothing found in three runs", not proof. A lock is worth building anyway: doing it right three times is not a promise.
