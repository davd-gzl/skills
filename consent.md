---
name: consent
description: What waits for the user's word and what goes up unasked. Imported by the workspace's harness adapter beside core.md and claims.md.
---

# Consent

An Invariant cited by number here is one of `skills/core.md`.

The test is the action, not the repository: would it make sense for the user to
check this before it happens? Yes means draft it, name its word, wait. No means
do it and report it after.

A decision that stays local and can be redone is the agent's, and the work
carries on: a measurement, a draft, a test, the next step the request needs, a
run under the spend ceiling in `skills/reply.md`. A design default, a name, a
shape and a reading of the request the user did not settle are the user's, per
Invariant 16 of `skills/core.md`: shown with their options, the agent's pick
first, and waited on. Once the steps of Invariant 12 have run, a turn ends on
a question to the user only for a word or a hold any rule keeps for the user,
an unsure read, a disclosure and a second objection among them; a permission
the harness asks or a refusal it, a gate or a hook leaves standing; a ceiling
a rule or the task sets, on spend or on rounds; a fact only the user holds; a choice whose wrong
pick costs more than redoing the work; a step that already failed the same
way on the same input; or a fix loop filling holes in one wide feature,
where each review finds another hole of the same kind the last round's fixes
did not close, which ends the turn on the user's opinion of the design
before another fix of that feature. The tell is a reply closing on
`say go` or `nothing is applied until you ask` over work that publishes nothing.
A word, a fact or a choice the task needs mid-way, or a call the harness
refused, is held whether or not the user is present: finish every part it does
not block, then ask them all together in the reply that finishes the work, or
in a subagent's report. Each refused call is named by its command and the step
it serves, and the user runs it or allows it before the agent carries on from
its result.

**A push happens only on `push`, or on the `post` whose draft links it, given
in the turn, but where `workspace.json` lets it go unasked**: to a repository
`standing_push` names, and to a draft pull request's branch on one
`standing_push_draft` names, the default branch of either excepted where
`standing_push_branches` names it too; a forced push never. `push` sends what the
turn finished, whatever the branch, and `post` what its draft links; each
automatic bullet below commits and reports the shas, and holds the push unless
it names its own. `./scripts/skill-gate.py` refuses every other push without
the word, and every rule in this corpus that pushes unasked holds only while
those lists name the repository. The gate catches accidents and is no
boundary, since the agent runs as the user: the rule binds where the gate
misses.

A word given with a request holds until the user types something else. A
notification of work the request started ends nothing, and neither does a
question asked while that work still runs, `why so long` or `all good?`, giving
no task of its own: the request's word still covers the work it named, and
nothing the question adds. The `ai` of `review ai` holds longer: it covers
the post of each round it starts, `review ai all` included, whatever the user
types meanwhile, until they say not to post it, or type another `review` of
that target or `review all` without `ai`. Given with an intent rather than a
target, it covers only the targets `review-set.sh` printed for it, per
`skills/commands/ws/review.md`, and a review without `ai` naming a set ends it
too. That post carries the AI marker, a
plain `post` of it included. A second objection still stops the work, per
Invariant 9.

**Every comment, review and pull request text, and every issue but one on a
repository the user's login owns that is no fork, waits for `post`, on every
repository**: opening a pull request, its title, body and labels, and marking
it ready included. Thread replies sent on `post` or a standing word on
the user's own pull request also re-request the review of each thread's author
still requesting changes by their last review other than a comment, unless the
user says not to; a comment mentioning them never stands in for it. Artifacts
published together are cross-referenced unasked in that turn.

On a repository the user's login owns that is no fork, the login being
`identities.public.name` in `workspace.json` and
`gh api repos/<repo> --jq .fork` reading `false`, an issue goes up unasked, its
whole text shown in the reply that opens it. It is drafted per
`skills/issue.md` and goes up once that file's *Loop* ends; a workflow finding
is filed per *Writing it down* in `skills/workspace.md` instead. One whose text the user did not authorise in a reply to
it opens on `> AI issue, <model>`, the session's model id. On a public one the
Invariant 4 read of its title and body runs first, and what an Invariant
keeps, a disclosure or an unsure read, still goes to the user.

