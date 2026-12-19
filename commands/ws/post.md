---
description: Push what the shown draft links, then send the draft through its ws-* command; ai adds the AI marker; all sends each draft the pr, comment and issue lines of the reply before name, an issue line only with a layer above
argument-hint: "[ai] [all]"
disable-model-invocation: true
---
Send the shown draft to its target now: $ARGUMENTS. A pull request's title and body go through `ws-pr <change dir>`, a comment through `ws-comment <owner/repo> <n> <file>`, an issue through `ws-issue <dir>`, and a review as `commands/ws/review.md` posts it; where the user denies it, name it and stop. `ai` adds the marker of *Posting* in `skills/review-comment.md`. Push only the work the draft links or opens from first, as `/ws:push` does, then send the draft. A draft revising a comment already posted is sent by editing that comment in place, and where that comment carries the marker, the edit keeps it without `ai`, overriding for that edit the sentence of *Posting* in `skills/review-comment.md` that keeps the marker to `post ai`.

`all` sends, in this session, each draft the `pr`, `comment` and `issue` lines of the reply before name, one at a time, an `issue` line only with a layer above, and names each in the reply. Such a line is a closing-block line whose label is one of those, per *The closing block* in `skills/reply.md`.

- Each draft goes out as that reply showed it whole; one whose file no longer matches that text stays unsent.
- A draft another session left goes out only once its work is on its remote branch: nothing in that session's worktree is committed or pushed from here.
- `ai` beside `all` sends nothing and asks which drafts take the marker.
- With no layer above, an `issue` line stays unsent under `all`: an issue goes up on a `/ws:post` after a reply that shows it alone.
- After a push to an open pull request the user authored, `/ws:post` also moves their inline notes to the new head, `./scripts/renote <owner/repo> <pr> --worktree <path>`.
- Every line left unsent is named in the reply with its reason.
