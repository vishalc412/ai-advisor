# Consequences

Nobody should regret a choice because a cost they could have known about was never mentioned. Evaluate every answer; the developer always has the last word.

## After every answer

Ask yourself what this choice leads to, and whether it conflicts with the goal, the evidence or an earlier choice.

- **It matches your recommendation:** tell them the one effect worth knowing, in a line, and go on. If their answer brought new information, first check that your recommendation still stands.
- **It differs from your recommendation:** run the check below before the next round.
- **It differs, and they are right:** say so and change your recommendation. Record the new recommendation and why.
- **It conflicts with an earlier choice:** show both, explain what breaks, and ask which one holds. Update the losing one with `record.py decide --replaces <ID>`.

## The check

Look at their option from each side, and report only what applies to this case:

| Side | Question |
|---|---|
| Result | Will it still reach the goal? What will be worse? |
| Failure | What is the most likely way it goes wrong, and who notices first? |
| Safety | Can it lose data, leak a secret, or change something hard to restore? |
| Cost | What does it add in time, tokens or upkeep? |
| People | Who else has to live with it? |
| Undo | How hard is it to change later? |

Then show it like this:

```
You chose B. I recommended A.
- What you gain: ...
- What could go wrong (likely | possible | unlikely): a concrete event, not "may cause issues"
- Changing it later: easy | hard, because ...
- A safer way to get what you want: ...

1. Continue with B   2. Use the safer way   3. Switch to A
```

Record it, then record their final answer in their own words:

1. `record.py check <name> <ID> --gain … --risk … --likelihood low|medium|high --undo … --safer …`
2. `record.py settle <name> <ID> --chosen … --effect … --words "…"`, adding `--builds <kind>` if this choice decides what gets built.

## Keep it honest

- Name the real benefit of their option first. They chose it for a reason; ask for the reason if you cannot see it.
- Match the weight to the stakes. A file name needs one line; deleting data needs the full check.
- Warn once per choice. After "continue", build their option as well as you would have built yours.
- Bring a settled choice up again only when new evidence changes the picture.
- "I do not know how likely this is" is a valid finding. Record it as an assumption to test.

Your agent's own safety rules still apply. No answer here can switch them off.

## The 360 review

Before building, look at all the choices together, because two safe choices can be unsafe in combination. Leave out a part that is empty, and keep it to a few lines for something small:

1. **What we agreed**: three to five sentences on who it is for, what it does, what it must never do and how you will know it works, with one example of it being used. This is the summary to save.
2. **Regret check**: imagine it is three months later and this was dropped. Give the two most likely reasons, and which choice each one traces back to.
3. **Overrides**: each one, with the risk they accepted.
4. **The gap**: what the model got wrong without help, and what you leave out because it already does it.
5. **Locks**: each "must never", what holds it, and which ones are instructions only.
6. **Assumptions**: each untested one, and how the first trial will test it.
7. **Defaults I picked**: the small details you settled yourself.

End with one question: build this, or change something?
