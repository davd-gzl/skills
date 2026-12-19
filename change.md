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
contribution. Where a convention is missing, `./scripts/measure-repo.sh
<checkout> <remote>/<branch> <owner>/<repo>` prints the merge style, the commit
body width and length, the commit granularity and the changelog placement;
write each answer into that file with the command, per `skills/authoring.md`.

Prose follows `skills/writing-style.md`.

## The change directory

`projects/<repo>/changes/<slug>/` holds the work; the findings it acts on stay
in `projects/<repo>/reviews/<slug>/<n>-<sha>/`. Link each tree to the other and
never repeat what the other states. The kind of change goes in its
`README.md`, never in the path.

- `README.md`: the single entry point: what is broken, what the fix does,
  status, the create-PR link, and a link to every other artifact.
- `spec.md` and `plan.md`, below.
- `pr-body.md`, per `skills/pr-body.md`.
- `overview.md`, per `skills/review/overview.md`.
- `issue.md`, only where no upstream issue covers the problem, per
  `skills/issue.md`, linked from `README.md`.
- `checkout/`: a submodule pinned to the branch,
  `git submodule add -b <branch> <fork-url> projects/<repo>/changes/<slug>/checkout`,
  required whenever the fix is presented. The worktree stays scratch, out of
  version control, and the project's own checkout stays on its default branch.

## Spec and plan

