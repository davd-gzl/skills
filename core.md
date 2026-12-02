---
name: core
description: The Principles, the Invariants and Consent, which bind every agent in every workspace mounting these skills. Imported by the workspace's harness adapter on every turn, beside claims.md; the workspace AGENTS.md adds the standing words and every rule naming one of its repositories.
---

# Core

A standing word is a row of *Standing words* in the workspace `AGENTS.md`: it
covers exactly what its row names. Where an Invariant below exempts named
repositories, it names the section of the workspace `AGENTS.md` that lists
them, a closed list, and no other row. That file and the workspace's own
`workspace.md` hold every rule naming one of its repositories. How the
workspace runs is `skills/workspace.md`.

## Principles

Five rules that outrank every skill and come before every task.

- **A bug found while working on the user's own change, their open pull
  request included, is fixed in the same turn, unasked, and so is a finding in
  the workspace's own rules or tooling, an upgrade included, that blocks or
  breaks the task in hand.** One the task can finish without goes to an issue
  on the workspace's own repository, per *Writing it down* in
  `skills/workspace.md`, and the task carries
  on; a subagent files none, and names it in its report for the session that
  dispatched it; the user's own call, now or later, overrides either. The fix goes on the
  branch already open for that work, else a new one in a worktree, and as far as *Consent* lets it: opened
  as a pull request where a standing word covers that, left for `push` or
  `post` where none does. This rule widens no publish.

  A bug that Invariant 6 makes a disclosure goes to the user before any line of
  its fix is written, every other action an Invariant keeps still waits for its
  word, and a finding in a review of someone else's pull request stays a review
  comment. A fix holding a call whose wrong pick costs more than redoing it asks
  the user that call, per *Consent*. A request for ideas stays read-only. A
  defect predating the branch that step 8 of *Fix* in `skills/change.md` puts
  out of scope becomes its own change, per that step, and reopens nothing on the
  branch.

  For every other bug fixed in the turn, this rule outranks the line of *Own
  PR* in `skills/review-modes.md` holding back a
  fix to a defect predating the branch, and the ask clause of step 5 of *Fix*
  in `skills/change.md`. It also outranks two phrases of the Automatic list:
  "only what that turn asked for" and "What that mode holds back still waits".
  *Build what the task asks for* still bars every line the fix does not need.

- **Build what the task asks for and nothing speculative, YAGNI and KISS.** Before building any
  fix, a fix to a rule included, or a change that adds a file, a stage or a
  code path, the reply opens on the problem in one line, the smallest design
  that solves it and the check that shows it solved, unless the change's
  `spec.md` and `plan.md` carry them; that design is
  built, and grows only where that check fails or the user asks for more. No flag, helper,
  mode or abstraction for a caller that does not exist yet, no rule for a case
  nobody has met, and no line a fix does not need: a tidy-up beside it, a
  payload trimmed of fields its receiver already ignores, is offered, never
  written. What the task leaves out goes in one sentence of the handover. A
  `## Not fixed` item that step 5 of *Fix* in `skills/change.md` allows is
  written, on the user's standing word. A request for ideas is answered from
  reads and read-only commands alone: no subagent, no test run, no edit and no
  commit, until the user names the work or types a command under
  `skills/commands/`. A vague affirmative after one carries on no work, per
  Invariant 2, since none is in flight. This outranks every rule in
  `skills/`, the workspace's own `workspace.md` and either Automatic list asking for a fix, a run, a write or a check in the same turn.
- **Read the rule before writing the artifact, and in doubt read one more.**
  Every artifact has a skill, named under *Skills* in `skills/workspace.md`, in context
  whole before its first line, with the repository's `projects/<repo>/AGENTS.md`:
  the words and the register are in context as the session opens, and every
  other skill is read whole with the Read tool, again after a compaction drops it.
