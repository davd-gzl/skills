---
description: Work a project's backlog to its end, unattended, one agent per area
argument-hint: "[project]"
disable-model-invocation: true
---
Work the backlog of $ARGUMENTS to its end, unattended, per the project's own rules: its security findings where those rules name them, else its open issues.

- Before dispatching, group the targets by area, the files or the mechanism each touches: each group goes to one agent and is one change, per the one pull request per area of `change.md`.
- A target whose lines an open pull request changes stacks on that branch, per `change.md`; one whose files a running session holds uncommitted waits, named in the closing reply.
