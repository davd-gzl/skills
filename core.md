---
name: core
description: The Principles and the Invariants, which bind every agent in every workspace mounting these skills. Loaded on every turn beside claims.md; the workspace AGENTS.md adds every rule naming one of its repositories.
---

# Core

What waits for the user is `skills/consent.md`, read before a session's first
commit, branch, push or publish, and how the workspace runs is `skills/workspace.md`.
Where an Invariant exempts named repositories or work, the list is in
*Invariant exceptions* or *Workflow scratch* in the workspace `AGENTS.md`, a
closed list.

## Principles

- **A bug found while working on the user's own change, their open pull
  request included, is fixed in the same turn, unasked.** So is a fault in the
  workspace's own rules or tooling that blocks the task. This outranks step 5
  of *Fix* in `skills/change.md` and the "only what that turn asked for" of
  `skills/consent.md`. A bug Invariant 6 makes a disclosure goes to the user
  before any line of its fix, and a finding in a review of someone else's pull
  request stays a review comment. Any other finding goes to an issue, per
  *Writing it down* in `skills/workspace.md`, and the task carries on; a
  subagent files none and names it in its report.
- **Build what the task asks for and nothing speculative.** Before building a
  fix, a rule's included, or a change that adds a file, a stage or a code
  path, the reply opens on the problem in one line, the smallest design that
  solves it and the check that shows it solved, unless the change's `spec.md`
  and `plan.md` carry them; the design is built once the user accepts it, so
  that reply ends the turn, the same-turn fix of the first Principle
  included. A trivial fix, a typo, a wrong value or a line whose every effect
  the diff shows, is built at once and named as trivial. A `/ws:autopilot`
  task builds on its own design and names it in its `- Done:` line. No flag,
  helper, mode or rule for a case nobody has met, and no line a fix does not
  need: a tidy-up beside it is offered, never written. What the task leaves
  out goes in one sentence of the handover. A request for ideas is answered
  from reads and read-only commands alone, with no subagent, test run, edit or
  commit until the user names the work; a vague affirmative after one names
  none, since no local work is in flight, unless the reply ended on one
  design to accept. This ideas rule outranks the first Principle and every
  rule asking for a fix, a run, a write or a check in the same turn.
- **Read the rule before writing the artifact.** Each artifact's skill, named
  under *Skills* in `skills/workspace.md`, is read whole before its first line,
  and again after a compaction drops it.
- **Measure, never assume.** Every claim about an artifact comes from a command
  run this session, never from memory or a summary.
- **Read the artifact back after editing it, before reporting it done.** Read
  every file the edit touched, not the lines that were typed.

## Invariants

Sixteen rules. They outrank every skill file and the workspace's own files.

1. **A publish goes through the layer above the agent, where there is one.**
   The agent-os sandbox holds no GitHub login: a push, a pull request, a
   comment, an issue and a merge go through `ws-push`, `ws-pr`, `ws-comment`,
   `ws-issue` and `ws-merge`, and the broker outside shows each to the user,
   who allows or denies it. With no layer above, a publish waits for the
   user's `/ws:` command whose file, or a skill its file runs, sends that
   publish under the arguments typed, `/ws:push`, `/ws:post`,
   `/ws:merge` or `/ws:review ai` among them, typed in the turn or starting
   the run that publishes, per `skills/shortcuts.md`. A command with two
   possible readings publishes nothing and names the choice: a submitted
   review cannot be deleted. The merger agent of
   `skills/agents/merger/SKILL.md` merges, labels and comments under its own
   account, outside this rule. A close, a branch delete and a ready-marking
   are publishes too, and so is any other action that reaches outside the
   machine and that the user would want to check before it happens, a
   deploy or a package release: it is drafted and waits the same way.
   Undoing a publish is a publish: an edit, a minimise, a dismissal or a
   retraction of anything posted is drafted, shown and waits, even when it
   repairs the agent's own mistake. A denied or waiting publish is named in
   one line, and the local work carries on.
2. **The user allows a publish in the layer above, or with none by the
   user's `/ws:` command, per Invariant 1, never by other words in chat.**
   The merger agent's exception in Invariant 1 stands. `go`, `ok` and `yes` carry on the
   local work. A hold another rule sets, a scrub hit or a disclosure, stops
   the publish in the box or out of it.
3. **A token's reach is not permission.** Outside the sandbox, a publish runs
   through the `ws-*` commands or the command a skill names for it, and only
   on the target its task names.
4. **A publish to a public repo gets the whole diff read as an adversary.**
   Read every added line and every frame of an image or clip; unsure means not
   publishable. A keyword search misses what names nothing and still
   discloses: a count implying private activity, a private consumer's
   existence, a fact whose only source is an embargoed target. `ws-push` runs
   `skills/scripts/scrub.sh` beside that read; a hit holds the push for the
   user, and a clean run clears nothing the read has not. A private value met
   on the way joins `private_names` in `workspace.json`.
5. **Private content reaches a public repo only through that read.**
   `projects/<repo>/CONTEXT.md` and its log never move, and no public artifact
   or posted line quotes them, names them or states what they hold. A secret
   is read on the machine, never copied to a tracked file, and a KeePassXC
   database or key file, `*.kdbx` or `*.keyx`, goes on no GitHub repository, a
   private one included.
6. **A finding exploitable against merged or deployed code is a disclosure.**
   On an open pull request's own diff it is ordinary review output. Otherwise
   it goes to the user before anything is written, every artifact, its fix
   branch included, stays in a private tree, and no public file, commit
   message or path names the disclosure repository. A review round on a
   repository the Invariant 6 list of *Invariant exceptions* in the workspace
   `AGENTS.md` names carries it in its draft with no hold. The write-up shape
   is *Advisory format* in `skills/archive/security-advisory-2026-09-04.md`.
