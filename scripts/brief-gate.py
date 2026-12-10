#!/usr/bin/env python3
# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
"""Refuse a review brief that tells the pass what not to report.

A fresh pass is given only the diff and the skill's path, per step 8 of *Fix*
in skills/change.md. A brief listing defects as known or accepted, "do not
re-report", stops the pass measuring them, and an accepted defect that never
reaches the body's leaves-out line is what the next reviewer meets first.

    brief-gate.py < <brief>    exits 1 naming the match on stderr, 0 otherwise; agent-run.sh runs it
"""
import re
import sys

SUPPRESSION = re.compile(
    r"\b(do\s+not|don'?t|never|no\s+need\s+to)\s+re-?(report|raise|flag)"
    r"|\bknown\s+and\s+accepted\b"
    r"|\balready\s+accepted\b",
    re.I,
)


QUOTED = re.compile(r'^(`{3,}).*?^\1|"[^"\n]*"|`[^`\n]*`|“[^”\n]*”', re.S | re.M)


def problem(prompt):
    # A quoted phrase or a fenced block, a diff under review, is what the brief names, never an order.
    m = SUPPRESSION.search(QUOTED.sub(" ", prompt or ""))
    return f"the brief says `{m.group(0)}`" if m else None


def main():
    why = problem(sys.stdin.read())
    if why:
        print(f"brief-gate: {why}. A pass gets the diff and the skill's path, never a list of what to leave out: "
              "put each accepted item in the body's `## Not fixed` section and drop the list, "
              "per step 8 of *Fix* in skills/change.md.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
