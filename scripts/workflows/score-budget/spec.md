# Judge batches cut by verification effort

A judge batch closes at a count of candidates today. One candidate may take a
judge two minutes or seven, and three may take six or thirteen, because what a
candidate costs to verify varies more than how many there are. This change has
each candidate scored for the effort its verification takes, and fills a judge
to a score budget; a later phase counts the setup several candidates share
once.

## Decisions for a human

Describes the design before any code; five calls open, S0 to S4, nothing
settled. Both outside reviews agree with the picks of S0 and S2; they split
on S1.

### S0. A pilot first, with no production code

Now: the measured data shows that count misprices judges. It does not show
that a score would price them better.

Other way: build the scored batching straight away, with the calibration of
R6 running in production.

Pick: phase 0 scores a recorded round's candidates by hand, blind to the
judges' results, two scorers apart. It compares how well summed score and
candidate count each track the measured cost and minutes per judge. Phase 1
goes ahead only where score beats count. Phase 1 then records the finders'
scores in shadow, batching unchanged, for three rounds. Phase 2 batches by
score.

### S1. Score on a fixed scale of 1, 2, 3, 5 and 8

Now: no score; a batch holds at most 5 candidates, 3 where the target closes it.

Other way: three sizes: read, trace, and run or build. One review prefers it
as enough to test the signal; the other prefers five levels, since three leave
nothing between "read a function" and "build a harness".

Pick: score the pilot on five levels, and test the three-size collapse on the
same data. Keep whichever tracks cost as well with fewer levels.

### S2. Score each candidate whole; a shared base comes later

Now: candidates group by file and bundle, and the judge rereads what each
needs.

Other way: each candidate names its base, the setup its check shares, and a
batch pays each base once. That fits findings on one mechanism best. But it
adds a key that finders spell differently, a discount that rewards broad keys,
and no data yet shows setup reused within a batch.

Pick: phase 2 scores each candidate whole. R2 to R4 wait until the recorded
rounds show a base repeated within a batch.

### S3. A budget of 10 points per judge

Now: 5 candidates, 3 where the target closes the batch.

Other way: 6 points, smaller judges and more of them, each paying the
overhead again. Or 16, half the judges, each nearer the longest measured run.

Pick: 10, with 6 on a critical bundle, as starting values tried in shadow in
phase 1, then set from its measurements (R6). A candidate scored 8 already
passes 6, and takes a judge to itself.

### S4. The finder scores, the reflector corrects

Now: neither scores.

Other way: the reflector alone scores, since it sees every candidate and can
name shared bases across finders. But a round whose reflector dies would
have no score.

Pick: the finder scores each candidate it raises. The reflector, where it
runs, corrects a score it disputes, and once R2 ships, merges bases that name
the same setup. A round without either falls back to the count (R5).

## Problem

A judge's cost is a fixed overhead plus what each candidate's check takes, and
the second part varies most. In one measured round on the same model and effort,
one candidate cost a judge between 0.6 and 2.1 dollars and 2 to 7 minutes, and
a batch of five cost 3.0 dollars and 21 minutes. A cap by count either leaves
cheap candidates spread over many judges, each paying the overhead, or packs
expensive ones into one judge that runs long and holds up the round. The data
does not split overhead from per-candidate cost, and no judge in it failed for
its size: that is what phase 0 measures.

## Scenarios

1. Twenty findings that each need one line read go to two or three judges,
   not four. This needs the cap of R8 raised, since a cap of 5 alone makes
   four judges at least.
2. Three findings that each need a test harness built go to one judge each.
3. Later phase, with R2 to R4: four findings on the same mechanism, each
   naming it as their base, go to one judge that sets the mechanism up once.
4. A round whose finders return no score batches by count, as today.

## Requirements

- R1. Each candidate carries an own score from 1, 2, 3, 5, 8, for the work
  left to the judge once the finder's own evidence is in hand: 1 a line or a
  quoted fact checked; 2 a function and its callers read; 3 a path traced
  across files or packages; 5 an existing test run or a short new one written;
  8 a new harness, fixture or multi-step reproduction built.
- R2, later phase. Each candidate may name a base: a short key for the setup
  its check shares with others, with its own score on the same scale. A
  candidate with no base has its whole cost in its own score.
- R3. A batch's score is the sum of its candidates' own scores, plus, once R2
  ships, each distinct base's score once. A batch closes before a candidate
  that would take it past the budget. A candidate whose score alone passes the
  budget gets a judge to itself.
- R4, later phase. Candidates sharing a base are placed together before any
  other order applies, while their total fits the budget; a group that fits
  an empty batch is never split by the fill order. Past the budget they split,
  and each part pays the base.
- R5. Where no candidate carries a score, batching is what it is now. Where
  some do, an unscored candidate counts as 3.
- R6. Each round records, per judge, its score beside its measured cost and
  time, so the budget and the scale can be recalibrated from data.
- R7. The pre-launch projection prices judges by score where the plan has
  scores, and by count where it does not.
- R8. A candidate cap stays as a ceiling: a batch closes at whichever of the
  score budget and the cap it reaches first. Where every candidate is scored,
  the cap is `budget_candidates_scored`, set high enough for scenario 1. The
  line budget and the file-boundary rule of today's batching still apply.

## Acceptance

- Phase 0: on a recorded round's candidates scored by hand, summed score
  tracks each judge's measured cost and minutes better than candidate count
  does, and the two scorers' scores agree on most candidates.
- Phase 2: against count batching on comparable rounds, total judge cost does
  not rise, the slowest judge finishes sooner, and fewer judges end without a
  complete answer.
- Scenarios 1 to 4 each hold in a unit test of the batching.
- Over the phase 1 rounds, a judge's measured cost tracks its score better
  than its candidate count.

## Out of scope

- Choosing the judge's model or effort by score.
- Scoring finders' bundles; this is judge batching only.
- Changing how a judge verifies a candidate.
