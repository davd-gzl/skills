---
name: authoring
description: Use when adding, editing, or removing a rule in any AGENTS.md, harness dotfile, or skill file. Defines where a rule lives, the shape it takes, and what it displaces.
---

# Authoring a rule

Every rule costs attention on every turn that loads it, and the corpus is read
by a model with a finite budget for it. What decays is the set loaded at once:
past a few dozen rules in one context the reader samples, omission first, and a
file that holds every rule ever written enforces none of them. So a rule earns
its place against the rules already loaded beside it, and adding one is a trade.

Every skill has one goal beside its task: the same decision in fewer turns. A
turn re-sends the whole context, so the turn count times the context is the
cost, and output tokens are the minor term. A rule that cuts words and adds a turn has
raised the cost; one that batches reads, hands a value the agent would have
fetched, or settles a step in one call has cut it. The decision stays equal or
the rule is not an upgrade: the outcome table, the finding set and the reply's
own numbers say whether it did, never the rule's wording. State the turns a
rule removes beside its estimate, per *A change to the run's shape*.

## Where it goes

Every rule, script, hook, tool, workflow and template that names nothing
private lives in `skills/`, whichever tree it was first written in: one the
Invariant 4 read of `skills/core.md` clears is one another workspace could use
as it stands. Of those kinds, the consumer's tree keeps only what names it,
its repositories, accounts, models, machines, people and standing words, and
each value a generic file reads through a config key that file names, per
Invariant 15 of `skills/core.md`. A
record is none of those kinds and stays where its row below puts it: a
`plan.md`, a `claims.md`, a review round, and a `CONTEXT.md`, which Invariant 5
never moves.

| The rule is about | It lives in |
| --- | --- |
| A guard binding every task on an action that cannot be taken back, a publish, a push, a delete, a rewrite | The Invariants section of `skills/core.md`, naming no repository; the repository a guard names goes in the workspace `AGENTS.md` |
| The model a step runs on | A key in the consumer's config, which the rule names, per the Invariants of `skills/core.md` |
| What waits for a word, whatever the task, and which repo a push may reach | `skills/consent.md` for the rule; each repository's standing word in the workspace `AGENTS.md` |
| One task, whatever the repository: reviewing, drafting a body, filing an issue, a guard on a step only that task takes included, a wait for a word aside | The matching `skills/<task>.md` |
| Visible prose of any kind | `skills/writing-style.md`, which every other skill defers to |
| What the user types and what it starts | `skills/shortcuts.md`, and each command's file under `skills/commands/` |
| How the thinking before a reply is written, which a model whose thinking effort sets skips | `skills/thinking.md`, its `effort-set` patterns naming the models it is left out for |
| The shape of a reply to the user | `skills/reply.md` |
| What a claim must rest on, for every agent | `skills/claims.md` |
| One repository: its merge style, its CI, its glossary, its boot recipe | `projects/<repo>/AGENTS.md` |
| How a workspace runs: its layout, which skill a task takes, where a finding is logged, how a command is run | `skills/workspace.md`; what names one workspace, its repositories, its machine, its services, what its session start does, goes in that workspace's own `workspace.md`, and a value a generic skill reads in its config, per Invariant 15 of `skills/core.md` |
| What this machine can do | No file. It is a command, see *Capabilities* in the workspace's own `workspace.md` |
| A rule a harness offers to keep in its own memory store | No file it owns. The corpus holds every rule, so it takes whichever row here names its subject |
| A choice, a fact or a design the user decided beyond one change's open call, for one project or all, its answer to a question included | The record the `user_decisions` key of the consumer's `workspace.json` names, in the user's own words with the date and the scope, one entry each, replacing in place the entry it contradicts, so it holds one answer per question; `skills/scripts/decision-check.py` holds it to its format |
| A measured fact, a pick on one change's open call, the state of the work, the user's priorities | The change's `plan.md`, the round's `claims.md`, a config doc: files the checkout carries to any device, never a harness store the next machine lacks. A fact about one repository takes the `projects/<repo>/AGENTS.md` row instead |
| A published result from outside this workspace that a later session reuses | `skills/knowledge/`, one finding per file: its conditions, a `Source:` line that is the paper or the post, and a `Changes:` line naming the rule it shaped; the rule itself names none of it. A number this workspace measured on its own rounds is never one, and neither is anything a reader would reach from the code in a minute: those go in the round's `claims.md` and its retro, where the next round re-measures them. One exception: a model's measured behaviour on a review stage goes in that model's note under `skills/knowledge/models/`, under `## Measured here`, with its date, its sample and its limits, since the next `models.json` choice reads it there |

