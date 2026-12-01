---
name: review
description: Use whenever a pull request, a branch, a working diff or a red CI is to be reviewed, in any project, and whenever the user types `/ws:review`, with any of its arguments, pastes a pull request URL alone, or asks what to think of a change or why CI is red. One round, finders per angle, judges batched by band, a reflector, a writer, a text pass, producing overview.md, comment_<model>.md per skills/review-comment.md, claims.md and links.md. Several targets at once and a target the reviewer wrote are skills/review-modes.md.
argument-hint: <repo>#<pr-number> | <url> | <repo> <subject>
---

# Review

**Input:** `$ARGUMENTS`: a PR number or URL, a repo name plus a subject, or several. Process each target independently.

## Words and sections

One word per thing, everywhere in a round: a *candidate* is what a finder
returns; a *finding* is a candidate a verifier kept; a *claim* is a sentence
the draft asserts; a *round* is one run over one head; a *pass* is one agent's
sweep; the *draft* is `comment_<model>.md`; a *verdict* is CONFIRMED,
PLAUSIBLE, REFUTED or UNVERIFIED.

In every artifact, verdict first, then narrative, then findings;
every reference clickable, every file readable without the chat, and the one
number or word that carries the decision in bold.

Sections, and the moment each is read. This file is the parent's, every round;
each other file is read whole when its moment comes:

| File | Sections | Read by |
| --- | --- | --- |
| this file | *Workflow*: *The round*, *Design first*, *Launch*, *Retro*, *Handover*; *Subjects*; *Modes* | the parent, every round: *Design first* at the end of step 2, *Launch* at step 4, *Subjects* for a branch or a red CI, *Modes* for several targets, an authored target or `review plan` |
| [`skills/review/target.md`](review/target.md) | *Fetch & understand*, *Re-review rounds*, *Reproduce the failure*, *Review the diff*, *Write tests for test-shaped findings* | the parent at steps 1 to 3, a re-review when a prior round exists, the finders, the reflector and every verifier |
| [`skills/review/stages.md`](review/stages.md) | *Triage*, *Finders*, *Reflector*, *Verifiers*, *Writer*, *Text pass* | the stage of that name; *Triage* also the parent naming a class at step 4 |
| [`skills/review/critical-pass.md`](review/critical-pass.md) | *The critical pass* | a target fixing a vulnerability |
| [`skills/review/overview.md`](review/overview.md) | *Overview* | the overview agent |
| [`skills/review/output.md`](review/output.md) | *Links & citations*, *Repro rules*, *Output* with its *Calibration* and *Rules* | the writer, the verifiers for *Repro rules*, every stage for *Calibration*, the parent at the close for *Rules* |

## Workflow

### The round

One shape for every target: the parent prepares, a workflow finds, verifies,
criticises and writes, the parent checks and ships. Run from the workspace
root; multi-target runs wrap this via *Parallel dispatch* in
`skills/review-modes.md`.

The word, how well the user knows the code, sets the shape:

| Word | For | Shape |
| --- | --- | --- |
| `review quick` | the overview of what a change is worth, the fewest tokens and the shortest clock | one finder per bundle carrying the angles that find Warnings, lines, reach, removed, the catalog and rollout, plus claims on a bundle carrying a doc, the Warning cap untouched and fewer Nit slots, each finder running its own Warning checks, no reflector, small judge batches on short runs, the writer, the text pass past its floor of visible words, the lowest ceiling |
| `review` | any change | one finder per bundle per angle with material, or one per bundle carrying every angle past `finder.fold_past_bundles` bundles, the defect angles, lines, reach, removed, the catalog and rollout, plus claims on a bundle carrying a doc, each running its own Warning checks, the standard caps, the reflector, the standard judge batches, the writer, the text pass, the standard ceiling |
| `review deep` | code that is complex or unknown | every finder at more calls, the tests angle and the claims angle on every bundle on top of the defect ones, missing tests kept, a higher Warning cap and the standard Nit caps, small judge batches on long runs at the standard effort, the writer, the text pass, the highest ceiling |

Each word's caps, batches, calls and output ceiling, `budget_total`, are its preset in `scripts/workflows/review-pipeline.json` laid over each stage's entry, `review` being `standard`; `./scripts/review-plan.py --preset <quick, standard or deep>` prints the caps, batches and calls per stage.

Every round runs solo but a `review deep` one, which alone runs the pipeline; the class then names the round note and no stage. A diff past one careful read, which `./scripts/review-plan.py --diff` names, is offered as `review deep`, and a solo round on it says so in its round note.

