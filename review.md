---
name: review
description: Use whenever a branch, a working diff or a red CI is to be reviewed, or the user asks why CI is red, and for a pull request's round that scripts/review-start.sh refuses; a `/ws:review` of a pull request goes through skills/commands/ws/review.md first. The master of a round: presets, design question, launch, finders and judges, disclosures, verdict, draft and handover.
argument-hint: <repo>#<pr-number> | <url> | <repo> <subject>
---

# Review

**Input:** `$ARGUMENTS`: a PR number or URL, a repo name plus a subject, or
several, each processed independently. Each command below carries the exits
the master acts on; `<tool> --help` covers any other.

## Words

- the *master* runs this file: the user's session, or the orchestrator it launched;
- a *bundle* is the changed code one set of finders reads together, per *Sizing*;
- a *framing* is one question a finder walks, A or B, per `review-finder/SKILL.md`;
- a *finder* is a fresh agent running `review-finder/SKILL.md` over its bundle, and returns *candidates* and *leads*, `{file, line, question}`;
- a *cell* is one part of a finder's work, a framing over its files or one bound or topic; an unfinished one goes to `thin.json`;
- a *judge* is a fresh agent running `review-judge/SKILL.md`, never the finder of what it judges; a *finding* is a candidate it kept;
- a *verdict* is CONFIRMED, PLAUSIBLE, REFUTED or UNVERIFIED;
- a *round* is one run over one head; the *draft* is `comment_<model>.md`.

Every artifact: verdict first, then narrative, then findings; every reference
clickable, every file readable without the chat.

## The round

Run from the workspace root; several targets wrap this per *Several targets*
in `review/modes.md`.

1. Prepare, per *Prepare*, and *Modes* or *Own PR* where they apply.
2. Run the *Re-review rounds* gate when a prior round exists; a base-only move ends the round there.
3. *Reproduce the failure*.
4. Run setup, per *Launch*.
5. The runner cuts the bundles and sizes the finders, per *Sizing*.
6. Print the plan, its finder table and its cost, per *Cost*.
7. Answer *Design first*, which may end the turn here.
8. Launch the run, per *Launch*; a vulnerability fix per *The critical pass*.
9. Read the run's return, per *The run's return*.
10. Run the disclosure check, per *Disclosures and older defects*, before any draft.
11. Assemble `claims.md`, `findings.md` and the verdict, per *Assembling the round*. On the user's own pull request the round goes on per *Own PR* from here.
12. Write the draft and `overview.md`, per *The draft*.
13. Run the *Final check* of `skills/review-comment.md`, then the `skills/writing-style.md` Pass over `overview.md` and the draft, again after any later edit.
14. Read the finished round back as its critic: each draft section, `SKIP` ones included, against its `claims.md` row and the tree it names; the findings ranked by their measured cost, so no held section outweighs a posted one; each `Not posted:` reason against the project's delta and the scope rules the judge bands by; and each fact naming a revision at that revision. Fix what the read finds.
15. One commit covering everything, to the repository holding the round directory, plus the workspace gitlink commit where it is a submodule, then pushed. Under the orchestrator, the session makes it after steps 16 and 17.
16. Retro, per *Retro*.
17. Hand over, per *Handover*.

Steps 5, 6 and 8 run in the runner; `args.plan_only` stops it after step 6.

## The orchestrator agent

A fresh agent that plans and drafts every round `review-start.sh` runs, and a
long round's draft, `tight` or several targets, so the round does not carry
the session's chat. It runs on the consumer's `orchestrator` task, per
`skills/models.md`, else the session's model.

- **It runs as its own process holding no credential, per Invariant 14 of `skills/core.md`: `./scripts/review-orchestrator.sh <args.json> --model <model> < <prompt file>`, in the background, on `review/orchestrator.md`.** It publishes nothing and returns one report to the session.

