---
name: review/target
description: Reading one review target: fetching and syncing it, gating a re-review, reproducing its failures, reviewing the diff and writing its tests. Read by the parent at steps 1 to 3 of skills/review.md and by the finders and the judges.
---

# Reading a review target

Sections, and the moment each is read: *Fetch & understand*, the parent at
step 1 of `skills/review.md`; *Re-review rounds*, a prior round exists;
*Reproduce the failure*, the parent at step 3 and every verifier; *Review the
diff*, the finders and the reflector; *Write tests for test-shaped findings*,
the finders and the judges.

## Fetch & understand

What the parent prepares, each one line, each a value the runner takes:

- the checkout synced, per *Sync a checkout* in `skills/git.md`: `git remote -v`, fetch every remote, compare `git rev-list --left-right --count HEAD...<remote>/<branch>`; the canonical remote is often `upstream`;
- the head and merge-base worktrees, per the worktree rules below;
- the blanked head, the diff and its blanked twin, the risk table, pasted in the launch reply, the bundles, the toolchain line, `args.free_mb` and each stage's config, all from `./scripts/review-setup.sh` per *Launch* in `skills/review.md`; a launch by hand runs the steps in that script's source;
- the overview agent, dispatched the moment the head worktree exists, one agent per *Overview* in `skills/review/overview.md`, so `overview.md` is committed, pushed and linked in the reply that launches the run; the workflow then gets `overview_exists`.

Reading the target:

- **Review from a worktree, never from the checkout itself.** `git worktree add <scratch>/<repo>-review-<target> <canonical-remote>/<default-branch>`, check the target out inside it, and run every command of the review there.
- **A worktree that already exists is reused, never cleaned.** `worktree add` fails on an existing path: re-run only the checkout. Never stash, clean or revert its uncommitted edits, which may be another session's; report them and work around them.
- For a PR: `gh pr view <number> -R <repo> --json title,body,author,baseRefName,headRefName,files,additions,deletions,commits` and `gh pr diff <number> -R <repo>`.
- Read the description, linked issues, all comments via `gh api repos/<repo>/issues/<number>/comments`, and all review comments via `gh api repos/<repo>/pulls/<number>/comments`. Note unresolved threads. Paginate every list call with `gh api --paginate`: truncation at 30 items is silent.
- Read past reviews first, wherever they were filed, and focus on what changed since the last reviewed commit.
- Before the first finder, search the repository's pull requests, open, closed and merged, for another one touching the same files or fixing the same defect: `gh pr list -R <repo> --state all --limit 300 --json number,state,title,files --jq '.[]|select(.number != <n> and any(.files[].path; test("<changed path regex>")))|"\(.number) \(.state) \(.title)"'`, then `gh search prs --repo <repo> <symbol the change fixes>`. One fixing the same defect makes the target a duplicate: the verdict opens by linking it. One fixing a neighbouring defect in the same lines goes in the overview, saying what each closes and which hunks the second to merge rebases over.
- Read `projects/<repo>/CONTEXT.md` before the target and take the round's pace from it, which outranks the plan's projection: a launch weeks away means a lower finder cap and more targets, a quiet stretch the full cap and the `deep` word. An author's stated wants shape the draft, and a finding class they asked not to receive ships `SKIP`.
- Read every changed file in full, and map callers, dependents and siblings. A guard the diff rewrites, a nil check, a panic, an early return, is mapped at the merge base before its replacement is read: what the rewrite changes is what each of those callers now gets.
- **A finding the description already names is one sentence at most, and often none.** What is left to say is the consequence the author may not have pictured, and a clip says that better than a paragraph.

The danger pass, before a branch from outside the project is fetched into a local checkout, nothing executed:

- The trigger is `author_association` of `NONE` or `FIRST_TIME_CONTRIBUTOR`, from `gh api repos/<repo>/pulls/<n> --jq '.author_association'`; `gh pr list --json` has no such field. A target nobody has reviewed on the forge yet gets the pass whatever its author's association.
- Read the raw diff for changes to the build and dependency surface, the CI workflows, the lockfile, the manifest, container files and any shell script.
- Read it for calls that execute, reach the network, read credentials or the environment, or write the filesystem; for encoded or generated code; and for Trojan Source, non-ASCII added lines, bidirectional overrides, zero-width characters and homoglyphs.
- Say in the review what the pass covered and what it found, and carry anything not malicious but risky into the findings.