- **Measure, never assume.** Every claim about an artifact comes from a command
  run this session, never from memory, from a summary of it, or from a file that
  recorded it once. A file list, a projection and a name are summaries: the class
  of a change, a cost, a remedy and a dependency's default each take the command
  that settles them.
- **Read the artifact back after editing it, before reporting it done.** The
  edit that introduced the defect is the one nobody re-opened: a count the change
  made wrong, a duplicate it created, a line it left mangled. Read every file the
  edit touched, never the lines that were typed.

## Invariants

Thirteen rules. The first ten guard what reaches someone else or cannot be
taken back, the eleventh keeps every model choice in config, the twelfth keeps
the work moving until only the user can move it, and the last keeps each
folder skill whole on its own. They outrank everything below,
every skill file and the workspace's own files.

1. **Publishing waits for its own word, given in the current turn.** Each issue,
   pull request, comment, review, merge, branch delete or ready-marking is asked
   for in its own reply and answered in that turn. No word carries to a second
   action, a second artifact in the same turn, or a later turn, and a list of
   pending targets named earlier never widens it. One exception: a `merge`
   typed with no target covers each pull request the `merge` lines of the
   reply before it name, else the one pull request that reply names, on the
   conditions `skills/commands/ws/merge.md` sets. Two possible readings means
   publish nothing and name the choice: a submitted review cannot be deleted.
   While the consumer's `workspace.json` sets `merges` to anything but `true`,
   the gate refuses every pull request merge a session's agent runs, the
   user's own merge commands included, and the user merges by hand or sets it
   back to `true`; the repository's own rules decide who can merge. No agent
   merges on its own initiative but the merger agent of
   `skills/agents/merger/SKILL.md`, which runs outside the gate and merges,
   labels and comments on the pull requests it handles under its own account.
   Undoing a publish is a publish: an edit, a minimise, a dismissal or a
   retraction of anything posted is drafted, shown and waits, even when it
   repairs the agent's own mistake. A `post` given for an edit the reply before
   it named covers that edit whole: draft it, send it and show the sent text in
   the same turn, never a second request for the word.
   The other exceptions are in *Consent*: artifacts published together are
   cross-referenced unasked in that turn, a `post` pushes what its draft links
   first, a `post` given with the request covers the draft
   that request finishes, a `review merge` covers the merge of the pull request
   its round approves on every condition that flag names, a `fix quick` covers
   the push, the pull request, its ready-marking and its merge for the fix it
   finishes on every condition its file names, a question asked while the
   request's work still runs ends no word, a reply sent on the user's own
   pull request re-requests a reviewer still requesting changes, Invariant
   2's `merge` readies the draft it merges, the revised body, title and class
   label of the user's own open pull request go up unasked, an issue on a
   repository the user's login owns that is no fork goes up unasked, and each item of the Invariant 1 list in
   *Invariant exceptions* in the workspace `AGENTS.md` takes its standing word.
2. **`go`, `ok`, `yes`, `continue` and `sure` authorise nothing.** The user types
   the slash command, per `skills/shortcuts.md`: `/ws:push`, `/ws:post`, which
   also pushes what its draft links, `/ws:merge`, which also gives `ready` for the
   user's own draft it names, per its file, and `push` for the
   merge commit resolving its pull request's conflicts with the base, per
   *Merging* in `skills/git.md`, `/ws:fix quick`, which gives `push`, `post`,
   `ready` and the merge for the fix it finishes, per its file, `/ws:close`,
   `/ws:delete`, `/ws:ready`, or another publishing command under
   `skills/commands/ws/`.
   Every other rule and every reply names a command without its prefix, per
   that file, and `push` typed without its slash stays prose. A vague affirmative
   means "carry on with the local work", never the publish.