Written before any fix code, split by audience per
[spec-kit](https://github.com/github/spec-kit):

- `spec.md` is what and why: the problem, the scenarios, the numbered
  requirements, the acceptance criteria, what is out of scope. No technology is
  named in it. Write one for every change.
- `plan.md` is how: root cause, approach, the files, how it is tested, a
  `## Paths walked` section, and an Iterations section naming every round and
  what it caught. Write one where the fix has a second defensible shape, a call
  for a human, or a diff nobody reads in one sitting; a fix with one shape and
  no call goes straight to the body.

`## Paths walked` names every path reaching each absolute the title, body or diff
states, a cap, a never, an at most, with the run showing it holds or the
`## Not fixed` bullet naming it, checked by `./scripts/absolutes-check.py`.
An exemption the walk finds narrows the sentence in the same commit, in every
doc and comment that states it.

`plan.md` also lists what is in scope, one row per finding; what is out, with
the decision each needs; and one row per CI job with its command and result.

Put a guard where the value it guards enters the system, never on each reader,
unless `plan.md` shows by a command that the entry point cannot hold it.

Size the first pull request to the smallest diff that closes the ask.

When one ask produces fixes in several areas, open one pull request per area,
each on its own branch from the default branch. Branches touching the same
lines stack, the later based on the earlier and saying so in its body; once
the earlier merges, the later's base moves to the default branch. Before
each push, read `git diff --stat <base>...HEAD` against the title: a file
outside its area moves to that area's branch. Work asked for on an open pull
request lands on its branch.

Before replying to a reviewer, or reporting their comments as handled, read
every review body, thread and comment on the pull request, uncut, and list
each point with one disposition: applied at a sha, a numbered open call, or a
separate change the user agreed to. A point marked report-only, out of scope
or left out goes back to the user as a question, never into the report as
handled. An agent drafting the reply gets that whole list, never one finding.
Tell a reviewer their
review is handled only once every point reads applied.

### Numbered open calls

An open call is a decision a human could reasonably make differently. List
every one. The human meets each call three times:

1. `spec.md` and `plan.md` open with `## Decisions for a human`, right after
   the summary: one line naming the head it describes, how many calls are
   open, and what is settled, then one `###` section per open call. The heading
   is the action, numbered `S1` upward in the spec and `P1` upward in the plan
   so "P3 other way" is a complete instruction. Under it, three short
   paragraphs: `Now:` what the code does, what the project or its upstream
   does in the same case, and what it costs; `Other way:` and what that costs;
   `Pick:` the author's choice, in numbers. A settled call leaves its section
   for the opening line.
2. Where the call takes effect, a one-line blockquote names it and links back
   to its section.
3. The change `README.md` gathers every call from both documents under
   `## Waiting on a human`, naming the one or two to weigh first.

Before a `Pick:` keeps code a finding flagged, run the premise it rests on
against the input the finding named, and quote the run under `Now:`. A premise
the run disproves turns the call into a fix.

In the handover reply, repeat the first call in full and link the rest.

## Setup

Read `git -C <checkout> remote -v` untruncated. The push target is the user's
fork, and no other remote is ever pushed to. Create it when missing:

```bash
gh repo fork <owner>/<repo> --clone=false --default-branch-only
git -C <checkout> remote add fork https://github.com/<login>/<repo>.git
```

## Fix

A docs or test-only change runs every step below like a fix: a page's claims
and examples meet the claims angle, step 10's round runs with `+claims`, and
each guard a test pins is mutated per step 7.

A fix the user calls a hotfix runs short: no builder agent, a few lines of the
change's `README.md` for a plan, one branch and pull request whatever its
areas, step 6 without its fresh agent, and one fresh agent reading the whole
diff in place of steps 8 to 10, its read covering step 9's cleanup; `fix
quick` lands it only after step 10's round, which its conditions read. Each
finding of that fresh agent this session confirms is applied with its guard
mutated, and the hotfix is presented once they are.

Steps 1 to 3 run in this session, on its model: the plan settles the fix's
shape, where its guard sits and the limits it claims. Steps 4 to 7 go to one
builder agent on the first profile of the `build` task in the consumer's
`models.json`, per `skills/models.md`, or on the session's model where none is
set or the fix needs a mechanism new to the code; name it and why on a
`Builder:` line in `plan.md`, or at the head of the brief where none is
written. Give it `plan.md` where written, this file's path and the
project's `AGENTS.md`, and keep only its report: the diff stat, each test with
the guard it pins and the mutation that turned it red, and the open calls,
which this session decides. The builder applies only the step 8 findings this
session confirmed.

1. **Check that nothing already covers the problem**, before the branch exists,
   and again before the pull request opens and before marking it ready.
   Search the target repo's open and merged pull requests and its issues for
   the symbol the finding names and the behaviour the fix changes, then the
   review corpus on disk and the upstream the repo forks. A duplicate found
   later goes to the user, linked, before the pull request opens or goes
   ready. The user's open pull requests fixing the same defect on another path
   and the new one name each other under `## Not fixed`, edited through
   `./scripts/pr-body-apply`.
2. **Understand.** `gh issue view <n> -R <repo>`, then read the code it names
   and run the repro it carries. Before editing, `git grep` the callers of the
   function the issue names, or every page stating the fact a docs change
   corrects: one guard where the callers all route through covers the
   siblings. A fix that changes what a shared surface receives, a document
   listener, a store, a setting, maps every other consumer of that surface.
   Then list the tests that reach the code the fix will touch, `git grep -l -e
   <symbol> -- <the project's test paths>` over the functions and callers
   found. A fix that needs a regression test gets one that fails without it.
3. **Plan**, per *Spec and plan* above.
4. **Worktree**, never the checkout:
   ```bash
   git -C <checkout> fetch <canonical-remote> <default-branch>
   git -C <checkout> worktree add "$PWD/.worktrees/<repo>-fix-<id>" <canonical-remote>/<default-branch>
   git -C .worktrees/<repo>-fix-<id> checkout -b <branch>
   ```
   `<id>` is the issue number where one exists, a short slug otherwise. Run it
   from the workspace root with the path absolute: `-C` resolves a relative one
   inside the checkout. Run the tests step 2 listed and note which fail before
   any edit. Before the first edit, run `./scripts/snapshot <worktree>`: its
   sha is the fix's base for step 10.
5. **Weigh each finding before building it.** Name what it costs in files and
   what it buys in cases a user hits. A suggestion covering a case nobody has
   hit goes to the body's `## Not fixed`, never to a second issue; a finding
   whose absence makes the feature not work is never in this class. But an
   item headed for `## Not fixed` before the pull request opens, a sibling
   with the same defect, a limit or cost of the fix, is fixed on this branch
   where that adds no new type, option, field or dependency, stays in the
   title's area, and no other open pull request covers it. On an open pull
   request this runs only where the user asks or a round of
   `skills/review/own-pr.md` finds it. A fix added after step 7 reopens steps
   7 and 8. What needs new machinery or a design call stays a `## Not fixed`
   bullet.
6. **Implement** inside the worktree. A defect met on the way is fixed in the
   same worktree and named in the body. Comments follow
   `skills/writing-style.md`; a comment stating what the code does is a claim,
   run before it is written. An existing test's expectation changes only as a
   named open call in the plan, never to turn a job green: the issue outranks
   the tests. A rename or moved fixture with the same expectation is no call.
   Before step 7, read the change as a newcomer who knows the codebase and
   nothing of the change, and rewrite each line whose purpose the code and its
   comments do not show. Once per fix, hand a fresh agent the diff, the
   worktree path and this file's path, nothing else, for the same read, told
   to return lines and edit nothing; rewrite each line it returns once its
   claim holds against the code.
   - A block the change adds inside a function it did not write, where the
     newcomer loses that function's flow, moves into a named function beside
     it where the move changes nothing else.
   - A function the change adds whose name does not say what calling it does
     is renamed until it does, or inlined.
   - Names are whole words, `paramTypes` rather than `pts`, unless the short
     form is the codebase's convention.
7. **Run the CI locally.** While iterating, run only the tests and linters
   covering the files each edit touched, step 2's list first. Before pushing,
   reproduce every job the diff touches until green, the formatter and
   auto-fixer included. Take the command from the workflow file, never the
   Makefile or README, and match it exactly, the job's environment variables
   included. Report a job that cannot run locally as not run. Before a job
   goes green by a skip, an allow-list entry or a loosened threshold, check the flagged value at its
   source and correct it where it is wrong.

   Mutate every guard the fix adds, in a copy of the tree, `rsync -a
   --exclude .git ./ <scratch>/mut/`. A mutation weakens the guard rather than
   deleting it, a bound off by one, and a guard choosing between two
   behaviours is mutated toward each. Each test the diff adds names the guard
   it pins and goes red under its mutation on every run; one that stays green
   is rewritten or dropped. A later pass mutates only the guards its own fix
   changed. A check whose reach the diff changes, a linter now walking new
   files or a suppression that moved, is proved by breaking what it covers,
   watching it fire, and restoring it. For a behaviour-preserving refactor of
   a pure function, ship an equivalence proof over a large input set. Once
   green, run the issue's repro from step 2 again.
8. **Loop over the whole diff until a pass returns no Critical or Warning, or
   only ones on lines the pass before it changed.** Read it as a reviewer who
   did not write it, with the checks of `skills/review-finder/verify.md` and
   the bands of `skills/review-judge/calibration.md`. The first pass runs each
   bound the body names and each guard the plan leans on, on every axis that
   reaches it: summed over a loop, two callers at once, state that never
   expires, the largest input the deployed configuration admits, each setting
   at every value a deployment sets. An axis it cannot run goes to the plan as
   an open call with its measured cost, except the deployed limit, which runs
   or has its growth curve run. A fix that caps, charges or adds work or lock waits per call is
   benchmarked against its merge base; a rise is fixed or becomes an open call
   carrying its numbers.

   The first pass starts once step 7's tests pass, in the background while
   the body is drafted; every later pass reads only the diff of the fixes the
   pass before it applied. Each runs in a fresh
   agent given only the user's words for the change, that diff and this file's
   path, told to return findings and edit nothing, as a critical pass per
   `skills/review/critical-pass.md` where it carries the plan's bounds, judged
   a second time by another model family on setup's `--second-judge` where the
   consumer's config names one. This
   session judges every finding, and only confirmed ones are applied, each
   with a test that turns from red to green. Each pass starts with
   `./scripts/snapshot <worktree>`, its head, and `./scripts/round stop <list>
   --repo <worktree> --prev <the pass before's head> --head <this pass's
   head>` settles the stop. Step 10's round is the closing pass. The loop runs
   once per change, before its first push; a later push reopens it only on
   `push review`.

   Never park a finding as a suggestion. A Warning on code the diff neither
   changes nor makes reachable, per *Older defects* in
   `skills/review-judge/calibration.md`, becomes its own change, named in the
   handover. What survives unapplied is named as a decision for the user. A
   measurement that moves a claim, or a change that makes one false, is swept
   with `git grep` on its key words over every tracked file, the command and
   its hits written into `plan.md`.
9. **Simplify once per fix before step 10**, reused for an unchanged diff
   unless the user asks again. `git add -N` each new file, save `git diff HEAD
   --binary > <scratch>/pre-simplify.patch` and `git status --porcelain >
   <scratch>/pre-simplify.status`, then run `/simplify` with the worktree's
   absolute path over the whole branch's diff. Read every hunk and new file
   after; revert one that undoes a step 6 rewrite or that no applied finding
   names. A test the branch adds stays only where a mutation of the code it
   covers turns it red. Report the behaviour unchanged only from the suite and
   the repro run after the pass. Ask under Invariant 16 of `skills/core.md`
   before applying a change to the agreed design.
10. **Run a `review wide` round over the fix's own diff, unasked.** The base
    worktree sits at step 4's snapshot and the head at a `./scripts/snapshot
    <worktree>` taken now, each by `git -C <worktree> worktree add --detach
    <path> <sha>`; then `./scripts/review-setup.sh <head> <base> ... --preset
    wide` and *Launch* in `skills/review.md`, in Own PR mode per
    `skills/review/own-pr.md`. A finding reopens step 8. On `/ws:push review`
    the round reads the whole branch diff instead, before the push. A review
    round's own fixes take the loop of `skills/review/own-pr.md` instead. Its
    verdict goes on a `Verdict: <verdict> at <snapshot sha>` line of the
    change's `README.md`, beside a `Worktree:` line naming the worktree it
    read.
11. **Report** the changed files and what each change does. First run
    `./scripts/dropped-findings.py --worktree <worktree> <each round's
    claims.md> <plan.md>`; on exit 1 apply each row it prints or cite it in a
    numbered open call. Claim `/simplify` only for an actual run; with none
    covering the change, run step 9 once. Exit 2, no session id, leaves the
    pass unchecked: say so.
12. **Keep the worktree.** It carries review feedback, rebases and follow-up
    work until the pull request merges.

## Presenting the change

A fix is presented once every item in its `plan.md` is done and verified, or
once the loop above closes where there is no plan. An item left undone is
named with the decision it needs. The reply carries
`https://github.com/<upstream>/compare/<base>...<fork-owner>:<repo>:<branch>`
as a hyperlink, with the file and line counts in the sentence.

The pull request opens on upstream, as a draft on a repo the user does not
own and ready on their own; the user marks a draft ready. A fork pull request
opens only when the user asks, and closes when the upstream one opens.

Open them through `ws-issue <change dir>` and `ws-pr <change dir>`. They
run `./scripts/post-fix.sh`, which
reads `issue.md` and `pr-body.md`, creates what is missing, links the pull
request to the issue, and writes both URLs into the drafts' `Target:` lines; a
re-run finishes a partial failure. The pull request carries its body and the
author's inline notes per `skills/review-comment.md`, nothing more.

Before proposing to close a pull request another replaces, diff the two heads
and name every user-visible feature the replacement drops.

Before any claim about an open pull request, run `./scripts/pr-state <change
dir>`: it prints the pull request's head, the fork branch's tip, the local
HEAD and the sha the body names, and exits 1 where they differ. A claim then
reads the body, the diff and the threads at the pushed sha and says so.

After a push to an open pull request the user authored, their inline notes
move to the new head on the `/ws:post` after that push, `./scripts/renote
<owner/repo> <pr> --worktree <path>`. In the next command run
`./scripts/repin-links.py <file> <worktree> <old head> <new head>` for the
overview's code links, per
`skills/review/overview.md`. Before the turn ends, read what the bots posted,
`gh api repos/<owner>/<repo>/pulls/<n>/comments`, `gh api
repos/<owner>/<repo>/issues/<n>/comments --jq '.[] | select(.user.type ==
"Bot")'` for a quality gate's findings, each finding it links followed, and
`gh pr checks <n>`, and report what landed, or that nothing has yet.
Replying to a bot follows `projects/<repo>/AGENTS.md`.
