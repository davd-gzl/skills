---
name: pr-body
description: Write the title and body of a pull request, a first draft or a rewrite. Use whenever a change is proposed, before its pull request opens, and whenever a push changes what an open pull request's body describes. Produces pr-body.md in the change directory from the template below that fits the change.
---

# PR body

Pick the template that fits what the pull request carries, and fill it. Prose
follows `skills/writing-style.md`; this file holds only what a body adds to it.
A bad body changes a template here, never adds a rule elsewhere, a project's
delta under *The parts* aside. The first row that fits wins.

| The pull request carries | Template |
| --- | --- |
| One fix, every bug fix included, or a change with no new ability for a user: tests, tooling, a refactor | *Bug fix* |
| Something a user can now do or see | *Feature* |
| Documentation pages only | *Docs* |
| Several independent changes | *Several changes* |

## Bug fix

````markdown
TL;DR: <what was wrong and what it does now, in one sentence>

## Problem

<What breaks, when, and for whom. The shortest code that triggers it, with a comment on the failing line.>

## Fix

<What the code does now, and why it is done this way.>

## Review

- `<file>`: <the one question a reviewer answers there>

## Not fixed

- <What the change leaves standing, one line each>

<details><summary>Terms</summary>

- `<term>`: <one line>

</details>

<the How it was reviewed block, per its section below>
````

Filled in:

````markdown
TL;DR: a null RPC answer crashed the client; it now returns an error.

## Problem

When a node answers `null`, `Client.Call` in `rpc/client.go` dereferences the empty result and panics. Any client talking to a node that is still starting up can hit it.

```go
c.Call("status") // node answers null: panics on base; returns ErrEmptyResult now
```

## Fix

`Client.Call` checks for an empty result before decoding and returns `ErrEmptyResult`. An error, rather than a zero value, so the caller can't mistake it for a real answer.

## Review

- `rpc/client.go`: is every caller of `Call` ready for the new error?

## Not fixed

- `Client.Stream` has the same nil read.
````

## Feature

````markdown
TL;DR: <what a user can now do, in one sentence>

## What it does

<What the user sees or does, before and after, with the screenshot or clip.>

## How it works

<The parts the change adds, each naming its file, and why it is built this way.>

## Review

- `<file>`: <the one question a reviewer answers there>

## Not fixed

- <What the change leaves out, one line each>

<details><summary>Terms</summary>

- `<term>`: <one line>

</details>

<the How it was reviewed block, per its section below>
````

## Docs

````markdown
TL;DR: <what the pages had wrong, or lacked, and what they say now, in one sentence>

## What changed

- `<page>`: <what it said, what it says now>

## Review

- `<page>`: <the claim to check against the code, naming the file that settles it>

## Not fixed

- <What the pages still get wrong or leave out, one line each>

<the How it was reviewed block, per its section below>
````

## Several changes

````markdown
TL;DR: <what the changes have in common, in one sentence>

### <first change, named in a few words>

<What was wrong or missing, and what the code does now.>

### <next change>

<The same.>

## Review

- `<file>`: <the one question a reviewer answers there>

## Not fixed

- <What the changes leave standing, one line each>

<details><summary>Terms</summary>

- `<term>`: <one line>

</details>

<the How it was reviewed block, per its section below>
````

## The parts

Each part is two to four sentences, or one line per bullet. A part with nothing
to say is dropped, the `TL;DR:` line aside, and no heading outside the template
is added. A project's delta in `projects/<repo>/AGENTS.md` adds its own lines, a
severity line for one, and wins where it disagrees.

- Above `TL;DR:` sit only the lines a project's delta asks for, and
  `Fixes #<n>` where an issue closes on merge.
- Every sentence saying what the code does names the file or the function it is
  about, so a reviewer can check it.
- A bug's trigger code is the fewest lines a caller writes, from the branch's
  own test where one exists, with a comment on the call that goes wrong saying
  what it does on the base branch. A crash and a wrong value are two kinds, a
  block each.
- `## Review` names one to three places, never every file the diff touches.
- `## Not fixed`: first fix on the branch what step 5 of *Fix* in
  `skills/change.md` allows.
- `Terms` gives one line per term, only for a word the `TL;DR:` line or the
  first part uses that a reader outside the code would not know. How a
  mechanism works goes in the change's `overview.md`, never here.

A body never carries the diff restated, how the branch was made, or the pull
request's state; the one exception is the review footer below. What it waits on, a move back to draft, an unreviewed commit,
goes in a comment: a state written in the body outlives the state.

## How it was reviewed

Every body ends on a collapsed block telling the reviewer what the branch went
through before it opened, one bullet per step, never a paragraph:

