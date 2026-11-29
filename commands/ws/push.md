---
description: Push what the closing block named; review, loop or force change the push, and delete, merge, close or ready follow it
argument-hint: "[review|loop|force|delete|merge|close|ready ...]"
disable-model-invocation: true
---
Push everything the closing block names, then the post, upload, title or body it links. Each leading argument changes it, and the first other word ends them: $ARGUMENTS

- `review`: first run step 10 of *Fix* in `skills/change.md` over the whole branch and apply its fixes.
- `loop`: first run the review loop of *Own PR* in `skills/review-modes.md` on the user's pull request the session works on.
- `force`: replace the named branch on its remote with `--force-with-lease`, the user's approval of that one forced push.
- `delete`, `merge`, `close` or `ready`: that action too, after the push, a `merge` run as `commands/ws/merge.md` says.
