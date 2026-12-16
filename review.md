---
name: review
description: Use whenever a branch, a working diff or a red CI is to be reviewed, in any project, or the user asks why CI is red, and for a pull request's round that scripts/review-start.sh refuses; a `/ws:review` of a pull request, or its URL pasted alone, goes through skills/commands/ws/review.md and loads this file in the session only where that command file sends it on an exit of scripts/review-start.sh. The master of the round, run by the session or the review orchestrator: the presets, the design question, the launch, the finders and judges it launches on `review-finder` and `review-judge`, the disclosure path, the verdict, the draft and the handover, producing claims.md, findings.md, overview.md and comment_<model>.md per skills/review-comment.md. Several targets, a blind round and a target the reviewer wrote are skills/review/modes.md and skills/review/own-pr.md.
argument-hint: <repo>#<pr-number> | <url> | <repo> <subject>
---

# Review

**Input:** `$ARGUMENTS`: a PR number or URL, a repo name plus a subject, or
several. Process each target independently.

Each command below carries its arguments, the exits the master acts on and
the action for each. `<tool> --help` is the tool's full reference where the
tool has one, `round prior` aside, read only for an exit this file does not
name.

## Words

One word per thing, everywhere in a round:

- the *master* is the agent running this file: the user's session, or the orchestrator that session launched;
- the *session* is the user's own session, the one that takes every word;
- a *bundle* is the changed code one set of finders reads together, per *Sizing*, tests and docs riding with it;
- a *framing* is one question a bundle's finder walks, A or B, per `review-finder/SKILL.md`;
- a *lead* is a `{file, line, question}` a finder returns, carried to the next round in `thin.json`;
- a *finder* is a fresh agent running `review-finder/SKILL.md` over the bundle packed for it;
- a *cell* is one part of a finder's work, its framing over its files or one bound or topic it carries, which goes to `thin.json` when left unfinished;
- a *candidate* is what a finder returns;
- a *judge* is a fresh agent running `review-judge/SKILL.md`, never the finder of what it judges;
- a *finding* is a candidate a judge kept;
- a *verdict* is CONFIRMED, PLAUSIBLE, REFUTED or UNVERIFIED;
- a *round* is one run over one head, and a *pass* is one agent's sweep;
- the *draft* is `comment_<model>.md`.

In every artifact, verdict first, then narrative, then findings; every
reference clickable, every file readable without the chat, and the one number
or word that carries the decision in bold.

## The round

The master prepares and measures, the runner finds and judges, and the master
assembles, writes, checks and ships. Run from the workspace root; several
targets wrap this per *Several targets* in `review/modes.md`.

1. Prepare, per *Prepare*, and *Modes* or *Own PR* where they apply.
2. Run the *Re-review rounds* gate when a prior round exists; a base-only move ends the round there.
3. *Reproduce the failure*.
4. Run setup, per *Launch*.
5. The runner cuts the bundles and sizes the finders by rule, per *Sizing*; on `critical` the bounds set the work.
6. Print the plan, its finder table and its cost, per *Cost*.
7. Answer *Design first*, which may end the turn here.
8. Launch the run, per *Launch*. A target fixing a reported vulnerability launches with its bounds grouped, per *The critical pass*.
9. Read the run's return, per *The run's return*.
10. Run the disclosure check, per *Disclosures and older defects*, before any draft.
11. Assemble `claims.md`, `findings.md` and the round's verdict, per *Assembling the round*. On the user's own pull request the round goes on per *Own PR* from here.
12. Write the draft and `overview.md`, per *The draft*.
13. Run the *Final check* of `skills/review-comment.md`, then the `skills/writing-style.md` Pass over `overview.md` and the draft, again after any later edit to either, per *The draft*.
14. Read the finished round back as its critic before the commit: every section of the draft, `SKIP` ones included, against its row in `claims.md` and the tree it names; the findings ranked against one another by their measured cost, so no held section outweighs a posted one; every `Not posted:` reason against the project's delta and the scope rules the judge bands by; every fact naming a revision, read at that revision. Fix what the read finds, re-running where a claim changes, before the handover.
15. One commit covering everything, to the repository holding the round directory, plus the workspace commit recording its gitlink where that repository is a submodule, pushed as *Standing words* in the workspace `AGENTS.md` says for that repository. Under the orchestrator, the session makes them once it returns, after steps 16 and 17, per *The orchestrator agent*.
16. Retro, per *Retro*.
17. Hand over, per *Handover*.

Steps 5, 6 and 8 run in the runner, and `args.plan_only` stops it after step
6, returning the bundles and the finder table.

### Source-only rounds

Use `scripts/review-start.sh --profile <name> source-only <target>` for a
defensive source review, on the user's word `source-only` alone. Where a
model's safety filter stops a round, report the stop and ask: never switch to
source-only unasked. Choose a profile using the built-in Codex and Vibe
routes. Pass the pinned head with `--expect-head` and a pinned comparison
ancestor with `--base` when the plan names them. Use the plan's focus width,
effort, guarantees and independent readers.

The runner gives each finder the whole change map and its assigned source
excerpts. Use A for changed and removed behavior and B for callers and
invariants. The reflector groups duplicate candidates, and independent judges
assess the source evidence. Record missing context, disagreements and fresh
questions in handover. The tools stay disabled for model calls, so nothing is
built, run or reproduced, and the plan opens on saying so. The script assembles
the evidence and writes a local `comment.md` that posts no finding: every
Critical and Warning goes under **Needs reproduction** until a reproduction
outside the round confirms it. Give the file path and carry every such item
into the handover.

