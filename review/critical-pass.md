# The critical pass

Read by the master of `skills/review.md` before setup, on a round whose target
is a security fix as the first paragraph below defines it.

**A round whose target fixes a reported vulnerability, counts as a security
fix in the project's `CONTEXT.md`, or whose description names a guard it adds
or hardens against an attack, carries one topic per bound the fix claims to
hold, in the launch itself and never offered after it.** A bound is one
sentence a single check can refute. The master writes each bound from the
description, the vulnerability's write-up where the project's delta names the
tracker holding it, and the guard's code: what it promises on every call shape
reaching the guarded value, every case it exempts, and every consumer the
change reaches across the trees it ships to. Step 8 of *Fix* in
`skills/change.md` runs this pass on a fix of its own.

- In a code review, a bound that crosses bundles goes in as a guarantee, per *Sizing* in `skills/review.md`, open until its evidence is recorded. Group the other bounds by what one finder can break in its budget, and pass each group as `--group <what its finder reads>` then its `--topic`s: a finder per group carrying that group's bounds, each run, and the judges over every candidate and held run; the round note names any left unrun.
- A pass run after a round closes takes the `critical` preset, its surviving bounds grouped the same way: no general angle, the judges over every candidate.
- The pass records itself in `critical-<n>/` inside the round it closes, `args.parent_round` naming that round, which `./scripts/review-setup.sh` sets where its `claims.md` is on disk, and `args.critical_pass` numbering it; a round under the preset with no `claims.md` there is a first round and writes into its own directory. The master appends the verdicts to the round's `claims.md` under `## Critical pass <n>` and the kept findings to the round's draft, or to its `findings.md` in an own-PR round, rewriting neither.
- Pass the round's own `prior_checks`, and print the cost first with `./scripts/review-plan.py --preset critical` and its groups.
- Another model family reads the change only on setup's `--second-judge`, or a review profile whose cross-family roles name the judge, as a second judge on each batch of a pass under the `critical` preset and on each hot batch of a round, per *Judging* in `skills/review.md`; a bound finder has no twin.
- **Run another pass while the last one returned a candidate the judge banded above Nit.** Stop at two whatever the second returns, and name in the round note which bound is left standing on one pass.
- A bound the round already broke is a finding, never a topic.
- A review the user keeps to one concern, security for one, runs `--preset critical` with the concern's bounds grouped as above and `finder.angles` empty.