On a `/ws:review` of a pull request, `./scripts/review-start.sh` runs the
whole round, its planning run answering *Design first*. A round the script
refuses runs as below: the session runs steps 1 to 8, then launches the
orchestrator with the target, the word, the round directory and
`result.json`. The orchestrator runs steps 9 to 14 and returns at the draft,
or on the user's own pull request at `findings.md`. The session then runs
each GitHub read the report lists, steps 12 to 14 over each section a read
changes, steps 16 and 17, the head check of *Handover* first, and step 15
last.

## Presets

A round takes three words: the scope, the effort, and the focus width, how much
code one finder reads. `review full xhigh tight <target>`
names all three, passed to setup as `--scope`, `--effort` and `--preset`. The
word `mistral`, setup's `--second-judge`, adds the consumer's
`review_cross_family` model: a twin of each bundle finder and a second judge on
every hot batch; that task runs only with it, or where its `--profile` names
the roles, per `skills/models.md`.

| Word | Choices | Default | Sets |
| --- | --- | --- | --- |
| Scope | `lean`, `normal`, `full` | `normal` | `finder.angles`, from `finder.scopes`, and `scope_stages`: `lean` keeps Criticals and Warnings alone, the reflector judging nothing outside the diff; `normal` is framings A and B, the bound angle on hot bundles and the catalog lines; `full` adds the craft angle, a claims finder and a page finder |
| Effort | `low`, `medium`, `high`, `xhigh` | per bundle | a manual finder override |
| Focus width | `tight`, `standard`, `wide` | `standard` | `finder.bundle_scale`: a quarter, half or all of `finder.bundle_lines` |

A cold bundle takes medium, warm or unrated takes high and hot takes extra high.
The `effort` block in `scripts/workflows/review-pipeline.json` sets each
step. A number moves that many steps, a word chooses a level. A judge's
minimum is configurable. Effort alone never adds agents.

A security concern takes the `critical` preset in place of a focus width, per
*The critical pass*. A `tight` round runs under *The orchestrator agent*.

Finders hunt Criticals and Warnings and return any Nit they meet. Every
changed line is read but a generated or lock file's and a file under the
catalog's `## Excluded`; what no run covered goes to `thin.json`. No stage runs
tests but on `+coverage`, where on a Go change `scripts/test-check` measures
which changed lines the change's own tests reach.

- **An angle the user names runs, whatever the word**: `+claims`, `+claim` or `+comment` add the claims angle to `args.stages.finder.angles`; `+coverage` passes `--coverage` to setup.

### Sizing

A rule cuts the round, never an agent:

- **Zones.** A changed code file's zone is the first catalog section holding it, per `round sections`, else its directory or package.
- **Bundles.** Zones merge in catalog order, then directories in path order, up to `finder.bundle_lines` in `scripts/workflows/review-pipeline.json`, or the consumer's `review_bundle_lines`, times `finder.bundle_scale`. Cold code takes larger bundles than hot; a zone still over the size splits by directory, then by file.
- **Labels.** A file the risk table ranks hot, or any code under `args.critical_path`, is `hot`; other code is `code`; config, docs, tests and generated files are `other`, riding with the bundle sharing their longest directory. A bundle takes its highest label. A change with no code gets one finder, at most at `high`.
- Each bundle is read whole by one finder on the consumer's `review_finder` model, else the session's: framing A, what the change does wrong, then B, who it reaches. On a `hot` bundle it also takes the bound angle: every bound the change adds, changes or relies on, attacked.
- On `mistral` each bundle finder has a twin with the same framing; bound, topic, claims and page finders have none, and `finder.max_per_bundle` cuts twins first.
- A property holding only across bundles is a *guarantee*, named before dispatch in `--guarantees` or the planning output's `guarantees`, shaped per *Guarantees* in `scripts/workflows/review-pipeline.md`; its owning finder records evidence or leaves it open.
- A finder returns quoted candidates and runs nothing; a dead one runs once more, and each saves its `share`, the lines it was handed.
- On `critical`, the bounds from the advisory go to bound finders by group, a bound covered only by a run with its output quoted.

### Judging