## The orchestrator agent

A fresh agent writing a long round's draft, `tight` or several targets, and
planning and drafting every round `review-start.sh` runs, so the round does
not carry the session's chat. It runs on the consumer's
`orchestrator` task, per `skills/models.md`, else on the session's model.

- **It runs as a process of its own holding no credential, per Invariant 14 of `skills/core.md`: `./scripts/review-orchestrator.sh <args.json> --model <model> < <prompt file>`, launched in the background, runs it on `review/orchestrator.md`.**
- **It takes no word**, and returns one report to the session, which talks to the user and keeps every commit, push and post.

On a `/ws:review` of a pull request, `./scripts/review-start.sh`, per
`skills/commands/ws/review.md`, runs the worktrees, the GitHub reads, the
orchestrator's planning run, setup, the runner and the orchestrator's
drafting run. The session reads this file only where the command file's
bullet for the script's exit sends it, and posts only on the user's word.
The planning run answers *Design first*, per that section. Step 3 runs there
only in the planning run, after the danger pass, for an
author from outside the project, per *Prepare*: elsewhere the judges run each
check a candidate names. A round the script refuses runs as below.

The session runs steps 1 to 8, every GitHub read and the run of *Launch*
among them, and resumes a run its return shows `stopped` on the disk floor.
It then launches the orchestrator, naming the target, the word, the round
directory and `result.json`, and waits on that exit. The orchestrator runs
steps 9 to 14 and returns at the finished draft, or on the user's own pull
request at `findings.md`, where the session goes on per *Own PR*.

On either path, once the orchestrator returns with a draft, the session runs
each GitHub read the report lists, steps 12 to 14 again over each section a
read changes, then steps 16 and 17, the head check of *Handover* first, and
the commit of step 15 last, so it carries the retro and the `settled` lines.

## Presets

A round takes three words from the user, each with a default: the scope says
what to cover, the effort how complex the work is, and the focus width how much
code one finder reads. `review full xhigh tight <target>` names all three, and the
master passes them to setup as `--scope`, `--effort` and `--preset`. The word
`mistral`, setup's `--second-judge`, adds the consumer's `review_cross_family`
model: a twin of each finder over a bundle, per *Sizing*, and a second judge
on every hot batch, per *Judging*; no round runs on that task without it.

| Word | Choices | Default | Sets |
| --- | --- | --- | --- |
| Scope | `lean`, `normal`, `full` | `normal` | `finder.angles`, from `finder.scopes`, and `scope_stages`: `lean` is `normal` keeping Criticals and Warnings alone; `normal` is framings A and B, the bound angle on a hot bundle and the catalog lines; `full` adds the craft angle to each code finder, a claims finder and a page finder |
| Effort | `medium`, `high`, `xhigh` | `high` | `finder.effort`, every finder's |
| Focus width | `tight`, `standard`, `wide` | `standard` | `finder.bundle_scale`: a quarter of `finder.bundle_lines` on `tight`, half on `standard`, all on `wide` |

Of the scope's angle list the runner reads only `catalog`, `craft`, `claims`
and `page`; the other names price the projection. A security concern takes the
`critical` preset in place of a focus width, per *The critical pass*: the bound
finders alone, the bounds written from the advisory, whatever the scope. A
`tight` round runs under *The orchestrator agent*.

Every finder hunts Criticals and Warnings, and returns a Nit its walk meets
without hunting for one, and every Nit returned is judged; on `full` the craft
angle bands a finding that costs little as a Nit, and a round posts at most three
craft Nits.
Every changed line is read
but a generated or lock file's, by the risk table's kind, and a file the
catalog lists under `## Excluded`: the bundles cover the rest of the diff. Each bundle's finder asks the catalog lines of
every section its files sit in as questions, and the reflector asks each line no candidate covers. No second wave of finders runs: what a finder leaves unfinished, its leads, a dead or
shallow finder's cells, a code file no run of a framing read and a bound no run covered go to `thin.json` for the
handover. A test file rides with the code it tests: no stage runs the tests
but on `+coverage`, where on a Go change `scripts/test-check` measures which
changed lines the change's own tests reach, and its candidates go to the judge.
Run by hand with `--pin`, for an outside contributor's change, it also checks
that each new test fails at the base. A judge runs a test only where a
candidate names it. Claims runs on `full`.

- **An angle the user names in the launch turn runs, whatever the word**: `review <target> +claims`, `+claim` or `+comment` all name the claims angle, and the master adds it to `args.stages.finder.angles`; `+coverage` passes `--coverage` to `./scripts/review-setup.sh`.

### Sizing

A rule cuts the round, never an agent and never the word:

