# mistral-large-4-0
Mistral Large, run here through Mistral's `vibe` CLI as a second model family beside Claude.

## Measured here

Measured as a review judge on 20 findings with a known answer, 10 real and 10
not real. Each was judged blind at `high` effort, given `review-judge/SKILL.md` and
`calibration.md`, the finder's candidate and a head and merge-base tree.

| | |
| --- | --- |
| Real bugs wrongly REFUTED | 0 of 10 |
| Not-real candidates wrongly CONFIRMED | 5 of 10 |
| PLAUSIBLE or UNVERIFIED | none |
| Agreement | 15 of 20 |
| Cost | $2.35 in all, about $0.12 a case |
| Wall time | median 339 s, max 825 s |

All 20 ran `go test` or `go build`, 19 at head and merge base.

Each wrong CONFIRM reran or rebuilt a check that reached the sink, then
stopped before the reach or cause question the true refutation rested on.

Limits:

- Every real case shipped with the finder's working artifact, so 10 of 10
  shows it reruns a repro and reads it, not that it builds one.
- One run per case: run-to-run variance is unmeasured.
- Four of the five wrong confirms came on candidates that shipped an artifact;
  one of five on question-shaped hypotheses.

Changes: the cross-family pass of `review/critical-pass.md` reruns finders on
the second family and never its judges; an approver that confirms half the
false findings fails the job. Earlier runs found confirmed Warnings there that
the Claude rounds had missed. Re-measure when a new second-family model is set.
