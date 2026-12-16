---
description: One review round on a target; quick is lean wide, lean, normal or full sets the scope, medium, high or xhigh the effort, tight, standard or wide the focus width, mistral adds a twin of each finder over a bundle and a second judge on hot batches, ai posts the draft, and all, plan, branch, public or set change what runs
argument-hint: "[--profile <name>] [--guarantees <json>] [quick] [lean|normal|full] [medium|high|xhigh] [tight|standard|wide|light|heavy] [mistral] [ai] [all|plan|branch|public|set <stage> <key> <value>] <target>"
disable-model-invocation: true
---
On a pull request, first run `./scripts/review-start.sh $ARGUMENTS` in the background. Use `--profile <name>` before the review words to choose a workspace profile for this invocation, including `plan`. A live round records its assignments and reuses them on retry. For a workspace without an `orchestrator` task, Claude Code can pass `--model <session model>`. A configured profile error holds the review. Show the stage table, finder table and projected cost at `:: review plan ready` while the round continues. Show its result on exit. Answer questions about the round from its `overview.md` and `claims.md`.

- 0 under `plan`: show what it printed; nothing is left to run.
- 0 where the round directory holds `disclosure.json`: show the report to the user and commit nothing, per *Disclosures and older defects* in `skills/review.md`.
- 0 otherwise: the round is unfinished. Read `skills/review.md` whole, then finish the round before asking the user anything, per *The orchestrator agent* there: the GitHub reads the report lists, each draft section a read changes written again, the head check, the retro, a `settled` line on every `thin.json` cell, and the commit last.
- 2 with no checkout for the target: read `.gitmodules` and *Layout* in `skills/workspace.md` for the printed checkout command. An existing registration uses `git submodule update --init <path>`. Ask before adding or initializing the checkout. For a hand-run round, follow `skills/review.md`.
- 2 otherwise: a round it does not run, an unsupported word, the user's own pull request or a re-review runs per `skills/review.md`.
- 3: address the stop it reports. For a sandbox preflight failure, check the same skills checkout with `./scripts/sandbox-run.sh --preflight` from the session that will run the review. Retry when that passes. A retry replays finished calls from the same round.
- 4: the projection passed the spend ceiling: ask the user, and run again with `--past-ceiling` on their word.
- 5: the planning run found the design doubtful: show the user its `plan.md`, the talk of *Design first* in `skills/review.md`, and once they say to go on, run again with `--design-heard` on their word.

A post or a push waits for its word, the post through `./scripts/post-review.sh <draft> --args <the round's args.json>`, with `--as-ai` under `ai`. Anything else reviews per `skills/review.md`: one round, committed, nothing pushed or posted unless the workspace's rules let that target publish unasked. On the user's own pull request it is the loop of `skills/review/own-pr.md`, until `round stop` or its round cap. Each leading argument changes it, and the first other word is the target: $ARGUMENTS

- `lean`, `normal` or `full`: the scope, what the finders attack, `normal` unless named, per *Presets* in `skills/review.md`, passed to setup as `--scope`.
- `--guarantees <json>`: use this ownership list for a live review or a preview. See [Sizing](../../review.md#sizing).
- `quick`: an alias of `lean wide`.
- `medium`, `high` or `xhigh`: the effort every finder runs at, `high` unless named, passed as `--effort`.
- `mistral`: a twin of each finder over a bundle and a second judge on every hot batch, on the consumer's `review_cross_family` task, passed as `--second-judge`; without it no stage runs on that task.
- `tight`, `standard` or `wide`: the focus width, how much code one finder reads. The default is `standard`. Existing `heavy` and `light` commands select `tight` and `wide`.
- `ai`: once the round finishes, post its draft as `/ws:post ai` does, pushing nothing, nothing asked on the way, however many turns the user typed since, per `skills/consent.md`; a target the user authored still gets a draft, and a missing catalog runs on its proposed draft. A rule's hold, an unsure read or a disclosure, still holds the post and goes to the user, but a disclosure on a repository the consumer's `disclosure_in_review` lists, which the draft carries per *Disclosures and older defects* in `skills/review.md`.
- `all`: every open target not yet reviewed, the scope written down first, per *Several targets* in `skills/review/modes.md`.
- `plan`: the worktrees and setup alone, then the stage table, the finder table and the projection setup prints, per *Cost* in `skills/review.md`; no test runs and nothing launches.
- `branch`: step 10 of *Fix* in `skills/change.md` over the change's whole branch, its fixes applied; commit and push nothing.
- `public`: move the round to the public artifact repository and repoint its links, once every added line is read as an adversary and the scrub runs clean.
- `set <stage> <key> <value>`: change that value of the review workflow, then give the new estimate, per *A change to the run's shape* in `skills/authoring.md`.
