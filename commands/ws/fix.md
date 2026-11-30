---
description: Fix an issue or finding on the fork, nothing pushed; ai fixes every reviewer comment on your pull request, pushes and answers each thread; quick pushes, opens and merges the fix once its round approves
argument-hint: "[ai|quick] <issue, finding or pull request>"
disable-model-invocation: true
---
Fix per *Fix* in `skills/change.md`, its step 10 a `/ws:review quick` of the fix's own diff, never the whole branch, and push nothing unless `ai` or `quick` leads: $ARGUMENTS

- `ai`, then a pull request the user authored: apply every reviewer comment on it per *Fix*, push, revise the body, answer each thread behind the AI marker per `skills/review-comment.md`, and re-request each reviewer still requesting changes, nothing asked on the way. A rule's hold, an unsure read or a point left unapplied, still holds that reply and goes to the user.
- `quick`: once the fix's handover is written, land it in the same turn, nothing asked on the way; beside `ai` it runs as `ai` alone. Where every condition before the push holds, commit and push it as `/ws:push` does. On a repository that *Where a push goes* in `skills/git.md` sends straight to its default branch, that push is the landing. Elsewhere, open its pull request or update the one it fixes, mark a draft ready as `commands/ws/merge.md` says, and merge it once its checks pass and the merge's conditions hold. A failing condition, a rule's hold, an unsure read or a disclosure included, stops there and goes to the user with the condition that failed: before the push nothing is pushed, as `/ws:fix` alone ends; after it the pull request stays open and unmerged.
  - Before the push:
    - The base repository's owner is the user's GitHub login, the public identity's name in `workspace.json`, and `gh repo view <base> --json isFork` reads `false`. A pull request it updates is the user's own, its head repository theirs.
    - The round read everything the merge lands: step 4's snapshot and `git merge-base <canonical-remote>/<base branch> HEAD` share one tree, and the snapshot the `Verdict:` line of step 10 names shares the tree of the commit being pushed, each pair checked with `git rev-parse <a>^{tree} <b>^{tree}` printing one sha twice. Every Critical and Warning row of that round's `claims.md` reads REFUTED.
    - The handover ends on no hold and no numbered open call, step 11's check run and not left unchecked, and every job step 7 reproduces green, none reported as not run.
    - No Invariant of the workspace `AGENTS.md` holds the push, and the change moves nothing an agent may push, post, merge or delete unasked. A change to a rule file, or to a script or hook a rule names, has ended its review of *Editing this corpus* in `skills/authoring.md`.
  - Before the merge, the GraphQL and merge-command conditions of `review merge` in `commands/ws/review.md` hold, the pushed sha standing for `args.sha`, and the method is the one its merge-method condition names, else `--merge`.
