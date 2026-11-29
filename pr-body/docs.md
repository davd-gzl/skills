---
name: pr-body/docs
description: The pull request body for a change to documentation pages, however many. Read whole once skills/pr-body.md has picked this shape.
---

# A docs change

The pages are what the reader reads, so the body never restates what they now say. No headers, no section per correction, no count to hit; one change spanning a dozen files still takes this shape.

- Open on the `TL;DR:` line of `skills/pr-body.md`: the fact the pages had wrong, in one short sentence, stated as the fact and never as the correction, in the reader's terms: what the flag is, what the chain does.
- Then what the error cost the reader, in numbers: what the pages asked for against what holds.
- One paragraph per class of correction, each naming what was wrong and what it cost, and never what the page now says.
- Close on the riders in one paragraph, each with its own why.

These four parts are the whole body between the `Fixes` line above and the reading order block where `skills/pr-body.md` keeps it. The general order of `skills/pr-body.md` does not reach past them: no paragraph on the approach chosen, on an overlapping pull request, on what the change leaves out or on what was verified. Each of those goes in `plan.md`, or to the user in the handover.

## Skeleton

```markdown
TL;DR: <The fact the pages had wrong, stated as the fact, in one short sentence.>

<What that cost the reader, in numbers: what the pages asked for against what holds.>

<One paragraph per class of correction: what was wrong and what it cost.>

<The riders, in one paragraph, each with its own why.>

<details><summary>Read the code in this order</summary>

<The stops, hot then warm then cold, per skills/pr-body.md.>

</details>
```
