---
name: doc-check
description: Find the last week's merged changes on the user's repositories that left their documentation behind, and post each gap with the text to add. Opens no pull request.
---

# Documentation check

Read-only on GitHub: open no pull request and post nothing there. The user's repositories are those `gh repo list <login> --source --no-archived --json nameWithOwner,pushedAt` lists with a push in the last 30 days, the login being what `gh api user --jq .login` prints.

1. List what merged in the past 7 days on the user's repositories: `gh search prs --owner <login> --merged ">=<date>"`, and the direct pushes `git log --since='7 days ago'` shows on each default branch.
2. For each change that adds or alters a public API, a config option, a command, a deploy step or a behaviour a user sees, check its documentation was updated: README, docs/, ADRs, runbooks, and the doc comments on new public symbols.
3. List each gap: repository, file path, what is missing, and the text to add in one or two lines.
4. Post the list as one comment on this issue.
