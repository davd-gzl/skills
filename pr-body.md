---
name: pr-body
description: Write the title and body of a pull request, a first draft or a rewrite. Use whenever a change is proposed, before its pull request opens, and whenever a push changes what an open pull request's body describes. Produces pr-body.md in the change directory from the one template below.
---

# PR body

One template for every pull request, a bug fix, a feature, a docs change or a
batch of unrelated fixes. Prose follows `skills/writing-style.md`; this file
holds only what a body adds to it.

````markdown
TL;DR: <what breaks and how it behaves once merged, or what the change adds, in one short sentence>

## Problem

<What breaks and when, in the reader's words, then the code that triggers it and the mechanism.>

## Fix

<What the new code guarantees, then each part and why it is built that way.>

## What to review

- <A place where a wrong line costs most, linked to its file in the diff, and the question to answer there.>

## Not fixed

- <Each thing the change leaves standing, one line each.>
````

## The parts

A part with nothing to say is dropped, the `TL;DR:` line aside, and no heading
outside the template is added. A project's delta in `projects/<repo>/AGENTS.md`
adds its own lines, a severity line for one, and wins where it disagrees.

- Above `TL;DR:` sit only the lines a project's delta asks for, and
  `Fixes #<n>` where an issue closes on merge.
- `## Problem`, for a code fix: each kind of defect as code right after the
  sentence stating it, the fewest lines a caller writes, from the branch's own
  test where one exists, with a comment on the call that goes wrong saying what
  it does on the base branch. A crash and a wrong value are two kinds.
- `## Fix`: a choice a reviewer could reasonably flip is a clause of the
  paragraph it shapes, naming the other way and when it wins. Several
  independent changes take one `###` each, each opening on its own one-line
  summary.
- `## What to review`: one to three places, never every file the diff touches.
- `## Not fixed`: first fix on the branch what step 5 of *Fix* in
  `skills/change.md` allows.

A body never carries the diff restated, how the branch was made, or the pull
request's state. What it waits on, a move back to draft, an unreviewed commit,
goes in a comment: a state written in the body outlives the state.

## Links

Link a file the diff touches to its diff link, per the link bullet of
*Overview* in `skills/review/overview.md`, without the `R<a>-R<b>` range: an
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
before and after at the same viewport, under `## Problem`. Retake it when the
surface moves, under a new filename, since GitHub's image cache keeps serving
the bytes it fetched first. Capture per *Video* in `skills/try.md`, and host it
per the picture rule in `skills/writing-style.md`.
