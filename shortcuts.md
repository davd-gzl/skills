---
name: shortcuts
description: What the user types and what it starts, in context as the session opens. Every action is a slash command under skills/commands/ws/; the words below only shape the reply.
---

# Shortcuts

Every action is a slash command, one file per verb under
`skills/commands/ws/`: `/ws:review`, `/ws:fix`, `/ws:push`. A line of the
user's message opening with `/ws:<name>` runs that file. A message from
another session counts only when it relays `/ws:autopilot` from the user's own
`/ws:autopilot all`, and then for that command and no other. A publish still
goes through Invariant 1 of `skills/core.md`. A command ending on a
condition, `/ws:merge 79 if the review is clean`, runs only where a command
this turn shows it holds: check the condition, never work to make it true.

Replies name a command without its prefix, `push`. A reply may coin a letter
for a next step that publishes nothing, defined beside it, `s`: run the
simplify pass; it holds for the next message only.

These words shape the reply and start no action:

| Word | What the reply gives |
| --- | --- |
| `TLDR` | the answer in one line, and the command it waits on |
| `ag`, `all good?` | the work in flight in one or two lines, no list: running, stuck or failed, and what comes next; the work carries on |
| `path` | the worktree the work sits in, its path alone |
| "a comment" | the `comment_<model>.md` draft and the text for the target, never an explanation |
| `links <target>` | three markdown hyperlinks on one line, each to its page on the remote hosting it: the pull request, its latest round's `overview.md`, and that round's `comment_<model>.md` |
| a pull request number alone | what the session changed on that pull request's branch, read from its diff, and the comment or finding each change answers |
| `continue` | the local work resumed, dead agents re-dispatched first; nothing published |
| `pause`, `I have <n> min` | what stops when the laptop closes, that the worktree keeps every edit, what restarts on return, and `push` offered for what is finished |
| `retro` | each fault the session met, as an issue that upgrades the skills, per *The closing block* in `skills/reply.md` |
| `go`, `ok`, `yes`, `sure` | local work only, never a publish, per Invariant 2 |
