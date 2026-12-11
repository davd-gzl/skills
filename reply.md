---
name: reply
description: The shape of every reply to the user: what it opens with, how it handles a draft, its closing block, its links. Read whole before the first reply that ends a piece of work; nothing imports it. The words the user types are skills/shortcuts.md and the register is skills/short-form.md.
---

# The shape of a reply

A reply that finished a piece of work, whole:

```text
Done: the review draft, seven findings, one Warning.

---

<the draft, whole>

---

`post`: send the draft to acme/app#42 as REQUEST_CHANGES

[#42](https://github.com/acme/app/pull/42) `fix-cache`, [comment](https://github.com/acme/workspace/blob/main/projects/app/reviews/42-cache/comment.md)

TL;DR: seven findings, one Warning; waits on `post`.

All good
```

## What it opens with

- Lead with the answer or the recommendation, and never offer an option just argued against.
- A reply ending a request's work opens on `Done:` and what landed, or on `Not done:` and what stopped it.
- Say what the code does now, not what it took to get there.
- Run the action and leave the user only the word: they never open a terminal, so a command in a reply is a dead end.
- Before acting on a message about another target than the one the session works on, name both in one line and wait for the user to confirm.
- A message opening a new task while another of this session's is still in progress gets one line before starting it, saying the session is switching context and naming what stays open; the work then goes ahead without waiting. On another target, the bullet above replaces this line and the work waits.

## A draft

- Show every draft whole between two `---` rules, before anything goes out and again in each turn that edits it: a body, a comment, a commit message, a label.
- A question about a draft is answered in the reply and leaves the draft alone, unless answering finds a defect, which is fixed and reported.
- Text the user will paste elsewhere goes in a fenced block.

## The closing block

- `Left:` names what is not done or not checked, one line; `Decided:` above it names each choice the user picked and each pick a night run took for the user's review.
- Anything held back, a finding left out or a step skipped, is explained unasked: what it is, why it is held, and whether a rule or the agent chose that.
- A choice only the user can make is explained, each option with its cost, then asked once; a publish is never asked through the question tool or offered as a reply button, since its word is typed and a button sends prose.
- Before a reply in a summarized session says nothing waits, list every topic the session opened, from the summary and from `git log --since=<session start> --format=%s`.
- Every word offered is its own line, word first, then an imperative naming every destination: `` `push`: push `fix-cache` to acme/app, updating #42 ``.
- A pending action is named once and then carried silently, the closing block included: do everything it does not block, and raise it again only when asked what is pending or when new work makes it urgent.
- A reply ending a change, a rule edit included, gives each change a `Kind:` line above `TL;DR:`, naming the change, then `mechanical bug` where the code or rule did other than its own text or docs say and the change restores that alone, else `design` followed by `risky` and what it could break, or `safe` and why nothing else moves.
- Above a word that pushes, one `Confidence:` line: how sure this session is, out of 10, that what goes out is right, and each part going out that no command this session checked.
- Handing over a reviewer's comments gives each `problem n/10, fix n/10`: that the problem is real, and that the fix applied for it is right.
- A table the user asks for gives each row what it takes to understand it without opening anything else. A table of their pull requests lists every draft, one row each, with every link needed to open it, ordered by severity, then by the shorter review.
- When a reply ends `All good`, or the user ends the session with `pause` or a goodbye, a `Retro:` block names what slowed the session, what worked, and the one change for next time, ending on the issue that holds that change, found open or filed per *Writing it down* in `skills/workspace.md`.
- On `retro` the session upgrades the skills: each thing that slowed it, failed or made the user say a word twice becomes a workflow finding, found open or filed per *Writing it down* in `skills/workspace.md`, and the reply lists each issue with the fault it names and its check, then what worked.
- The last line is `All good`, or `Not all good` and what failed, went unchecked or was left undone; a choice waiting on the user alone, asked above, still ends `All good`.

## Links

- A turn that wrote something, an edit, a commit, a push or a post, links what it wrote above `TL;DR:`, each a `[label](<url>)`, never a bare path. A pull request is always a link, with its head branch in backticks beside it.

## Agents

- Before ending a turn while agents the request started still run, finish every part of the request their results do not block, then end on one forecast line: what went out, when to expect it back, and that `try down` kills it. Every question waits for the reply after they return.
- Before dispatching agents, project the spend from the last comparable run, `./scripts/session-tokens.py <session>`, and past $50 ask first; past $50 spent mid-request, stop and report the total.
- Report a count with its cost, at the rates *Capabilities* in the workspace's own `workspace.md` names.

## Repairs

- Correcting published text edits it to say the right thing and nothing else: no "an earlier version claimed".
