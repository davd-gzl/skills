---
description: Work every open task of a list, default tasks.md, marking each Done or Blocked; all puts every other open session on autopilot too
argument-hint: "[all] [list file]"
disable-model-invocation: true
---
Work every open task of the list $ARGUMENTS names, else the consumer's `tasks.md` at its root, in order. A task is a `## ` heading and the lines under it: its repository, its word, its goal and its ceiling. It is open until a `- Done:` line, linking its result, or a `- Blocked:` line, saying what it waits on, stands under it; write that line as each task ends. Run each as its word runs by hand, stopping at the ceiling it names. A publish goes through the layer above, per Invariant 1 of `skills/core.md`, without waiting for its answer: the task's Done line names it as queued, and a later task that needs it done waits for that answer alone. It never stops to ask the user in chat: a choice it would ask by hand it takes, and names on the task's Done line for the user to read later. A session given this command mid-task takes the task it holds as its one task. Keeping the session going until no task is open is the harness's own goal command, `/goal every task in <the list> is marked Done or Blocked`, naming the list this command works, never a loop of this command's. Each leading argument changes it:

- `all`: first send every other open session the harness lists in this workspace one message, `/ws:autopilot`, relayed from the user's `/ws:autopilot all` in this session, and name each session reached in the reply.
