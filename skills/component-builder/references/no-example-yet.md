# No example yet

The developer has a clear goal but no project, past case or trial to learn from. Build it anyway. Replace the missing experience with sources, label every guess, and plan the trial that will settle them.

## 1. Draw out the vision

Ask for what they already know: the end state, what must never happen, the technologies and versions, who will use it, and which parts they feel sure or unsure about. Record what they know from their own work as `said`, and what they expect but have not seen as `assumption`.

## 2. Replace missing experience with sources

Look for these, in this order, and record each with its link as `doc`, or its path as `repo`:

1. Official documentation and standards for the exact versions involved.
2. Migration guides, release notes and known-issue lists from the vendor.
3. Public repositories that did the same thing, including what they had to fix afterwards.

If you have no web access, say so, and ask for documents. Anything you know only from training is an `assumption`, however sure you feel.

## 3. Imagine the failures

Ask: "The trial went badly. What happened?" Offer three concrete failures from the sources and let them add their own. Each one becomes a rule, a check or a test case. Record it as `doc` if a source describes it, otherwise as `assumption`.

## 4. Build for learning

- Prefer steps that inspect and report before steps that change anything.
- Put a stop for approval before the first change that is hard to undo.
- Where an assumption drives a step, write the step so that it checks the assumption first: "Confirm which library ends the connection, then…", not "Edit the server settings".
- Leave out areas nobody can check yet. A smaller skill that is right beats a broad one that guesses.

The build writes the untested assumptions at the end of a skill or an agent, so whoever uses it knows what is not yet proven.

## 5. Make a practice target

Offer a tiny sample project that contains the situation, including one of the imagined failures. Use it in the test cases. A sample shows that the steps run. It does not show that they fit real systems, so its results never confirm an assumption about real ones.

## 6. Plan the first trial

Put this in the draft:

- the smallest real target, and how to restore it
- which assumption each part of the trial will test, riskiest first
- what result would mean "stop and redesign"

Afterwards, record what happened with `record.py result <name> <ID> confirmed|rejected --note "…"`. Change `src/` and run `build.py`: it refuses to rebuild while any rule still depends on a rejected assumption, and names the exact lines to change.
