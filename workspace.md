---
name: workspace
description: How a workspace mounting these skills runs: its layout, which skill each task takes, where a fact or a finding is written down, the scratch directory, and how a command is run. Read before the first artifact of a session and whenever a rule names one of its sections; the workspace's own workspace.md adds what names its repositories, its machine and its services.
---

# Workspace

The Principles and the Invariants are `skills/core.md`, what waits for a word
`skills/consent.md`; nothing here is inherited, so nothing here binds a
subagent.
The workspace's own `workspace.md` adds its night runs, its sync, its commit
identities, its machine and the facts naming its repositories.

## Layout

Everything about one project lives under `projects/<repo>/`. Only `skills/`,
`scripts/` and the workspace's own files sit beside `projects/` at the root.

- `skills/`: submodule of the skills repository, the canonical repo-agnostic
  skills, tracking `main`, so one `git submodule update --remote skills` makes
  an edit live and no consumer needs a bump.
- `scripts/`: executable, run as `./scripts/<name>` and never by naming an
  interpreter. The shebang picks the language, whichever suits the work.
- `projects/<repo>/checkout/`: the project, a submodule. A repository whose name
  another project already holds takes `projects/<owner>-<repo>/`, a leading dot
  spelled `dot-`, and the first keeps the bare name: `<owner>-tools` beside
  `tools`, `<owner>-dot-github` beside `.github`. Check the name against the
  owners in `.gitmodules` before creating the directory.
- `projects/<repo>/AGENTS.md`: conventions measured from that repo, plus its
  glossary. Where one task's measured
  knowledge outgrows the file, it splits into a named sibling that `AGENTS.md`
  points at, a `running.md` holding the boot-and-drive recipes for one.
- `projects/<repo>/CONTEXT.md`: what the user knows about the project and no
  command measures: where it stands, what it is for, how each person on it
  works and what they want from a review, and the pace a round takes from that.
  Private, per Invariant 5 in `skills/core.md`. Its shape is *A project's context*
  in `skills/authoring.md`.
- `projects/<repo>/context-log.md`: that file's history, one dated entry per
  change, newest first, so a session reads what the project looked like before.
- `projects/<repo>/reviews/<slug>/<n>-<sha>/`: the problem.
  `comment_<model>.md`, `claims.md` from the judges, `tests/`, and `issue.md`
  when no upstream issue covers it; `overview.md` beside the round at the slug
  root. An issue outlives its fix, so it lives here.
- A draft's header puts the code one click away, on an `Open the code:` line: `github.dev` and `vscode.dev` at the head repository and
  the reviewed sha, then `./scripts/review-worktrees.sh <repo> <pr>` for a real
  checkout at `.worktrees/<repo>-<pr>-<sha>/`. The editor links need nothing
  installed and nothing cloned. Take the head owner from
  `gh pr view <n> --json headRepositoryOwner`: a fork's tree does not resolve
  under the upstream name.
- Every file about a pull request, an overview, a findings file, a plan, a
  README, carries `PR: [<owner>/<repo>#<n>](<url>)` on the line under its
  title, so the pull request is one click away from whichever file is open.
- `projects/<repo>/changes/<slug>/`: the work. `README.md` as the entry point,
  `spec.md`, `plan.md`, `pr-body.md` and `checkout/` pinned to the fix branch.
- `projects/<repo>/audits/<slug>/README.md`: one audit of already-merged code,
  where a review targets a proposal. **It is an index and not a report.** Open on
  the counts and name the one finding to read first, then a table per severity
  band, one row per finding and one clause per cell, then what was already known
  with a column for what this audit adds to each, then the attacks that failed,
  then the scope and what it did not cover. The base sha every line pins goes in
  the scope, at the end, not in front of the findings. A finding whose detail
  runs past its row gets its own file beside it and the row links it.

## Skills