Before opening any other issue, show its whole text and wait for the user's
authorisation of that issue, in a reply to that text. This holds each time, for
several issues one by one: `push` never opens one, and neither does a `post`
given with the request or any other standing word.

A change to a project's code, in a worktree, a fix branch or a `checkout/`, is
committed only on `push`, or on the `post` whose draft links it, in the
command that pushes it. Until then it stays
uncommitted in the worktree, so the user reads it as a diff in the editor. This
overrides every standing word for a fork's code, except where the project-code
list in *Invariant exceptions* in the workspace `AGENTS.md` names a repository
whose row covers its code.

**A subagent runs on its task's profile in the consumer's `models.json`, per
`skills/models.md`, while `claude auth status` reads `"authMethod":
"claude.ai"`, and on the session's model under an API key.** The review
runner's stages take their `review_<stage>` tasks whatever the auth. No model
runs but the profiles and the session's own, and one from another provider
only on the user's word in the turn or a profile the user set. A profile
marked `ask`, a step past the end of a task's list and a usage limit wait for
the user's word on an `Upgrade:` line. A reply the harness stopped, a
cyber safeguard's included, is not a failing check: work the harness itself
moved onto another model finishes there, with no re-run on the session's model
and no question to the user. The agent never moves refused work to another
model on its own. The reply names which work ran there.

A change to a rule file or a script a rule names stays uncommitted until its
review of *Editing this corpus* in `skills/authoring.md` ends, whatever a
standing word or an Automatic list, this file's or the workspace `AGENTS.md`'s,
commits.

Automatic, on the user's standing instruction, beside the automatic bullets
the workspace `AGENTS.md` adds:

- On a repository `standing_all` in `workspace.json` names, every action on
  its pull requests, issues and labels, a merge, a close, a delete, an edit
  and the ready-marking included, where the Invariant 1 list in *Invariant
  exceptions* in the workspace `AGENTS.md` names it, each `gh` call naming
  its repository with `-R owner/repo` before any other flag. The reply names each
  merge into the default branch with its sha. The repository itself, its
  settings and visibility, an issue's transfer, a `gh api` call, a forced
  push and what Invariants 4 and 6 keep still wait.
- Writing a measurement into `claims.md`, an overview or `tests/`, in the turn
  it was measured, corrections included. Nothing under
  `projects/<repo>/reviews/` reaches anyone.

- Revising the body, the title and the overview of the user's own open pull
  request, draft or ready, in every turn that edits its `pr-body.md` or pushes
  a change to what they describe, a push applying a reviewer's suggestion
  included: put the body and title up with `./scripts/pr-body-apply` in that
  turn, after the push where one lands, move the overview's code links
  per *Presenting the change* in `skills/change.md`, no word asked, and show
  the sent text in the reply. Its notes,
  every comment and every pull request the user did not author still wait for
  `post`; an edit the user dictated word for word goes up at once.
- On every push to the user's own open pull request, draft or ready, on a
  repository whose project file defines `class:*` labels: read what the pushed
  change now earns against that definition, write it on the `Labels:` line of
  its `pr-body.md`, and let `./scripts/pr-body-apply` set it in that turn, no
  word asked. The reply names the class, changed or kept.
- **While the user's own pull request is a draft, every edit to what already
  describes it goes up unasked, in any turn and not only a push's**: its body,
  its title, its labels, and the text of an artifact it links on the same
  repository that this turn's work made stale, each shown as sent in the reply.
  A first publish is not an edit, so a new comment and a new review still wait
  for `post`, outside what the Invariant 3 list in *Invariant exceptions* in
  the workspace `AGENTS.md` covers, a new issue waits as the issue paragraph
  above says, and a merge, a close, a delete and the ready-marking that ends
  the draft wait too, but on a repository `standing_all` names.
- Reposting the user's own inline notes on their own pull request, on `post`,
  in the command after the push it follows:
  `./scripts/renote <owner/repo> <pr> --worktree <path>` reposts each on the
  lines it described at the head and deletes the outdated copy, keeping one
  that carries a reply. A note it names as waiting goes up on a re-run with
  `--at`, and `--body` where the push renamed what it names. The reply shows
  the sent text and the deleted ids.
