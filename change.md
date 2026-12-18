---
name: change
description: Use when taking an issue, a review finding, or a docs or test-only change to a pull request. Covers the change directory, spec.md and plan.md with their numbered open calls, the worktree, the fix, the CI run, and the pull request upstream.
argument-hint: <issue-number|url|description>
---

# Change

**Input:** `$ARGUMENTS`: an issue number, a URL, or a free-text description. A
finding exploitable against merged or deployed code is read from its disclosure
repository, and is not a change until the gate in the Invariants of
`skills/core.md` has run.

Read the project's own `AGENTS.md` and `projects/<repo>/AGENTS.md` before the
first command, for its build and test commands and what it demands of a
contribution.
Where a convention is missing, `./scripts/measure-repo.sh <checkout>
<remote>/<branch> <owner>/<repo>` prints the merge style, the commit body width
and length, the commit granularity and the changelog placement; write each
answer into that file with the command, per `skills/authoring.md`.

Prose follows `skills/writing-style.md`.

## The change directory

`projects/<repo>/changes/<slug>/` holds the work; the findings it acts on stay
in `projects/<repo>/reviews/<slug>/<n>-<sha>/`. Link each tree to the other and
never repeat what the other states. A change with no review behind it carries
the same files minus the review links, and the kind of change goes in its
`README.md`, never in the path.

- `README.md`: the single entry point: what is broken, what the fix does,
  status, the create-PR link, and a link to every other artifact with what it
  holds, the review included.
- `spec.md` and `plan.md`, below.
- `pr-body.md`, per `skills/pr-body.md`.
- `overview.md`, for every change, per `skills/review/overview.md`.
- `issue.md`, only where no upstream issue covers the problem, stays in the
  review directory per `skills/issue.md` and is linked from `README.md`.
- `checkout/`: a submodule pinned to the branch,
  `git submodule add -b <branch> <fork-url> projects/<repo>/changes/<slug>/checkout`,
  required whenever the fix is presented. The worktree stays scratch, out of
  version control. Only the fix branch ever enters the reviewed checkout, and
  never in place: the checkout is restored to its default branch.

## Spec and plan