| Task | File |
| --- | --- |
| All visible prose, which every other skill defers to | `skills/writing-style.md` |
| What the user types | `skills/shortcuts.md`, each command's file under `skills/commands/` |
| The shape of a reply to the user | `skills/reply.md` |
| Committing, pushing, syncing a checkout, a submodule or a worktree | `skills/git.md` |
| Reviewing a pull request, a branch, or a red CI | `skills/review.md` |
| Fact-checking a script for an audience, a video, a talk, a podcast or an article draft | `skills/script-review/SKILL.md` |
| The title and body of a pull request | `skills/pr-body.md` |
| Filing an issue for a problem a review found | `skills/issue.md` |
| Taking an issue, a finding, or a docs or test-only change to a pull request, its spec and plan | `skills/change.md` |
| Booting a project locally so the user can try it | `skills/try.md` |
| A project's documentation site: its pages, guides, screenshots and GIFs | `skills/docs-site.md` |
| Full background on a repository, a how-it-works doc for a newcomer to its code | `skills/project-background.md` |
| A periodic status report | `skills/report.md` |
| Adding, editing or removing a rule | `skills/authoring.md` |
| Which model runs a step, and the consumer's `models.json` | `skills/models.md` |
| Querying the review corpus on disk | `./scripts/review-history.sh --help` |

Under `projects/<repo>/` the skill is the delta plus the core it names, the
delta winning on disagreement, and a `skills/` listed in the checkout is part of
the delta. Another project's tree is never in scope, whatever its skill is
called.

## Writing it down

A rule the user orders is written into a file in the same turn, per
`skills/authoring.md`, which says which file, what shape it takes, and what it
displaces.

Every same-turn write below fires on a turn that did work, never on a turn that
answered a question. A question gets its answer and one closing line offering
the write; the user says whether it lands. Editing three files before answering
is how a question becomes a task nobody asked for, and a rule written from a
turn where nothing ran is written from a guess. Friction is the exception: a
correction the user makes, a word they had to repeat, or a question that turns
up a workflow fault is handled unasked: the artifact it names is fixed then,
and the fault behind it as a workflow finding below. A request
for ideas, a look back over past sessions included, gets the ideas and no edit,
per the first Principle in `skills/core.md`.

A line that proposes a change to the workflow without ordering it is a
suggestion, filed as a workflow finding below: no rule file changes and no
branch or pull request goes up until the user asks for that change, even where
it would unblock the task in hand. A line that reads both as a suggestion and
as an order or friction counts as a suggestion.

Where a measurement, a decision or a stated priority is written down is *Where it goes* in `skills/authoring.md`, always a file the checkout carries. The harness memory directory stays empty, whatever the harness offers to write there, and so does the harness's own instruction file outside the workspace, `~/.claude/CLAUDE.md` for one: a run that leans on either works on one machine and forgets on the next. Find a rule there and move it to the file *Where it goes* names, then leave a pointer in its place.

