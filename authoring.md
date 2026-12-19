---
name: authoring
description: Use when adding, editing, or removing a rule in any AGENTS.md, harness dotfile, or skill file. Defines where a rule lives, the shape it takes, and what it displaces.
---

# Authoring a rule

Every rule costs attention on every turn that loads it. Past a few dozen rules
in one context the reader samples and omits, so a rule earns its place against
the rules already loaded beside it, and adding one is a trade.

Every skill also aims at the same decision in fewer turns. A turn re-sends the
whole context, so a rule that cuts words but adds a turn has raised the cost.

## Where it goes

Every rule, script, hook, tool and template that names nothing private lives
in `skills/`. The consumer's tree keeps only what names it, and a generic file
reads each such value through a config key, per Invariant 15 of
`skills/core.md`.

| The rule is about | It lives in |
| --- | --- |
| A guard on an action that cannot be taken back | The Invariants of `skills/core.md` |
| The model a step runs on | A key in the consumer's config, which the rule names |
| What waits for the user, whatever the task | `skills/consent.md` |
| One task, whatever the repository | The matching `skills/<task>.md` |
| Visible prose of any kind | `skills/writing-style.md`, which every other skill defers to |
| What the user types and what it starts | `skills/shortcuts.md`, and each command's file under `skills/commands/` |
| How the thinking before a reply is written | `skills/thinking.md` |
| The shape of a reply to the user | `skills/reply.md` |
| What a claim must rest on | `skills/claims.md` |
| One repository: its merge style, its CI, its glossary, its boot recipe | `projects/<repo>/AGENTS.md` |
| How a workspace runs | `skills/workspace.md`; what names one workspace goes in its own `workspace.md` |
| A measured fact, a decision, the state of the work | The change's `plan.md` or the round's `claims.md`, never a harness memory store |
| A published result a later session reuses | `skills/knowledge/`, one finding per file, with its conditions, a `Source:` line and a `Changes:` line |

One home each. A rule worth stating in two files is stated in the broader file
and linked from the narrower, and the lint reports the copy. A prompt
delegating a task names the skill file and never restates its steps. It opens
on the user's own words for that task, quoted verbatim, before any instruction
of the delegator's: a subagent prompt, a workflow agent's prompt and a session
brief alike.

## The shape

Name the action, not only its absence: `push the submodule in the command that
commits it`, not `never leave a submodule commit unpushed`.

Put what matters first and last. A reader weighs the opening and the close and
loses the middle.

Open with the trigger, so a reader whose task does not match skips the rest.

One rule, one bullet.

**A rule is read by someone with only the rule.** Write the trigger, the action
and the command that settles it. A reason goes in only where the reader would
otherwise apply the rule wrongly; the session, sha or paper behind it goes in a
`plan.md`, a `claims.md` or a commit message.

Keep a rule general and leave the how to the agent's judgment. A fact the agent
cannot measure alone, a choice the user made and a guard on what cannot be
undone stay specific.

Keep a new rule only if it forbids the mistake that earned it.

Write what a measurement means and the command that prints it, never the
reading: a frozen count or version is wrong the day after. Key a rule on the
property a count stands for, never on the count as a limit.

Bold marks only the rules whose violation cannot be undone.

Write the reader's words, per `skills/writing-style.md`. A rule that names a
new home for visible prose names the writing-style section it defers to, since
its reader takes the new rule as the whole spec for that place.

## A skill file

- Frontmatter first, `name` and `description`. The description names what the
  file produces and every situation that reaches it, with no `I` or `you`. The
  harness picks a file from that line alone, so a situation it leaves out never
  reaches the file; the body never restates when to use it.
- A loaded skill may keep only its head after a compaction, so the steps its
  task needs on every turn sit there, ahead of the sections read once.
- **A skill depends on no one harness.** It names what it needs, a web search,
  a sub-agent, a shell, and gives a mechanism only one harness has only as that
  harness's way, beside what to do where it is missing.