Written before any fix code, split by audience per
[spec-kit](https://github.com/github/spec-kit):

- `spec.md` is what and why: the problem, the scenarios, the numbered
  requirements, the acceptance criteria, what is out of scope. No technology is
  named in it. Write one for every change.
- `plan.md` is how: root cause, approach, the files, how it is tested, a
  `## Paths walked` section, an Iterations section naming every round and what
  caught it, failures included, and the commit split, the threat model and the
  module inventory where the change is large enough to need them. Write one
  where the fix has a second defensible shape, or a call for a human, or a diff
  nobody reads in one sitting. A fix with one shape and no call goes straight
  to the body.

`## Paths walked` names every path that reaches each absolute the title, the
body or the diff states about the code, a cap, a never, a cannot, an at most,
each with the run showing it holds or the body's `## Not fixed` bullet naming
it, enumerated before the first push and checked by
`./scripts/absolutes-check.py`. A path the walk finds the absolute exempts, a
transfer to the sender itself for one, narrows the sentence in that same
commit, in every doc and comment stating it.

`plan.md` also carries what admits a change into scope: what is in, one row per
finding with its effect on the failing signal; what is out, with the decision
each excluded item needs; and one row per CI job with its real command and
result, the checks beyond the jobs included.

Before choosing where a guard sits, find the one place the value it guards
enters the system or is first written, a peer message at its decode or a value
where it is created or stored, and put the guard there. Keep a guard on every
reader or at the output, a copy on each read or a cut on each logged error,
only where `plan.md` shows by a command that the entry point cannot hold it,
and reject a shape for its cost only on that cost measured. The tell is a guard
each new reader of the value has to remember.

Code that displays a list with no limit is better with a pager.

Size the first pull request to the smallest diff that closes the ask, and send
every further capability to the out row with the decision it needs.

When one ask produces fixes in several areas, open one pull request per area,
each on its own branch from the default branch, never one pull request merging
them: a reviewer can merge the sync fixes without reading the CSS cleanup.
Branches that touch the same lines stack, the later one based on the earlier
and saying so in its body; once the earlier one merges, the later one's base
moves to the default branch, an edit to its pull request. Before each push, read `git diff --stat
<base>...HEAD` against the pull request's title: a file outside its area moves
to that area's branch.

Work asked for on an open pull request lands on that pull request's branch, and
`push` pushes it there. A branch stacked on it opens only when the user names a
second pull request.

Before drafting a reply to a reviewer, or reporting their comments on a pull
request as handled, read every review body, thread and comment on it, from
every reviewer, never cut to a length, and list each point it asks for with one
disposition at the head of the draft: applied at a sha, a numbered open call,
or a separate change the user agreed to. A brief that has an agent draft a
reply hands it that list, never the one finding it fixes. A point a brief or an
agent marked report-only, out of scope or left out goes back to the user as a
question, never into the report as handled. The tell is a long review whose
last paragraphs no brief quoted.

Post a reply telling a reviewer their review is handled only once every point
in that list reads applied, never while one is an open call, a separate change
or documented rather than fixed: a reviewer reads "done" as the defect closed.

### Numbered open calls

An open call is a decision the document made that a human could reasonably
make differently. A document listing none is hiding them, so list every one. The human meets each call three times:

1. `spec.md` and `plan.md` open with `## Decisions for a human`, right after
   the summary: one line naming the head it describes, how many calls are
   open, and what is settled, then one `###` section per open call, never a
   table and never one block. The heading is the action, numbered `S1` upward
   in the spec and `P1` upward in the plan so "P3 other way" is a complete
   instruction. Under it, three short paragraphs: `Now:` what the code does,
   what the project or the code it forked from does in the same case, and
   what it costs, `Other way:` and what that costs, `Pick:` the author's
   choice, in numbers, so a reader who has read the overview and the pull
   request decides without opening anything else. A settled call leaves its
   section for the opening line.
2. Where the call takes effect, a one-line blockquote names it and links back
   to its section.
3. The change `README.md` gathers every call from both documents under
   `## Waiting on a human`, naming the one or two to weigh first.

Before a `Pick:` keeps code a finding flagged, run the premise the pick rests
on, against the input the finding named, and quote the run under `Now:`. A
premise the run disproves turns the call into a fix. The tell is a `Pick:` whose
reason is a claim, `the base does the same` or `nothing reaches it`, with no
command beside it.

In the handover reply, repeat the first call in full and link the rest.

## Setup

Read `git -C <checkout> remote -v` untruncated. The push target is the user's
fork, and no other remote is ever pushed to. Create the fork when it is
missing:

```bash
gh repo fork <owner>/<repo> --clone=false --default-branch-only
git -C <checkout> remote add fork https://github.com/<login>/<repo>.git
```

## Fix

A docs or test-only change runs every step below like a fix: a page's claims
and examples meet the claims angle, step 10's round run with `+claims`, and each guard a test pins is
mutated in the code under test per step 7.

A fix the user calls a hotfix takes the hotfix form. This session builds it
with no builder agent, its plan a few lines of the change's `README.md` in place
of `spec.md` and `plan.md`, and its fixes share one branch and one pull request
whatever their areas, overriding the one pull request per area of *Spec and
plan*. Steps 1, 2, 4, 5, 7, 11 and 12 run as written, every guard mutated, and
step 6 without its fresh agent. One fresh agent then reads the whole diff,
returning findings and editing nothing: it stands for step 6's newcomer read,
step 8's passes, step 9's cleanup, step 10's round and the `/simplify` run of
*Editing this corpus* in `skills/authoring.md`, and it is the closing pass. Each finding
this session confirms is applied with its guard mutated, and the fix is
presented once they are. Permission changes still take the review required
by *Editing this corpus* in `skills/authoring.md`. A hotfix goes up and
merges while its switches are on: `fix quick` lands it only after step 10's round, which its conditions read. A step this
form folds runs in full when the user asks for it.

Steps 1 to 3 run in this session, on its model, which the `plan` task in the
consumer's `models.json` names first: the plan settles the fix's
shape, where its guard sits and every limit it claims, written as the bounds
step 8 attacks. Before dispatch, write the model that builds the code and why
on a `Builder:` line, in `plan.md` or, where none is written, at the head of
the brief. The build model is the first profile of the `build` task in the
consumer's `models.json`, where one is set and the consumer's rules let a subagent
take it, and the session's own model otherwise. The session's own model builds a fix whose
planned code the build model could not settle in one reading: a mechanism new
to the code, two mechanisms that interact, or a change whose effect a reader of
the planned diff could not state, with the build model as the reader, named
here by this session. Any other fix goes
to the build model. Then dispatch steps 4 to 7 to one builder agent on that
model, given `plan.md` or the brief, this file's path and the project's
`AGENTS.md`, and keep only its report: the diff stat, the class
evidence, each test with the guard it pins and the mutation that turned it
red, the items step 5 fixed instead of leaving under `## Not fixed` and those
it left, and the open calls. The builder settles no call the plan leaves
open, a step 5 item the plan does not name included: it returns each as an
open call, and this session decides. Where the builder cannot start an agent of its own, the fresh
agent of step 6 starts from here: the builder returns after its own newcomer
read with its diff stat, this session hands that agent the diff, judges each
line the agent returns against the code, and sends the ones that hold to the
builder, which, continued by message rather than started again, rewrites them
and runs step 7. Step 8 runs here; the builder, continued the same way, applies
each finding this session confirmed. A step whose
check is refuted twice moves one profile up the `build` task's list, and past
its end waits for the user on an `Upgrade:` line, per `skills/models.md`. A fix run in the session's
own thread makes every later call in that thread re-read its test output and
file reads.

1. **Check that nothing already covers the problem**, before the branch exists,
   and again before the pull request opens and before acting on `ready`.
   Search the target repo's open and merged pull requests and its issues for the
   symbol the finding names and for the behaviour the fix changes, then the
   review corpus on disk and the upstream the repo forks. A duplicate found
   after the diff is a diff thrown away; one found at the later searches goes to
   the user, linked, before the pull request opens or goes ready.

   Among what the search before opening finds, each of the user's own open
   pull requests on the same repository that fixes the same defect on another
   code path, the same unbounded work reached through a second caller for
   one, is named by number in the new body's `## Not fixed` bullet for that
   path.

   In the turn the new pull request opens, each of those gets a bullet naming
   the new one and the path it fixes, under its `## Not fixed` or the heading
   it uses for what the fix leaves standing: `./scripts/pr-body-apply --pull
   <file>`, the edit, then `./scripts/pr-body-apply <file>`, the file being
   the `pr-body.md` whose `Target:` line is that pull request's URL, else a
   scratch file holding that line and a `## Body` line, then a newline.
   ```bash
   grep -rlx 'Target: <url>' projects --include=pr-body.md
   ```
2. **Understand.** `gh issue view <n> -R <repo>`, then read the code it names
   and run the repro it carries. Before editing, `git grep` the callers of the
   function the issue names, or every page stating the fact a docs change
   corrects: one guard where the callers all route through covers the siblings,
   and a term corrected only on the pages that argued for it survives on the
   page a reader reaches from search. A fix that changes what a shared surface
   receives, a listener on the document, a store, a setting, maps every other
   consumer of that surface the same way: a key listener moved to the capture
   phase reaches every control's keys, not only the control the issue names.
   Then list the tests that reach the code the fix will touch, one `git grep -l
   -e <symbol> -e <symbol> -- <the project's test paths>` over the functions
   the issue names and the callers the grep above found. Add no test-first
   ritual; a fix that needs a regression test gets one that fails without it,
   per the plan.
3. **Plan**, per *Spec and plan* above.
4. **Worktree**, never the checkout:
   ```bash
   git -C <checkout> fetch <canonical-remote> <default-branch>
   git -C <checkout> worktree add "$PWD/.worktrees/<repo>-fix-<id>" <canonical-remote>/<default-branch>
   git -C .worktrees/<repo>-fix-<id> checkout -b <branch>
   ```
   `<id>` is the issue number where one exists, a short slug otherwise. Run it
   from the workspace root, and keep the path absolute: `-C` resolves a
   relative one inside the checkout. Then run the tests step 2 listed, in the
   worktree, and note which fail before any edit. Before the first edit, run
   `./scripts/snapshot <worktree>`: its sha is the fix's base for step 10.
5. **Weigh each finding before building it.** Name what implementing one costs
   in files and what it buys in cases a user hits: a suggestion covering a
   transition nobody has been through yet goes to the pull request body's
   `## Not fixed` section, never to a second issue. A finding whose absence
   makes the feature not work is never in this class.

   Whenever an item would go to `## Not fixed` before the pull request opens,
   here, in steps 8 to 10 or while the first body is written, a sibling with
   the same defect, a limit of the fix or a cost it leaves, fix it on this
   branch where the fix adds no new type, option, field or dependency, sits in
   the area the title names, keeps the pull request's class label, and no
   other open pull request covers that path, step 1's search run on the
   sibling's own symbol. On an open pull request it runs only where the user
   asks for that item or a round of the loop in `skills/review/own-pr.md`
   finds it. A fix added after step 7 reopens steps 7 and 8. For
   that item this overrides the sentence above on transitions nobody has met, the smallest-diff sizing under *Spec and plan*,
   step 8's sentence sending out-of-scope code to its own branch, and any delta
   sending a follow-up to an issue draft. What needs new machinery or a design
   call stays a `## Not fixed` bullet, except where the loop of
   `skills/review/own-pr.md` applies it. The tell is a `## Not fixed` bullet
   whose fix is a few lines in a file the pull request already changes.
6. **Implement** inside the worktree. A defect met on the way is fixed in the
   same worktree and named in the body. Comments follow `skills/writing-style.md`,
   and a comment stating what the code does is a claim, run before it is written.
   An existing test's expectation changes only as a named open call in the
   plan, written where none exists yet, with the line and what the issue says
   against it, never to turn a job green: the issue outranks the tests. The
   review loop of `skills/review/own-pr.md` changes one that a behaviour change
   it applies requires, on that change's `Decided:` line. A
   rename or a moved fixture carrying the same expectation is no call.
   Before step 7, and over every line a later step adds, read the change as a
   newcomer who knows the codebase's vocabulary and nothing of the change, and
   rewrite each line where they cannot tell what it does from the code and its
   comments alone. The lines a rewrite adds are lines the fix needs under the
   Principle *Build what the task asks for* of `skills/core.md`. Once per fix,
   before step 7, hand a fresh agent the diff, the worktree path and this
   file's path, and nothing of the body, the plan or the chat, for the same
   read, told to return lines and edit nothing, since the author no longer
   sees the change's jargon; rewrite each line it returns once its claim holds
   against the code.
   - A block of statements the change adds inside a function it did not
     write, where the newcomer read loses that function's own flow across it,
     moves into a function beside it whose name says what the block does,
     called from the site, wherever the move changes nothing but the site. A
     block no name describes, or one the move would change, stays.
   - A function the change adds and calls directly, whose name does not say
     what calling it does, so a reader of the call site opens the body to
     learn it, is renamed until it says, or inlined where no name would.
   - A name the change adds is whole words, `paramTypes` rather than `pts`,
     unless the short form is the codebase's convention for that thing, as a
     method receiver or Go's `err` and `ctx` are.
7. **Run the CI locally.** While iterating, after each edit run only the test
   files and linters that cover the files it touched, step 2's list first,
   and leave the whole suite to CI, read from the pull request's checks,
   unless the project's `AGENTS.md` runs it locally. Reproduce every job the
   diff touches, loop until green before pushing, the formatter and the
   auto-fixer included: that job fails on their diff whatever the linter
   itself found. Take the command from
   the workflow file, never the Makefile or README, read what each script runs,
   and match it exactly, the job's environment variables included: a `check`
   target may be formatting only, and a local container's env file may set what
   the job leaves at its default. Report a job
   that cannot run locally as not run, never as passing, naming the missing
   dependency and the closest real substitute. Before a job goes green by a
   skip, an allow-list entry or a loosened threshold, settle what the flagged
   value should be from its source, a DNS lookup, the deployment's
   config for a host, or the same line on the canonical remote's other
   branches, and correct the value where it is wrong: the skip ships only
   where the value is right and the check errs. A check whose reach the diff
   changes, a linter now walking new files or a suppression that moved, is
   proved by breaking what it covers, watching it fire, and restoring it. For a
   behaviour-preserving refactor of a pure function, ship an equivalence proof
   over a large input set. Run every mutation, this step's or step 8's, in a
   copy of the working tree, untracked files included,
   `rsync -a --exclude .git ./ <scratch>/mut/`, never in the tree itself. A
   mutation weakens the guard rather than deleting it, a bound off by one or a
   check on the wrong length, and lands at the call site as well as in the
   helper. A cap takes a second mutation at several times its value, and the
   test asserts the cap's own figure or what it produces: two inputs past the
   cap compared to each other match at any cap below them. One mutation per
   guard reproduces the defect class the fix closes, a truncation, an alias, a
   copy nothing reads, and the test meets it with an input the right code
   accepts: an input every version refuses, all-zero bytes for one, reddens no
   mutation. A guard choosing between two behaviours is mutated toward each.
   Each test the diff adds names the guard it pins and goes red under a
   mutation of that guard on every one of several runs; one that stays green
   because another guard, an earlier refusal, the garbage collector or a
   timeout gives the same outcome is rewritten until it does, or dropped. A
   test of a refusal asserts the guard's own error, never only that one
   occurred. A later pass mutates only the guards its own fix changed.
   Once green, run the issue's own repro from step 2 again, the way its
   reporter hit it.
8. **Loop over the whole diff, green, until a pass returns no Critical or
   Warning, or only ones on lines the pass before it changed.** Read it as a
   reviewer who did not write it, with the checks of
   `skills/review-finder/verify.md` and the bands of
   `skills/review-judge/calibration.md`. The first pass opens one topic per
   bound the body names and per guard or premise the plan leans on, and runs
   each, never argues it, on every axis that reaches it: summed over a batch, a
   loop or a value shared at many places; many identities from one host; two
   callers at once; state that never expires; every return and call shape that
   reaches the guard; the largest input the deployed configuration admits, its
   configured limit or size cap, never one workload's figure; each setting the
   guard reads, at every value a deployment sets, from the deployment configs
   the project's `AGENTS.md` names, never its code default alone. An axis it
   cannot run goes to the plan as an open call with its measured cost, except the
   deployed limit, which runs or has its growth curve run per *Every check* in
   `skills/review-finder/verify.md`. A fix that caps, charges, adds work per call or per byte,
   or changes who waits on a lock times itself against its merge base with the
   canonical branch: time and allocations per operation, and wall time under
   the load it targets, at a small and a typical size, at the deployed limit or
   its growth curve, and at the shape that costs most per byte, many minimal
   items or content colliding in a hash or substring search, each a benchmark
   run several times per side and compared statistically, `benchstat` in Go. A
   rise is fixed, or, where only the user can weigh it against what the fix
   buys, becomes a numbered open call carrying its numbers. Apply
   each, re-run the checks, read again. The
   first pass reads in this session; every later pass, one step 10's round reopens
   included, runs in a fresh agent given only the user's own words for the
   change, the diff and this file's path, told to return findings and edit
   nothing. A later pass carrying the plan's bounds runs as a critical pass,
   its bounds grouped per *The critical pass* in
   `skills/review/critical-pass.md`. Another model family the consumer's
   config names runs a twin of each finder over a bundle and judges each hot
   batch, and each batch of a critical pass, a second time on setup's
   `--second-judge`, under `run-local.mjs`, per *Sizing* and
   *Judging* in `skills/review.md`. This
   session judges every finding a pass returns before anything is applied,
   refuting what the code contradicts, and the builder applies only what it
   confirmed, each fix landing with a test that turns from red to green.
   Each pass starts by snapshotting the worktree, `./scripts/snapshot
   <worktree>`, whose sha is that pass's head. `round stop <list> --repo
   <worktree> --prev <the pass before's head> --head <this pass's head>`
   settles the stop, the list one `<Band> <file:line>` line per Critical and
   Warning the pass returned, or a round's `claims.md`; it exits 0 to stop,
   and counts every commit between the two heads as the fix.
   `<first rebased fix commit>^` stands in for the pass before's head after a
   rebase. Apply the closing pass's findings too; it runs unasked and gates
   the handover. Step 10's round is the closing pass, and no fresh-agent pass
   runs before it: both read the same diff, and a finding the round returns
   reopens this step anyway.
   A commit landing after the closing pass, a check moved or a line added,
   reopens this step and step 7's mutations for every guard it touches, and
   every review count the body states is measured again, never carried over.
   Never hand a finding back as a suggestion, and never park one as an open
   question to keep the report tidy. A Warning on code the diff neither
   changes, sweeps the class of, freezes nor makes reachable, per *Older
   defects* in `skills/review-judge/calibration.md`, is out of scope: it becomes its own change on its own
   branch, per *Spec and plan*, rather than the issue draft a review sends it
   to, is named in the handover, and reopens nothing here. Every other Warning
   reopens this step.
   What survives unapplied needs a decision only the user can make, and each is
   named as a decision rather than a leftover. A measurement
   that moves a claim, or a change that makes one false, a line `plan.md`
   quotes from an earlier design or decision record included, is swept over
   the whole artifact by the claim's own words, every restatement included,
   with `git grep` on its key words over every tracked file and no pathspec,
   the command and its hits written into `plan.md`. Each line the diff adds is
   read against the lead of the section it sits under, since the loop reads
   only the diff.
9. **Simplify once per fix before step 10.** Reuse that pass for an unchanged
   diff at push, ready and merge unless the user requests another pass.
   Use `git add -N` on each new file in the change before saving the patch
   or checking coverage. Run `/simplify` with the worktree's absolute path over
   the whole branch's diff: reuse, fewer lines for the same behaviour, a value
   computed once. A hunk that undoes a step 6 rewrite is reverted, whichever
   finding made it. A subagent running the fix calls `/simplify` itself and
   follows it in its own thread: reviewer agents it launches in the background
   are cut off when it hands back, before any of them reports. Save
   `git diff HEAD --binary > <scratch>/pre-simplify.patch` and
   `git status --porcelain > <scratch>/pre-simplify.status` before the pass,
   read every hunk and new file after it, and revert one no applied finding
   names, a probe the pass's agents left behind. Every test the branch adds, a
   golden and a fixture included and whoever asked for it, stays only where a
   mutation of the code it covers turns it red, run per step 7; drop the rest.
   Apply what holds, re-run the checks, and report the behaviour unchanged only
   from the suite and the issue's repro run after the pass, never from a read
   of the diff. Keep the agreed design. Before applying a suggestion that
   changes it, ask under Invariant 16 of `skills/core.md`. Step 10 reads the
   resulting diff. Only a finding there reopens step 8 for this cleanup.
10. **After the simplify pass, run a `review wide` round over the fix's own
    diff, unasked, never over the branch's or the feature's.** The base
    worktree sits at step 4's snapshot and the head at `./scripts/snapshot
    <worktree>` taken now, each by `git -C <worktree> worktree add --detach
    <path> <sha>`; then `./scripts/review-setup.sh <head> <base> ... --preset
    wide` and the run of *Launch* in `skills/review.md`, in Own PR mode per
    `skills/review/own-pr.md`, whose author check is the branch itself where no
    pull request exists yet. A finding reopens step 8. On `push review` the round
    reads the whole branch diff instead, at the `wide` or `critical` preset,
    before the push; `push` with no argument runs no further round. A review round's fixes take
    the loop of `skills/review/own-pr.md` instead, whose rounds
    already read the fixes alone. Its verdict goes on a `Verdict: <verdict> at
    <snapshot sha>` line of the change's `README.md`, beside a `Worktree:` line
    naming the worktree it read.
11. **Report** the changed files and what each change does. Before the
    report, run `./scripts/dropped-findings.py --worktree <worktree> <each
    round's claims.md> <plan.md>`; on exit 1, apply each `claims.md` row it
    prints or cite its `file:line` in a numbered open call, and where it
    prints a `plan.md` line, verify which cleanup ran. Record a fresh
    agent's cleanup with its report and the diff it covered. Only claim
    `/simplify` for an actual invocation. If no valid pass covers the
    change, run step 9 once. Recheck the report. Exit 2 for want of a
    session id, a harness that sets none, leaves the pass unchecked: name it so
    in the report.
12. **Keep the worktree.** It carries review feedback, rebases and follow-up
    work until the pull request merges.

## Presenting the change

A fix is presented once every item in its own `plan.md` is done and verified,
or once the loop above closes where there is no plan.
An item that stayed undone is named, with the decision it needs. The reply
proposing a pull request carries
`https://github.com/<upstream>/compare/<base>...<fork-owner>:<repo>:<branch>`
as a hyperlink, with the file and line counts in the sentence.

The pull request opens on upstream, as a draft on a repo the user
does not own, which `./scripts/post-fix.sh` passes, and ready on their own
repos; the user marks a draft ready after revising it. A fork pull request
opens only when the user asks for one, and closes when the upstream one opens,
unasked and with no comment on it.

Before proposing to close a pull request another one replaces, diff each
closed head against the replacement, `git diff <replacement head> <closed head> --stat`
then the hunks, and name in the reply proposing the close every user-visible
feature the replacement drops: each is carried over, or named as dropped.

Open them through `ws-issue <change dir>` and `ws-pr <change dir>`, which
run `./scripts/post-fix.sh`: it reads `issue.md` and `pr-body.md`, creates what is missing, links the pull
request to the issue, and writes both URLs into the drafts' `Target:` lines. A
`Target:` holding a real URL counts as open, so a re-run finishes a partial
failure. Use `--dry-run` when anything about the drafts is uncertain, and
commit the updated drafts after. Nothing else goes up with it: the pull request
carries its body and the author's inline notes per `skills/review-comment.md`,
nothing more.

Before any claim about an open pull request's body, code or threads, run
`./scripts/pr-state <change dir>`: it prints the pull request's head, the fork
branch's tip, the local tree's HEAD and the sha the body names, and exits 1
where they differ. A claim then reads the body, the diff and the threads at
the pushed sha and says so.

After a push to an open pull request the user authored, move their inline
notes to the new head in the command after that push:
`./scripts/renote <owner/repo> <pr> --worktree <path>` reposts each on the
lines it described and deletes the outdated copy, keeping one that carries a
reply; a note it names as waiting goes up on a re-run with `--at`, and
`--body` where the push renamed what it names. Move the code links of the
overview in the turn of the push, `./scripts/repin-links.py <file> <worktree> <old head> <new head>`, per
`skills/review/overview.md`: it carries the diff links and the blob
links, and each range it names is read and set by hand before the overview goes
up; the body's links name no commit, per *Links* in `skills/pr-body.md`. Then
read what the bots posted before the turn ends:
`gh api repos/<owner>/<repo>/pulls/<n>/comments` for the inline
ones, `gh api repos/<owner>/<repo>/issues/<n>/comments --jq '.[] | select(.user.type == "Bot")'`
for the ones a quality gate posts on the conversation, each finding it links
followed, and `gh pr checks <n>`. Report what landed, or that nothing has
yet. A review bot answers a push within minutes, so a turn that stops at the
push leaves the user to find the findings. Replying to a bot's finding is the
project's own rule, in `projects/<repo>/AGENTS.md`.