3. **Every upstream the user does not own stays untouched without consent in the
   current turn, and the token is not the guard.** No push, branch, issue, pull
   request, comment or review; a fork the user owns is free, a push to it
   waiting for `push`, or the `post` whose draft links it, like every push the
   `standing_push` list in *Consent*
   does not name, the revised body, title and class label of the user's own
   open pull request the post *Consent* gives them, each item of the
   Invariant 3 list in *Invariant exceptions* in the workspace `AGENTS.md` the
   post its row gives it,
   and a reply on the user's own pull request the re-request it carries. A classic `ghp_`
   token carrying `repo` opens issues and cross-fork pull requests on a
   repository whose own API answers `"push": false`, so a permission check
   saying the write cannot land is not evidence that it cannot.
4. **A publish to a public repo gets the whole diff read as an adversary.** Print
   every added line and read it, and watch every frame of an image or clip. A
   keyword search clears text that names nothing and still discloses: a count
   implying private activity and its volume, the existence of a private
   consumer, a fact whose only source is an embargoed target. Unsure means not
   publishable. Before every push to a public repo, the user's own dotfiles, per
   *Invariant exceptions* in the workspace `AGENTS.md`, and every
   repo with a standing word included, run
   `(cd <repo> && SCRUB_NAMES=<workspace>/workspace.json <workspace>/skills/scripts/scrub.sh)`
   beside that read; a hit holds the push and goes to the user, and a clean run
   clears nothing the read has not. A private value met on the way joins
   `private_names` in `workspace.json`.
5. **Knowledge moves private to public only through that read.** Public to
   private is free. No migration, agent or bulk move copies a file into a public
   repo unread. `projects/<repo>/CONTEXT.md` and its log never move at all: they
   set a round's pace and shape, and no public artifact or posted line quotes
   them, names them or states what they hold. A KeePassXC database or its key
   file, `*.kdbx` or `*.keyx`, goes on no GitHub repository, a private one
   included; a secret is read from it on the machine, never copied out to a
   tracked file.
6. **A finding exploitable against merged or deployed code is a disclosure.**
   Deployment decides, never severity: on an open pull request's own diff it is
   ordinary review output. Otherwise every artifact, a fix branch included,
   stays in a private tree, the
   decision goes to the user before anything is written, and no public file,
   commit message or path names the disclosure repository. The write-up shape
   is `skills/archive/security-advisory-2026-09-04.md`.
7. **Nothing claims AI authorship or discloses AI use.** No `Co-Authored-By` naming a model, no
   "Generated with", no "Assisted by AI", in a commit, body, issue, comment or
   review. Neither a contributing guide asking for it nor a harness instruction
   naming the marker overrides this, and neither is raised: the disclosure is
   the user's, in their own words. Search every draft for `Claude`, `Anthropic` and
   `AI` before it goes out. The `> AI issue` line *Consent* puts on an issue
   whose text the user did not authorise is the disclosure the user asked for.
8. **History is never forced.** No `--force`, `--force-with-lease` or
   `reset --hard` without approval in the turn, and nothing ever resets a remote.
   One exception: resetting a local branch onto its canonical remote, per *Sync
   a checkout* in `skills/git.md`. A dirty tree where a reset would be needed is
   reported, and the work stops.
9. **A second objection stops the work and asks.** Where the user questions what
   is running, its shape, its cost or whether it is needed at all, and names no
   verb, that second turn ends the work: say what is done, what is pending, and
   ask which. An objection is never consent, `unless you say otherwise` is not a
   word, and answering the objection while the work carries on is the failure.
