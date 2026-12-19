---
description: One review round on a target; quick is lean wide, lean, normal or full sets the scope, low, medium, high or xhigh the finder override, tight, standard or wide the focus width, mistral adds a twin of each finder over a bundle and a second judge on hot batches, ai posts the draft, and all, plan, prefill, branch, public or set change what runs
argument-hint: "[--resume|--redraft] [--assign role=profile] [--profile <name>] [--guarantees <json>] [quick] [lean|normal|full] [low|medium|high|xhigh] [tight|standard|wide|light|heavy] [mistral] [ai] [all|plan|prefill|branch|public|set <stage> <key> <value>] <target>"
disable-model-invocation: true
---
Use `review.json` at the workspace root when present, otherwise `models.json`.
For one review, pass `--assign role=profile` before the review words.
It overrides the named profile and defaults for that role. Repeat for
`planner`, `finder`, `reflector`, `judge`, `second-judge` or `drafter`.

`--status <round-directory>` prints the target, head and last phase. Stop there.
For a pinned round with its scratch intact, repeat its target, profile,
assignments and source-only mode with `--resume`. Workers reuse cached
calls. Drafting reuses the result. A ready report needs only handover.
`--redraft` runs drafting alone. If recovery fails, report the reason and
stop. Neither command grants permission to post.

On a pull request, run `./scripts/review-start.sh $ARGUMENTS` in the background, adding `--model <session model>` only for a new review where neither `review.json` nor a configured `models.json` provides an `orchestrator` task. At its `:: review plan ready` line, show the stage table, the finder table and the projected cost while the round runs on; on its exit, act per the list below, and answer a question on the round from its `overview.md` and `claims.md`. Its exits:

- 0 under `prefill`: show the scope, width, reason and estimate. Stop for edits. A later start uses `--expect-head` with the returned revision.
- 0 under `plan`: show what it printed; nothing is left to run.
- 0 where the round directory holds `disclosure.json`: show the report to the user and commit nothing, per *Disclosures and older defects* in `skills/review.md`.
- 0 otherwise: the round is unfinished. Read `skills/review.md` whole, then finish the round before asking the user anything, per *The orchestrator agent* there: the GitHub reads the report lists, each draft section a read changes written again, the head check, the retro, a `settled` line on every `thin.json` cell, and the commit last.
- 2 with no checkout for the target: show the checkout command it printed, `git submodule update --init <path>` where `.gitmodules` registers one, per *Layout* in `skills/workspace.md`, and run it on the user's word.
- 2 otherwise: a round it does not run, a word it names, the user's own pull request or a re-review: run it per `skills/review.md`.
- 3: free what it names and run the same command again, which replays every call that finished; on a sandbox preflight failure, first run `./scripts/sandbox-run.sh --preflight` from the session that runs the review until it passes.
- 4: the projection passed the spend ceiling: ask the user, and run again with `--past-ceiling` on their word.
- 5: the planning run found the design doubtful: show the user its `plan.md`, the talk of *Design first* in `skills/review.md`, and once they say to go on, run again with `--design-heard` on their word, `ai` dropped unless they type `/ws:review ai` again.

A post goes through `./scripts/post-review.sh <draft> --args <the round's args.json>`, with `--as-ai` under `ai`. Anything else reviews per `skills/review.md`: one round, committed, and nothing posted but under `ai`. On the user's own pull request it is the loop of `skills/review/own-pr.md`, until `round stop` or its round cap. Each leading argument changes it, and the first other word is the target: $ARGUMENTS

- `lean`, `normal` or `full`: the scope, what the finders attack, `normal` unless named, per *Presets* in `skills/review.md`, passed to setup as `--scope`.
- `--profile <name>`, ahead of every review word: the review profile of the selected configuration for this round, `plan` included. An error in that profile holds the round: show it to the user.
- `--guarantees <json>`: the guarantees the finders own, per *Sizing* in `skills/review.md`.
- `quick`: an alias of `lean wide`.
- `low`, `medium`, `high` or `xhigh` pins finder effort. Without a pin, each bundle follows its risk.
- `prefill` runs the planning agent and projection alone. It grants no permission to start workers.
- `mistral`: a twin of each finder over a bundle and a second judge on every hot batch, on the consumer's `review_cross_family` task, passed as `--second-judge`; without it no stage runs on that task, unless the standalone configuration or `--profile` names its `roles`, per `skills/models.md`.
- `tight`, `standard` or `wide`: the focus width, how much code one finder reads, `standard` unless named; `heavy` and `light` select `tight` and `wide`.
- `ai`: once the round finishes, post its draft as `/ws:post ai` does, pushing nothing, nothing asked on the way, however many turns the user typed since, until they say not to post it or type another `/ws:review` of that target, or `/ws:review all`, without `ai`; a target the user authored still gets a draft, and a missing catalog runs on its proposed draft. A rule's hold, an unsure read, a doubtful design or a disclosure, still holds the post and goes to the user, but a disclosure on a repository the consumer's `disclosure_in_review` lists, which the draft carries per *Disclosures and older defects* in `skills/review.md`. The user's answer to a doubtful design ends the post.
- `all`: every open target not yet reviewed, the scope written down first, per *Several targets* in `skills/review/modes.md`.
- `plan`: the worktrees and setup alone, then the stage table, the finder table and the projection setup prints, per *Cost* in `skills/review.md`; no test runs and nothing launches.
- `source-only`, with `--profile`: stages read source excerpts with their tools off, and the round's draft posts no finding until one is reproduced. Where a model's safety filter stops a round, report the stop and ask the user, never adding this word yourself.
- `branch`: step 10 of *Fix* in `skills/change.md` over the change's whole branch, its fixes applied; commit and push nothing.
- `public`: move the round to the public artifact repository and repoint its links, once every added line is read as an adversary and the scrub runs clean.
- `set <stage> <key> <value>`: change that value of the review workflow, then give the new estimate, per *A change to the run's shape* in `skills/authoring.md`.
