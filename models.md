---
name: models
description: Which model runs a step, read from the consumer's models.json. Use when dispatching a subagent, sizing a review stage, or writing models.json; covers profiles, tasks and the upgrade line.
---

# Models

The consumer sets model choices in `models.json` at the workspace root.
Only the user changes that file. `skills/scripts/models.py pick <task>`
prints the first available profile with its model, harness and effort.

For reviews, a standalone `review.json` at the same root replaces that file.
It uses the same format. Set the `orchestrator` task for the default and
add only the stages that differ. For example, this runs two finders on
each code bundle. Add `--assign second-judge=main` to select a second
judge on hot batches for one review.

```json
{
  "profiles": {
    "main": {"model": "claude-opus-5-5"},
    "other": {"model": "example-model", "harness": "codex"}
  },
  "tasks": {
    "orchestrator": {"try": ["main"]},
    "review_cross_family": {"try": ["other"], "roles": ["finder"]}
  }
}
```

- A profile is one model: `available: false` keeps one the user cannot run
  yet and never picks it, `ask` runs it only on the user's word, and its own
  `effort` overrides the task's.
- A task lists the profiles it `try`s in order and those it runs `also`
  beside on the same work, the `try` profile judging what they return, with
  an `effort` and a `why`. A subagent's wording takes `wording`, a check that
  only reads and compares `read_check`, a plan `plan`, a fix's code `build`,
  and a judgment of what a rule, a design or code means `judge`. The review
  runner's stages take `review_<stage>`, and on the `mistral` word the twin
  of each finder and the second judge of each hot batch, `review_cross_family`.
- A named set of review assignments under `review_profiles` overrides
  the matching tasks for one review. Select it with `--profile <name>`.
  The default in `review.json` or the named profile’s `review_cross_family` task may carry `roles`, `finder`, `judge` or
  both, which runs that model in those roles with no `mistral` word; the
  word still runs both.
  `review_planner` and `review_drafter` fall back to `orchestrator`.
  `review_reflector` falls back to the verifier's assignment. Claims and
  page finders take `review_content_finder` where set, else `review_finder`.
  Register a custom harness under `review_harnesses` using the
  [review adapter protocol](scripts/workflows/review-pipeline.md#custom-harnesses).
- The `merge_judge` task lists exactly two `judges` profiles, read by
  `skills/agents/merger/SKILL.md`; `pick` does not apply to it.
- The agent moves one profile up a task's list when a result is refuted
  twice. An agent that finds its step beyond it ends on `UPGRADE: <why, and
  what it found>`, and the next profile continues from that, never a blind
  retry. A wait `skills/consent.md` names finishes every part that
  does not need it, then asks on an `Upgrade: <task> from <profile>, <why>,
  proposing <what would unblock it>` line.
- The notes under `skills/knowledge/models/` are read whole only when
  `models.json` is written; a review round reads just the session model's
  review section.

**Automatic reviews.** Set `review_defaults` at the configuration root or
`defaults` inside a named review profile. An explicit launch word wins.
Omit `scope` and `width` to use the planner's choices. Set `reuse_lead` to
false for a fresh drafter. Matching Claude leads can reuse their isolated
planning transcript. Other routes run separately. Set `always_reflect` to
true to check even an empty union.

`effort` overrides individual entries in the pipeline's ladder. For example,
`{"finder_cold":"medium","judge_min":"medium","judge_hot":1}` sets a
cold finder, a judge floor and a one-step increase for hot batches.
A task effort pins that stage unless `adaptive` names the stage as
`finder`, `reflector` or `verifier`. A manual finder effort still wins.