- **Every candidate gets a check, a run and a verdict of its own.** Candidates the reflector groups as one defect are judged once. One judge per bundle holds its candidates in file order; a batch splits, never inside a file, past `verifier.budget_lines`, `verifier.budget_candidates`, its `_target`, or `verifier.budget_score` where set, each with a consumer `review_` key in `workspace.json`.
- A run that shows a candidate promotes it, a check the judge could not build never demotes it, and a REFUTED quoting neither run output nor a disproving line ships UNVERIFIED. A refuted candidate on a critical bundle stays under `refuted_critical`.
- **Hot bundles** batch at the `_critical` keys, judged one effort step above ordinary batches unless pinned. On `mistral` each hot batch, and every batch under `critical`, gets a blind second judge; a disagreement goes to a third judge, and a row no run settles ships PLAUSIBLE naming both.
- Skip reflection only when fewer than two candidates need grouping and there are no gaps, leads, bounds, guarantees or catalog lines. Source-only and `always_reflect` keep the pass. The reflector, a fresh agent, reads every candidate once the finders return: grouping first, then the leads, then the completeness question over each touched catalog line no candidate covers. Its candidates, and each real bug a judge reports outside any candidate, go to further judges; what stays open goes under `other_bugs`. Under `lean`, a reflector candidate on a file outside the diff takes no judge and goes under `outside_diff`.
- A judge's open question, or a bound it could not verify, goes in a follow-up round the user authorises to the framing B finder of its file, then to a different judge.

### Cost

- **Size the round by what the target is worth, and print its cost before it runs.** Developer tooling and CI scripts take `wide`; a diff one read settles whole takes `quick`, the alias of `lean wide`, unless the user names another word.
- `./scripts/review-plan.py --preset <word> --scope <word> --set finder.effort=<word> --diff <repo> <base> <head>`, plus `--second-judge` on `mistral`, prints the projection in dollars the launch reply carries.
- **A projection past the ceiling in `skills/reply.md` goes to the user before the launch**; below it the round launches in the same turn.
- The pace in `projects/<repo>/CONTEXT.md` outranks the projection: a launch weeks away means `wide`, a quiet stretch `tight`.

## Prepare

- Sync the checkout, per *Sync a checkout* in `skills/git.md`.
- **Review from a worktree, never the checkout**: `git worktree add <scratch>/<repo>-review-<target> <canonical-remote>/<default-branch>`, the target checked out inside, and a merge-base worktree the same way. Reuse an existing one, never cleaned, reporting its uncommitted edits.

**For a branch from outside the project, run the danger pass before any
worktree or finder exists**, nothing executed, where
`gh api repos/<repo>/pulls/<n> --jq '.author_association'` reads `NONE` or
`FIRST_TIME_CONTRIBUTOR`, or nobody has reviewed the target on the forge yet,
whatever its author's association. Step 3 runs no outside code before it.
The pass reads the raw diff for changes to the build and dependency surface,
CI workflows, lockfile, manifest, container files and shell scripts; for code
that executes, reaches the network, reads credentials or the environment, or
writes the filesystem; for encoded or generated code; and for Trojan Source
characters. The review says what the pass found, and anything risky goes into the findings.

- Read `projects/<repo>/CONTEXT.md` first: a finding class the author asked not to receive ships `SKIP`.
- Read the description, linked issues, every comment, `gh api --paginate repos/<repo>/issues/<n>/comments` and `.../pulls/<n>/comments`, past reviews, then the diff whole.
- Search for a pull request touching the same files or fixing the same defect: `gh pr list -R <repo> --state all --limit 300 --json number,state,title,files --jq '.[]|select(.number != <n> and any(.files[].path; test("<changed path regex>")))|"\(.number) \(.state) \(.title)"'`, then `gh search prs --repo <repo> <symbol the change fixes>`. A same-defect fix makes the target a duplicate, linked first in the verdict; a neighbouring one goes in the overview.
- The project's catalog is `review/catalog.md`, read here.
- Read CI for the exact commit, external checks included: `gh api --paginate repos/<repo>/commits/<sha>/check-runs --jq '.check_runs[] | "\(.conclusion)\t\(.name)"'` and `gh api repos/<repo>/commits/<sha>/status --jq '.state'`. Quote each failing check's own API, never its summary.

