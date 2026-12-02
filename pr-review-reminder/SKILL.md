---
name: pr-review-reminder
description: List the pull requests waiting on the user's review and the user's own pull requests that are stuck, as one list. Read-only on GitHub.
---

# PR review reminder

Read-only on GitHub: `gh` reads, never comments, labels, reviews or merges.

1. List the pull requests waiting on the user's review: `gh search prs --review-requested=@me --state=open`. Drop each one that asks the `gnolang/devrels` team and not the user by name (`user-review-requested:@me`): the user joined that team after those requests were made.
   Leave out, until the user says otherwise, every Kodera pull request: any repository in `kodera-hq` or named `kodera-*`, in both lists.
2. List the user's own open pull requests that have had no review for 24 hours or more, have changes requested, or have a red CI: `gh search prs --author=@me --state=open`, then `gh pr view` on each.
3. For each: repository, the pull request as a link, author, age, a one-line summary, and what it waits on.
4. Return the list as your final message, the oldest wait on the user first. End with one line naming what you could not check.
