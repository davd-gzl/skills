---
name: models
description: Which model runs a step, read from the consumer's models.json. Use when dispatching a subagent, sizing a review stage, or writing models.json; covers profiles, tasks and the upgrade line.
---

# Models

The consumer's `models.json`, at the root this repository is mounted in, holds
every model choice, per Invariant 11 in `skills/core.md`; the user alone
changes it. `skills/scripts/models.py pick <task>` prints the first available
profile of a task's `try` list, with its model, harness and effort.

```json
{
  "profiles": {"main": {"model": "claude-opus-5-5"}},
  "tasks": {"judge": {"try": ["main"], "effort": "medium", "why": "one line read off the model notes"}}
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
  Its `review_cross_family` task may carry `roles`, `finder`, `judge` or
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