| Shape | When | Stages |
| --- | --- | --- |
| solo | every round but a `review deep` one | a finder, then one fresh agent that answers the completeness question of *Reflector* in `skills/review/stages.md`, judges, runs every Critical and Warning, and writes the draft and `claims.md`, and the overview where step 1 dispatched no overview agent: `args.solo` true, and no triage |
| solo, wider | as solo, where the diff spans several code files, tests aside, or changes what a consensus, gas, funds or permission path computes, charges or accepts; touching such a path without changing its result is plain solo | `solo.finders` 2 ahead of that same judge, run side by side, the word's angles dealt between them; every finder past the first carries `--brief`, what it reads that the others do not; `./scripts/review-plan.py --solo --set solo.finders=<N>` prints the cost |
| pipeline | `review deep` | the triage where no class is named, the finders, the reflector, the judges, the writer, the text pass and the overview, each as the word configures it |

1. Prepare, per *Fetch & understand* in `skills/review/target.md`, and dispatch the overview agent the moment the head worktree exists.
2. Run the *Re-review rounds* gate of `skills/review/target.md` when a prior round exists, then answer *Design first*, which may end the turn here.
3. *Reproduce the failure* in `skills/review/target.md`: each suite once per tree state, the project's tool built once from the head worktree, named in `args.prebuilt`; a tool whose source lives in another repository is pinned there, per that section.
4. Print the plan and launch, per *Launch*; the parent names the class, the triage only where the parent has not read the diff whole, and the stages read *Finders*, *Reflector*, *Verifiers*, *Writer* and *Text pass* in `skills/review/stages.md`. A target fixing a reported vulnerability launches with its bounds grouped, per *The critical pass* in `skills/review/critical-pass.md`.
5. Run the *Final check* of `skills/review-comment.md`, then the `skills/writing-style.md` Pass over `overview.md` and the draft, `./scripts/prose-check.py <file>` first; re-run it after any later edit to that prose, an edit made in answer to a question included; the handover lists every row it still prints, each with the reason it stays.
6. Read the finished round back as its critic before the commit: every section of the draft, `SKIP` ones included, against its row in `claims.md` and the tree it names; the findings ranked against one another by their measured cost, so no held section outweighs a posted one; every `Not posted:` reason against the project's delta and the scope rules of *Calibration* in `skills/review/output.md`; every fact naming a revision, read at that revision. Fix what the read finds, re-running where a claim changes, before the handover.
7. One commit covering everything, to the repository holding the round directory, plus the workspace commit recording its gitlink where that repository is a submodule, pushed as *Consent* in the workspace `AGENTS.md` says for that repository.
8. Retro, per *Retro*.
9. Hand over, per *Handover*.

### Design first

The first round on a change, one with no earlier round directory beside it,
asks one question before any finder: is the design a good idea? Judge whether
the problem is real and worth fixing here, whether the fix acts where the
problem starts, and whether a simpler or more standard design covers it. The
session the user talks to answers it, per target; no stage or subagent answers
it. The round step 10 of *Fix* in `skills/change.md` runs, on `push review` too, skips
it, and so does a pass run after a round per *The critical pass* in `skills/review/critical-pass.md`.

- Answer from the description, its linked issue and the diff, and run the check that settles each doubt: the problem reproduced at the merge base, the alternative tried where one run shows it.
- A sound design gets one line in the reply, `Design: sound`, then why in one clause, and the round runs as configured.
- **A doubtful or wrong design turns the review that way and holds that target's launch, and every step the word names after it, for a talk with the user, whatever word started the round.** The reply ending the request's turn carries that review: the problem measured, what the design gets wrong, the alternative and what each costs, every claim beside the command that settled it; nothing is drafted for the author and nothing is posted. Other targets of the same request launch as configured. The overview agent step 1 dispatched still finishes, its `overview.md` committed, pushed and linked as *Fetch & understand* in `skills/review/target.md` says, in the talk or in the reply after it lands; a turn its notification opens before the user answers launches nothing for the held target. Under `review plan` steps 1 to 3 still run and the case goes ahead of the questions, taking no topic. This overrides the same-turn launch of *Launch*, the `nothing asked on the way` of `review ai`, `fix ai` and `fix quick` and the unattended run of `sweep`, under `skills/commands/ws/`, the loop of *Own PR* in `skills/review-modes.md`, and the turn-ending cases of *Consent* in the workspace `AGENTS.md`, for the held target alone.
- The user's answer to the talk ends the post a `review ai` carried, per *Consent* in the workspace `AGENTS.md`; the round then runs as their word sets it, a design objection they uphold reaching the stages through `--notes`.

### Launch

