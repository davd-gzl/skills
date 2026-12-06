---
name: pr-review-reminder
description: List the pull requests waiting on the user's review and the user's own pull requests that are stuck, as one list. Read-only on GitHub.
---

# PR review reminder

Read-only on GitHub: `gh` reads, never comments, labels, reviews or merges.

1. List the pull requests waiting on the user's review: `gh search prs --review-requested=@me --state=open --limit 1000`. Drop each one that `gh search prs --state=open --limit 1000 -- user-review-requested:@me` does not return and whose every requested team, read with `gh pr view <url> --json reviewRequests`, is in `review_reminder.ignore_teams` of the consumer's `workspace.json`.
   Leave out of both lists, before any `gh pr view`, every repository whose `owner/name` matches a glob in `review_reminder.skip_repos`. A missing file or key drops nothing.
2. List the user's own open pull requests that have had no review for 24 hours or more, have changes requested, or have a red CI: `gh search prs --author=@me --state=open --limit 1000`, then `gh pr view` on each.
3. For each: repository, the pull request as a link, author, age, a one-line summary, and what it waits on.
4. Return the list as your final message, the oldest wait on the user first. End with one line naming what you could not check.