- One term per thing, across the file and the files it links.
- One worked example before the rules it governs, never two for the same rule.
  The prose under it carries only what the example cannot show.
- A file a reader opens for one section starts with a table of contents, one
  line per section naming the moment it is read.
- A subagent carries every `AGENTS.md` import on every call, so only files
  binding every agent each turn are imported: `skills/core.md` and
  `skills/claims.md`. A file only the user's chat needs comes through a
  SessionStart hook.
- A subagent gets the skills its own artifact needs and no others. A dispatch
  names the task skill, and `skills/writing-style.md` where the artifact is
  prose.

## A project's file

`projects/<repo>/AGENTS.md` holds what was measured about one repository. Read
it before the first task there, and write to it in the turn a fact is measured,
unasked.

- Conventions, each with the command that produced it: merge style, commit
  shape, changelog placement, issue title style, which CI signals lie, every
  trap that cost a round. A convention read off the docs is not measured.
- A glossary, filled during the first read of the code: the codebase's term and
  the reader's words for the same thing. Posted text takes its words from the
  reader's column.
- What a session cost to find: how the project runs locally, the fixture a
  manual test needs, the version a build required, each with the symptom a
  wrong one prints.

A delta file for a skill sits beside these, opening by naming the file it
overrides.

## A project's context

`projects/<repo>/CONTEXT.md` holds what the user knows about one repository and
no command measures, a line per fact in the reader's words. Create it on the
first task in a project, unasked, and write to it in the turn a fact arrives.
A fact with a command behind it goes to `AGENTS.md` instead.

- Where the project stands: its phase and what it is trying to become.
- The people: one line per login, how they work and what they want from a
  review.
- The review pace, in the terms *Cost* in `skills/review.md` reads.

The file is private, per Invariant 5 in `skills/core.md`. Every change to it
gets a dated line at the top of `context-log.md` beside it: what changed and
where it came from.

## What a new rule displaces

Before a commit adds words to the rule files, as
`skills/scripts/rule-growth.py` counts them, get the user's agreement in this
turn: a rule they ordered is that agreement, and otherwise ask, naming what
the commit adds. The agreement puts `Grows: <why>` on the commit, and the hook
refuses a growing commit without one. No hook counts a
`projects/<repo>/AGENTS.md`.

When the user orders a rule, write the shape you would recommend and name the
others with their cost, so one word swaps it.

A rule leaves when:

- A script or a linter now enforces it.
- Another rule says the same thing. Keep the one with the clearer trigger.
- A broader rule covers it. Widen the broader one if needed.
- It names a file, flag, script or service that no longer exists. `git grep`
  the name first.
- The tool already refuses what it forbids.

A mistake a rule already forbids gets a check, never more words. Grep the
corpus for the rule it breaks; where one exists, the fix is a script, a hook,
a lint or nothing.

Size never splits a file. A section that fires at a different moment from the
rest of its file becomes its own file, named in the index.

Never write a ceiling on words, in a skill or a script, for any artifact: the
only way to meet one is to delete words that carry meaning. Delete one wherever
it is found, a ratio like articles per hundred included. The counts the lint
prints, words per rule, negations and bold, are information: a cut made to
move one goes to the user first. The rule files'
total is the one exception, met by removing whole rules. A count of sentences,
lines or items that shapes a bounded artifact stays.

## Contradictions

Two rules that cannot both be followed get resolved in the file, never left to
the model. Precedence, when a conflict survives a rewrite:

1. The user's instruction in the current turn.
2. The Invariants and Principles of `skills/core.md`.
3. The workspace `AGENTS.md`.
4. `skills/consent.md`, and the Asking and Models sections of `skills/core.md`.
5. `projects/<repo>/AGENTS.md`.
6. The task skill in `skills/`.
7. `skills/writing-style.md` for prose.

A skill that overrides a layer above says so in the rule, naming what it
overrides and where.

## Measuring a rule

