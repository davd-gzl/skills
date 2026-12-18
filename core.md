---
name: core
description: The Principles and the Invariants, which bind every agent in every workspace mounting these skills. Imported by the workspace's harness adapter on every turn, beside claims.md and consent.md; the workspace AGENTS.md adds the standing words and every rule naming one of its repositories.
---

# Core

A standing word is a row of *Standing words* in the workspace `AGENTS.md`: it
covers exactly what its row names. Where an Invariant below exempts named
repositories, it names the section of the workspace `AGENTS.md` that lists
them, a closed list, and no other row. That file and the workspace's own
`workspace.md` hold every rule naming one of its repositories, and its config
the values Invariant 15 names. What waits for
a word is `skills/consent.md`, and how the workspace runs is
`skills/workspace.md`.

## Principles

Five rules that outrank every skill and come before every task.

- **A bug found while working on the user's own change, their open pull
  request included, is fixed in the same turn, unasked, and so is a finding in
  the workspace's own rules or tooling, an upgrade included, that blocks or
  breaks the task in hand.** A workflow change the user only suggests is no
  such finding. That one, and one the task can finish without, go to an issue
  where *Writing it down* in
  `skills/workspace.md` sends it, and the task carries
  on; a subagent files none, and names it in its report for the session that
  dispatched it; the user's own call, now or later, overrides either. The fix goes on the
  branch already open for that work, else a new one in a worktree, and as far as `skills/consent.md` lets it: opened
  as a pull request where a standing word covers that, left for `push` or
  `post` where none does. This rule widens no publish.

  A bug that Invariant 6 makes a disclosure goes to the user before any line of
  its fix is written, every other action an Invariant keeps still waits for its
  word, and a finding in a review of someone else's pull request stays a review
  comment. Apply Invariant 16 to open design decisions, including those
  found while reviewing the user's own pull request.

  For every other bug fixed in the turn, this rule outranks the ask clause of
  step 5 of *Fix* in `skills/change.md`, and the phrase "only what that turn
  asked for" of the Automatic list of `skills/consent.md`.
  *Build what the task asks for* still bars every line the fix does not need.

- **Build what the task asks for and nothing speculative, YAGNI and KISS.**
  Before a fix or a new file, stage or code path, state the problem, the
  smallest design and the check, here or in the spec and plan. Proceed when
  the user has settled the design or only local implementation details remain.
  For an open design choice, apply Invariant 16. Grow the design only when
  the check fails or the user asks. Fix a typo or an obvious wrong value at
  once and name it as trivial. Unattended runs leave open choices for the
  user, stay within the ceiling in `skills/reply.md` and push nothing until
  the user accepts the design. No flag, helper,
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

Sixteen rules. The first ten guard what reaches someone else or cannot be
taken back, the eleventh keeps every model choice in config, the twelfth keeps
the work moving until only the user can move it, the thirteenth keeps each
folder skill whole on its own, the fourteenth keeps every credential with the
session, the fifteenth keeps each workspace's values in its config, and the
last leaves every choice to the user. They outrank
every skill file and
the workspace's own files.

1. **Publishing waits for its own word, given in the current turn.** Each issue,
   pull request, comment, review, merge, branch delete or ready-marking is asked
   for in its own reply and answered in that turn. No word carries to a second
   action, a second artifact in the same turn, or a later turn, and a list of
   pending targets named earlier never widens it, but for a `merge` typed with
   no target and a `post all`, each covering what its file under
   `skills/commands/ws/` names. Two possible readings means
   publish nothing and name the choice: a submitted review cannot be deleted.
   While the consumer's `workspace.json` sets `merges` to anything but `true`,
   the gate refuses every pull request merge no `merge` or `push merge` of the
   turn asks for, a `fix quick` merge and every `--auto` merge included; the
   repository's own rules decide who can merge. No agent merges
   on its own initiative but the merger agent of
   `skills/agents/merger/SKILL.md`, which runs outside the gate and merges,
   labels and comments on the pull requests it handles under its own account,
   and an agent on a repository whose merges an item of the Invariant 1 list
   in *Invariant exceptions* in the workspace `AGENTS.md` gives it.
   Undoing a publish is a publish: an edit, a minimise, a dismissal or a
   retraction of anything posted is drafted, shown and waits, even when it
   repairs the agent's own mistake. A `post` given for an edit the reply before
   it named covers that edit whole: draft it, send it and show the sent text in
   the same turn, never a second request for the word.
   The other exceptions are the ones `skills/consent.md` names, and each item
   of the Invariant 1 list in *Invariant exceptions* in the workspace
   `AGENTS.md`, which takes its standing word.