- `./scripts/review-setup.sh <head worktree> <base worktree> <scratch> --preset <word> --suite-min <minutes> --repo <owner/name> --target <text> --round-dir <dir> --catalog <file> --delta <project review.md> --prebuilt <tool>` does the fixed part of the launch in one command: the blanked head, the risk table, the bundles with their diffs, the rule files per stage, the diff and its material, the suggested shape, and `args.json`; `--solo` and `--finders <n>` set the solo shape, and it sets `args.own_pr` where the pull request's author is the account `gh` is signed in as. A pull request stacked on an open parent whose head moved passes `--own-commits <sha> ...`, so the plan, the risk table and the bundles measure its own commits alone. The round directory is numbered after the highest `<n>-<sha>/` beside it; setup stops on any other number. `--shape <class, then why>`, `--notes <text>` and `--blind` fill the rest of `args`; setup reads `args.pr_head` and whether the pull request carries any thread, runs `round prior` over a slug holding earlier rounds, and writes the `args.js` the workflow loads.
- Paste the table `./scripts/review-setup.sh` prints, its stages, topics and projection measured on the diff, whole in the launch reply and in every reply before the launch: every column and every stage the round runs, the triage included. A named target never gets the projection `./scripts/review-plan.py` prints with no `--diff`. Before setup runs, read the target's description for a tracker link and draft each bound from it as a `--topic` under its `--group`, and name what each solo finder past the first reads that the others do not as `--brief <text>`.
- Name each target's class in the launch reply, from the *Triage* table in `skills/review/stages.md`, and pass it as `args.shape`: the class, the line that earns it, where a Warning would sit, what that class makes the round, and what `./scripts/review-plan.py --shape <class>` costs it. A solo round passes its class too, `--shape <class>` beside `--solo`, for the round note; it moves no cost.
- Where the parent drove the target before the launch, pass what it drove and what came back through `--notes`; no stage sees that run otherwise.
- Where the description tabulates what its author already weighed, pass each point and the author's answer through `--notes` as the author's claims: a finder checks each answer and reports the point only where it falls short, and a judge settles it like any other candidate. Pass none where the danger pass of *Fetch & understand* in `skills/review/target.md` fires.
- `--preset` takes the word, `quick`, `review` or `deep`, and `--suite-min` the measured minutes a judge's checks take, from the project's `AGENTS.md`.
- Then call the Workflow tool: `scripts/workflows/review-pipeline.js` as `scriptPath`, and as `args` only `{"args_file": "<scratch>/args.js"}`; an edit to `args.json` after setup re-runs `./scripts/workflows/args-script.py <scratch>/args.js <scratch>/args.json`, with `prior_checks=<scratch>/prior.json prior_applied=<scratch>/applied.json` on a re-review round; a key passed inline beside `args_file` wins over the file's, and a resume passes the same `args`.
- `args.bundles` is what `round dispatch` wrote, and its table goes in the launch reply beside the plan's: the finder count is read off it, one per bundle per angle with material, or one carrying every angle for a bundle under the floor.
- **A Critical or a Warning is run before it ships, always.** No preset cap, output ceiling or budget floor reaches one: the judges take the bands in order and a batch holding either is dispatched whatever is left. A round that cannot run one drops the band and says which check is missing, so a PLAUSIBLE Warning never reaches an author.
- **Size the round by what the target is worth, and print what it costs before it runs.** Developer tooling, a docs page and a CI script take `quick` unless the user names another word; the triage class raises the shape inside a word, never the word. `./scripts/review-plan.py` prints the projection in dollars from `rates` in `workspace.json`; the launch reply carries that figure, and the round launches on the review word in the same turn whatever the figure: no question about cost, shape or preset goes to the user before a launch. A doubtful design talks first, per *Design first*.
- On a pull request that combines several pull requests reviewed apart, a backport or a release branch, the round keeps Criticals and Warnings alone. Every finding in any other band ships as `## SKIP <path>:<line>` with `Not posted: a combined pull request carries its Criticals and Warnings alone`, whichever stage filed it, a Body bullet moving to a section of its own and one no line owns staying in `claims.md`; pass the rule to the stages through `--notes`. On one the reviewer authored, apply the Critical and Warning fixes alone. This overrides `skills/review-comment.md` where severity never gates a post and where a finding held at posting writes no marker, and *Own PR* in `skills/review-modes.md` where every mechanical fix is applied.
- Each stage runs at the `effort` its entry in `scripts/workflows/review-pipeline.json` sets: `xhigh` for the finders, the solo shape's finder included, and `high` for every other stage, a trivial round's single solo agent included, on the user's word. A retro whose round missed a Warning someone later found names the effort beside it. No stage moves off the config's value on a model note's inference; the triage's per-stage effort is the exception, the finder's never below its configured value.
- Launch or resume the workflow only from a turn whose message asks for the round: every stage obeys that turn's message over the runner's prompt.
- Hand a stage the lines it needs from a vulnerability write-up, a prior security round or an exploit, never the whole file.
- `./scripts/review-setup.sh --model <id>` names the session's model, so the triage reads the *Inference for review stages* section of `skills/knowledge/models/<id>.md` and nothing else of it.
- **An angle the user names in the launch turn runs, whatever the word.** The parent adds it to `args.stages.finder.angles` and clears `claims_docs_only` where claims is the one named, so `review <target> +claims` buys the deep angle without the deep round.
- A preset moves knobs, the Warning cap never among them.
- A candidate a budget left unrun arrives with its check named as a statement; the user runs it and flips the section to posted or `SKIP`.
- Each stage reads only the rule sections its artifact needs: the set per stage sits beside the stage's model in `scripts/workflows/review-pipeline.json`, written out by the plan as one file per stage, since an agent told `path#Heading` reads the file whole. The parent never picks the list.
- The two drafting rules, `skills/review-comment.md` and `skills/writing-style.md`, are read when the writer stage opens, by the agent or the parent running it, never at the prompt.
- The verify stage is the claim gate; no second gate runs.
- Without the Workflow tool, run the same runner through `node scripts/workflows/run-local.mjs <args.json> --model <session model> --variants <its effort variants, lowest first>`: one headless session per stage on the session's model, or on the model a stage's key in `args.stages` names, a `claude-*` one on `claude -p`, with the denials, the quota stop and the `models.json` record its header describes. A harness that can run neither runs the stages serially in the parent. The round note names which ran, what ruled out the others, and the parent's context at handover, read from the transcript's last `usage` line.