```
<details>
<summary>How it was reviewed</summary>

Single-reader review, first: one reader checks the whole diff, its findings are fixed, and a fresh reader starts again until one finds no serious problem.
Multi-angle review, after it: several readers each check the diff for one kind of problem, such as a wrong line, a caller it breaks or a removed guard, then every finding is re-checked against the code.

- **Single-reader review**: 4 passes; one issue fixed
- **Simplify**: 1 pass
- **Multi-angle review**: 2 rounds; one issue fixed
- **Mutations**: 4; breaking the fix on purpose turns an added test red each time
- **Runtime**: the failing request answered by hand at the base and the head

</details>
```

The block opens on the definition lines above, word for word, keeping only the
line for a review that ran, since a reviewer from outside knows neither word.
The bullets follow the order the steps first ran, and each opens on its bold
label, then its count; what a step found goes in a few words, `one issue
fixed`, the detail staying in `plan.md`. A step that never ran has no bullet:
no round, no `**Multi-angle review**`; no added test, no `**Mutations**`. Each
review bullet that stays gives the issues fixed, `none` included, so a reader
can compare what each caught. A round and a single-reader pass are different
work, so they never share a bullet. A figure the body already gives elsewhere
is stated once. The block names the process, never the tool or the model that
ran it, per Invariant 7 in `skills/core.md`. No bullet names a finding still
open: the block reports what was checked, never where a gap is.

| Label | What it counts |
| --- | --- |
| `**Single-reader review**` | The fix's own passes over the whole diff, step 8 of *Fix* in `skills/change.md`. Each pass has one reader. The first reads in the session, the rest are fresh. It stops on a pass that finds no Critical or Warning. |
| `**Simplify**` | Simplify passes, step 9 of *Fix*. |
| `**Multi-angle review**` | Rounds: several finders read the diff, one kind of problem each, then a judge re-runs every finding. Step 10 of *Fix*, or a `review` on the branch. |
| `**Mutations**` | The mutations that turned each added test red. |
| `**Runtime**` | A check run by hand that the CI jobs do not show. |

## Links

Link a file the diff touches to its diff link, per the link bullet of
`skills/review/overview.md`, without the `R<a>-R<b>` range: an
anchor naming no commit and no line stays valid through every push. Code the
diff does not touch links to `blob/<base branch>/<path>`, never at a sha or a
line. Before the pull request opens, the body names each file in backticks;
once `./scripts/post-fix.sh` writes its URL on `Target:`, add the links and run
`./scripts/pr-body-apply <pr-body.md>` in that turn. Name the symbol in
backticks beside each link. This overrides checks 3 and 4 of the Pass in
`skills/writing-style.md` for a body: a code link names a file, never a line or
a sha, and a symbol in backticks needs no link of its own.

## File

`pr-body.md` sits in `projects/<repo>/changes/<slug>/`. It opens with a header
block: `Target:` holding the opened pull request's URL, or else the
`compare/...?expand=1` URL, `Head:` and `Base:` with shas, `Status:` when there
is something to say, a `Labels:` line where a project's delta asks for one, and
the `Reader passes:` line *Before it goes up* records.
Then `## Title` and `## Body`, and nothing after them: `./scripts/post-fix.sh`
opens the pull request from this file and pastes every line after `## Body`.

## After a push

Before changing a body already on GitHub, run
`./scripts/pr-body-apply --pull <pr-body.md>`, since an edit made in the
interface is invisible here. Then list what the push touched,
`git diff --name-only <old head> <new head>`, and write each part whose
sentences name one of those files or their symbols again from the template,
whole, rather than editing the sentence that went stale. Every other part stays
as it is. A retaken picture, a heading the template no longer has and a link
moved off a sha go up with `--drop`, each named in the reply.

## Before it goes up

1. Run the Pass of `skills/writing-style.md` over the body, its check 11,
   *Reader read*, once over the whole body, fixing only the stops in the parts
   written this time.
2. Before the pull request opens, run
   `./scripts/post-fix.sh <change dir> --record-read`, which writes the body's
   hash on the `Reader passes:` line. Post-fix opens no body that line does not
   match.

## Title

Lowercase after the scope, no trailing period. Name the outcome, not the edit:
"stop the block gas price from climbing forever" beats "fix gas price bug".
Match the target repo's titles, per *Measure first* in `skills/writing-style.md`,
and its `.gitlint`.

## Diagrams

Draw one where the reader would otherwise assemble a shape from sentences:
which of several checks fails, a trust boundary, an ordering change. ASCII in a
fenced block, Mermaid only where edges cross, real symbols and numbers on the
nodes, and the thing the change moves marked with an arrow. Delete the
sentences the diagram makes redundant.

## Pictures

A change someone sees carries a screenshot, or a short clip for an interaction,
before and after at the same viewport, under its first part. Retake it when the
surface moves, under a new filename, since GitHub's image cache keeps serving
the bytes it fetched first. Capture per *Video* in `skills/try.md`, and host it
per the picture rule in `skills/writing-style.md`.
