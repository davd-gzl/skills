---
name: models
description: Which model runs a step, read from the consumer's models.json. Use when dispatching a subagent, sizing a review stage, running a flow, choosing a fix's judges, or writing models.json; covers profiles, tasks, modes, variants and the upgrade line.
---

# Models

The consumer's `models.json`, at the root this repository is mounted in, holds
every model choice, per Invariant 11 in `skills/core.md`; the user alone
changes it. `skills/scripts/models.py pick <task>` prints the first available
profile of a task's `try` list, with its model, harness and effort; a flow's
`mode` may start a step further down that list.

```json
{
  "profiles": {"main": {"model": "claude-opus-5-5", "family": "claude"}},
  "tasks": {"judge": {"try": ["main"], "effort": "medium", "why": "one line read off the model notes"}}
}
```

- A profile is one model and its `family`, the line of models it belongs to:
  `available: false` keeps one the user cannot run yet and never picks it,
  `ask` runs it only on the user's word, and its own `effort` overrides the
  task's.
- A task lists the profiles it `try`s in order and those it runs `also`
  beside on the same work, the `try` profile judging what they return, with
  an `effort` and a `why`. A subagent's wording takes `wording`, a check that
  only reads and compares `read_check`, a plan `plan`, a fix's code `build`,
  and a judgment of what a rule, a design or code means `judge`. The review
  runner's stages take `review_<stage>`, its read judges `review_read`, and
  the critical pass's second family `review_cross_family`, whose `after`
  names the review words its pass follows. The `merge_judge` task lists
  `judges` instead, every one of which runs, per
  `skills/commands/ws/autopilot.md`; `skills/scripts/merge-judges.py` reads
  it, and `pick` refuses it, having no `try` list.
- The agent moves one profile up a task's list when a result is refuted
  twice. An agent that finds its step beyond it ends on `UPGRADE: <why, and
  what it found>`, and the next profile continues from that, never a blind
  retry. A wait *Consent* in `skills/core.md` names finishes every part that
  does not need it, then asks on an `Upgrade: <task> from <profile>, <why>,
  proposing <what would unblock it>` line.
- In a flow, which the consumer's flow runner executes, a `rate` line runs the `rate` task, a rater apart from the
  planner, on the class of the change and the severity of where it lands, 0
  to 6, a project's `--severity` map a floor it cannot lower. `mode` picks,
  per task, the profile each risk starts on; `max` is the default, and a task
  moves to a cheaper start only where `skills/scripts/models.py compare` shows
  that risk band as good there. No mode lowers `rate` or `judge`, so risk and
  quality mean the same in each.
- Every flow run is a line in the consumer's `metrics/flow-runs.jsonl`:
  `compare` ranks configurations by the share whose `QUALITY` held, then cost,
  and `agreement` counts how often each shadow `also` profile rated as its
  main. To compare configurations an agent may write a variant file that
  reorders or drops the profiles a task lists, never adds one, and run it with
  `--models`, never to re-run work a model refused; `skills/scripts/models.py
  promote` writes it into `models.json` only when the user asks in the turn.
- The notes under `skills/knowledge/models/` are read whole only when
  `models.json` is written; a review round reads just the session model's
  review section.