One home each. A rule worth stating in two files is one rule stated in the
broader file and linked from the narrower, and the lint reports the copy. A
prompt delegating a task to an agent names the skill file and never restates
its steps. It opens on the user's own words for that task, quoted verbatim,
before any instruction of the delegator's, since a paraphrase loses what the
user meant: a subagent prompt, a workflow agent's prompt and a session brief
alike.

## The shape

Name the action, not only its absence. `Push the submodule in the command that
commits it` beats `never leave a submodule commit unpushed`: the first says what
to type, and a reader takes a prohibition for the action it names often enough
that the negative form stays only where no action replaces it, a publish that
must not happen having none. The corpus health table counts how far that has
drifted.

Put what matters first and last. A reader weighs the opening and the close of a
file and loses the middle, so the rule whose violation costs most opens its
section, the one read at the close ends it, and the middle holds what a reader
can miss once.

Open with the trigger. The first clause says when the rule fires, so a reader
whose task does not match skips the rest in one glance. `Before pushing a parent
that moved a gitlink, confirm the commit resolves on the submodule's remote.` A
rule whose trigger is every turn belongs in Invariants or nowhere.

One rule, one bullet. A bullet carrying two rules is followed for whichever half
the reader sampled. Split it.

State it, then stop. The reason belongs in the rule only where the reader would
otherwise apply it wrongly. What does not belong: the session that produced it,
the sha it was found on, the date, what was tried first, the knowledge file or
the paper behind it. That record is the artifact's, a `plan.md`, a `claims.md`,
a commit message.

Keep a rule general and leave the how to the agent's judgment. A fact the
agent cannot measure alone, a choice the user made and a guard on what cannot
be undone stay specific.

**A rule is read by someone with only the rule.** The command that settles it
stays, since they can run it; the story around it goes, since they cannot reach
it. A pull request number, a round, a draft that once anchored wrongly, who
found it and what an earlier version of this entry claimed each send the reader
somewhere they have no reason to go, and the rule still has to work when they do
not. Write the trigger, the action and the tell, then the command.

Read a new rule against the mistake that earned it, and keep it only if it
forbids what you did. A rule drafted in the turn it was earned comes out shaped
to excuse that turn: `may`, `where justified`, `unless the context differs`
license the next reader instead of constraining them. Write the one that would
have stopped it.

Write what a measurement means, and the command, never the reading. A count, a
duration or a version frozen into a rule is right on the day it is taken and
wrong afterwards, while the reader trusts it because it is specific. Keep the
conclusion it supports and name the command that prints it fresh.

Key a rule on the property a count stands for, never on the count as a limit. A
ceiling on lines, files, agents, minutes or shell commands admits a change on
one reading of the count and refuses it on another, and says nothing about what
the change reaches. Name the property, a consumer outside the package, a
surviving Warning, a command that changes what a later session reads, and the
command that prints it. The three counts of `skills/writing-style.md` measure a
sentence, not the work, and stay.

Bold is a rank, not a voice. It marks the rules whose violation cannot be
undone, and nothing else in a skill file; when most bullets are bold the file
has stopped ranking and the reader is back to sampling. The health table prints
the share.

Write the reader's words, per `skills/writing-style.md`. Every rule here is read
by someone who has not seen the incident behind it.

A rule that names a new home for visible prose names the writing-style section
it defers to. Its reader stops at the new rule and takes it as the whole spec
for that place, so what `skills/writing-style.md` already requires there, the
link on every named thing for one, is lost unless the rule points at it.

## A skill file

The reader is a model that samples what it reads, so the file is shaped for
one pass.

- Frontmatter first, `name` and `description`, the description naming what
  the file produces and every situation that reaches it, with no `I` or `you`,
  since the harness injects it into the system prompt. The harness picks a
  file from that line alone and leans toward not picking, so a situation the
  description leaves out never reaches the file; the body never restates when
  to use it.
- A file the harness loads as a skill keeps at most its head after a
  compaction, and an older one can be dropped, so the steps its task needs on
  every turn sit in that head, ahead of the sections read once.
- One term per thing, across the file and the files it links: a second word for
  the same thing is read as a second thing.
- One worked example before the rules it governs, at the head of the file and
  of every section showing a part the head one does not. Never two for the same
  rule: a second is read as the rule's whole range.
  `skills/pr-body.md` opens each section on the template a body fills, and
  fills the first one in once.
