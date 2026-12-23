# Try it without help first

Most of what people ask for, the model already does. A trial shows which part it does not, before anyone writes a rule.

## 1. Write the cases

Follow [testing.md](testing.md). For the trial, the cases tagged `output` matter: a real or hard input, and one check for each thing the developer cares about. Put sample files in the case's `fixtures/` folder.

Write the request the way they would type it today, without telling the model how to do the job. A request that already contains the rules hides the gap.

If a line in `.ai-advisor/STANDARDS.md` fits this job, add a case for it too. Write the rule only if that case fails, and record the line as `repo` evidence.

Show the checks in a line each with your draft design. Fix what they object to.

## 2. Offer the run

`prove.py <name> --before` prints how many agent runs it takes. Say that number and what it is for, as one line of the draft design, and wait for a yes. Suggest skipping it when they already told you what goes wrong, and running it when nobody knows. Then add `--yes`. Use the model they work with (`--model`), because a stronger one hides gaps.

| They say | Do |
|---|---|
| yes | run it; the script saves the gap in the record |
| no | `record.py no-trial --words "…"`, and say that some rules may not be needed |
| no Claude Code here | give one or two cases to a fresh session of their agent, then `record.py trial --wrong "…" --right "…" --source "…"` |

Never fill in a result you expect.

## 3. Read the gap

Open the failed runs before you trust them, because a badly worded check fails good work. Then:

| The model got wrong | Build |
|---|---|
| nothing | recommend not building. If they agree, record it with `decide --builds nothing` and stop. If they still want it, use `decide --topic "worth building" --recommended no --chosen yes`, which brings up the consequence check |
| only the house format, such as a verdict line or a length | a few lines: an instruction file entry, a prompt, or a very short skill |
| facts or rules only this team knows | those rules, in the smallest thing that carries them |
| the same step in different ways each time | a script for that step |
| the judgement itself | a skill or agent with the expert's checks, and a real example |

Tell them in three lines: what it already does, what it gets wrong, and what you will therefore leave out. If the gap changes your recommendation from step 2, say so and let them choose again.

Something the model did right in every run needs no rule. Write one only when a mistake there would be costly, and record that reason as a decision.

A lock is worth building even when the trial finds nothing, because doing it right three times is not a promise. For the same reason, call a clean trial "nothing found in three runs", not proof.