## Re-review rounds

When the head moved from `<old-sha>` to `<new-sha>`, compare patch-ids:

```bash
git fetch <remote> <base-branch>
git diff $(git merge-base <remote>/<base-branch> <old-sha>) <old-sha> | git patch-id --stable
git diff $(git merge-base <remote>/<base-branch> <new-sha>) <new-sha> | git patch-id --stable
```

- **Equal**: a base-only move. Copy the latest round's `.md` files into `<n+1>-<new-sha>/`, rewrite the shas, remap the anchors, add a round note saying nothing changed, commit, and stop.
- **Differ**: a full round on what changed since `<old-sha>`, the commits since it passed to setup as `--own-commits`.
- **The new head merges the base branch**: never base-only; review each hunk of `git show <new-sha> --cc` as conflict resolution, and run the suites the base's new tests touch on the new head.
- **`<old-sha>` unreachable**: a full round against the merge base, noted.

| Command, before a re-review round's draft ships | Exit | Action |
| --- | --- | --- |
| `./scripts/round stop <round dir>/claims.md --repo <head worktree> --prev <old-sha> --head <new-sha> --prior <slug dir>` | 0, `stop: no Critical or Warning` | none |
| | 0, every row `on the fix` | write the section on the condition every answer so far fails, per step 4 of *Building each inline comment* in `skills/review-comment.md` |
| | 1, `another pass` | none |
| | 2 | fix the input its message names, run it again |

## Reproduce the failure

- Run the project's own test and lint commands from its CI workflow file, pinned versions included.
- **Run each suite once per tree state into a file under `<scratch>`, and read only a grep of it**: exit code, failing names, counts. The draft's repro pastes from that file.
- **Where the harness cannot select one fixture, run a probe in a copy of the package pruned to that fixture, never in the worktree**, with the copy recipe in the project's delta.
- Run a failing check on the merge base before blaming the diff, and reproduce there the problem the change says it fixes, so *Design first* has evidence.
- Build the project's tool once from the head worktree, passed as `--prebuilt <tool>`; where the head has no source for it, install it at the revision the target names and record that in `claims.md`.
- **Run the static analyzers `projects/<repo>/AGENTS.md` names in `## Review tools` at the head and at the merge base**, leaving out one a CI job already fails on; a warning the base already has is no regression. Write each real defect, Warning or above, as a candidate shaped per `review-finder/SKILL.md`, angle `analyzer`, to `<round dir>/candidates/analyzers.json`, passed to setup as `--analyzers`.
- **Reproduce a red check on the merge with its base**: at the head, `git merge --no-commit --no-ff <remote>/<base>`, run the failing test, `git merge --abort`.
- A change to a server's or tool's runtime behavior is booted and exercised live, recorded as rows in `claims.md`. A live deployment is probed by the master, read-only, its output passed to judges through `--notes`. A call asking whether a permission holds can exercise it, a `POST` to `/rest/v1/rpc/<fn>` running the function: read a grant with `GET`, and run a check that must write on a throwaway copy.

## Launch

| Command | Exit | Action |
| --- | --- | --- |
| `./scripts/review-setup.sh <head worktree> <base worktree> <scratch> --preset <word> --scope <word> --effort <word> --repo <owner/name> --target <text> --round-dir <dir> --suite-min <minutes> --prebuilt <tool> --model <session model>`, plus `--catalog <file>`, `--delta <project review.md>`, `--critical-path`, `--second-judge`, `--analyzers <file>`, `--own-commits <sha> ...`, `--group <text> --topic <text> ...` and `--notes <text>` where they apply | 0 | paste the table it prints, whole, in the launch reply |
| | 2 | fix what its message names and run it again; past the own-PR loop's cap, pass `--past-cap` only on the user's word |
| | 1 | a step failed: fix the cause shown above the message, run it again |
| `node scripts/workflows/run-local.mjs <scratch>/args.json [<key>=<file.json> ...] --cache --model <session model> > <round dir>/result.json`, through the `run-local.mjs` setup's `:: args at` line names, in the background, waited on until it exits | | step 9 reads `result.json` |

