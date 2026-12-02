# Review modes

The master of `review-next.md` reads the section a case names here at step 1,
when one of these cases applies.

## Subjects

The subject is a PR by default. Two others recur; they change only *Prepare* in
`review-next.md` and the anchors, the `file:line` a finding attaches to:

- **Branch or working diff**: no PR yet. Anchor findings to `file:line` at the branch head.
- **Repository-level failure**: red CI on the default branch, a failing gate, a broken release. The "diff" is the failing surface. Enumerate every failing condition from its authoritative source, attribute each to the code or config causing it, and separate what a PR can fix from what only a maintainer with project permissions can. `<slug>` names the failure, not a commit.

## Several targets

1. The master prepares each target first, per *Prepare* in `review-next.md`: its worktrees, its round directory, its `args`.
2. Launch one round per target, all at once, each with its own `args`: one workflow per target, or one orchestrator per target, per *The orchestrator agent* in `review-next.md`. Where the harness has neither, one agent per target instead, running the stages serially with this prompt, `<this file>` being the path of `review-next.md`:

> Run the review at `<this file>` on `<target>`, URL `<url>`, stages serial. Read `skills/writing-style.md` before drafting any prose; every line of `overview.md` and `comment_<model>.md` conforms to it. The worktrees already exist at `<paths>`: never create one at the shared path or switch branches. Do not commit, push, or post; the session does that at the end. Report back the draft path and a one-paragraph summary of the verdict and headline findings.

3. Corrections to a dispatched agent go in one message, sent once every QA result is in: a resumed agent replays its whole transcript, so each message costs the round again. Prose edits are the master's own; an agent is resumed only for a run.
4. The master runs the *Final check* in `skills/review-comment.md` over every returned draft, before the commit. A subagent's own pass never stands in for it.
5. After all return, the master makes a single commit covering all reviews, its subject naming every target, pushed as *Standing words* in the workspace `AGENTS.md` says for its repository.
6. Reconcile before handing over. When agents on coupled targets disagree, re-derive the answer from the source, name the constraint both sides must satisfy, and write the same conclusion into every affected draft. Never ship contradicting drafts, and never settle it by taking one agent's summary.

A batch target set, `review all`: every open non-draft target absent from the
review directory, minus bot-authored, WIP-titled and already-reviewed ones.
Check the forge itself per target, not only the review directory, and drop on
any hit. Confirm the final list with the user before reviewing more than one
target, naming what was dropped and why.

- A listing that returns exactly its `--limit` was clipped, not exhausted. Re-run higher before treating the set as complete.
- A security fix in the set leaves the batch and runs alone, first: a batch spends one budget per target, and a fix earns its own.
- **Before confirming the set, read every target's latest reviews and comments, maintainers' first, and drop a target one of them says will not merge**: a changes-requested review declining the design, a comment pointing at a counter-proposal, a superseding pull request. A keyword search over issue comments misses a review body, so read both lists: `gh api --paginate repos/<repo>/pulls/<n>/reviews --jq '.[]|select(.body!="")|"\(.user.login) \(.state): \(.body[:300])"'` and the same over `issues/<n>/comments`.
- Before confirming the set, read every target's description whole, never a keyword search over it or its title: a fix bundled into a feature names itself in one bullet of the body. Then run `./scripts/review-plan.py --config scripts/workflows/review-pipeline-next.json --diff <repo> <merge-base> <head>` per target, with `--catalog <file>` where the project keeps one, as the launch does, with the other target's head as the base where one sits on another, `git merge-base --is-ancestor` naming each pair. Re-read every head, loop until a full pass over the set changes nothing, and confirm it with each target's word, the plan that prints and its price.
- **Read every target's state again while the batch runs, and stop the round on one that merged.** The set is a snapshot and a batch outlives it: a target merges, a head advances, and the agent keeps measuring a tree nobody will read. Re-check before each handover at least, kill the rounds whose target closed, and re-point the ones whose head moved at the new sha and a new round directory. What a stopped round already wrote is kept as a record with a `Status:` line saying the target merged, never offered as a draft. A finding that survives on the default branch is then an issue, not a review.
- Sync the workspace before reading the review directory, and state the synced head when confirming the set. When it cannot be synced, derive the set read-only from the remote tree, `git ls-tree -r --name-only <remote>/<branch> -- <reviews-path>`, never from the working tree.
- Write the scope down before dispatch, in a status file beside the reviews: the confirmed set as a table, one row per target with its head sha and review directory, the dropped targets grouped by reason, and the steps to resume. Update it as results come back and commit it with the batch.
- A reviewer-authored target is named as available on request. A self-review runs only when the user asks for that one target by number, never as batch scope.
- An external contributor's target leaves the set. It is reviewed only when the user names it.
- When the run also covers already-reviewed targets whose head advanced, keep only the heads whose content changed: compare patch-ids per *Re-review rounds* in `review-next.md`, drop every base-only move, and drop every target the reviewer already approved on the forge.

## Blind round

Use when the round measures the reviewer against findings already known: an
earlier round's, another reviewer's, or fixes already merged. Nothing the
round reads may carry them, so the agents get a repository holding the two
commits and nothing else, real shas kept, so every worktree command and every
blob link still resolves.

1. Build it from the synced checkout, full shas, then hang every worktree the round uses off it, the judges' included; `git log` there stops at the two commits.
   ```bash
   git init -q <scratch>/blind-<target>
   git -C <scratch>/blind-<target> fetch -q --depth=1 <checkout> <full head sha>
   git -C <scratch>/blind-<target> fetch -q --depth=1 <checkout> <full merge-base sha>
   git -C <scratch>/blind-<target> worktree add --detach <scratch>/blind-<target>-head <head sha>
   git -C <scratch>/blind-<target> worktree add --detach <scratch>/blind-<target>-base <merge-base sha>
   ```
2. No PR dump under `.worktrees/` for the round, and no prior-round read by the master: the workflow gets `args.blind: true`, whose sentence forbids the threads, the round directories, the dump and history.
3. The round note and the draft's `Round:` line say `Blind round`.

## Briefing and simplify

The user's briefing, `review plan <target>`: steps 1 to 3 run, then the master
asks what it could not read, three to five questions in one reply, the
target's purpose, the invariants it must keep, where the user expects the risk
and what they know of the area. Each answer naming a place or a property
becomes a topic, `args.topics`, one finder each with that topic as its angle,
and the run launches once the user answers.

A request to simplify a target: one agent reads the whole feature before the
round and names the cuts that span more than one bundle. The round launches on
the diff once those cuts land.