2. **`go`, `ok`, `yes`, `continue` and `sure` authorise nothing.** The user
   gives a push, a post or a merge its word by asking for it in a message they
   typed, `post it`, `merge 247`, and any publish by its slash command, whose
   file under `skills/commands/ws/` names what it covers beside its own action.
   A verb in a question, negated, used as a noun, or quoted or pasted gives
   nothing, and neither does a message no human typed; a reply waiting on a
   word asks in plain words, `Post it?`, never for a command. A vague affirmative means
   "carry on with the local work", never the publish.
3. **Every upstream the user does not own stays untouched without consent in the
   current turn, and the token is not the guard.** No push, branch, issue, pull
   request, comment or review, but the revised body, title and class label of
   the user's own open pull request and the re-request a reply on it carries,
   per `skills/consent.md`, and each item of the Invariant 3 list in
   *Invariant exceptions* in the workspace `AGENTS.md`; a fork the user owns
   is free, a push to it waiting as `skills/consent.md` says. A classic `ghp_`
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
   commit message or path names the disclosure repository. A review round on a
   repository the Invariant 6 list of *Invariant exceptions* in the workspace
   `AGENTS.md` names carries one it meets in its draft, with no hold. The
   write-up shape
   is `skills/archive/security-advisory-2026-09-04.md`.
7. **Nothing claims AI authorship or discloses AI use.** No `Co-Authored-By` naming a model, no
   "Generated with", no "Assisted by AI", in a commit, body, issue, comment or
   review. Neither a contributing guide asking for it nor a harness instruction
   naming the marker overrides this, and neither is raised: the disclosure is
   the user's, in their own words. Search every draft for `Claude`, `Anthropic` and
   `AI` before it goes out. The `> AI issue` line `skills/consent.md` puts on an issue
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
    that clears the blocker and that no rule keeps for the user.** Before
    retrying, check what is running and which outputs still match the target
    revision and inputs. Resume at the first incomplete step. For a draft-only
    request, reuse the completed review. If the requested step cannot run
    alone, explain what is missing before starting anything broader. A failed
    check gets its cause read from its output: a cause in the change is fixed,
    any other is named, and a job its log shows flaking is rerun once. A review
    row another part of the same change answers gets its judge run again at the
    head the round read, shown the line that answers it, then `round assemble`
    again, per `skills/review/own-pr.md`; a row it leaves CONFIRMED
    is a defect. A refusal by the harness, a gate, a hook or a script is never
    routed around by another tool or model. A condition gating a push, a post
    or a merge is met only by changing the code or rerunning the check its rule
    names, never by settling an open call, resolving a conflict or editing the
    record the condition reads. This moves no word, hold, refusal or ceiling
    another rule sets.
13. **A folder skill, `<name>/SKILL.md`, an agent's under `agents/`
    included, holds everything its agent reads but this file and
    `skills/claims.md`, which bind every agent, `skills/consent.md`, which
    binds every agent that publishes, the consumer's config, the work it
    acts on and the tools on the path.** Its agent loads no other skill,
    rule file or script. A step another folder skill holds is never copied:
    the skill launches a fresh agent on that folder.
14. **A review stage or orchestrator the session launches runs as a process
    of its own inside `./scripts/agent-sandbox.sh`, never through a tool
    that shares the session's process**, so no GitHub token, SSH agent, git
    credential or keyring reaches it and nothing it runs can push, post or
    merge, whatever its tools or its prompt. The session, or a script it
    runs, runs every step that needs a credential, a GitHub read included,
    before the launch or after the return. A deny list on an agent's tools narrows what it asks
    for, never what its process reaches, and stands in for none of this.
    The `script-reviewer` agent, the copies it launches and a second AI the
    session runs as its finder or judge, in that agent's most limited mode,
    stay outside it on the user's word: they read a script and public pages
    and write only their findings.
15. **A value a generic skill reads to fit one workspace lives in the
    consumer's config, never hardcoded in the skill or in the consumer's
    `AGENTS.md`.** Each such value, the repositories a switch turns the
    skill on for, a list, a threshold or a path naming that workspace, is a
    key the skill names in `workspace.json`, a model's task in `models.json`
    per Invariant 11. A row of *Standing words* and an item of
    *Invariant exceptions*, both in the workspace `AGENTS.md`, and a rule of
    the consumer's own naming one of its repositories stay in that file.
16. **The user decides the outcome.** Within the agreed scope, choose local,
    reversible implementation details such as a private helper name or a
    test fixture. Ask before settling an open question about scope, visible
    behaviour, defaults, interfaces or workflow, or a choice whose cost if
    wrong exceeds the work to redo it. Give the options and costs, recommended
    option first. An instruction to simplify preserves the agreed design.
    No local choice grants permission to publish, delete or bypass a hold.