- **Zones first.** A changed code file's *zone* is the first catalog section, in the catalog's order, whose files hold it, per `round sections`, else its directory, a Go package or a `.gno` one, as every file's is in a project with no catalog.
- **Then the bundles.** The zones merge, in the catalog's order and then directories in path order, up to `finder.bundle_lines` in `scripts/workflows/review-pipeline.json`, 400 lines, times the focus width's `finder.bundle_scale`, and make the *bundles*, so one finder may cover several small zones. The consumer's `workspace.json` key `review_bundle_lines` replaces the 400 where set. Where either maps model ids to line counts, the finder stage's model picks its count, else the `default` key. The risk table supplies the changed files and their lines. A change within the preset target stays together. Above it, warm code can use at least the standard target and cold code the full configured size. A related cooler focus can join a narrower bundle if it fits. Oversized zones split by directory, then file. Effort follows complexity.
- **Labels.** A changed file is `hot`, code or config the risk table ranks hot, or any code on `args.critical_path`, which the master sets where the diff changes what a consensus, gas, funds, permission or input-size path computes, charges or accepts; `code`, any other code; or `other`, config, docs, tests and generated files. A bundle takes the highest label its files hold. `other` files ride with the bundle whose code shares the longest directory with them and count toward none, a generated file reaching no finder. A change with no code gets one finder over its files, and its twin on `mistral`, at most at `high` and with no second judge; on `full` a change of docs alone gets the claims finder alone, with no page finder beside it.
- Each bundle is read whole by one finder, on the model the consumer's `review_finder` task names, else the session's: framing A, what the change does wrong, then framing B, who it reaches, per `review-finder/SKILL.md`. On a `hot` bundle it also takes the bound angle: it lists every bound the change adds, changes or relies on, inspects each with the catalog lines of its sections and attacks it, the list going to the reflector and the result. Every finder runs at `finder.effort`, the effort word.
- On `mistral`, each finder over a bundle has a twin on the model the consumer's `review_cross_family` task names: the same framing, bound angle and catalog lines, so that model runs as many finders over bundles as the session's. A bound, topic, claims or page finder has none, and `finder.max_per_bundle` cuts a bundle's twins before its own finders, the run's log naming each one cut.
- **Own cross-bundle guarantees before dispatch.** Name each guarantee, the affected files, and the evidence that checks it. Pass a JSON array with `--guarantees` on setup and plan, or record it under `guarantees` in the planning output. Each object has a unique lowercase `id`, a `statement`, repository-relative `files` with the owner anchor first, and `evidence`. The optional `requires_run` defaults to true. Add `independent: true` to send the same guarantee and evidence requirement to the owner’s second-model twin. The twin assesses it independently, and both reads are required to settle it by reading. The first named changed code file selects its primary finder. With separate framings, B owns the check. The owner reads the listed files across bundles and records the evidence or leaves an open coverage entry.
- The launch table setup prints names each bundle's zones, temperature, focus width, label, review effort and whether a second judge follows, before anything runs.
- A guarantee is a property the review checks. State it as an invariant if it must hold initially and be preserved by each relevant transition, a bound if it limits a value or resource, or a postcondition if it must hold on return or unwind.
- A guarantee may name formal proof as an evidence option. Add `formal_proof`, an array of objects with `tool`, `obligation`, `assumptions` and `coverage`. Name the exact property and model. Set coverage to `partial` for a subclaim or where the model leaves relevant implementation behavior out, and `full` when the proof would cover the entire guarantee. The option goes to the owner and any independent reader, and setup shows it alongside the other evidence.
- A finder returns Criticals, Warnings and the Nits it met, each quoted, and runs nothing. A finder that dies runs once more; what one leaves unfinished goes to the reflector. Each finder over code saves its `share`, the lines it was handed, so a later change can measure the cap.
- On `critical`, the bounds the master writes from the advisory go to bound finders by group, and a bound counts as covered only by a run with its output quoted.

### Judging

- **Every candidate gets a check, a run and a verdict of its own; no run settles two.** Candidates the reflector groups as one defect are one candidate, judged once. The judges start once the reflector has written its groups, one judge on `review-judge/SKILL.md` a bundle, holding every candidate on that bundle's files in file order, so each builds its picture of one part of the change once; a candidate on a file no bundle holds joins the bundle nearest by directory, and a bundle splits only where its candidates' files pass `verifier.budget_lines` in `scripts/workflows/review-pipeline.json`, the changed lines one judge reads, `finder.bundle_lines` unscaled while it is unset, never inside a file, or its candidates pass `verifier.budget_candidates`, three, which the consumer's `workspace.json` key `review_budget_candidates` replaces, a file holding more split in line order. Where `verifier.budget_candidates_target`, or the consumer's `review_budget_candidates_target`, is set below that cap, a batch closes before a file that would take it past the target, so more judges run at once while a file's candidates stay together up to the cap. A judge asks whether each candidate is real: a run that shows it promotes it, a check it could not build never demotes it, and a REFUTED verdict quoting neither a run's output nor a disproving line ships UNVERIFIED. A refuted candidate on a critical bundle stays on the result under `refuted_critical`.
- **A hot bundle's judges read less, and on `mistral` each of its batches is judged twice.** A `hot` bundle's batches close at `verifier.budget_lines_critical` and `budget_candidates_critical`, two, each the general key while unset and the second replaced by `review_budget_candidates_critical` in the consumer's `workspace.json`, a target below that cap closing them before it as it does the general one, and its judge runs at `verifier.effort_critical`, `high`. On the `mistral` word, setup's `--second-judge`, each batch of a hot bundle, and every batch of a pass under the `critical` preset, is judged again by a second judge on the model the consumer's `review_cross_family` task names, blind to the first; any other batch, a round without the word, or one with no such task, takes none. Where the two disagree, a third judge on the first one's model, handed both verdicts with their reasons, settles the row with a run of its own, and a row no run settles ships PLAUSIBLE naming both. The result's `second_judges` counts the agreements and how each disagreement settled.
- The reflector, a fresh agent on the same skill, reads the union once every finder has returned: the grouping first, written for the judges to start on, then the leads, then the completeness question, each catalog line of the touched sections that no candidate covers included, each answer a candidate with its check. The candidates it adds go to a second wave of judges, batched the same way and running beside the first, so a bundle it adds to takes a judge of its own. Each other real bug a judge reports on a line no candidate holds goes to one more wave of judges. Discoveries still open when that wave ends stay under `other_bugs` for the round lead to assign to a different agent in an authorized follow-up.
- **Give a judge's discovery to a different agent for its verdict.** Another path through the same property stays with the judge of that candidate. A distinct unresolved correctness question goes in `questions` when it matters to the reviewed change and cites the code that raised it. It stays open in `thin.json`. The session coordinating the round is the round lead and checks for duplicates across candidates and other questions. If a concrete check is ready, the lead assigns a fresh judge who did not raise the question. When merging reports, keep all reporting judges so the lead can assign someone else. If the question needs more tracing, the primary B finder, or the finder carrying A and B, for the question's changed code file owns that tracing, then hands it back for independent judging. The round lead takes it when no such finder was assigned. The scheduled second judge still checks the original candidate independently. Follow-up runs take the usual review authorization.
- A stated bound with a concrete check can be judged alongside finder discovery when the authorized launch supports both. When a judge cannot verify a material bound because its paths or assumptions are unclear, keep the original verdict and record the missing fact. In an authorized follow-up, give a finder that specific gap. The finder returns the refined bound, source locations, assumptions and a concrete check. A different judge checks it before the round lead closes the open item. A refusal still follows the handover rule.