A finding about the workflow, an upgrade to it, a stale rule, a script that
misbehaves, is fixed in the turn it is found only where it blocks or breaks the
task in hand, or where the user asks for that fix. The rule or the script
changes per `skills/authoring.md`, in a commit of its own beside the task's once
its review under `skills/consent.md` ends. A change to a path the
workspace `AGENTS.md` sends to a pull request goes on that branch and pull
request, and a `skills/` one per
*Where a push goes* in `skills/git.md`. A mistake the
agent made is such a finding. Where it is fixed in the turn, an obvious fix is edited
unasked and the reply names the edit, and its sha once the review ends; a fix that is a choice, a
gate, a new step, a changed default, takes the option the agent would
recommend and the reply names it, beside the sha once the review ends, so one word reverts it. Fixing only
this turn's artifact reaches one round, and the rule reaches every later one.
Every other finding, and one whose fix waits on a run, a capability not yet
there or a word an Invariant keeps for the user, goes to an issue on
the workspace's own repository instead, and the task carries on. First run
`./scripts/todo find` with three or four distinctive words of the finding,
which it searches one at a time, and read every hit: where an open issue
already names the finding, nothing is filed and the reply names that issue.
Otherwise `./scripts/todo add <title> <body file>` opens one, labelled
`finding`, unasked, and the reply shows its text: a title naming the target and
what was seen, and a body opening on `> AI issue, <model>` per
`skills/consent.md`, then carrying where it was seen, the cause as far as
traced, the check that settles it, and `Waits:` with what it waits on. A
finding Invariant 6 makes a disclosure goes to the user before anything is
filed, and a night run lists it under the change's `## Waiting on a human`
instead, per *Night runs* in the workspace's own `workspace.md`.
A finding whose fix lands in `skills/` alone, a `./scripts/<name>` that
`readlink` shows linking there included, goes on the repository `skills_repo`
in `workspace.json` names instead, so the pull request fixing it closes it on
merge with `Fixes #<n>`, per `skills/pr-body.md`. It stays on the workspace's
repository where the user's login does not own that repository or it is a
fork, where it names a guard, the publish gate, a scrub or a git hook letting
through what it should stop, and where it was seen in a disclosure or in a
round on a repository holding an unpublished fix, an embargoed or an advisory
one. A guard that refuses too much goes on the skills repository. Its body
says where it was seen by skill file and section, and names no project, no
round, no other path and nothing else *Editing this corpus* in
`skills/authoring.md` keeps out of that repository. The body passes the
Invariant 4 read and `./scripts/scrub-text <skills repo> <body file>`, and the
title passes both piped in on its own; a text that cannot pass stays on the
workspace's repository. The search runs `todo find` and, one word at a time,
`gh issue list -R <skills repo> --search '<word>'`, and the issue opens with
`gh issue create -R <skills repo> -t <title> -F <body file>`. Once a fix lands
for a finding an open issue names, put off or fixed in the turn, the reply
names that issue and offers `close` for it, unless a `Fixes` line of the
fixing pull request closes it on merge, or the Automatic list of
`skills/consent.md` closes it unasked.

Before a pull request body on the workspace's own repository or on the skills
repository goes up, first or revised, file each workflow finding it
leaves open that no issue names yet, a `## Not fixed` bullet or an item of a
closing `Not covered:` paragraph, per the paragraph above. On
the workspace's repository the item then ends with the number of its issue,
filed or found; a skills body names only an issue on the skills repository,
since that repository is public. A project's finding stays out, per the paragraph after this one. For
these two repositories this overrides the sentence of step 5 of *Fix* in
`skills/change.md` sending an item to `## Not fixed` and never to a second
issue.

A `finding` issue holds the workflow's own findings alone, a skill or a script. A
project's finding never goes there, a defect, a missing catalog, a measured
recipe: the session that finds it writes it into that project's tree in the
same turn, an issue draft per *Disclosures and older defects* in `skills/review.md`, a recipe or a
trap into `projects/<repo>/AGENTS.md` per *A project's file* in
`skills/authoring.md`. `skills/TODO.md` is another file, the user's own skill backlog, public and read
by no command: a finding never goes there, since a private target named in it
is disclosed.

A bug in the workflow's own rules or tooling, a rule, a script or a hook
doing other than it says, whose fix lands on a repository the consumer's
`workspace.json` lists under `hotfix_repos`, gets a hotfix once `todo` has
filed its issue or found an open one naming it.
Every such bug gets one, and nothing but a bug does: a feature, an
improvement or a suggestion never takes a hotfix and waits for the user's
word. The hotfix is a session the user can open, which this session starts and
names in its reply, one a bug, and never this session's own work nor a
subagent's: it cuts a branch from the default branch of the repository the
fix lands in and ends in a pull request, whatever a consumer rule says of
landing there without one. Its push and its pull request go up as that
repository's standing word allows, else wait for `push` and `post`, and the
session reports the link back. None starts in a turn answering a request for
ideas, nor for a fix that waits on a run or a capability not yet there. A gap
in a guard, the publish gate, a scrub or a git hook, one that lets through
what it should stop, goes to the user instead.