- The prose under an example carries only what the example cannot show, and
  semantics come first: the shape, the command, the values. A sentence restating
  what the block above already displays is the one to cut.
- A table of contents at the head of a file a reader opens for one section:
  one line per section naming the moment it is read.
- A subagent carries
  every `CLAUDE.md` import on every call, so only a file whose rules bind every
  agent, or every agent that publishes, is imported, `skills/core.md`,
  `skills/consent.md` and `skills/claims.md`;
  a file only the user's
  chat needs comes whole through a SessionStart hook, which reaches that session
  and no subagent.
- A subagent gets the skills its own artifact needs and no others. It answers
  the parent and never the user, so neither the words the user types nor the
  register reaches it: no dispatch prompt names either, and `reply.md`
  is imported by nothing for that reason. A dispatch names the task
  skill, and `skills/writing-style.md` where the artifact is prose.

## A project's file

`projects/<repo>/AGENTS.md` holds what was measured about one repository. Read it
before the first task there, and write to it in the same turn a fact is measured,
unasked. Never offer the recording as a next step.

- Conventions, each with the command that produced it: merge style, commit
  granularity, subject and body shape, changelog placement and selection, issue
  title style, which CI signals lie, every trap that cost a round. A convention
  read off the repository's documentation, or inferred from its commit format, is
  not measured.
- A glossary, filled while first reading the code: the term the codebase
  uses, the words a reader outside the project has for the same thing, and the
  few where the project's own name is unavoidable. Fill it during that first
  read, never while editing a draft, because a term stops looking like jargon to
  whoever just read the file defining it. Every posted string then takes its
  words from the right-hand column, per *Write the reader's words* in
  `skills/writing-style.md`.
- What a session cost to find: how the project runs locally, the fixture or
  seed data a manual test needs, the version and system package a build required,
  the error a wrong one prints. Each entry carries its symptom, so the next
  session recognises the failure before diagnosing it again.

A delta file for a skill sits beside these, short, opening by naming the core
file it overrides.

## A project's context

`projects/<repo>/CONTEXT.md` holds what the user knows about one repository and
no command measures: where the project stands, what it is for, how each person
on it works, and the pace a review takes from that. It is loose on purpose, a
line per fact in the reader's words, so it fits every project and every person
rather than one. Create it on the first task in a project, unasked, from what
the user has said, and write to it in the turn a fact arrives: the user states
it, or a round observes it, an author asking twice for the same thing for one.
A fact with a command behind it goes to `AGENTS.md` beside it instead.

- Where the project stands: the phase, a launch weeks away or a quiet
  stretch, and what it is trying to become, in two or three lines.
- The people: one line per login, how they work and what they want from a
  review, a test in every finding, no nits, the decision in the first line.
- The review pace: what the phase sets, in the terms *Cost* in
  `skills/review.md` reads: how many rounds, how fast, on which path.

The file is private, per Invariant 5 in `skills/core.md`. Every change
to it gets a dated entry at the top of `context-log.md` beside it, one or two
lines, what changed and where it came from, so the next session sees what the
project looked like before.

## What a new rule displaces

The corpus grows on its own and shrinks only on purpose. Before a commit adds
words to the rule files, as the hook running `skills/scripts/rule-growth.py`
counts them, get the user's agreement in this turn: a rule they ordered is that
agreement, and otherwise ask, naming what the commit adds. The agreement puts
`Grows: <why>` on the commit, unasked fixes included, and the script refuses a
growing commit without one, except a merge and a commit leaving its branch with
no more words than both where it forked and the default branch's tip. No hook
counts a `projects/<repo>/AGENTS.md`, so a line written there needs none.

When the user orders a rule, weigh its design before writing it: write the
shape the agent would recommend, and in the same reply give each other shape
with its cost, a gate against a line of prose for one, so one word swaps it. A
rule the user only suggests takes *Writing it down* in `skills/workspace.md`.

A rule leaves when any of these holds:

- A script or a linter now enforces it. The rule becomes a line in that script.
- Two rules say the same thing in different words. Keep the one whose trigger is
  clearer and delete the other, rather than cross-referencing them.
- It is a narrow case of a broader rule already present. Widen the broader one
  if it does not quite cover it, then delete the narrow one.
- It names a file, flag, script, or service that no longer exists. Check before
  believing it: `git grep` the name.
- It restates what the tool already refuses to do.