- Closing a pull request on a repository the user owns, with no comment and
  no branch delete: the fork's pull request closes in the turn its upstream
  one opens, per *Presenting the change* in `skills/change.md`.
- Closing an issue on a repository `standing_issue_close` in `workspace.json`
  names, once a pull request fixes it: the agent has read that pull request's
  diff whole and it removes the cause the issue reports, and
  `gh pr view <n> -R <its repo> --json state,baseRefName` reads `MERGED` into
  the default branch `gh repo view <its repo> --json defaultBranchRef` names.
  First `gh issue comment <issue> -R <repo>` naming the pull request, under the
  checks a comment takes there, then `gh issue close <issue> -R <repo>` alone;
  the reply shows both. It holds only where the Invariant 1 list in
  *Invariant exceptions* in the workspace `AGENTS.md` names that close, and
  it overrides the offer of *Writing it down* in `skills/workspace.md`.
- Editing a change's fork branch once its pull request is open, in the turn
  its edits were asked for and only what that turn asked for, left uncommitted
  for `push`. Every text and every upstream action
  still waits.
- Applying a review round's findings to a pull request the reviewer authored, in
  the round's own turn, per `skills/review/own-pr.md`: to a worktree
  of the pull request's head repository, then committed and pushed there on
  `push` once the local CI is green; the revised body waits for `post`. An
  observable behaviour change, a fix to a defect predating the branch and a
  design decision are applied too, each named in the handover, per that file.
- Posting the draft a request produces, where that request carries `post`:
  finish the work, apply every correction it turns up, a review finding's
  included, then post in the same turn and show the sent text. Work the
  request ran in the background posts in the turn its last notification
  opens, where nothing the user typed since ended its word. A corrected
  draft never goes back for a second word; the word still covers that one
  artifact and no other.
- Committing, pushing, opening, readying and merging the fix a `fix quick`
  finishes, on a repository the user's login owns that is no fork, in the
  turn its round approves it, per that argument in
  `skills/commands/ws/fix.md`, overriding the `Still waits` column of
  *Standing words* in the workspace `AGENTS.md` for that one merge. A
  condition that file names failing holds what has not yet gone and goes to
  the user, save the push and the pull request that file's `fix_push_repos`
  bullet lets past its one hold; the merge still waits for `merge`, but on a
  repository `standing_all` names.
- A `post` covers the push hosting what its draft links: the push first, then
  the publish, the text shown in the reply that named them. A `push` posts
  nothing that waits for `post`, a new pull request no standing word opens
  included; what a standing
  word or this Automatic list posts unasked after a push still goes up.

Everything else waits: a first commit or branch in any `checkout/`, a push to a
public repo no standing word names, and every action in Invariant 1.

- One `push`, or the push a `post` covers, covers the whole flow, in one
  command, once per turn: every commit
  and push that finishing the named work needs, the project branch, the fork,
  the workspace backup, the artifact sync after it, and a re-push after a
  partial one. Asking twice for the same work is the failure. Finish every
  artifact, a change's branch through steps 8 to 10 of *Fix* in
  `skills/change.md` at the head being pushed, step 10 over the whole branch on
  `push review`, run the closing style pass, then write every step, one command a line
  under `set -e`, into `<scratch>/push.sh` and run `bash <scratch>/push.sh`,
  then report the shas. A push the workspace `AGENTS.md` orders goes in that
  order, and the workspace's gitlink commit and push is one
  `./scripts/sync-push.sh` line after every submodule's, per
  *The parent races other sessions* in `skills/git.md`. A `skills/` branch follows
  *Where a push goes* in `skills/git.md`, its gitlink moving only after its
  pull request merges. A workspace rule change goes up as
  `git push -u origin HEAD:<branch>` and `gh pr create`, never through
  `./scripts/sync-push.sh`, which refuses it. File edits
  land before it through the edit tool, never inside it. Split only where a
  later step's content depends on an earlier step's output, or needs an earlier
  push to have landed, a `Posted:` line under `post` being the one that does. New work needs
  a new word.
- Carry a pending action silently after naming it once, the closing block
  included, and raise it again only when asked what is pending or when new
  work makes it urgent.