The catalog:

- **A project with no invariant catalog gets one proposed before its first round starts**, built from the repository's own bug history, its past reviews and the classes its domain is known for, one class per entry with the check that settles it; the round waits for the user's word on the draft. Under `/ws:review ai` the draft runs the round and the handover names it.
- A CONFIRMED finding whose class the catalog lacks adds that class to the catalog in the same round, with the check that found it.
- **A defect a human reviewer raises on a head a round already reviewed, which no candidate of that round named, adds its class to the catalog in the turn it is read**, with the check that finds it, and goes under what failed in that round's `## Retro`, naming the angle that should have walked it.

Treat CI as a first-class source. `gh run list` shows only GitHub Actions; external checks from apps are check runs. Read the authoritative list for the exact commit:

```bash
sha=$(gh api repos/<repo>/commits/<branch> --jq '.sha')
gh api --paginate repos/<repo>/commits/$sha/check-runs --jq '.check_runs[] | "\(.conclusion)\t\(.name)"'
gh api repos/<repo>/commits/$sha/status --jq '.state'
```

Query each failing check's own API for detail, not its GitHub summary blurb; quote the gate's own numbers. When that API refuses, fall back to the check run's `output` fields and label every number as read from the summary, never as gate-verified.

## Re-review rounds (head advanced)

When a prior round exists and the head moved from `<old-sha>` to `<new-sha>`, compare patch-ids:

```bash
git fetch <remote> <base-branch>
git diff $(git merge-base <remote>/<base-branch> <old-sha>) <old-sha> | git patch-id --stable
git diff $(git merge-base <remote>/<base-branch> <new-sha>) <new-sha> | git patch-id --stable
```

- **Equal**: base-only move. Do NOT re-author: copy the latest round's `.md` files into `<n+1>-<new-sha>/`, rewrite shas, remap anchors, reading the checkout to fix any that no longer map, add a one-line round note saying the head advanced with content unchanged, anchors re-cut, verdict unchanged, then commit. Skip the rest of the workflow.
- **Differ**: full re-review round, focused on what changed since `<old-sha>`. A file the head adds gets first-round depth. Before the launch, pass the commits since `<old-sha>`, which setup prints, as `--own-commits`: the shape, the risk table and the bundles then measure what moved, and the finders follow callers out of it.
- **New head is a merge of the base branch**: never base-only. Run `git show <new-sha> --cc`; any hunk it prints is conflict-resolution content, reviewed like any diff. Base commits may add tests the branch now fails: run the affected suite on the new head.
- **`<old-sha>` unreachable**: skip the gate, run a full round against the merge-base, note the fallback.

Before a re-review round's draft ships, run `./scripts/round stop <round dir>/claims.md --repo <head worktree> --prev <old-sha> --head <new-sha> --prior <slug dir>`. A Warning it prints `on the fix`, on lines an earlier round's finding asked the author to change, is that answer failing on its next case: write the section on the condition every answer so far fails, with a change that holds for all of them, run per step 4 of *Building each inline comment* in `skills/review-comment.md`, never on the one value this head chose. The tell is a fix that swaps one fixed value for another, a constant, a fallback or a limit, after an earlier round refused the first.

Open every full re-review round with a `Round:` line in the draft's header: `Round <n>.`, how the head moved, what changed, which prior findings and `SKIP` sections were resolved or carried.

## Reproduce the failure