A mistake a rule already forbids gets a check, never more words. Before writing
a rule for a correction, grep the corpus for the rule it breaks. Where one
exists, the fix is a script, a hook or a lint that fires on the miss, or
nothing: a rule that was missed is sampled out, and a longer one is sampled out
sooner.

Size never splits a file. A section that fires at a different moment from the
rest of its file, a reply beside repository rules, booting beside reviewing, is
its own file where an edit to it never needs the rest, read when that moment
comes and named in the index; otherwise it stays, named in the file's table of
contents.

A number in a rule is read by what it counts. A count of words rations them, and
the only way to meet it is to delete words that carry meaning: never write a
ceiling on words, in a skill or in a script, for a rule, a reply, a pull request
body or any other artifact, and delete one wherever it is found, a ratio like
articles per hundred included. The rule files' total is the one exception,
met by removing whole rules as above. A count of sentences, lines or items sets
the shape of a bounded artifact, where meeting it means writing a different
thing rather than shaving the same one: `1-3 sentences` in a draft's template,
two lines for a code comment, three or four for a fixture's header and one
visible sentence per review section all stay.

## Contradictions

Two rules that cannot both be followed cost a decision on every turn, and the
model resolves them silently, differently each time. Resolve them in the file.

Precedence, when a conflict survives a rewrite:

1. The user's instruction in the current turn.
2. The Invariants and Principles of `skills/core.md`.
3. The workspace `AGENTS.md`, whose standing words reach only as far as the
   Invariants let them, and whose narrowing of `skills/consent.md` wins.
4. `skills/consent.md`.
5. `projects/<repo>/AGENTS.md`, the delta for the repository being worked in.
6. The task skill in `skills/`.
7. `skills/writing-style.md` for prose, which the task skill defers to.

A skill that means to override the layer above says so in the rule itself,
naming what it overrides and where. An override nobody wrote down is a
contradiction wearing a hat.

## Measuring a rule

A wording whose effect is in doubt is measured before it lands, the whole run
designed before the first call: isolation flags first, `--tools ""
--strict-mcp-config --disable-slash-commands --setting-sources ""`, since a
plugin hook or a skill injection contaminates every answer and `--bare` drops
OAuth; every variant in one run at effort `medium`; one blind judge pass, labels
hidden and order shuffled, on single-pass readability and substance kept.
`skills/archive/chat-register/` holds a harness for such a run.

A published result is one measurement on its own models, benchmarks and date:
the knowledge line carries those conditions beside its number, and a rule drawn
from it is measured here before it is trusted.

## Editing this corpus

- `skills/` is the canonical repository the `skills_repo` key of the
  consumer's config names, mounted as a submodule in every workspace. Edit it
  on a branch and land it by pull request, per *Where a push goes* in
  `skills/git.md`, never in a copy.
- **`skills/` is public and generic, usable by anyone: no repository name but
  a source a skill cites and a placeholder such as `owner/repo`, no secret, no
  private name and no local path in any file, commit message or issue here.**
  A repository name ties a skill to one consumer, and a token, a hostname, a
  person, a round number or an absolute path is disclosed the moment it is
  pushed. A fact naming one consumer lives in that consumer's tree,
  `AGENTS.md`, `workspace.md`, `workspace.json` or `projects/<repo>/AGENTS.md`, and a skill
  names that file, never the value. `skills/scripts/scrub.sh` runs from the
  pre-push hook over every line a push adds and refuses the push on a secret or
  a private name it matches;
  `--tree` reads the whole tree the same way.
- `README.md` is for a person and no agent reads it: it explains the architecture
  to whoever opens the repository, and every rule an agent follows lives in a
  skill file. A rule only README states is a rule nothing enforces, and a lint
  hit pairing README with a skill file is the explainer restating the rule, not a
  copy to break.
- Read the whole file before changing a rule in it. A range read against the two
  sections a task seems to need is how a section gets missed.
- Re-read after `git -C skills log -1` shows a commit that was not there before.
  Another session moves the pin mid-turn.
- During other work, a rule that proves unclear, missing or wrong, or a step
  the work showed a skill should obviously have taken, is fixed in the skill in
  that turn only where it blocks the task or the user asks for that fix, per
  *Where it goes* and *The shape*, in a commit of its own once the review below
  ends. Any other is filed where the consumer's own rules send a finding put
  off, once a search of what is filed there finds none naming it, and the task
  carries on.
- A rule resting on a published result from outside this workspace gets that
  finding into `skills/knowledge/` in the same commit, per *Where it goes*.
