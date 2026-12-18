---
name: reply
description: The shape of every reply to the user: what it opens with, how it handles a draft, its closing block, its links. Read whole before the first reply that ends a piece of work; nothing imports it. The words the user types are skills/shortcuts.md and the register is skills/short-form.md.
---

# The shape of a reply

Of the three reviews, two have drafts ready and one is still running.
Nothing has been posted.

## What it opens with

- Lead with the answer or the recommendation, and never offer an option just argued against.
- Say what changed, what remains and what blocks it. For several targets,
  account for each one before reporting completion. Distinguish a finished
  run, a ready draft and a published result.
- Run the action and leave the user only the decision or the Allow: they never open a terminal, so a command in a reply is a dead end.
- Before acting on a message about another target than the one the session works on, name both in one line and wait for the user to confirm.
- A message opening a new task while another of this session's is still in progress gets one line before starting it, saying the session is switching context and naming what stays open; the work then goes ahead without waiting. On another target, the bullet above replaces this line and the work waits.

## A draft

- Show every draft whole between two `---` rules, before anything goes out and again in each turn that edits it: a body, a comment, a commit message, a label.
- A question about a draft is answered in the reply and leaves the draft alone, unless answering finds a defect, which is fixed and reported.
- Text the user will paste elsewhere goes in a fenced block.

## The closing block

- Explain any skipped check, held finding or unfinished work and why it
  matters. Keep `Decided:` for decisions a task requires.
- A choice only the user can make is explained, each option with its cost, then asked once; a publish is never asked in chat: the layer above asks it, or with none the reply names the `/ws:` command it waits on, per the publish-line bullet below and Invariant 1 of `skills/core.md`.
- Before a reply in a summarized session says nothing waits, list every topic the session opened, from the summary and from `git log --since=<session start> --format=%s`.
- Each publish waiting on the user is its own line, its command first, then the action naming every destination: `` `push`: push `fix-cache` to acme/app, updating #42 ``.
- Name material risks and unchecked assumptions when handing over a change.
- A table the user asks for gives each row what it takes to understand it without opening anything else. A table of their pull requests lists every draft, one row each, with every link needed to open it, ordered by severity, then by the shorter review.
- On `retro`, report what worked and what slowed the session. Handle each
  failure or repeated instruction per *Writing it down* in `skills/workspace.md`
  and link each issue with the fault and its check.

## Links

- Link what changed. Give each pull request its link and branch in backticks.

## Agents

- Before ending a turn while agents the request started still run, finish every part of the request their results do not block, then end on one forecast line: what went out, when to expect it back, and that `try down` kills it. Every question waits for the reply after they return.
- Before dispatching agents, project the spend from the last comparable run, `./scripts/session-tokens.py <session>`, and past $50 ask first; past $50 spent mid-request, stop and report the total.
- Report a count with its cost, at the rates *Capabilities* in the workspace's own `workspace.md` names.

## Repairs

- Correcting published text edits it to say the right thing and nothing else: no "an earlier version claimed".