### Retro

Before the handover, run `./scripts/review-retro.py <workflow-dir>` and write
`## Retro` at the end of `claims.md`, three parts from that table and the run's
notifications, never from memory:

- what failed: an agent that died, a cap hit, an escalation, an angle whose candidates were mostly refuted, minutes over the plan, and every agent `./scripts/review-retro.py <workflow-dir> --model <session model>` names on its exit 1, a turn on another model or a stopped reply, with its turns per model;
- what worked: an angle whose candidates held, a batch that verified clean;
- the hit rate per tier: confirmed rows over rows per tier, from the Tier column, beside the files per tier in the risk table; a tier whose rate is not above the next one's is a weight to revisit in `round risk`;
- one upgrade to the workflow with its estimate per *A change to the run's shape* in `skills/authoring.md`, applied in the same turn only where it blocks the next round or the user asks for it, else filed as a finding put off, per that file;
- every agent's row in the metrics store, which the harness hook writes as each agent ends and `./scripts/agent-metrics.py add <workflow dir>/agent-*.jsonl` completes for a round the hook missed; `./scripts/agent-metrics.py summary` is where a baseline's turns, tokens and minutes are read, an average over every agent of that stage and never one round.

The handover repeats the retro in three lines.

### Handover

Name the cost first: agents, minutes and tokens per stage from the task
notifications, and the dollars on the `Measured cost:` line of
`./scripts/review-retro.py`. The draft and the overview go in the closing links
every reply ends on, per `skills/reply.md`, never mid-reply. Add a "Decisions needed" list, one
line each: a borderline verdict, a PLAUSIBLE worth a decision, and every
CONFIRMED finding the merge base shares with the issue or disclosure it takes
per *Calibration* in `skills/review/output.md`; omit it when empty, and never list an APPROVE as needing
confirmation. Name a pull request head that moved since setup: `gh pr view <n> -R <repo> --json headRefOid --jq .headRefOid` against `pr_head` in the round's `args.json`, both commits on one line. Acting on the
findings is `skills/change.md`; they stay here.

## Subjects

The subject is a PR by default. Two others recur; they change only *Fetch & understand* in `skills/review/target.md` and the anchors, the `file:line` a finding attaches to:

- **Branch or working diff**: no PR yet. Anchor findings to `file:line` at the branch head.
- **Repository-level failure**: red CI on the default branch, a failing gate, a broken release. The "diff" is the failing surface. Enumerate every failing condition from its authoritative source, attribute each to the code or config causing it, and separate what a PR can fix from what only a maintainer with project permissions can. `<slug>` names the failure, not a commit.

## Modes

Multi-target parallel dispatch and a target the reviewer authored are in
`skills/review-modes.md`, read when the trigger fires.

A third case is the user's briefing, `review plan <target>`: steps 1 to 3 run,
then the parent asks what it could not read, three to five questions in one
reply, the target's purpose, the invariants it must keep, where the user
expects the risk and what they know of the area. Each answer naming a place or
a property becomes a topic, `args.topics`, one finder each with that topic as
its angle, and the run launches once the user answers.

A fourth is a request to simplify a target: one agent reads the whole feature
before the round and names the cuts that span more than one bundle. The round
launches on the diff once those cuts land.