- `gh pr checks <number> -R <repo>` first, plus the check-runs API. Note every failure.
- Run the project's own test and lint commands, taken from its CI workflow file, never guessed. Match the invocation exactly, pinned versions included.
- Record pass or fail per affected package or job.
- **Run each suite and each linter once per tree state, into a file under `<scratch>`, and read only a grep of that file: the exit code, the failing names, the counts.** *Repro rules* in `skills/review/output.md` still paste that run's output, trimmed, from the file.
- **Where the harness cannot select one fixture, run a probe in a copy of the package pruned to that fixture, never in the worktree**, with the copy recipe in the project's delta.
- Before attributing any failure to the diff, run the same check on the merge-base. A failure that also occurs there is pre-existing.
- **Before the finders, run the project's static analyzers at the head against the merge base, and hand each finding new at the head to the judges as a candidate.** The analyzers are those the project configures whose new findings no CI job fails on: a linter the workflow runs in report-only mode, a check its lint config enables that no job gates, one its contributing guide names; a finding a job already fails on goes no further, per *Calibration* in `skills/review/output.md`. Run each with its own baseline where it has one, `golangci-lint run --new-from-merge-base=<merge base>` or `semgrep --baseline-commit <merge base>`, and compare the two runs of one without a baseline by rule, file and message. Write each new finding as a candidate in the shape of *Finders* in `skills/review/stages.md`, angle `analyzer`, its band and failure scenario per *Static-analysis findings* below, numbered from 9001, to `<round dir>/candidates/analyzers.json`, and pass that file to `./scripts/review-setup.sh --analyzers`; the reflector groups those sharing a root cause, so such hits reach one judge.
- **Reproduce a pull request's red check on the merge with its base, never on the head alone**: the check ran on the merge commit its job log names, `HEAD is now at <sha> Merge <head> into <base>`. In a scratch worktree at the head, `git merge --no-commit --no-ff <remote>/<base>`, run the failing test, `git merge --abort`. A head that passes clears nothing while the merge fails.
- **Where the head worktree carries no source for the project's tool, `make install` fetching it from another repository, pin that tool's revision before any run: install it from the revision the target names, record the revision in `claims.md`, and band no claim needing it CONFIRMED against a binary the round did not pin.**
- A repository-level failure gets the same discipline: reproduce each condition on the default branch and identify the introducing commit where history allows.
- When a target changes runtime behavior of a server or tool, boot it and exercise it live; record what was verified live as rows in `claims.md`.

## Review the diff

Read every line. A reuse or simplification finding, a duplicated helper, foldable code, unclear naming, a missing doc comment or an undocumented invariant, is filed as a Suggestion or a Nit, never a blocker.

- **Refactor pass, over every added block.** Ask whether fewer lines carry the same behaviour: a value computed twice, a guard the caller already applied, memoization that stabilises nothing, an abstraction with one call site whose name does not tell a reader of that site what the body does. Where they do, post the replacement as a `Refactor:` suggestion the author applies in one click, never prose describing the change, and record both line counts in `claims.md`.
- **Ask whether each fix sits at the right depth.** A special case added to shared code for one caller, a new root or flag where the cause could be removed, a guard at the call site while the callee stays unsafe for its next caller: each is a Suggestion naming the deeper form and what the shallow one costs to maintain.
- **Inline a local read once that exists only to fit the line width**, and let the formatter wrap the expression: one repeating the expression beside it promises uses that do not exist.
- **A silent fallback where a human has to decide is a finding.** Where code cannot satisfy a rule and quietly returns the old value, the state that needs a person belongs in the return, a flag beside it or an error, carried to the surface that person reads. The same pass covers a lookup into a fixed list, `list.index(value)` and friends, which raises on a value the list lost and takes every read of that record down with it.
- **Check every claim the diff writes about itself before clearing the code it decorates.** A godoc, a comment, a test header, the description and a decision record name symbols, counts, tests and shapes they call safe: grep each symbol, count each number, run each test the prose says catches something, and run each shape the prose calls bounded or harmless. A claim that fails anchors a finding on the code or the comment, per *Calibration* in `skills/review/output.md`.
- **Save the tree before the first mutation, `git diff > <scratch>/fixes.patch`, and restore with `git checkout -- <dir> && git apply <scratch>/fixes.patch`.** A bare `git checkout -- <dir>` against an uncommitted fix reverts the whole branch and the tests written beside it.
- **Make every test the diff adds go red before crediting it.** Revert the fix, swap the configuration the test claims to pin, and plant a sentinel panic in a body a comment says runs. A test still green after that pins nothing: it is a Missing test, per *Calibration* in `skills/review/output.md`, and the claim it decorated stays unverified.
- Run a guard the diff adds that reads a setting at each value a deployment sets for it, per the settings axis of step 8 of *Fix* in `skills/change.md`: a guard tuned to the code default can do nothing where a network overrides it.
- **Sweep again, by shape, any class the diff removes or rewrites one member of.** Grep the package for the return type, the signature, the sentence or the pattern that member had, never its name; the missed sibling is in scope per *Calibration* in `skills/review/output.md`.
- **Feed a path the diff makes reachable for the first time its extremes, and its own read-back.** When a setter, a decoder or a write path starts working, send the type's maximum, zero, empty and a foreign unit through it and follow each to the reader that consumes it; then read the record out and write it back whole: a field that reads as one value and stores another is rewritten by the next full save.

