---
name: review/overview
description: The overview.md a review round or a change writes for a reader who knows the project and has not seen the change. Read by the overview agent.
---

# The round's explainer

## Overview (`overview.md`)

Write one for every target, first: its own agent, dispatched at step 1 while the parent prepares the round, so it is on disk and linked before a finder starts; a run launched without `overview_exists` starts that agent itself beside the finders. Its reader knows the project and has not seen the change, and one read of the overview alone explains every topic the change touches, in plain words: what the change does and why each part is built that way, never what the project is. It teaches rather than lists: a stated fact with no reason beside it is the line to rewrite.

The skeleton, filled per subject:

```markdown
# <the change, named as the code names it>
<the generating model, once>
PR: [<owner>/<repo>#<n>](<url>)

## TLDR
## <each concept the change uses>   <- one section each, every change
## What <the feature> is            <- a feature
## How it works, in <n> steps        <- a feature
## The parts, at a glance            <- a feature
## Why <the old behaviour> was not enough   <- a complex fix
## How <the mechanism> works        <- a complex fix
## Before and after                  <- a change to existing behaviour
## What a user notices               <- someone else's change
## Not fixed                       <- someone else's change
## Upgrading
## Words used here
<details> Read the code in this order
```

- **After the TLDR, give every concept the change uses its own `##` section.** A concept is a value, a check or a mechanism the reader must hold to follow the change; its section says what it is, how it behaves and what the change does to it, in the order the reader needs them, each building on the one above. A concept section explains the mechanism, never the body's argument for merging it. The tell is an overview that is a TLDR and a glossary table: each row of that table was a section. The why and how sections are for a change whose mechanism is new to that reader or whose parts interact, and a section restating the body's Problem or Fix is cut whole, never shortened.
- On a change of our own, `What a user notices` and `Not fixed` live in the pull request body, per `skills/pr-body.md`, and so does the reading order wherever that body carries one: the overview then ends on `## Words used here`.

- Below the TLDR, name things as the code does, the function, the class, the setting, the endpoint. For those sections that overrides the reader's-words bullet of *The rules* in `skills/writing-style.md`. Every name a reader new to the change would look up gets one row in `## Words used here`, the last section: the name, then what it is in one sentence, with the condition a reader can check, an endpoint's method and path, a setting's default, how often a client calls it.
- The TLDR is two or three simple sentences a reader understands without opening the code or knowing any concept below it: what was wrong or missing, what the change does about it, and what that means for whoever uses it, in the reader's words, per *Write the reader's words* in `skills/writing-style.md`. A code name goes in it only where no plain word names the thing. The tell is a TLDR the user asks to have explained.
- A feature opens for a reader who has never seen it: what it is in the user's terms, then how it works in numbered steps carrying one concrete example of the data passed between them, then a table naming each part, its file and its job. It takes no `## Before and after` and never describes itself by its absence: the reader already knows the product without it.
- Unless the body carries it, `Read the code in this order` closes the file in a collapsed `<details>` of that title, numbered stops, each opening the next, each its own heading:

  ````markdown
  ### 1. `hot` · The room check, [`app/rooms/views.py`](<diff link>)
  Refuses a guest whose token names another room, before the token is issued.
  **If wrong:** a guest invited to one room joins any room.
  ```python
  <the lines that matter, copied from the pinned sha>
  ```
  ````

  The heading carries the file's temperature, its tier from `round risk <repo> <base> <head>`, `hot`, `warm` or `cold`, then what the stop is in a few words, then the file's full path from the repository root, linked to its diff; one sentence says what it decides, one bold `If wrong:` line what breaks. A stop on lines the diff left alone says so after its tier.
- The block opens on one line saying what the temperatures mean: `hot` is the risky code to read closely, `warm` other code, `cold` a test or a generated file.
- `## Before and after` is two short paragraphs, one opening `**Before:**` and one `**After:**`, each a sentence or two naming what happens and through which code, never a table: "**Before:** a guest joins the room as soon as the link opens, through `request_entry`." What the sections above already explain is not repeated here.
- `## Why <the old behaviour> was not enough` walks the reader through the defect: what the code assumed, where the assumption breaks, and what nothing else stopped.
- `## How <the mechanism> works` is one short paragraph per part, led by a bold phrase naming it, saying what it does and why it is built that way, the trade-off it makes included. A diagram goes beside the paragraphs only where a flow crosses more parts than prose holds in one read.
- `## Not fixed` is one bullet per case the change does not reach, each with what does reach it or that nothing does yet.
- `## What a user notices` gives each visible effect with what decides its scope, per browser, per account, never per IP unless the code reads one.
- `## Upgrading` appears only where the change touches stored state, a cookie, a setting or a migration.
- Write it as `overview.md`, never `overview.html`: GitHub serves an `.html` blob as source.
- **Every code block, diagram and table says whether it is the before or the after.** Put it in the prose introducing the block or in the block's own caption.
- Explainer only, carrying no review state: no verdict, no findings, no reviewed sha, no round.
- Use anything GitHub renders: a `mermaid` diagram, a `$$` formula, a decision table, before and after values, a `> [!NOTE]`, a `<details>` fold, a committed image. No emoji, and nothing needing a script or a click, which the blob page strips.
- Where a page would have used a simulator, compute the interesting inputs and put the results in a table.
- Run the mirrored logic before publishing its numbers, against the project's own tests where they exist and against the mirrored source where they do not, and say which of the two it was.
- A link to a line the pull request changes is its diff link, `https://github.com/<owner>/<repo>/pull/<n>/files#diff-<sha256 of the path>R<a>-R<b>`, `printf %s <path> | sha256sum` giving the hash. A blob link is only for code the diff leaves alone.
- Every link pins one sha, the head the overview describes. When that head moves, `./scripts/repin-links.py <overview.md> <head worktree> <old sha> <new sha>` carries every link and anchor across, and exits 1 naming each range whose lines the change touched, which is read and re-anchored by hand; excerpts from a touched file are copied again.
- Update it when new commits change the subject's own files, and, on a change of our own, in the same command as the push carrying those commits. A base-only head bump, a new finding, a verdict change and a new round never touch it.