A harness
adapter beside `AGENTS.md` holds the
imports and no rule, `@skills/core.md`, `@skills/consent.md`, `@AGENTS.md` and `@skills/claims.md`. A subagent inherits every import and re-reads it on every call, so what
the parent alone needs goes in none of them: `skills/short-form.md`, `skills/shortcuts.md` and
`skills/thinking.md` come through one SessionStart hook each, `./scripts/session-context.py`, whose text reaches
the parent's session whole and no subagent, and `skills/reply.md` is read whole
when a reply ends a piece of work. Another harness's own dotfile, `opencode.json` for one, lists the
six skill files in its syntax, since it runs no hook, and reads `AGENTS.md` itself. What the harness must enforce is a hook in `.claude/settings.json` calling the publish gate,
`skills/scripts/skill-gate.py hook-claude`, before every Bash command.
No plugin, whose hooks inject rules this corpus never reviewed, and no harness
memory, `autoMemoryEnabled` off there, since the corpus holds every rule. Every directory
carrying an `AGENTS.md` gets its adapter. A repo whose own layout differs keeps
it.

## The scratch directory

`<scratch>` in every skill is the directory the harness names for temporary
files, else a directory under `/tmp` named after the workspace's own directory. Worktrees, boot logs and probe scripts go
there, outside every repo. A worktree that must survive the session goes under
`.worktrees/` at the root, which is gitignored, and so do a review round's
inputs, `.worktrees/<round>/`, since `/tmp` is wiped mid-session and a resumed
round needs them. The session that made a round's input directory deletes it
once the resume, a critical pass, the handover and the fix push are done, since
each reads its `args.js` or `args.json`, and once nothing in it is missing from
the round's committed directory under `projects/<repo>/reviews/`, per
Invariant 10 in `skills/core.md`.

A pull request's branch is checked out in one worktree, under the workspace's
`.worktrees/`.

A worktree is recreated when it is needed again, never kept in case it is.
`./scripts/prune-worktrees.sh --merged` runs in the background from the
SessionStart hook: it removes each worktree whose pull request merged, per
Invariant 10 in `skills/core.md`, appends each one it removes to
`.worktrees/prune-removed.log`, and writes to `.worktrees/prune.log` every other worktree idle three days whose work a remote fully holds,
gitignored files aside, and why each other entry is held; a round's input directory is only listed, since it can hold the
only copy of a hand-written file. Nothing else that log names goes until the user
answers it, per Invariant 10 in `skills/core.md`: on a disk-full error or when the user
asks, the session shows a fresh dry run's list and offers `prune`, which runs
`--apply` in the same turn. A disk-full
error runs the dry run by hand with `--days 1`, and a
worktree it holds for root-owned files from a container is handed back with
`docker run --rm -v <path>:/w alpine chown -R $(id -u):$(id -g) /w` and pruned
again.

## Running commands

**Keep every command the user may be asked to approve to one step on one line.**
Logic that needs more goes in a file under `<scratch>`, which the line runs and
the description names, and the description says whether the command writes and
where. A heredoc of code, or several steps chained with `&&`, is a command nobody
can judge in a permission prompt; a subshell around one command,
`(cd <dir> && <command>)`, stays one step.

**Grep the file for the change after every scripted edit.** A script that raises
between its replacements and its write leaves the file untouched while printing
only the traceback, so the next edit is built on a tree the author believes has
changed.

**Wrap a command that needs its own directory in a subshell.** A bare `cd`
leaves the shell there for every later command in the turn, so the next
relative path resolves inside the repository that command needed, and a file
meant for the workspace lands in a checkout. Write `(cd <dir> && <command>)`,
or pass the directory to the tool, `git -C` and `docker compose --project-directory`.

**Before killing a process, resolve its pid by executable name, `pgrep -x <name>`,
the first 15 characters, then narrow by arguments with `ps -o pid=,args= -p <pids>`.**
Any match on a command line, `pkill -f`, `pgrep -f` or `ps -eo pid,args | grep`
with the `[x]` trick included, also hits the shell wrapper the harness runs the
command in and its pipeline subshells, whose command lines carry the pattern, so
the kill lands on the session and it dies at exit 144 with its work half done.
The session is itself the oldest `claude` process, so an age filter on `ps -C
claude` hits it too.
