# Weighing a choice

Nobody should regret a choice because you kept quiet about a cost. Weigh each one once; the developer has the last word.

- **They took your pick, perhaps with a change:** build it. If the change breaks something, say so in one line and build the version that works.
- **They told you something new:** first check whether your pick still stands. If not, say so and change it.
- **They chose something else, and they are right:** say so, and build that.
- **They chose something else, and it has a price:** the check below.
- **It conflicts with something they said before:** show both, and ask which one holds.

## The check

Think about the goal, the likeliest failure and who notices it, safety, cost, the people who live with it, and how hard it is to undo. Tell them only what matters here:

```
You want B, the agent. You can have it. First, what I see:

- **You gain:** it works alone while you do something else.
- **You lose:** you want to see the test cases before the code. An agent cannot stop and ask. (likely)
- **Undo later:** easy, it is one file.
- **Better way to get both:** a skill that shows the cases, waits, then writes.

**B as an agent, or the skill?** Either way I build it now.
```

Add the draft of what they would get, in a line or two, so that one word is enough to go on.

- Start with the real benefit of their option. They chose it for a reason.
- Match the weight to the stakes: a file name gets one line, deleting data gets all of it.
- Once per choice. After "B", build B as well as you would have built yours, and do not raise it again.
- "I do not know how likely this is" is a fair finding.

Save it in `design.json`, in `against`: `gain`, `risk`, `likelihood` (`low`, `medium` or `high`), `undo` and `safer`. Your agent's own safety rules still apply. No answer here can switch them off.

## Look at the whole

Two safe choices can be unsafe together. Before you build, imagine it is three months later and nobody uses this. Which choice caused that? If you find one, it belongs in the draft as the biggest risk, with what covers it.
