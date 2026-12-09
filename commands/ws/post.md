---
description: Push what the shown draft links, then send the draft; ai adds the AI marker; all sends each draft the `post` lines of the reply before name
argument-hint: "[ai] [all]"
disable-model-invocation: true
---
Send the shown draft to its target: $ARGUMENTS. `ai` adds the marker of *Posting* in `skills/review-comment.md`. Push only the work the draft links or opens from first, through the flow `/ws:push` runs, its checks and scrub included, then send the draft. A draft revising a comment already posted is sent by editing that comment in place, and where that comment carries the marker, the edit keeps it without `ai`, overriding for that edit the sentence of *Posting* in `skills/review-comment.md` that keeps the marker to `post ai`.

`all` sends, in this session, each draft the `post` lines of the reply before name, one at a time, as a `post` typed for that line alone would, and names each in the reply. A `post` line is a closing-block line whose word is `post` alone, per *The closing block* in `skills/reply.md`.

- Each draft goes out as that reply showed it whole; one whose file no longer matches that text stays unsent.
- A draft another session left goes out only once its work is on its remote branch: nothing in that session's worktree is committed or pushed from here.
- A line that would open an issue, alone or beside its pull request, stays unsent: each issue waits for its own authorisation, per *Consent* in `skills/core.md`.
- `ai` beside `all` sends nothing and asks which drafts take the marker.
- Every line left unsent is named in the reply with its reason.
