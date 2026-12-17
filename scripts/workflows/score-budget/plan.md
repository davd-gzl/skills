# Plan: judge batches cut by verification effort

How `spec.md` beside this file gets built in the review pipeline, in three
phases, each gated on the one before.

## Decisions for a human

Describes the design before any code; three calls open, P2 to P4, nothing
settled. The phases follow the pick of S0 in the spec, and the base key waits
with R2 to R4, per S2.

### P2. The reflector returns score corrections

Now: the reflector's `REFLECT` schema returns `groups`, `other_bugs` and
`settled`.

Other way: a separate scoring stage, which is one more call per round for a
signal the reflector already has in hand.

Pick: an optional `rescore`, a list of `{ index, own }`, applied after the
runner checks each index against the candidates it holds. A reflector that
dies leaves the finders' scores standing.

### P3. The budget lives beside the caps in `verifier`

Now: `verifier.budget_candidates`, `_critical` and `_target`, which the
consumer's `workspace.json` overrides.

Other way: a new config section.

Pick: `verifier.budget_score`, 10, `budget_score_critical`, 6, and
`budget_candidates_scored`, the cap of R8 where every candidate is scored, 12.
Each is read through the same `capOf` and `budgetOf`, so a per-model map works
as it does for the caps.

### P4. Calibrate by hand

Now: `models.json` records each judge's cost, time and usage, but not what
the judge held.

Other way: fit the budget automatically as each round starts. That is
premature with no scored round recorded.

Pick: phase 1 writes each batch's candidates, their scores and its judge's
label into `packing.json`. A script joins that with `models.json` and prints
cost and minutes against score and against count, per judge role, first
judge, continuation, second judge and settle apart. The budget is set by
hand after three rounds.

## Phase 0: the pilot, no production code

1. Take one or more recorded rounds whose judges' cost is in `models.json`
   and whose candidates are in `candidates/`.
2. Two scorers, a person or two fresh agents of different families, each
   score every candidate on R1, blind to the verdicts and the judges' costs.
   They score the work left once the finder's evidence is in hand.
3. A scratch script sums the scores per recorded batch. It prints the rank
   correlation of score with cost and with minutes, beside count's, and the
   scorers' agreement, on five levels and collapsed to three.
4. Gate: go on to phase 1 only where score tracks cost better than count.

Size: a scratch script of about 40 lines, plus the scoring.

## Phase 1: shadow scoring

1. `CANDIDATE` in `review-pipeline.js` gains `verify_own`, enum
   `[1, 2, 3, 5, 8]` or the three-size enum phase 0 picked. It is optional,
   so an older finder's answer still fits.
2. `skills/review-finder/SKILL.md` gets the scale of R1 in five lines.
3. `REFLECT` gains `rescore`, per P2, with two lines in
   `skills/review-judge/SKILL.md`.
4. `batches()` stays as it is. Each batch's `score`, candidate indexes and
   judge label are written to `packing.json`.
5. `scripts/workflows/judge-cost.mjs` joins `packing.json` and `models.json`,
   per P4.

Size: about 40 lines plus the script, and one test that the scores reach
`packing.json`.

## Phase 2: batching by score

1. Inside a bundle, `batches()` keeps file and line order and fills by own
   score. It closes before a candidate that passes `budget_score`, or that
   passes `budget_candidates_scored`, or the line budget, at a file boundary
   as today. A candidate over the budget alone takes a judge to itself.
2. Where no candidate in a bundle carries `verify_own`, the current loop runs
   unchanged (R5).
3. `plan_only` keeps pricing by count until phase 1's data gives both an
   overhead and a cost per point. One measured pair cannot fix both.

Size: about 50 lines, plus the scenario tests.

## Paths walked

- A candidate scored 8 alone takes a judge of its own, even past the
  critical budget of 6.
- A `:more` continuation takes the leftovers unbatched, so they escape the
  budget. Phase 1 records continuations apart, so their rate shows.
- The second judge reads the same batch, and takes the same score.
- A source-only round keeps count batching: its judges run no checks, so the
  scale does not describe them.
- An over-scoring finder buys judges. An under-scoring one crowds a batch.
  Phase 1's records show each finder's scores against judge cost, so a drift
  is visible before phase 2 trusts the scores.

## Testing

- Phase 0 is its own check.
- Phase 1: a `review-pipeline.test.mjs` test that a scored candidate's score
  reaches `packing.json`, and that batches are unchanged.
- Phase 2: one test per scenario of the spec, and a test that an unscored
  round's batches are identical to today's.

## Iterations

- Round 0: the first draft, one phase, bases included.
- Round 1: two outside reviews, of two other model families, read the draft
  against the code and the measured round. Both found that the data shows
  count misprices judges but not that a score prices them better, and asked
  for a pilot first; this became S0 and phase 0. Both put shared bases last;
  this became S2. One found that scenario 1 cannot hold under a cap of 5; this
  became `budget_candidates_scored` in R8. One found that the acceptance
  measure could fall while total cost rose; acceptance now guards total cost.
  One prefers three score levels over five; phase 0 tests both.
