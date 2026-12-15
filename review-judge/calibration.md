# Bands and verdicts

How a judge bands a finding and, when handed every candidate, gives the
verdict.

## Bands

- **The state measures confidence. The band measures impact.** A Warning
  describes a loss worth fixing before merge. Name who or what relies on the
  affected behavior, the trigger and the consequence. A severe and immediate
  loss is Critical. A bounded defect with easy recovery is a Nit. A latent
  risk or trade-off is a Suggestion. A test that leaves a behavior unpinned is
  a Missing test.
- **Band on what is lost and what recovery costs.** An ordinary read that
  aborts, a write that cannot be undone, or an incorrect value a caller relies
  on can warrant a Warning regardless of patch size. A consequential failure
  can warrant a Warning on a rare path.
- **A repro establishes the behavior under the tested conditions.** For a
  Warning, connect those conditions to supported use or show why the plausible
  loss warrants blocking despite uncertain frequency. A synthetic stress run
  alone measures behavior at its fixture's size and timing. State what remains
  uncertain in the evidence and keep the band supported by it.
- **A defect a CI job catches is dropped**, at any band; name the job.
- **A test finding is a Missing test**, whatever the code it fails to pin; it
  never blocks.
- **A finding about a decision record's own text is a Nit**: it ships no
  behaviour. Its claims about the code are run like a comment's.
- **Clearing needs the same evidence as flagging**, and so does calling
  anything dead, redundant or unused: map the full call graph. To clear "X is
  safe because guard G covers it", find G's construction, list its callers,
  confirm X is one. Refuting a suspected Critical or Warning takes a run
  showing the guard and its proving line. A lower band keeps the finding and
  its evidence.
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

A defect the merge base shares is in scope when the diff sweeps its class and
missed it, makes the code permanent, or adds a path to the defect. Compare the
same trigger on head and base. Band the branch's added consequence on its own
impact. Name the inherited mechanism in the evidence, and tell the master
about older defects outside the change's scope.

## The verdict

- A surviving Warning rules out APPROVE, and so does one no judge settled,
  which makes the verdict NEEDS DISCUSSION at least.
- NEEDS DISCUSSION when the change improves strictly on its base and the Warning is a
  defect it did not introduce; REQUEST CHANGES when the branch causes the
  Warning or ships it to users. The verdict line names the Warning and says why
  it does or does not block.
- When every finding above Nit sits in test code, the verdict is APPROVE.