- `--preset critical` needs at least one `--topic`, each bound under its `--group`. `--suite-min` is the minutes a judge's checks take, from the project's `AGENTS.md`. Pass `--critical-path` where the diff changes what a consensus, gas, funds, permission or input-size path computes, charges or accepts.
- The user's words asking for the review go verbatim in `args.user_words`; every agent prompt opens on them.
- Write the description and linked issue to `<scratch>/description.md`, `args.description_file`, read by judges and the claims finder only. **No author claim reaches any other finder**: the points a description tabulates as weighed go in `args.author_points`, for the claims finder alone, and none where the danger pass of *Prepare* fires. `--notes` carries the master's runs and the user's words, never the author's.
- For measurement, `args.finders_only`, `args.skip_judges` and `args.only_finders` stop or narrow the run; each still stops on a disclosure, but under `args.disclosure_in_review`. `args.judge_from` judges a past run's saved `candidates/find-<job>.json`, copied into the round's `candidates/` and set with `jq -n '[inputs | {key: (input_filename | capture("find-(?<j>[0-9]+)").j), value: .}] | from_entries' <dir>/find-*.json`; the round's note names that run.
- Step 6's plan run sets `args.plan_only` and step 8 clears it. A re-review passes `prior_checks=<scratch>/prior.json prior_applied=<scratch>/applied.json` too, and a resume the same `args`.
- **Every stage runs in the sandbox, per Invariant 14 of `skills/core.md`, through the row above, never the Workflow tool.** Where it cannot, the round stops and says why.
- Hand a stage only the lines it needs from a vulnerability write-up or exploit.

## Design first

The first round on a change, with no earlier round directory beside it, asks
before any finder whether the design is a good idea: is the problem real, does
the fix act where it starts, would a simpler design do, does the change close
its issue and nothing more. The session, or `review-start.sh`'s planning run,
answers it from the description, the diff and step 3's reproduction. A round
run by step 10 of *Fix* in `skills/change.md`, or a pass per *The critical
pass*, skips it.

- A sound design gets `Design: sound` and why in one clause.
- **A doubtful one holds that target's launch and every step after it, a draft and a post included, for a talk with the user**: the problem measured, what the design gets wrong, the alternative and each one's cost. The user's answer ends the post a `review ai` carried, a later post waiting for `/ws:post ai`, and an objection they uphold reaches the stages through `--notes`.

## The run's return

After an interruption, check the running process and `result.json` against
the requested head. Resume an incomplete run from `argv` in `launch.json` only
when no runner is active. Launch or resume a run only from a turn whose
message asks for that round.

A redraft from a complete run first runs step 10's disclosure check again,
then the drafting path with no finder or judge,
`scripts/review-source-draft.py` for a source-only round, then, before the
draft goes out, the thin-cell check, the head check and the `Mergeable:`
conditions of *Handover* again.

| Return | Action |
| --- | --- |
| `stopped: 'disclosure'` | per *Disclosures and older defects* |
| `stopped` on the disk floor | free space, then resume the run with `args.disk_retry` raised by one |
| the `round assemble` command | step 11 |
| `other_bugs` | name each no verdict settled under "Decisions needed", with its check |
| `outside_diff`, raised outside the diff under `lean` | list each in the handover with its file, line and check for the user to pick; none is judged or fixed until the user names it |
| `bounds` | list them beside the planned guarantees in the coverage checklist |
| `thin`, the cells left thin | write it to `<round dir>/thin.json` as `{"head": <sha>, "cells": [{section, unit, files, why}]}` |

An UNVERIFIED verdict on a file the judge was refused is a hold for the user,
named as a refusal in the handover; no rerun clears it.

## Disclosures and older defects