### Cost

- **Size the round by what the target is worth, and print what it costs before it runs.** Developer tooling and a CI script take `wide` unless the user names another word.
- **A diff one read settles whole, docs, comments, a test-only change or a few lines whose every effect the diff itself shows, takes `quick`, the alias of `lean wide`,** unless the user names another word.
- `./scripts/review-plan.py --preset <word> --scope <word> --set finder.effort=<word> --diff <repo> <base> <head>`, plus `--second-judge` on `mistral`, prints the projection in dollars that the launch reply carries.
- **A projection past the ceiling in `skills/reply.md` goes to the user before the launch.** Below it, the round launches on the review word in the same turn: no question about cost, shape or preset goes to the user. A doubtful design talks first, per *Design first*.
- Read `projects/<repo>/CONTEXT.md` for the round's pace, which outranks the projection: a launch weeks away means `wide` and more targets, a quiet stretch the `tight` word.

## Prepare

- Sync the checkout, per *Sync a checkout* in `skills/git.md`.
- **Review from a worktree, never from the checkout itself**: `git worktree add <scratch>/<repo>-review-<target> <canonical-remote>/<default-branch>`, the target checked out inside it, and a merge-base worktree the same way. One that already exists is reused, never cleaned, its uncommitted edits reported and worked around.

**Before any worktree or finder exists for a branch from outside the project,
run the danger pass**, nothing executed:

- The trigger is `author_association` of `NONE` or `FIRST_TIME_CONTRIBUTOR`, from `gh api repos/<repo>/pulls/<n> --jq '.author_association'`. A target nobody has reviewed on the forge yet gets the pass whatever its author's association.
- Read the raw diff for changes to the build and dependency surface, CI workflows, lockfile, manifest, container files and shell scripts; for calls that execute, reach the network, read credentials or the environment, or write the filesystem; for encoded or generated code; and for Trojan Source: non-ASCII added lines, bidirectional overrides, zero-width characters, homoglyphs.
- Say in the review what the pass covered and found, and carry anything risky into the findings.

Reading the target:

- Read `projects/<repo>/CONTEXT.md` first: an author's stated wants shape the draft, and a finding class they asked not to receive ships `SKIP`.
- Read the description, linked issues, every comment and review comment, `gh api --paginate repos/<repo>/issues/<n>/comments` and `.../pulls/<n>/comments`, since truncation at 30 is silent, and past reviews, focusing on what changed since the last reviewed commit. Then read the diff whole.
- Before the launch, search the repository's pull requests, every state, for one touching the same files or fixing the same defect: `gh pr list -R <repo> --state all --limit 300 --json number,state,title,files --jq '.[]|select(.number != <n> and any(.files[].path; test("<changed path regex>")))|"\(.number) \(.state) \(.title)"'`, then `gh search prs --repo <repo> <symbol the change fixes>`. One fixing the same defect makes the target a duplicate, and the verdict opens by linking it. One fixing a neighbouring defect in the same lines goes in the overview, with what each closes and which hunks the second to merge rebases over.

The project's catalog, its format, how a project without one gets one and how
it grows are `review/catalog.md`, read here.

CI is a first-class source, read for the exact commit, external checks
included, since `gh run list` shows only GitHub Actions:
`gh api --paginate repos/<repo>/commits/<sha>/check-runs --jq '.check_runs[] | "\(.conclusion)\t\(.name)"'`
and `gh api repos/<repo>/commits/<sha>/status --jq '.state'`. Quote each
failing check's own API, never its summary blurb; where that API refuses, label
every number read from the check run's `output` as read from the summary.

## Re-review rounds

When a prior round exists and the head moved from `<old-sha>` to `<new-sha>`,
compare patch-ids:

```bash
git fetch <remote> <base-branch>
git diff $(git merge-base <remote>/<base-branch> <old-sha>) <old-sha> | git patch-id --stable
git diff $(git merge-base <remote>/<base-branch> <new-sha>) <new-sha> | git patch-id --stable
```