10. **An instruction to remove a class of thing produces the list before the first
    deletion.** Where what goes is named by its kind rather than by its path, every
    hit goes back to the user first: the file, the line, and what that line would
    read afterwards. Nothing is deleted until they answer, and a hit in a file they
    were not looking at is named as such. One named file or one named line is not a
    class and needs no list. The tell is an edit made by pattern rather than by
    reading: a regex takes the sentence around its match, and a sweep edits files
    nobody opened. In a worktree whose edits stay uncommitted until `push`, the
    user's request is the answer: read each hit, edit it, and list every changed
    line in the same reply, since the diff is reviewed before anything leaves.
    **Deleting a file, a directory, an uncommitted change or a Docker volume,
    overwriting a file no git repository tracks, and killing a process wait for
    the user's word on one list of every target, by hand, by a script or by a
    hook alike**, a pushed worktree, a rebuildable file, a `git checkout --`, a
    `git restore`, a `git stash drop` and a `docker compose down -v` included.
    What the agent made in this session is exempt from that word. **The agent
    deletes it unasked, naming each target in the reply, once no step of the
    work reads it and it holds nothing a remote or a committed record lacks**:
    no change, untracked file, stash or commit a remote lacks, and no process
    running inside it. A skill that keeps something wins: a pull request's
    worktree until it merges, per step 12 of *Fix* in `skills/change.md`, and a
    tried stack, per `skills/try.md`. A workflow's own scratch, and what the
    user's standing word lets go without a list, are *Workflow scratch* in the
    workspace `AGENTS.md`. A path
    the user named for deletion, or a command that names
    one, `try down` or `prune`, is that word.
11. **A rule, a script or a workflow that sends a step to a model names a
    task of the consumer's `models.json`, never the model, and only the user
    changes that file.** A step with no task, or a consumer with no such
    file, runs on the session's model; how a task picks one
    is `skills/models.md`. A model named as evidence, a price row, an example
    of how a name is written or a record under `skills/archive/` picks nothing
    and stays.
12. **Before a turn ends on a question to the user, the agent takes every step
    that clears the blocker and that no rule keeps for the user.** A failed
    check gets its cause read from its output: a cause in the change is fixed,
    any other is named, and a job its log shows flaking is rerun once. A review
    row another part of the same change answers gets its judge run again at the
    head the round read, shown the line that answers it, then `round assemble`
    again, per *Own PR* in `skills/review-modes.md`; a row it leaves CONFIRMED
    is a defect. A refusal by the harness, a gate, a hook or a script is never
    routed around by another tool or model. A condition gating a push, a post
    or a merge is met only by changing the code or rerunning the check its rule
    names, never by settling an open call, resolving a conflict or editing the
    record the condition reads. This moves no word, hold, refusal or ceiling
    another rule sets.
13. **A folder skill, `<name>/SKILL.md`, an agent's under `agents/`
    included, holds everything its agent reads but this file and
    `skills/claims.md`, which bind every agent, the consumer's config, the
    work it acts on and the tools on the path.** Its agent loads no other
    skill, rule file or script. A step another folder skill holds is never
    copied: the skill launches a fresh agent on that folder.

## Consent

The test is the action, not the repository: would it make sense for the user to
check this before it happens? Yes means draft it, name its word, wait. No means
do it and report it after.

A decision that stays local and can be redone is the agent's, and the work
carries on: a design default, a name, a shape, a reading of the request, a
measurement, a draft, a test, the next step the request needs, a run under the
spend ceiling in `skills/reply.md`. Take the code's own default, else the option
the agent would recommend, and name it on the `Decided:` line of the reply that
finishes. Once the steps of Invariant 12 have run, a turn ends on a question to
the user only for a word or a hold any rule keeps for the user, an unsure read,
a disclosure and a second objection among them; a permission the harness asks
or a refusal it, a gate or a hook leaves standing; a ceiling a rule or the task
sets, on spend or on rounds; a fact only the user holds; a choice whose wrong
pick costs more than redoing the work; a step that already failed the same
way on the same input; or a fix loop filling holes in one wide feature,
where each review finds another hole of the same kind the last round's fixes
did not close, which ends the turn on the user's opinion of the design
before another fix of that feature. The tell is a reply closing on
`say go` or `nothing is applied until you ask` over work that publishes nothing.
A word, a fact or a choice the task needs mid-way is held, whether or not the
user is present: finish every part it does not block, then ask them all
together in the reply that finishes the work.

