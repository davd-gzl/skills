---
description: One review round on a target; quick or deep sets the preset, ai posts the draft, merge merges another author's pull request the round approves, and all, plan, branch, public, cost or set change what runs
argument-hint: "[quick|deep] [ai] [merge] [all|plan|branch|public|cost|set <stage> <key> <value>] <target>"
disable-model-invocation: true
---
Review per `skills/review.md`: one round, committed, nothing pushed or posted unless the workspace's rules let that target publish unasked. On the user's own pull request it is the loop of `skills/review/own-pr.md`, until `round stop`. Each leading argument changes it, and the first other word is the target: $ARGUMENTS

- `quick` or `deep`: the round's preset.
- `ai`: once the round finishes, post its draft as `/ws:post ai` does, pushing nothing, nothing asked on the way; a target the user authored still gets a draft, and a missing catalog runs on its proposed draft. A rule's hold, an unsure read or a disclosure, still holds the post and goes to the user.
- `merge`: once the round and every pass after it, a critical pass included, are done, merge the one pull request another author opened where all of these hold. Anything else, a rule's hold, an unsure read or a disclosure included, merges nothing and goes to the user with the findings. It takes no leading argument beside `quick`, `deep` or `ai`, and on the user's own pull request the user's `/ws:push loop merge` runs the loop, pushes its fixes and merges instead.
  - The draft's `Verdict:` reads `APPROVE`, and every Critical and Warning row of `claims.md`, from any pass, reads REFUTED.
  - The head is the one the round read: `args.sha` equals `args.pr_head` and the pull request's `headRefOid`.
  - `gh api graphql -f query='{repository(owner:"<owner>",name:"<name>"){pullRequest(number:<n>){isMergeQueueEnabled mergeStateStatus}}}'` reads `false` and `CLEAN`.
  - The merge method is the only one `gh repo view <repo> --json squashMergeAllowed,mergeCommitAllowed,rebaseMergeAllowed` allows, else the merge style the consumer's project file records; with neither, there is none.
  - The merge runs `gh pr merge <n> -R <repo> --<method> --match-head-commit <args.sha>`, with no `--auto`, `--admin` or branch delete and no conflict resolved.
- `all`: every open target not yet reviewed, the scope written down first, per *Several targets* in `skills/review/modes.md`.
- `plan`: steps 1 to 3 only, then three to five questions in one reply, each answer a topic and one finder; the round launches once the user answers.
- `branch`: step 10 of *Fix* in `skills/change.md` over the change's whole branch, its fixes applied; commit and push nothing.
- `public`: move the round to the public artifact repository and repoint its links, once every added line is read as an adversary and the scrub runs clean.
- `cost`: show what the next round will run and cost, its stages and their projection, and run nothing.
- `set <stage> <key> <value>`: change that value of the review workflow, then give the new estimate, per *A change to the run's shape* in `skills/authoring.md`.
