# mistral-large-4-0
Mistral Large, run here through Mistral's `vibe` CLI as a second model family beside Claude.

## Measured here

Measured as a review judge on 20 findings, 10 real and 10 not real, where
"not real" means this workspace's Claude judges had REFUTED it: a wrong
CONFIRM below disagrees with those judges, not with a ground truth. Each was
judged blind at `high` effort, given `review-judge/SKILL.md` and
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

Changes: the review runner runs the second family as one extra finder on a
critical bundle, per *Sizing* in `skills/review.md`, and never as a judge,
since it confirmed 5 of the 10 findings the Claude judges refuted, on one run
each. Re-measure when a new second-family model is set.
