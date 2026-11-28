---
description: Fix an issue or finding on the fork, nothing pushed; ai fixes every reviewer comment on your pull request, pushes and answers each thread
argument-hint: "[ai] <issue, finding or pull request>"
disable-model-invocation: true
---
Fix per *Fix* in `skills/change.md`, its step 10 a `/ws:review quick` of the fix's own diff, never the whole branch, and push nothing unless `ai` leads: $ARGUMENTS

- `ai`, then a pull request the user authored: apply every reviewer comment on it per *Fix*, push, revise the body, answer each thread behind the AI marker per `skills/review-comment.md`, and re-request each reviewer still requesting changes, nothing asked on the way. A rule's hold, an unsure read or a point left unapplied, still holds that reply and goes to the user.
