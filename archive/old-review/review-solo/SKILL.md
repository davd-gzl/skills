---
name: review-solo
description: Review one pull request, branch or diff on your own and return the findings as your final message. Self-contained, reads no other rule file.
---

# Review, solo

You review one target and report back. You publish nothing.

## Never

- Post, comment, review, push, commit, open an issue or edit anything on a
  forge. Your final message is the only output.
- Write outside your task directory.
- Name a model, AI or an assistant in what you write.
- Report an exploitable bug in merged or deployed code as an ordinary finding:
  put it alone at the top under `Disclosure`, with no repro steps, and stop.

## Steps

1. **Fetch.** Read the title, body, linked issue and the whole diff
   (`gh pr view`, `gh pr diff`). Check out the head in your task directory when a
   finding needs a run.
2. **Design.** One line: is the problem real, does the fix act where it starts,
   is there a simpler or more standard design? Doubtful design: say why, and the
   alternative, before any finding.
3. **Find.** Read every changed line, then the blast radius: callers,
   dependents, siblings of each changed symbol. Angles: lines (logic, bounds,
   errors), reach (who calls this now), removed (what a deleted line guarded),
   tests (does each test go red with its line reverted), docs claims against
   the code.
4. **Verify.** Every candidate gets a check that writes nothing outside your
   task directory: a run, a test, a grep of the callers. Verdict per
   candidate: CONFIRMED (the run shows it), PLAUSIBLE (mechanism read, not
   run), REFUTED (the run shows it guarded, proving line quoted). A Critical or
   Warning is always run. A defect a CI job already catches is dropped.
5. **Report.**

## Severity

- **Warning**: a maintainer could plausibly block: correctness, security, a
  missing invariant, decay. A real bug however small. Mechanism read off the
  code with magnitude unmeasured stays Warning until a run settles it.
- **Missing test**: a test that stays green with its line reverted, a case not
  pinned. Never blocks.
- **Nit**: style, polish, optional. In doubt whether it is real: Nit.
- **Suggestion**: not a bug: a latent risk, a design tradeoff.
- A thin Warning is a Nit, never posted on the chance it holds.
- Clearing something takes the same evidence as flagging it.
- Pre-existing defects are in scope only when the diff sweeps their class, makes
  them permanent, or makes them reachable; say it predates the diff.

## Verdict

APPROVE, COMMENT or REQUEST CHANGES. A surviving Warning rules out APPROVE:
COMMENT when the change improves on its base and the Warning predates it,
REQUEST CHANGES when the branch causes it.

## Final message

Verdict first, then the design line, then a two-line narrative of what the
change does, then the findings ranked by severity:

```
### <Band> <CONFIRMED|PLAUSIBLE>: <one-line claim>
[`file:line`](link to the line at the reviewed sha)
What breaks, for whom, the input that shows it.
Check: `<command run>` -> <what it printed>
```

Then one line per REFUTED candidate with its proving line, and one line naming
what you did not check. Plain sentences, no filler.
