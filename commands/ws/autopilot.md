---
description: Run every assigned task unattended, reaching nobody; all puts every other open session on autopilot too
argument-hint: "[all]"
disable-model-invocation: true
---
Run every task assigned to the agent unattended: reach nobody, no post, draft or upload on any forge and nothing to an outside service, and leave each result in its worktree for the user to read. A session given this command mid-task takes the task it holds as its one task, its goal what the user last asked of it, and runs it as the consumer's rules run a night run. Each leading argument changes it: $ARGUMENTS

- `all`: first send every other open session the harness lists in this workspace one message, `/ws:autopilot`, relayed from the user's `/ws:autopilot all` in this session, and name each session reached in the reply.