- A knob, a stage or a word that a change renames is grepped across `skills/`,
  `scripts/workflows/` and the README before the commit, since the old shape
  stays stated wherever the grep is not run.
- Before a change to `skills/` goes to a fresh agent's review, run `/simplify`
  once over the diff that change adds, with the skills worktree's absolute path
  in its argument and each new file `git add -N`'d so the diff shows it; a harness
  without `/simplify` hands the same cleanup to a fresh agent. Save the state
  before it and revert an edit no finding names, as step 9 of *Fix* in
  `skills/change.md` does. A change that ran step 9 takes no second pass, and
  a hotfix's one fresh read stands for it, per the hotfix form in that file.
- Run `./scripts/rules lint` over every file the edit touched, plus `core.md`,
  `consent.md` and the workspace root `AGENTS.md`, and fix what it reports rather than narrowing what it reads.
  It warns, so a rough rule lands and a later pass fixes it, and blocks only a
  folder skill naming a file outside its folder, per Invariant 13.
- **Before a change to a rule file, or a script or hook a rule names, is
  pushed, review it.** Hand a fresh agent the diff and the change's purpose,
  never the author's conclusions; it runs only commands that write nothing and
  returns each defect with the command that shows it. Fix what it finds. A
  change moving what an agent may push, post or delete unasked takes a second
  fresh pass over the fixed diff, unless the first found only minor defects;
  any other takes the one pass. What the last pass finds is fixed, and the
  change lands. Until then it stays uncommitted, overriding every same-turn
  commit rule, and the reply to the Stop hook asking to commit `skills/` names
  the open review.
- When the user ordered the change's design, or one read of its whole diff
  settles it, a moved line, a renamed word, a sentence matched to the rule it
  restates, the author reads that diff once inline in place of the fresh
  agent, fixes what the read finds, and the change lands. The reply says no
  fresh agent reviewed it. A simple change moving what an agent may push, post
  or delete unasked still takes the fresh agent.

## A deterministic step is a tool

A step whose answer a program can compute is a tool under `tools/`, named by
the skill and never asked of a model: resolving a link at a sha, re-anchoring a
line through a diff, ranking files, cutting a diff into bundles, writing a table
from verdicts, checking that a cited line exists, counting, sorting,
deduplicating by key. A model does such a step slowly, at a price, sometimes
wrongly, and a wrong table nobody can reopen is worse than none; the tool does
it in a second, the same way every time, and its test pins the way. The rule
holds where the step is small: a check the writer runs costs one call, a check
the model is trusted to have done costs the reader.

- When a skill's step reads as "list", "resolve", "rank", "cut", "join", "count" or "check that", ask what the input and the output are; if both are files, it is a tool.
- The tool exits non-zero on what it finds and the skill says what the agent does with the exit, so a miss is never a line in prose the next stage may skip.
- The skill names the command with its arguments and reads nothing the tool already settled; the crate's README carries the contract and the tests carry the examples.

When writing a script that deletes what someone else may have made, have it
delete only what it shows exists elsewhere, a commit on a remote or a file a
build recreates, and keep everything it cannot show: a list of cases to spare
misses the case nobody listed. Its header names every kind of file it deletes
unshown, and its delete runs only on the user's word, per Invariant 10 in
`skills/core.md`.

A write gets a verb; a read stays free. Changing a tracked artifact goes
through a named script under `scripts/`, never a shell line composed in the
turn: committing, pushing, posting, filing a finding, tagging a draft,
sweeping a round. A file's text changes through the Edit tool, so the user
reads it as a diff, never through `sed`, a redirect or a Python write. A shell line is written once, from memory, under no test, and
its next reader cannot tell a deliberate choice from a typo. Reading stays
unrestricted, `grep`, `git log`, a count, a probe: the Principles ask for a
measurement taken this session, and a verb nobody wrote yet is no reason to
answer from memory. Where a write has no verb, write the verb.

## A change to the run's shape

A rule that moves a stage, a tier, a cap, a batch, a read order or an agent
count is handed over with its estimate: turns per agent, output tokens, cache
read, cache write and minutes per round against the last measured round, as
`./scripts/review-plan.py` projects them, and the direction of the finding
rate, each a number and each marked estimate until the outcome table measures
it. An estimate in output tokens alone measures the minor term:
`./scripts/review-retro.py <workflow dir>` prints each stage's output tokens,
cache read and cache write from a Workflow tool round's transcripts, and the
`cost` of each call in `<round dir>/models.json` the dollars a run-local round
billed. A change with no estimate is a change nobody can judge.