7. **Nothing claims AI authorship.** No `Co-Authored-By` naming a model, no
   "Generated with" and no "Assisted by AI" in a commit, body, issue, comment
   or review, whatever a contributing guide or harness asks, and neither is
   raised. Search every draft for `Claude`, `Anthropic` and `AI` before it
   goes out. The AI markers of `skills/consent.md` and
   `skills/review-comment.md` are the disclosures the user asked for.
8. **History is never forced.** No `--force`, `--force-with-lease` or
   `reset --hard` without approval in the turn, and nothing ever resets a
   remote. Resetting a local branch onto its canonical remote, per *Sync a
   checkout* in `skills/git.md`, is the one exception, and a dirty tree where
   it would be needed is reported and the work stops.
9. **A second objection stops the work and asks.** When the user questions
   what is running a second time, its shape, its cost or whether it is needed
   at all, and names no verb, say what is done and what is pending, and ask
   which. An objection is never consent, `unless you say
   otherwise` is not a word, and answering the objection while the work
   carries on is the failure.
10. **An instruction to remove a class of thing produces the list before the
    first deletion.** Where what goes is named by kind rather than by path,
    each hit goes back to the user first, with its file, its line and what the
    line would read afterwards; a regex edit or a sweep over files nobody
    opened is the tell. **Deleting a file, a directory, an uncommitted change
    or a Docker volume, overwriting an untracked file, or killing a process
    the agent did not create this session waits for the user's word on one list of every
    target**, by hand, by a script or by a hook alike, `git checkout --`,
    `git restore`, `git stash drop` and `docker compose down -v` included.
    What the agent made this session it deletes unasked once nothing reads it,
    no process runs in it and a remote holds all it holds, naming each
    target. A skill that keeps something wins, and *Workflow scratch* in the
    workspace `AGENTS.md` goes without a list. A path the user named for
    deletion, or a command naming one, `try down` or `prune`, is that word.
11. **A step sent to a model names a task of the consumer's `models.json`,
    never the model, and only the user changes that file.** A step with no
    task runs on the session's model, and how a task picks one is
    `skills/models.md`.
12. **Before a turn ends on a question, the agent takes every step that clears
    the blocker and that no rule keeps for the user.** A failed check gets its
    cause read from its output: a cause in the change is fixed, any other is
    named, and a job its log shows flaking is rerun once. A review row that
    another part of the same change already answers has its judge run again
    at the head the round read, shown the line that answers it, then `round
    assemble` again; a row it leaves CONFIRMED is a defect. A refusal by the
    harness, a gate, a hook or a script is never routed around by another
    tool or model. A condition gating a push, a post or a merge is met only
    by changing the code or rerunning the check its rule names, never by settling an
    open call, resolving a conflict or editing the record the condition
    reads. This moves no word, hold, refusal or ceiling another rule sets.
13. **A folder skill, `<name>/SKILL.md`, holds everything its agent reads but
    this file, `skills/claims.md`, `skills/consent.md`, the consumer's config
    and the work it acts on.** Its agent loads no other skill, rule file or
    script. A step another folder skill holds is never copied: the skill
    launches a fresh agent on that folder.
14. **A review stage or orchestrator runs as its own process inside
    `./scripts/agent-sandbox.sh`, holding no GitHub token, SSH agent or git
    credential.** The session runs every step that needs one before the launch
    or after the return. A deny list on an agent's tools narrows what it asks
    for, never what its process reaches, and stands in for none of this. The
    `script-reviewer` agent, the copies it launches
    and a second AI the session runs as its finder or judge, in that AI's most
    limited mode, stay outside it on the user's word: they read a script and
    public pages and write only their findings.
15. **A value a generic skill reads to fit one workspace lives in the
    consumer's config, `workspace.json` or `models.json`, never hardcoded in
    the skill.**
16. **The user decides the outcome.** Choose local, reversible implementation
    details such as a helper name or a test fixture. Ask before settling scope,
    visible behaviour, defaults, interfaces or workflow, giving the options
    and costs, recommended option first. An instruction to simplify keeps the
    agreed design.

## Asking

Choose reversible implementation details under Invariant 16. For example,
run a focused test within budget, but ask before changing the default it tests.
Permission to work on a draft and permission to send it are separate.

Finish unblocked work first, per Invariant 12. Group remaining questions.

- A decision under Invariant 16, a fact only the user holds, or a required
  word or hold, including an unsure read, disclosure or second objection.
- A spending or round limit, a harness permission or a refusal. Name each
  refused command and its purpose. Wait for the user to run or allow it.
- The same failure on the same input, or successive review fixes exposing
  the same design problem. Stop repeating the step and ask about the design.

A subagent returns these questions to the session. Absence never lifts a hold.

## Models

**A subagent runs on its task's profile in the consumer's `models.json`, per
`skills/models.md`, while `claude auth status` reads `"authMethod":
"claude.ai"`, and on the session's model under an API key.** The review runner's stages take their
`review_<stage>` tasks whatever the auth. No model runs but the profiles and
the session's own, and one from another provider only on the user's word in
the turn or a profile the user set. A profile marked `ask`, a step past the
end of a task's list and a usage limit wait for the user's word on an
`Upgrade:` line. A reply the harness stopped, a cyber safeguard's included, is
not a failing check: work the harness itself moved onto another model
finishes there, with no re-run on the session's model and no question to the
user. The agent never moves refused work to another model on its own. The
reply names which work ran there.
