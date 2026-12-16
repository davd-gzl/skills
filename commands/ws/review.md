---
description: One review round on a target; quick is lean light, lean, normal or full sets the scope, medium, high or xhigh the effort, light or heavy the importance, mistral adds a twin of each finder over a bundle and a second judge on hot batches, ai posts the draft, and all, plan, branch, public or set change what runs
argument-hint: "[quick] [lean|normal|full] [medium|high|xhigh] [light|heavy] [mistral] [ai] [all|plan|branch|public|set <stage> <key> <value>] <target or intent>"
disable-model-invocation: true
---
On a pull request, read no other file until an exit below names one: run `./scripts/review-start.sh --model <session model> $ARGUMENTS` in the background, act on its exit, show what it printed, and answer a question on the round from its `overview.md` and `claims.md`. Its exits:

- 0 under `plan`: show what it printed; nothing is left to run.
- 0 where the round directory holds `disclosure.json`: show the report to the user and commit nothing, per *Disclosures and older defects* in `skills/review.md`.
- 0 otherwise: the round is unfinished. Read `skills/review.md` whole, then finish the round before asking the user anything, per *The orchestrator agent* there: the GitHub reads the report lists, each draft section a read changes written again, the head check, the retro, a `settled` line on every `thin.json` cell, and the commit last.
- 2: a round it does not run, a word it names, the user's own pull request or a re-review: run it per `skills/review.md`.
- 3: free what it names and run the same command again, which replays every call that finished.
- 4: the projection passed the spend ceiling: ask the user, and run again with `--past-ceiling` on their word.
- 5: the planning run found the design doubtful: show the user its `plan.md`, the talk of *Design first* in `skills/review.md`, and once they say to go on, run again with `--design-heard` on their word.

Where the words after the leading arguments name an author or a repository rather than one pull request, this runs in place of the command above, and reads no other file either: run `<workspace>/scripts/review-set.sh <owner/repo> [--author <login>]...` by its absolute path, in the foreground, alone on its line and its output whole, since under `ai` the post of a target it did not print waits for `post`. Keep those of its targets the rest of the words name, read off each one's title where they name a subject, then print the `review-start.sh` command for each target kept: the leading arguments but `all`, then any flag the words name, then the target. Run them one at a time in the background, each once the one before exits, since each fetches into the same checkout, first a target whose title or labels name a security fix, and take each exit as above. Before each launch, read the target's state again and skip one that merged or closed; stop a round whose target merges while it runs. A bare `all`, naming neither, reviews per `skills/review.md`.

A post or a push waits for its word, the post through `./scripts/post-review.sh <draft> --args <the round's args.json>`, with `--as-ai` under `ai`. Anything else reviews per `skills/review.md`: one round, committed, nothing pushed or posted unless the workspace's rules let that target publish unasked. On the user's own pull request it is the loop of `skills/review/own-pr.md`, until `round stop` or its round cap. Each leading argument changes it, and the words after them are the target or an intent, per `skills/shortcuts.md`: $ARGUMENTS

- `lean`, `normal` or `full`: the scope, what the finders attack, `normal` unless named, per *Presets* in `skills/review.md`, passed to setup as `--scope`.
- `quick`: an alias of `lean light`.
- `medium`, `high` or `xhigh`: the effort every finder runs at, `high` unless named, passed as `--effort`.
- `mistral`: a twin of each finder over a bundle and a second judge on every hot batch, on the consumer's `review_cross_family` task, passed as `--second-judge`; without it no stage runs on that task.
- `light` or `heavy`: the importance, the round's preset, how many lines one finder reads, `standard` unless named.
- `ai`: once the round finishes, post its draft as `/ws:post ai` does, pushing nothing, nothing asked on the way, however many turns the user typed since, per `skills/consent.md`; a target the user authored still gets a draft, and a missing catalog runs on its proposed draft. A rule's hold, an unsure read or a disclosure, still holds the post and goes to the user, but a disclosure on a repository the consumer's `disclosure_in_review` lists, which the draft carries per *Disclosures and older defects* in `skills/review.md`.
- `all`: every open target not yet reviewed, the scope written down first, per *Several targets* in `skills/review/modes.md`; with words naming an author or a repository, the paragraph above instead.
- `plan`: the worktrees and setup alone, then the stage table, the finder table and the projection setup prints, per *Cost* in `skills/review.md`; no test runs and nothing launches.
- `branch`: step 10 of *Fix* in `skills/change.md` over the change's whole branch, its fixes applied; commit and push nothing.
- `public`: move the round to the public artifact repository and repoint its links, once every added line is read as an adversary and the scrub runs clean.
- `set <stage> <key> <value>`: change that value of the review workflow, then give the new estimate, per *A change to the run's shape* in `skills/authoring.md`.
