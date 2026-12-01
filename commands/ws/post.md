---
description: Push what the shown draft links, then send the draft; ai adds the AI marker
argument-hint: "[ai]"
disable-model-invocation: true
---
Send the shown draft to its target: $ARGUMENTS. `ai` adds the marker of *Posting* in `skills/review-comment.md`. Push only the work the draft links or opens from first, through the flow `/ws:push` runs, its checks and scrub included, then send the draft.