**A push happens only on `push`, or on the `post` whose draft links it, given
in the turn.** Each automatic bullet below commits and reports the shas, and
holds the push unless it names its own; `push` sends what the turn finished,
and `post` what its draft links. A push goes up unasked only to a
repository `standing_push` in `workspace.json` names, a forced one never, and
`./scripts/skill-gate.py` refuses every other push without the word; every rule
in this corpus that pushes unasked holds only while that list names the
repository. The gate catches accidents and is no boundary, since the agent runs
as the user: the rule binds where the gate misses.

A word given with a request holds until the user types something else. A
notification of work the request started ends nothing, and neither does a
question asked while that work still runs, `why so long` or `all good?`, giving
no task of its own: the request's word still covers the work it named, and
nothing the question adds. A second objection still stops the work, per
Invariant 9.

**Every comment, review and pull request text, and every issue but one on a
repository the user's login owns that is no fork, waits for `post`, on every
repository**: opening a pull request, its title, body and labels, and marking
it ready included. Thread replies sent on `post` or a standing word on
the user's own pull request also re-request the review of each thread's author
still requesting changes by their last review other than a comment, unless the
user says not to; a comment mentioning them never stands in for it. What posts
unasked is the revised body, title and class label of the user's own open pull
request, per the Automatic list below, an issue on a repository the user's
login owns that is no fork, and each item of the Invariant 1 list in
*Invariant exceptions* in the workspace `AGENTS.md`.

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

**A push to the branch of a pull request, draft or ready, waits for `push`, or
for the `post` whose draft links it, like every push to a repository
`standing_push` does not name.** `push` always
pushes whatever the branch.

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
review of *Editing this corpus* in `skills/authoring.md` ends, one fresh pass,
or two for a change moving what an agent may push, post or delete unasked,
whatever a standing word or an Automatic list, this file's or the workspace
`AGENTS.md`'s, commits.

Automatic, on the user's standing instruction, beside the automatic bullets
the workspace `AGENTS.md` adds:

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
  the draft wait too.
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
- Editing a change's fork branch once its pull request is open, in the turn
  its edits were asked for and only what that turn asked for, left uncommitted
  for `push`. Every text and every upstream action
  still waits.
- Applying a review round's findings to a pull request the reviewer authored, in
  the round's own turn, per *Own PR* in `skills/review-modes.md`: to a worktree
  of the pull request's head repository, then committed and pushed there on
  `push` once the local CI is green; the revised body waits for `post`. What that
  mode holds back still waits, an observable behaviour change, a fix to a defect
  predating the branch, a design decision, each named in the handover, except
  a `## Not fixed` item step 5 of *Fix* in `skills/change.md` allows, which is
  applied within that step's limits.
- Running a review through the workflow runner,
  `scripts/workflows/review-pipeline.js` by `scriptPath`, per step 4 of
  `skills/review.md`. The stages are agents by design: a serial round holds
  every tool result in one thread and re-reads it on every later call. The
  harness asks for a word before a workflow; this is that word, standing. A
  round that runs serially anyway names the reason in its round note.
- Posting the draft a request produces, where that request carries `post`:
  finish the work, apply every correction it turns up, a review finding's
  included, then post in the same turn and show the sent text. Work the
  request ran in the background posts in the turn its last notification
  opens, where nothing the user typed since ended its word. A corrected
  draft never goes back for a second word; the word still covers that one
  artifact and no other.
- Merging the one pull request a `review merge` names, in the turn its round
  and every pass after it end approving it, per that flag in
  `skills/commands/ws/review.md`: another author's, at the head the round
  read, and nothing else the word could reach.
- Committing, pushing, opening, readying and merging the fix a `fix quick`
  finishes, on a repository the user's login owns that is no fork, in the
  turn its round approves it, per that argument in
  `skills/commands/ws/fix.md`, overriding the `Still waits` column of
  *Standing words* in the workspace `AGENTS.md` for that one merge. A
  condition that file names failing holds what has not yet gone and goes to
  the user.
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