- **A finding exploitable against merged or deployed code goes to the user before any draft, per Invariant 6 of `skills/core.md`**: a CONFIRMED finding the merge base shares, a candidate with `disclosure` true, or a judge report opening on `Disclosure`. Nothing is drafted for the author; it goes alone at the top of the handover, with no repro steps. First write the run's `disclosure` list to `<round dir>/disclosure.json` as `{"disclosures": [...]}`, which the post's lock reads; `post-review.sh --disclosure-heard` lifts it once the user has heard each one. The round directory stays uncommitted until the user decides, overriding step 15.
- On a repository the consumer's `workspace.json` lists under `disclosure_in_review`, a disclosure stops nothing: setup sets `args.disclosure_in_review`, and the draft carries it as a `Related` Body bullet once CONFIRMED, else under "Decisions needed", per *Building each inline comment* in `skills/review-comment.md`, with no `disclosure.json`.
- A pre-existing defect is in scope in the cases *Older defects* in `review-judge/calibration.md` names; one the new path reaches is the branch's own.
- A pre-existing defect found while reviewing first gets a search for an open fix, `gh search prs --repo <repo> --state open <symbol>`, upstreams included. Where a hit's head no longer fails the repro, it ships `SKIP` with `Not posted: <pull request URL> fixes it at <sha>`; otherwise it gets an issue draft per `skills/issue.md`.

## Assembling the round

Run the `round assemble` command the run returned, which carries
`--evidence yes`, and `--combined yes` where `args.combined` is set. It writes
`claims.md` with its `Verdict:` line, `findings.md` and the mechanical lines of
the draft.

| Exit | Action |
| --- | --- |
| 0 | step 12 |
| 1, an anchor not at the head | read the code, move the anchor, run it again; never drop the finding |
| 1, a `rejected:` line | that candidate reads unjudged: name it in the handover |
| 1, `ungated:` | no verdict backs a Critical or Warning: name it in the handover; the verdict reads UNVERIFIED |
| 1, `unsettled:` under `--own-pr yes` | per *Own PR* |
| 2 | nothing was written: fix what its message names, run it again |
| 3 | a disclosure, nothing written: per *Disclosures and older defects* |

- Reconcile `Verdict:` per `skills/review-judge/calibration.md`: a band correction is an `{index, band, reason}` entry in `bands.json`, new evidence a `verdicts/zz-master-<n>.json`, each followed by `round assemble` again.
- A pull request combining several reviewed apart, a backport or a release branch, sets `args.combined`: every finding but Criticals and Warnings ships `SKIP` with `Not posted: a combined pull request carries its Criticals and Warnings alone`. This overrides `skills/review-comment.md` where severity never gates a post, and *Own PR* where every fix is applied.

## The draft

The master writes the draft's sentences from `findings.md`, per
`skills/review-comment.md` and `skills/writing-style.md`, read whole first,
and `args.project_rules.master`, the project's draft notes, where setup wrote
it.

- Each finding carries its evidence in one line, from its `Observed:` line, and ranks by it within its band.
- A PLAUSIBLE finding keeps the check still needed; run it where it fits the round.
- `claims.md` above Completeness is the tool's; the master fills in Completeness.
- Write `overview.md` at the slug root per `review/overview.md`.

| Command | Exit | Action |
| --- | --- | --- |
| `./scripts/round links <round dir> --repo <head worktree>` | 1 | fix each anchor its `links.md` row flags, run it again |
| `./scripts/round check <round dir> --overview <slug>/overview.md --private <args.private_names>` | 1 | fix each row of `check.md`, run it again |
| `./scripts/prose-check.py <file>`, during the Pass and after any later edit | a row printed | rewrite it, or keep it per *Final check* in `skills/review-comment.md` and say why in the handover |

## The critical pass

A target fixing a reported vulnerability, or adding or hardening a guard
against an attack: read `review/critical-pass.md` before setup, since its
bounds go in the launch.

## Output