- **Equal**: a base-only move. Copy the latest round's `.md` files into `<n+1>-<new-sha>/`, rewrite the shas, remap the anchors against the checkout, add a one-line round note saying the content and verdict are unchanged, commit, and stop the round.
- **Differ**: a full round on what changed since `<old-sha>`, a file the head adds at first-round depth, the commits since `<old-sha>` passed to setup as `--own-commits`.
- **The new head merges the base branch**: never base-only. Each hunk `git show <new-sha> --cc` prints is conflict resolution, reviewed like any diff, and the suites the base's new tests touch run on the new head.
- **`<old-sha>` unreachable**: a full round against the merge base, the fallback noted.

| Command, before a re-review round's draft ships | Exit | Action |
| --- | --- | --- |
| `./scripts/round stop <round dir>/claims.md --repo <head worktree> --prev <old-sha> --head <new-sha> --prior <slug dir>` | 0, `stop: no Critical or Warning` | none |
| | 0, every row `on the fix` | an earlier answer failing on its next case: write the section on the condition every answer so far fails, with a change that holds for all of them, run per step 4 of *Building each inline comment* in `skills/review-comment.md`, never on the one value this head chose |
| | 1, `another pass` | none: a Critical or Warning outside the fix or unanchored ships as any other finding |
| | 2 | fix the argument, sha or input its message names, then run it again |

## Reproduce the failure

