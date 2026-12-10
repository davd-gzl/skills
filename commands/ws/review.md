---
description: One review round on a target; normal or full sets the scope, medium, high or xhigh the effort, light or heavy the importance, mistral adds a second judge, ai posts the draft, and all, plan, branch, public, cost or set change what runs
argument-hint: "[normal|full] [medium|high|xhigh] [light|heavy] [mistral] [ai] [all|plan|branch|public|cost|set <stage> <key> <value>] <target>"
disable-model-invocation: true
---
Review per `skills/review.md`: one round, committed, nothing pushed or posted unless the workspace's rules let that target publish unasked. On the user's own pull request it is the loop of `skills/review/own-pr.md`, until `round stop` or its round cap. Each leading argument changes it, and the first other word is the target: $ARGUMENTS

- `normal` or `full`: the scope, what the finders attack, `normal` unless named, per *Presets* in `skills/review.md`, passed to setup as `--scope`.
- `medium`, `high` or `xhigh`: the effort every finder runs at, `high` unless named, passed as `--effort`.
- `mistral`: a second judge on every batch, on the consumer's `review_cross_family` task, passed as `--second-judge`; without it no stage runs on that task.
- `light` or `heavy`: the importance, the round's preset, how many lines one finder reads, `standard` unless named.
- `ai`: once the round finishes, post its draft as `/ws:post ai` does, pushing nothing, nothing asked on the way; a target the user authored still gets a draft, and a missing catalog runs on its proposed draft. A rule's hold, an unsure read or a disclosure, still holds the post and goes to the user, but a disclosure on a repository the consumer's `disclosure_in_review` lists, which the draft carries per *Disclosures and older defects* in `skills/review.md`.
- `all`: every open target not yet reviewed, the scope written down first, per *Several targets* in `skills/review/modes.md`.
- `plan`: steps 1 to 3 only, then three to five questions in one reply, each answer a topic and one finder; the round launches once the user answers.
- `branch`: step 10 of *Fix* in `skills/change.md` over the change's whole branch, its fixes applied; commit and push nothing.
- `public`: move the round to the public artifact repository and repoint its links, once every added line is read as an adversary and the scrub runs clean.
- `cost`: show what the next round will run and cost, its stages and their projection, and run nothing.
- `set <stage> <key> <value>`: change that value of the review workflow, then give the new estimate, per *A change to the run's shape* in `skills/authoring.md`.