```text
projects/<repo>/reviews/<slug>/
  overview.md
  <n>-<sha>/
    comment_<model>.md  claims.md  findings.md  links.md  check.md
    tests/  candidates/  verdicts/  fixes/
```

- `<slug>`: for a PR, `<number>-<3-4 words from the title>`, lowercase, hyphenated; otherwise a name for the subject. `<sha>` is the reviewed head, short.
- On a repo's first review, create `projects/<repo>/reviews/README.md` with its GitHub link and one line.
- When a posted round's target merges or closes, run `./scripts/review-outcomes.py <draft> --write`.

## Retro

Before the handover, write `## Retro` at the end of `claims.md` from
`<round dir>/models.json` and `<round dir>/run-local.log`, never from memory:

- what failed, each stage whose `code` is not 0, and what worked, with its model;
- who found what: the table of `./scripts/review-tally.py <round dir> --metrics <the consumer's agent metrics>`;
- cost and minutes against the projection;
- every property of the change itself, unchanged output or a claimed bound, that ended under `dropped` or as a finder's clearing with no run behind it: a gap of the round, named as one;
- each `_unmeasured` key in `scripts/workflows/review-pipeline.json`: keep, or a value this round supports, changed on the user's word;
- one upgrade to the round, per *A change to the run's shape* in `skills/authoring.md`.

## Handover

Name the cost per stage and the total of the `cost` fields in
`<round dir>/models.json`. The draft and overview go in the closing links, per
`skills/reply.md`.

- **A round goes up only once it reviewed everything**: answer each `thin.json` cell by a read, a run or a follow-up round, written on its `settled` line. `scripts/post-review.sh` refuses a round with a cell unsettled.
- Write one Completeness row in `claims.md` per guarantee and found bound: source line, finder, evidence, and the check still open. A proof settles a check only with its obligation, head, assumptions, tool version, command and result recorded.
- Run `./scripts/catalog-sources.py record <catalog> <round dir>/result.json <round dir>`, then propose a catalog line for each confirmed Critical or Warning its section lacks, per `review/catalog.md`.
- Add a "Decisions needed" list, one line each: a borderline verdict, each UNVERIFIED row with its reason, each candidate left unrun, each "Needs reproduction" tag, and each CONFIRMED finding the merge base shares. Omit it when empty.
- **The head check: the post and the fix push go up only on the head the round read**, `pr_head` in `args.json`. The review goes up through `scripts/post-review.sh <draft> --args <round scratch>/args.json`; a refusal on a moved head is named in the handover.
- State `Mergeable: yes` where every condition below holds, else `Mergeable: no` with the first that fails. The review never merges.
  - The `Verdict:` line reads APPROVE, and no hold and no unjudged Warning stands.
  - Every required check is green: `gh pr checks <n> -R <repo> --required`.
  - `gh api graphql -f query='{repository(owner:"<owner>",name:"<name>"){pullRequest(number:<n>){isMergeQueueEnabled mergeStateStatus}}}'` reads `false` and `CLEAN`.
  - `args.sha` equals `args.pr_head` and the `headRefOid` of `gh pr view <n> -R <repo> --json headRefOid`.
- Acting on the findings is `skills/change.md`.

## Modes

A branch, a working diff, a red CI, several targets or `review all`, a round
against known findings, or a request to simplify: read the section of
`review/modes.md` the case names, at step 1.

## Own PR

A round on the reviewer's own pull request reads `review/own-pr.md` at
step 1: the round becomes a loop that fixes what it finds.

## The command's words

Each argument of `/ws:review` is defined in `skills/commands/ws/review.md`.

| Word | Acts at |
| --- | --- |
| `tight`, `standard`, `wide` | *Presets* |
| `ai` | the draft's marker, per the command's file |
| `all` | *Several targets* in `review/modes.md` |
| `plan` | *Cost*: the plan and its projection, nothing run |
| `branch` | step 10 of *Fix* in `skills/change.md` |
| `public` | the round directory, per the command's file |
| `set <stage> <key> <value>` | *A change to the run's shape* in `skills/authoring.md` |
