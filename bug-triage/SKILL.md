---
name: bug-triage
description: Rate the severity of new issues on the user's repositories and of unprioritised Multica issues, set Multica priorities, and post one triage table. Read-only on GitHub.
---

# Bug triage

Read-only on GitHub: add no label and no comment there. The user's repositories are those `gh repo list <login> --source --no-archived --json nameWithOwner,pushedAt` lists with a push in the last 30 days, the login being what `gh api user --jq .login` prints.

1. List the open issues on the user's repositories opened or updated since the last weekday: `gh search issues --owner <login> --state open --updated ">=<date>"`. Add the Multica issues in this workspace whose status is backlog or triage and whose priority is unset.
2. Read each one, with its logs, screenshots and linked code.
3. Rate its severity, critical, high, medium or low, by who it hurts and how widely, and say whether you reproduced it or read it from the report alone.
4. Set the priority field on the Multica issues only.
5. Post one table on this issue: issue as a link, severity, reproduced or not, a suggested next step.
