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

- Group the bounds by what one finder can break in its budget, and pass each group as `--group <what its finder reads>` then its `--topic`s: a finder per group carrying that group's bounds, each run, and the judges over every candidate and held run; the round note names any left unrun.
- A pass run after a round closes takes the `critical` preset, its surviving bounds grouped the same way: no general angle, one judge per candidate.
- The pass records itself in `critical-<n>/` inside the round it closes, `args.parent_round` naming that round, which `./scripts/review-setup.sh` sets where its `claims.md` is on disk, and `args.critical_pass` numbering it; a round under the preset with no `claims.md` there is a first round and writes into its own directory. The master appends the verdicts to the round's `claims.md` under `## Critical pass <n>` and the kept findings to the round's draft, or to its `findings.md` in an own-PR round, rewriting neither.
- Pass the round's own `prior_checks`, and print the cost first with `./scripts/review-plan.py --preset critical` and its groups.
- After the round, run its bound groups, every part holding a critical bound or, on a security fix, an attack question, and every part where a judge confirmed a Critical or a Warning, again with finders from another model family and the judge on the session's model: set up the pass as above, then run `./scripts/workflows/cross-family-pass.py <its args.json> --judge-model <session model> --word <the round's word> --groups <file>`, the file holding the run's `cross_family` return, written by the master, `quick`, `standard`, `deep` or `critical`, and `fix` for a pass inside *Fix* in `skills/change.md`. The `review_cross_family` task of the consumer's `models.json` names the model and, in `after`, the words the pass follows, every word where it lists none, and the script runs nothing after a word it leaves out. It runs regardless of the stop at two passes below and is not one of them, and a candidate it returns above Nit earns one more pass under that rule, on the session's model. Where the script exits 2, its run fails or it leaves a bound unrun, the round note names each group left on one model family.
- **Run another pass while the last one returned a candidate the judges banded above Nit.** Stop at two whatever the second returns, and name in the round note which bound is left standing on one pass.
- A bound the round already broke is a finding, never a topic.
- A review the user keeps to one concern, security for one, runs `--preset critical` with the concern's bounds grouped as above and `finder.angles` empty.