A wording whose effect is in doubt is measured before it lands: every variant
in one isolated run, then one blind judge pass. `skills/archive/chat-register/`
holds a harness for it.

## Editing this corpus

- `skills/` is the canonical repository the `skills_repo` key of the
  consumer's config names, mounted as a submodule in every workspace. Edit it
  on a branch and land it by pull request, per *Where a push goes* in
  `skills/git.md`, never in a copy.
- **`skills/` is public and generic, usable by anyone: no repository name but
  a source a skill cites and a placeholder such as `owner/repo`, no secret, no
  private name and no local path in any file, commit message or issue here.**
  A fact naming one consumer lives in that consumer's tree, `AGENTS.md`,
  `workspace.md`, `workspace.json` or `projects/<repo>/AGENTS.md`, and a skill
  names that file, never the value. `skills/scripts/scrub.sh` runs from the
  pre-push hook and refuses a push adding a secret or a private name it
  matches; `--tree` reads the whole tree.
- `README.md` is for a person; every rule an agent follows lives in a skill
  file.
- Read the whole file before changing a rule in it.
- Re-read after `git -C skills log -1` shows a commit that was not there
  before: another session moved the pin.
- A rule that proves wrong during other work is fixed in that turn only where
  it blocks the task or the user asks, in a commit of its own once the review
  below ends. Any other is filed where the consumer's rules send a deferred
  finding, once a search finds none naming it.
- A renamed knob, stage or word is grepped across `skills/` and the README
  before the commit.
- Before ready or merge, reuse the step 9 cleanup of *Fix* in
  `skills/change.md` for the whole diff, or run `/simplify` with the skills
  worktree's absolute path after `git add -N` on new files; a hotfix's fresh
  read covers it.
- Run `./scripts/rules lint` over every file the edit touched, plus `core.md`,
  `consent.md` and the workspace root `AGENTS.md`, and fix what it reports
  rather than narrowing what it reads. It blocks only a folder skill naming a
  file outside its folder, per Invariant 13.

Before committing a rule, or a script or hook it names, take the first matching
row, and keep the change uncommitted until the review ends.

| Change | Review |
| --- | --- |
| Changes what an agent may push, post, merge or delete | One fresh agent. If it finds a non-minor defect, a second fresh agent reads the corrected diff once. |
| The user specified the design, or one read of the diff settles it, such as a rename | The author reads the whole diff and reports that no fresh agent reviewed it. |
| Other changes | One fresh agent. |

Give each fresh agent the diff and its purpose without the author's
conclusions. It runs read-only commands and returns each defect with the
command showing it. Fix the findings of every pass, the last included.

## A deterministic step is a tool

A step whose answer a program can compute, with files in and out, is a tool
under `tools/`, named by the skill and never asked of a model: resolving a
link, ranking, counting, sorting.

- The tool exits non-zero on what it finds, and the skill says what the agent
  does with the exit.
- The skill names the command with its arguments; the tool's README carries
  the contract and its tests the examples.

A script that deletes what someone else may have made deletes only what it
shows exists elsewhere, and its header names every kind of file it deletes
unshown, and its delete runs only on the user's word, per Invariant 10.

A write gets a verb; a read stays free. Changing a tracked artifact goes
through a named script under `scripts/`, never a shell line composed in the
turn. A file's text changes through the Edit tool, so the user reads it as a
diff. Where a write has no verb, write the verb.

## A change to the run's shape

A rule that moves a stage, a tier, a cap, a batch, a read order or an agent
count is handed over with its estimate: turns per agent, output tokens, cache
read, cache write and minutes per round against the last measured round, as
`./scripts/review-plan.py` projects them, and the direction of the finding
rate, each marked estimate until the outcome table measures it.
`./scripts/review-retro.py <workflow dir>` prints each stage's measured
tokens, and the `cost` of each call in `<round dir>/models.json` the dollars a
round billed. A change with no estimate is a change nobody can judge.