**Verification discipline.** Every finding passes all of these before it enters the review:

- Follow a carried finding's path to its end: the handler that queues the work, the store that debounces it, the default the framework already applies. Its `tests/*` headers run verbatim from a plain clone before the handover.
- **Browser behaviour needs a browser, and headless is not one.** Anything the browser itself does rather than the page, exiting fullscreen on Escape, a shortcut, a permission prompt, is absent from a headless run. Run it headful on a virtual display, `xvfb-run -a`, before writing that it cannot be measured.
- Back every behavioral claim with an actual run, at every severity.
- **A probe of a live deployment reads and never writes.** A call asking whether a permission holds can exercise it: a `POST` to `/rest/v1/rpc/<fn>` with an anonymous key runs the function. Read a grant with `GET` on that path, which PostgREST runs in a [read-only transaction](https://github.com/PostgREST/postgrest/blob/main/docs/references/transactions.rst?plain=1#L53-L56), or from `information_schema.routine_privileges`; a check that must write runs on a throwaway copy loaded with the same migrations.
- **Enumerate the case space before writing the finding.** Two sets that must agree give four cells: both, first only, second only, neither. The neither cell is usually the live one.
- **Report what the user loses, never the artifact that causes it.** A conflict, a deleted file, a moved import and a missing guard are mechanical facts; name the action that stops working, for whom, and where. Test it by reading the line cold as a maintainer, deciding in one pass whether to care.
- **When the base has moved, build the merged state and run it.** Apply the base's version of the disputed hunk into the running branch, exercise the path, then revert.
- **A synthetic event is not a run, for anything a user drives with a mouse or keyboard.** Drive the real app with real input; a synthetic event is only a probe for which listener fired.
- When a baseline run or a test kills a finding, drop the finding. Never keep the conclusion and attach a new rationale.
- Treat every "bound" or "leak" claim as quantitative: name the quantity, vary what claims to bound it, confirm they track.
- **Two files carrying the same line are not the same file.** A claim that deployed or released code shares a defect names the revision it was read at, or says the line matched and the revision was not compared. "Identical" over a grep hit is the failure.
- A reachability claim is proved by construction, never by survey. Build the smallest artifact that would fail if the claim were false and run it, from outside the boundary the claim is about: never a test that builds its own victim, never a grep for existing instances.
- Vary the conditions before naming them. A finding that holds under one shape and not another states which, having tried both.
- When a second condition, tried once, changes no verdict, stop varying it: run the remaining cases under the first alone, and give the artifact one line naming what the try ruled out, never the doubled table.
- **Sweep for callers or consumers over the whole tree, never the diff's own directory.**
- Confirm a symbol exists with the project's own linter or compiler, sanity-checked first with a bogus symbol.

**Static-analysis findings** are leads, not findings. Before one enters the review: read the flagged lines and state the concrete failure in the project's own terms, never a rule ID plus stock message. Separate real defects from unadopted policies; only the defect may be a Warning or above. Say what the fix costs; a behavior-change fix is a maintainer decision, say so. Never report a count as a finding: group by rule, name one representative, give the full list once.

## Write tests for test-shaped findings

When findings suggest fragile or under-tested code, write edge-case tests, run them, report the failures. Save to `projects/<repo>/reviews/<slug>/<n>-<short-commit-hash>/tests/`.

When a finding's fix is a test the author should add, ship the test: write it under `tests/`, assert the post-fix state, never the bug's current output, run it, and when it also proves a bug show it failing before the fix and passing after. Embed it in the `comment_<model>.md` finding.

Pair the defect with the baseline it breaks in one assertion, and ship both expectations side by side, the current one active and the fixed one commented, each labelled. The commented line is what the author uncomments once the fix lands.

A test that waits on async work polls the condition it needs under a timeout, never a fixed sleep. Sleep only where the behaviour under test is itself a delay, with a comment saying so.

Start each test file with a comment block carrying exact repro commands runnable from a plain clone: no workspace paths, no `$HOME`. Pin `git checkout <hash>` in test-file headers only; a draft's repro blocks never pin. The header stands alone, shaped per *Repro rules* in `skills/review/output.md`. Name code paths by their actual symbol. One-line in-test comments per non-obvious step.
