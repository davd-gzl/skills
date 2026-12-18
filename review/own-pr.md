# Own PR

The master of `skills/review.md` reads this file from step 1 of a round over the
reviewer's own pull request.

When the reviewer authored the target, the round is a loop that fixes what it
finds, until `round stop` or its round cap.

- Draft nothing for a reader: no `comment_<model>.md`, no `pr-body.md`, and post nothing. `claims.md` is the record `round assemble` writes, never drafted by hand. The round ends at `findings.md` and the fixes come off it in the same turn.
- Launch with `args.own_pr` true. `./scripts/review-setup.sh` sets it on your own pull request, `--own-pr yes|no` overrides it, and `./scripts/review-plan.py --own-pr` prints the cost.
- Where the build is uncommitted, the round reads a snapshot of it: `./scripts/snapshot <worktree>` prints a dangling commit holding every uncommitted edit over HEAD, an untracked compiled executable aside, the worktree and its index left as they were, and `git -C <worktree> worktree add --detach <path> <sha>` gives `./scripts/review-setup.sh` its head worktree, removed once the round ends.
- Apply each fix within the agreed design in the branch's own worktree, never a snapshot's, from the judges' `fixes/` patches, `.behaviour.patch` included, in index order once read and the runs its verdict names checked, else by hand: comments, docs, tests, naming, dead code and behaviour. A test's expectation changes only where an applied behaviour change requires it, named on that change's `Decided:` line. Then step 7, the local CI, until green.
- Port each applied Critical's and Warning's repro from the round's `tests/` into the branch's own suite, in its framework and naming: a test that fails at the round's head and passes after the fix, in its fix's commit. A repro the suite cannot host, a timing probe or a script across services, is named in the handover as unported.
- Before the first round, merge the base branch into the branch, per *Merging* in `skills/git.md`, so every round reads what will merge.
- **Five rounds at most, three where the design is not holding, a critical pass counting as one.** Once a round's fixes are applied, run another at `wide`, unasked, until `./scripts/round stop <round dir>/claims.md --repo <worktree> --prev <previous round's head> --head <this round's head> --prior <slug dir>` says stop or the fifth round has run. The design is not holding where `round stop` names a mechanism an earlier round named too: the loop stops at the third round, and the next bullet governs redesign. Then apply the last round's fixes, run the local CI, and hand over, each finding left unapplied or unsettled named as an open item. A further round runs only on the user's word. Every round of the loop, the first included, passes `--loop` to `./scripts/review-setup.sh`, which counts the rounds so marked, refuses a sixth without `--past-cap`, the user's word, and refuses a first round behind its base. For this loop it overrides every reopen of steps 8 and 9 in `skills/change.md` and the stop at two in `review/critical-pass.md`.
- When several Warnings on the previous fix name one mechanism, compare a
  single fix with the individual patches on every known case. Show the
  results together and ask before changing the design.
- Fix defects within the agreed design, including older defects and changes
  that restore agreed behaviour. For this loop that replaces the separate
  issue or branch in *Disclosures and older defects* in `skills/review.md`
  and steps 5 and 8 of *Fix* in `skills/change.md`. Disclosure holds still
  apply. Leave any open design or cost choice
  to the user under Invariant 16. A pending choice or a design decision on a
  `Decided:` line still holds the merge of `fix quick`.
- One commit per finding class, conventional subject, for the PR's head repository and never upstream, pushed in the round's own turn once the local CI is green, while the `push` switch is on. A project whose delta measures one commit per push takes one commit for the round instead. Under the orchestrator, the judges leave their patches under `fixes/` and the session applies them once it returns, never the orchestrator.
- **Before the fix push, run the head check of *Handover* in `skills/review.md`.**
- Before the handover, the master runs the check each PLAUSIBLE row's verdict names as missing, and the check of each UNVERIFIED row no judge reached, its Observed reading `not run`, itself and with no judge first, writing the new verdict, its `how` and `where` fields filled since the command carries `--evidence yes`, `base` too for a CONFIRMED Critical or Warning and `refuted_by` for a REFUTED, else the row stays unsettled, to `verdicts/zz-master-<n>.json` after every judge's file is written, since `round assemble` orders verdict files by modification time, until the row reads CONFIRMED or REFUTED, then runs `round assemble` again with `--own-pr yes`: the latest verdict on an index replaces the earlier one, and the command exits 1 naming every row still PLAUSIBLE or UNVERIFIED, which holds the handover. The author reads every row as theirs to fix, and a row no run settled is one they cannot act on. An UNVERIFIED row on a refused file goes to the user as a refusal, per *The run's return* in `skills/review.md`.
- **Write the `## Applied` table with `./scripts/round applied <round dir> --repo <head worktree> --commit <sha>:<rows>`**, one `--commit` per fix commit, its rows comma-separated, since that table is what `round prior --applied` parses and hands the next round's finders. The rows stay in the private round, never in a commit message. Prose under the table is the reader's.
- Hand over the branch and shas, then each decision applied, on its `Decided:` line with the option not taken, and what was left unapplied with why.
