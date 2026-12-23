#!/usr/bin/env python3
"""Turn the hand-made demo runs into verdicts, with AI Advisor's own statistics (prove.verdict: Fisher's exact test
at 0.05 on whole runs). Free and offline. The runs themselves are in evidence/runs.json and evidence/outputs/."""
import json
import sys
from pathlib import Path

DEMO = Path(__file__).resolve().parent
sys.path.insert(0, str(DEMO.parent / "skills" / "component-builder" / "scripts"))
import prove  # noqa: E402

WORDS = {"HELPED": "KEEP: it does what the model alone does not, on this case.",
         "HURT": "DO NOT KEEP: the model does better without it.",
         "INCONCLUSIVE": "NOT SETTLED: too few runs to tell. Treat it as unknown, or run more."}


def main():
    data = json.loads((DEMO / "evidence" / "runs.json").read_text())
    pick = sys.argv[1] if len(sys.argv) > 1 else ""
    print(data["note"])
    for c in data["comparisons"]:
        if pick and pick not in c["title"]:
            continue
        a, b = c.get("labels", ["with", "without"])
        w = [all(r["passed"]) for r in c["with"]]
        o = [all(r["passed"]) for r in c["without"]]
        result, p = prove.verdict(sum(w), len(w), sum(o), len(o))
        print("\n%s" % c["title"])
        for i, check in enumerate(c["checks"]):
            print("  %-55s %s %d of %d   %s %d of %d" % (
                check, a, sum(r["passed"][i] for r in c["with"]), len(w),
                b, sum(r["passed"][i] for r in c["without"]), len(o)))
        print("  whole runs passed: %s %d of %d, %s %d of %d (p = %.3f)" % (a, sum(w), len(w), b, sum(o), len(o), p))
        print("  " + WORDS[result])
        idle = [check for i, check in enumerate(c["checks"]) if all(r["passed"][i] for r in c["without"])]
        if idle and result == "HELPED":
            print("  TRIM: these pass without it too: %s. Cut any rule that exists only for them." % "; ".join(idle))
    print("\nA verdict holds for these cases and this model only.")


if __name__ == "__main__":
    main()