- Run the project's own test and lint commands, taken from its CI workflow file, pinned versions included, never guessed.
- **Run each suite and each linter once per tree state, into a file under `<scratch>`, and read only a grep of that file: the exit code, the failing names, the counts.** The draft's repro pastes that run's output, trimmed, from the file.
- **Where the harness cannot select one fixture, run a probe in a copy of the package pruned to that fixture, never in the worktree**, with the copy recipe in the project's delta.
- Run a failing check on the merge base before attributing it to the diff: a failure there too is pre-existing. Reproduce there the problem the change says it fixes, where a run can show it, so *Design first* is answered from evidence.
- Build the project's tool once from the head worktree, named to setup as `--prebuilt <tool>`. **Where the head worktree carries no source for it, install it from the revision the target names, record the revision in `claims.md`, and band no claim needing it CONFIRMED against a binary the round did not pin.**
- **Before the finders, run the static analyzers `projects/<repo>/AGENTS.md` names in `## Review tools` at the head against the merge base**, leaving out one a CI job already fails on. An analyzer's finding is a lead: read the flagged lines and state the concrete failure in the project's own terms, never a rule ID, only a real defect banded Warning or above, grouped by rule. Write each as a candidate in the shape of `review-finder/SKILL.md`, angle `analyzer`, to `<round dir>/candidates/analyzers.json`, passed to setup as `--analyzers`.
- **Reproduce a red check on the merge with its base, never on the head alone**, since the check ran on the merge commit its job log names: in a scratch worktree at the head, `git merge --no-commit --no-ff <remote>/<base>`, run the failing test, `git merge --abort`. A repository-level failure is reproduced on the default branch, its introducing commit named where history allows.
- When a target changes runtime behavior of a server or tool, boot it and exercise it live; record what was verified live as rows in `claims.md`.
- **A live deployment is probed by the master, read-only, since the sandbox a judge runs in has no network**, and the output goes to the judge through `--notes`. A call asking whether a permission holds can exercise it, a `POST` to `/rest/v1/rpc/<fn>` running the function: read a grant with `GET`, which PostgREST runs in a [read-only transaction](https://github.com/PostgREST/postgrest/blob/main/docs/references/transactions.rst?plain=1#L53-L56), and run a check that must write on a throwaway copy.

## Launch

| Command | Exit | Action |
| --- | --- | --- |
| `./scripts/review-setup.sh <head worktree> <base worktree> <scratch> --preset <word> --scope <word> --effort <word> --repo <owner/name> --target <text> --round-dir <dir> --suite-min <minutes> --prebuilt <tool> --model <session model>`, plus `--catalog <file>`, `--delta <project review.md>`, `--critical-path`, `--second-judge`, `--analyzers <file>`, `--own-commits <sha> ...`, `--group <text> --topic <text> ...` and `--notes <text>` where they apply | 0 | paste the table it prints, whole, in the launch reply and every reply before the launch |
| | 2 | fix what its message names, an argument, a stale `round` binary to rebuild, a disk under its floor to free, and run it again; past the own-PR loop's cap, ask the user, and pass `--past-cap` only on their word |
| | 1 | a step failed: read the output above the message, fix the cause, run it again |
| `node scripts/workflows/run-local.mjs <scratch>/args.json [<key>=<file.json> ...] --sandbox --cache --model <session model> > <round dir>/result.json`, through the `run-local.mjs` setup's `:: args at` line names, in the background, waited on until it exits | | step 9 reads `result.json` |

- `--scope` takes `lean`, `normal` or `full`, `--effort` `medium`, `high` or `xhigh`, and `--second-judge` comes with the `mistral` word, per *Presets*. `--preset` takes `tight`, `standard`, `wide`, or `critical` with at least one `--topic`, each bound drafted from the description's tracker link under its `--group`. `--suite-min` takes the minutes a judge's checks take, from the project's `AGENTS.md`.
- Pass `--critical-path` where the diff changes what a consensus, gas, funds, permission or input-size path computes, charges or accepts, per *Sizing*: setup sets `args.critical_path` and prices every bundle as critical.
- The user's words asking for the review go verbatim in `args.user_words`, and every agent prompt opens on them, per `skills/authoring.md`.
- Write the description and its linked issue to `<scratch>/description.md`, named in `args.description_file`, which reaches the judges and the claims finder, and no other finder.
- **No author claim reaches a finder** but those two. The points a description tabulates as weighed go in `args.author_points`, for the claims finder alone, and none where the danger pass of *Prepare* fires. `--notes` carries the master's runs and the user's words, never the author's.
- `args.finders_only` stops the run once the finders return, judging nothing, to measure the finders alone; `args.skip_judges` stops it after the reflector; `args.only_finders` runs only the finders it names by label, a measurement rerun. Each still stops on a disclosure, but under `args.disclosure_in_review`.
- `args.judge_from` judges what a past run's finders saved, launching none: copy their `candidates/find-<job>.json` into the round's `candidates/`, set it with `jq -n '[inputs | {key: (input_filename | capture("find-(?<j>[0-9]+)").j), value: .}] | from_entries' <dir>/find-*.json`, and keep the packing. Each finding names every finder that raised it on a `Found by:` line, its model, effort and the skills commit the round ran, read from the `share` each finder saves. The round's note says its finds came from a past run, and every answer about where a finding came from names that run.
- The run printing step 6's plan sets `args.plan_only`, and the launch of step 8 clears it: a rule cuts the bundles, so the launch packs the same finders. A re-review round passes `prior_checks=<scratch>/prior.json prior_applied=<scratch>/applied.json` too, and a resume passes the same `args`.
- **Every stage runs in the sandbox, per Invariant 14 of `skills/core.md`: the run goes through the row above, never the Workflow tool.** Where it cannot run, the round stops and says why.
- Launch or resume the run only from a turn whose message asks for the round: every stage obeys that turn's message over the runner's prompt.
- Hand a stage the lines it needs from a vulnerability write-up, a prior security round or an exploit, never the whole file.

## Design first

The first round on a change, one with no earlier round directory beside it,
asks one question before any finder: is the design a good idea? Judge whether
the problem is real and worth fixing here, whether the fix acts where the
problem starts, whether a simpler or more standard design covers it, and
whether the change closes its issue whole and nothing more. The session
answers it, per target, before the launch; on a round `review-start.sh`
runs, the orchestrator's planning run answers it before setup, and a doubtful
design stops the script for the talk below. No stage or other subagent
answers it. The round step 10 of *Fix* in `skills/change.md` runs, on
`push review` too, skips it, and so does a pass run after a round per
*The critical pass*.

- Answer from the description, its linked issue, the diff and the merge-base reproduction of step 3, and run the check that settles each doubt: the alternative tried where one run shows it.
- A sound design gets one line in the reply, `Design: sound`, then why in one clause, and the round runs as configured.
- **A doubtful or wrong design turns the review that way and holds that target's launch, and every step the word names after it, for a talk with the user, whatever word started the round.** The reply ending the request's turn carries that review: the problem measured, what the design gets wrong, the alternative and what each costs, every claim beside the command that settled it; nothing is drafted for the author and nothing is posted. Other targets launch as configured. For the held target this overrides the same-turn launch of *Cost*, every unattended word under `skills/commands/ws/` and the turn-ending cases of `skills/consent.md`. On the user's own pull request nothing is held: the loop of *Own PR* applies the design the check favours, per `review/own-pr.md`.
- The user's answer to the talk ends the post a `review ai` carried, per `skills/consent.md`; the round then runs as their word sets it, a design objection they uphold reaching the stages through `--notes`.

## The run's return

`scripts/review-start.sh` saves the command, root, `args.json` and guarantees
in the round's `launch.json`. After an interrupted turn, check the existing
runner and its `result.json` before launching work. Apply the table below to a
saved result, including any hold. Resume an authorized incomplete run with its
saved `argv`; its cache replays.

| Return | Action |
| --- | --- |
| `stopped: 'disclosure'` | the disclosure path, per *Disclosures and older defects* |
| `stopped` on the disk floor | free space, then resume the run with `args.disk_retry` raised by one |
| the `round assemble` command | step 11 |
| `other_bugs`, the bugs judges reported beside their verdicts | name each that no verdict settled in the handover's "Decisions needed", with its check |
| `bounds`, the properties finders recorded with source locations and reports | reference discoveries alongside the planned guarantees in the round's coverage checklist |
| `thin`, the cells left thin: a cell unfinished, a dead or shallow finder's cells, a code file no run of a framing read, a bound no run covered, a lead, a reflector candidate past the end of its file | write it to `<round dir>/thin.json` as `{"head": <sha>, "cells": [{section, unit, files, why}]}` |

- **A verdict of UNVERIFIED on a file the judge was refused is a hold for the user**, named as a refusal in the handover; no rerun clears it.

## Disclosures and older defects

- **A finding exploitable against merged or deployed code goes to the user before any draft, per Invariant 6 of `skills/core.md`**: a CONFIRMED finding the merge base shares on deployed code, a finder's candidate carrying `disclosure` true, and a judge's report opening on `Disclosure` alike. Nothing is drafted for the author, and the finding goes alone at the top of the handover with no repro steps. Write the run's `disclosure` list to `<round dir>/disclosure.json` as `{"disclosures": [...]}` before anything else, which the post's lock reads. The round directory stays uncommitted until the user decides, overriding step 15.
- On a repository the consumer's `workspace.json` lists under `disclosure_in_review`, the exception Invariant 6 names, a disclosure takes no hold and no question to the user, overriding the bullet above and the issue draft below: setup sets `args.disclosure_in_review`, the run lists the finding under `disclosure` and goes on, `round assemble` and the post accept it, and the draft carries it as a `Related` Body bullet once CONFIRMED, any other under "Decisions needed" until a judge verifies it, per *Building each inline comment* in `skills/review-comment.md`, with no `disclosure.json`. On the reviewer's own pull request the loop fixes it on that pull request like any finding, per `review/own-pr.md`, and its body carries it as that bullet.
- A pre-existing defect is in scope in the cases *Older defects* in `review-judge/calibration.md` names, the draft naming the sweep or the freeze. A defect the new path reaches is the branch's own symptom, opened per the Opener step of *Building each inline comment* in `skills/review-comment.md`. Read the diff, never recall: promoting something to a security boundary, or adding a test asserting the behaviour, is the first case, and the verdict moves with it.
- A pre-existing defect found while reviewing, in scope or not, first gets a search for an open pull request fixing it, in the repository and in each upstream the project's `AGENTS.md` names, the user's own first, by the file's path and by the defect's symbol: `gh pr list -R <repo> --state open --search <path>` and `gh search prs --repo <repo> --state open <symbol>`. Run the finding's repro at each hit's head: where it no longer fails, the finding ships `SKIP` with `Not posted: <pull request URL> fixes it at <sha>`, and no issue is drafted. Where nothing is found, or the repro still fails, it goes the same turn to an issue draft per `skills/issue.md`, or to the audit tracking the project's delta names, never only a row in `claims.md`.

## Assembling the round

Run the `round assemble` command the run returned, which carries
`--evidence yes`, and `--combined yes` where `args.combined` is set. It writes
`claims.md`, its `Verdict:` line and `findings.md`.

| Exit | Action |
| --- | --- |
| 0 | step 12 |
| 1, an anchor not at the head | read the code, move the anchor, run it again; never drop the finding |
| 1, a `rejected:` line | that candidate reads unjudged: name it in the handover |
| 1, `ungated:` | no verdict stands behind any Critical or Warning: name it in the handover, and the verdict reads UNVERIFIED |
| 1, `unsettled:` under `--own-pr yes` | per *Own PR* |
| 2 | nothing was written: fix the argument or the file its message names, then run it again |
| 3 | a disclosure, and nothing was written: per *Disclosures and older defects* |

- Reconcile `Verdict:` with the findings per `skills/review-judge/calibration.md`. For a band correction, add an entry with `index`, `band` and `reason` to the round's `bands.json` array, then rerun `round assemble`. A `zz-master-<n>.json` verdict settles evidence.
- A pull request combining several reviewed apart, a backport or a release branch, keeps Criticals and Warnings alone: set `args.combined` true, and every other finding ships `SKIP` with `Not posted: a combined pull request carries its Criticals and Warnings alone`, the reviewer's own applying those fixes alone. This overrides `skills/review-comment.md` where severity never gates a post, and *Own PR* where every fix is applied.

## The draft

The master writes the draft from `findings.md`, per `skills/review-comment.md`
and `skills/writing-style.md`, each read whole before its first line.

- Read `args.project_rules.master` first where setup wrote it: the project's own draft notes.
- Each finding carries its evidence in one line, from its `Observed:` line in `claims.md`, and findings rank by that evidence within each band, so a reader sees `confirmed by an end-to-end run` apart from `confirmed by a unit test`.
- A PLAUSIBLE finding keeps the check still needed in `findings.md`. Run it where it fits the round and record what it establishes.
- Everything in `claims.md` above Completeness is the tool's and stays as written; the master replaces the Completeness placeholder with its answers.
- Write `overview.md` at the slug root per `review/overview.md`.

| Command | Exit | Action |
| --- | --- | --- |
| `./scripts/round links <round dir> --repo <head worktree>` | 1 | fix each anchor its `links.md` row flags, then run it again |
| `./scripts/round check <round dir> --overview <slug>/overview.md --private <args.private_names>` | 1 | fix each row of `check.md`, then run it again |
| `./scripts/prose-check.py <file>`, first in the Pass and after any later edit, an answer to a question included | a row printed | rewrite it, or keep it per *Final check* in `skills/review-comment.md` and name it in the handover with its reason |

## The critical pass

A target fixing a reported vulnerability, counted a security fix in the
project's `CONTEXT.md`, or whose description names a guard it adds or hardens
against an attack: read `review/critical-pass.md` before setup, since its
bounds go in the launch.

## Output

A round directory, `projects/<repo>/reviews/<slug>/<n>-<short-commit-hash>/`,
and the overview beside it at the slug root:

```text
projects/<repo>/reviews/<slug>/
  overview.md
  <n>-<sha>/
    comment_<model>.md  claims.md  findings.md  links.md  check.md
    tests/  candidates/  verdicts/  fixes/
```

- `<slug>`: for a PR, `<number>-<3-4 words from the title>`, lowercase, hyphenated; otherwise a name for the subject. `<model>` in the draft's name: lowercase, hyphenated. Hash = reviewed head.
- On the first review for a repo, create `projects/<repo>/reviews/README.md` with the repo's GitHub link and one line.
- When a posted round's target merges or closes, run `./scripts/review-outcomes.py <draft> --write`; its Outcomes table in `claims.md` is what a change to the run's shape is measured against.

## Retro

Before the handover, write `## Retro` at the end of `claims.md` from the
run's own record, `<round dir>/models.json`, which holds each stage's model,
effort, cost and exit code, and `<round dir>/run-local.log`, never from
memory:

- what failed, every stage whose `code` is not 0 among it, and what worked, each with its model;
- who found what: the table of `./scripts/review-tally.py <round dir> --metrics <the consumer's agent metrics>`, naming each angle that raised nothing, beside its finders' turns and context;
- the measured cost and minutes against the projection setup printed;
- each key of `_unmeasured` in `scripts/workflows/review-pipeline.json`, its value and what this round says of it, from the tally and `models.json`, per the reading the key names: keep, or a proposed value with this round as its evidence, changed on the user's word;
- every property of the change itself, unchanged output or a claimed bound, that ended under `dropped` or as a finder's clearing with no run behind it: a gap of the round, named as one;
- the hit rate per tier, against the risk table; a tier whose rate is not above the next one's is a weight to revisit in `round risk`;
- one upgrade to the round with its estimate per *A change to the run's shape* in `skills/authoring.md`, applied or filed as that file says.

The handover repeats the retro in three lines.

## Handover

Name the cost first, per stage, and the dollars the `cost` fields of
`<round dir>/models.json` sum to. The draft and the overview go in the closing
links of the session's reply, per `skills/reply.md`, never mid-reply.

- **Post only once the round reviewed everything**: answer each cell of `thin.json` by a read, a run or a follow-up round, and write what answered it on the cell's `settled` line. `scripts/post-review.sh` refuses a round with a cell left unsettled.
- Check the result's `guarantees` against their named evidence. For an open guarantee, record the check that settles its coverage entry before posting.
- Keep one coverage checklist for planned guarantees and bounds found during the round, including those a finder already settled. Under Completeness in `claims.md`, reference each bound's property, source line, reporting finder and evidence from `result.json` and `candidates/find-<job>.json`. Link a matching property to its existing row. Give distinct properties their own rows even where they share a source line. Record the remaining check where execution or independent evidence is still required.
- When a proof is used as evidence, record the obligation, head revision, model or script, assumptions, tool version, command and result where the coverage entry links to them. Check that the assumptions cover the relevant real inputs and that the model matches the code. A successful full proof can settle the check it covers. For a partial proof, record separate evidence for the remaining behavior. A timeout or unknown result leaves its obligation open.
- Run `./scripts/catalog-sources.py record <catalog> <round dir>/result.json <round dir>`, which adds each row of the result's `catalog_hits` to its line's `led_to`, then name each confirmed Critical or Warning that no catalog line of its section says, with the reworded or added line proposed, changed on the user's word, per `review/catalog.md`.
- Add a "Decisions needed" list, one line each: a borderline verdict, a PLAUSIBLE worth a decision, every UNVERIFIED row on a refused file named as a refusal and every other with its `Downgraded:` reason, every candidate the judge left unrun with its check still to run, and every CONFIRMED finding the merge base shares with the issue or disclosure it takes, per *Disclosures and older defects*, but a disclosure the draft carries under `args.disclosure_in_review`; omit it when empty, and never list an APPROVE as needing confirmation.
- Include each finding tagged **Needs reproduction** by `round assemble` once under "Decisions needed". Keep its verdict and name the evidence still required, following *Disclosures and older defects*.
- **The head check: the post and the fix push go up only on the head the round read**, `pr_head` in `args.json`. Post with `scripts/post-review.sh <draft> --args <round scratch>/args.json`; its refusal on a moved head, like git's on the fix push, holds that action and is named in the handover.
- The handover states `Mergeable: yes` where every condition below holds, else `Mergeable: no` with the first that fails. The review never merges.
  - The `Verdict:` line reads APPROVE.
  - No hold and no unjudged Warning stands.
  - Every check at the head is green: `gh pr checks <n> -R <repo> --required`.
  - `gh api graphql -f query='{repository(owner:"<owner>",name:"<name>"){pullRequest(number:<n>){isMergeQueueEnabled mergeStateStatus}}}'` reads `false` and `CLEAN`.
  - The head is the one the round read: `args.sha` equals `args.pr_head` and the `headRefOid` that `gh pr view <n> -R <repo> --json headRefOid` prints.
- Acting on the findings is `skills/change.md`; they stay here.

## Modes

A branch, a working diff or a red CI, several targets or `review all`, a round
measured against findings already known, and a request to simplify: read
the section of `review/modes.md` the case names, at step 1.

## Own PR

A round on the reviewer's own pull request reads `review/own-pr.md` at
step 1: the round becomes a loop that fixes what it finds.

## The command's words

Each argument of `/ws:review` is defined in `skills/commands/ws/review.md`;
this is where each acts in the round.

| Word | Acts at |
| --- | --- |
| `tight`, `standard`, `wide` | *Presets* |
| `ai` | the session, once the draft is written, on the conditions the command's file names |
| `all` | *Several targets* in `review/modes.md` |
| `plan` | *Cost*: the plan and its projection, nothing run |
| `branch` | step 10 of *Fix* in `skills/change.md` |
| `public` | the round directory, per the command's file |
| `set <stage> <key> <value>` | *A change to the run's shape* in `skills/authoring.md` |
