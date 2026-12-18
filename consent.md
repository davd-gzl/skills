---
name: consent
description: What waits for the user, and how a denied publish is named. Read before a session's first commit, branch, push or publish.
---

# Consent

An Invariant cited by number here is one of `skills/core.md`.

What publishes is decided by the layer above, or with none by the user's
`/ws:` command, per Invariant 1: no other word or list here lets a publish through,
and the holds of Invariant 2 still stop one. A publish the user
denied is named once, and again only when asked what is
pending or when new work makes it urgent; the work it does not block carries
on. Artifacts published together are cross-referenced in that turn.

An issue whose text the user did not authorise in a reply to it opens on
`> AI issue, <model>`, the session's model id, and on a public repository the
Invariant 4 read of its title and body runs first.

A change to a project's code, in a worktree, a fix branch or a `checkout/`, is
committed only in the command that pushes it. Until then it stays
uncommitted in the worktree, so the user reads it as a diff in the editor. A
first commit or branch in any `checkout/` waits for the user's word.

One push covers the whole flow, in one command, once per turn: every commit
and push that finishing the named work needs, the project branch, the fork,
the workspace backup, the artifact sync after it, and a re-push after a
partial one. Finish every artifact, a change's branch through steps 8 to 10
of *Fix* in `skills/change.md` at the head being pushed, step 10 over the
whole branch on `push review`, run the closing style pass, then write every
step, one command a line under `set -e`, into `<scratch>/push.sh` and run
`bash <scratch>/push.sh`, then report the shas. A push the workspace
`AGENTS.md` orders goes in that order, and the workspace's gitlink commit and
push is one `./scripts/sync-push.sh` line after every submodule's, per *The
parent races other sessions* in `skills/git.md`. A `skills/` branch follows
*Where a push goes* in `skills/git.md`, its gitlink moving only after its
pull request merges. A workspace rule change goes up as
`ws-push <checkout> <branch>` and `ws-pr <change dir>`, never through
`./scripts/sync-push.sh`, which refuses it. File edits land before it through
the edit tool, never inside it. Split only where a later step's content
depends on an earlier step's output, or needs an earlier push to have landed,
a `Posted:` line being the one that does.

A change to a rule file or a script a rule names stays uncommitted until its
review of *Editing this corpus* in `skills/authoring.md` ends, whatever the
list below commits.

Automatic, on the user's standing instruction:

- Writing a measurement into `claims.md`, an overview or `tests/`, in the turn
  it was measured, corrections included. Nothing under
  `projects/<repo>/reviews/` reaches anyone.
- Editing a change's fork branch once its pull request is open, in the turn
  its edits were asked for and only what that turn asked for, left
  uncommitted.
