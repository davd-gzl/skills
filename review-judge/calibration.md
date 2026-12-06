# Bands and verdicts

How a judge bands a finding and, when handed every candidate, gives the
verdict.

## Bands

- **A band measures whether the defect is real, not how big it is.** Warning:
  a maintainer could plausibly block, correctness,
  security, decay, a missing invariant, a small genuine correctness bug
  included, its magnitude in the details. Nit: style, polish, optional.
  Suggestion: not a bug, a latent risk or a design trade-off. Missing test: a
  test that stays green with its line reverted, a case not pinned. Critical: a
  Warning whose loss is severe and immediate for users.
- **Band on what a user loses when the line runs, never on the size of the
  fix.** A read that aborts on ordinary input, a write that cannot be undone, a
  value another party can move, and a reading that answers wrong and reports
  success are Warnings whatever their patch size. The last hides in
  Suggestion: a fallback that returns the host's figure for the container's, a
  parser that misses a shape and hands back a default with `ok` true. Where the
  caller cannot tell the wrong answer from the right one, it is a Warning.
- **In doubt whether the defect is real: Nit, never a Warning posted on the
  chance it holds, since the author stops reading after two wrong findings. In
  doubt only over its magnitude: Warning, until a run settles it.** The tell is
  a Nit whose details say the cost is not measured.
- **A defect a CI job catches is dropped**, at any band; name the job.
- **A test finding is a Missing test**, whatever the code it fails to pin; it
  never blocks.
- **Weigh the recovery before the band.** A defect whose worst case is doing
  the same thing again, a state that recovers, an attack that cannot repeat, is
  a Nit however cleanly it reproduces.
- **A finding about a decision record's own text is a Nit**: it ships no
  behaviour. Its claims about the code are run like a comment's.
- **Clearing needs the same evidence as flagging**, and so does calling
  anything dead, redundant or unused: map the full call graph. To clear "X is
  safe because guard G covers it", find G's construction, list its callers,
  confirm X is one. A suspected Critical or Warning leaves only through a run
  showing it guarded, the proving line quoted; without that run it stays.
- **A missed member of a class is measured with the whole class** in one
  harness, the likeliest to fail first, the rest listed as unmeasured.
- A CVSS vector decodes itself, scored from what the attack requires, and no
  base metric moves once a band is named; deployment context raises `IR`,
  `CR` or `AR` instead.
- Contribution-policy compliance is never a finding.
- The project's own governing document is never critiqued: where the code is
  wrong the finding is about the code, and where a comment repeats a claim the
  document has outrun, it anchors on that comment.
- A deferred-scope or extension question is a finding only where it carries a
  concrete risk or a decision the author must make now.

## Older defects

A defect the merge base shares is in scope in three cases: the diff sweeps
that defect's class and missed it, the change makes the code permanent, or the
change makes the defect reachable for the first time. Say it predates the
diff. Out of those cases it is still named in your final message, for the
master to file.

## The verdict

- A surviving Warning rules out APPROVE, and so does one no judge settled,
  which makes the verdict NEEDS DISCUSSION at least.
- NEEDS DISCUSSION when the change improves strictly on its base and the Warning is a
  defect it did not introduce; REQUEST CHANGES when the branch causes the
  Warning or ships it to users. The verdict line names the Warning and says why
  it does or does not block.
- When every finding above Nit sits in test code, the verdict is APPROVE.
