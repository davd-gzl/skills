# Review pipeline settings

[review-setup.sh](../review-setup.sh) loads [review-pipeline.json](review-pipeline.json)
into `args.stages` for [review-pipeline.js](review-pipeline.js). Set stage
models through the `review_<stage>` tasks in the workspace's `models.json`.
Stages inherit the session model by default. The optional
`review_cross_family` task supplies `stages.cross_family` when setup receives
`--second-judge`, in both roles, or where a review profile names its `roles`:
`finder` twins each finder, `judge` adds the second judge.

The workflow returns the `round assemble` command. The orchestrator runs it
and writes the draft and overview. [review.md](../../review.md) describes the
full review process.

## Custom harnesses

Run `scripts/review-start.sh --profile local quick plan owner/repo#42` to
preview the selected profile, or drop `plan` to run it. The shell command
and app shortcuts use the same workspace configuration.

```json
{
  "profiles": {
    "external": {"model": "provider/model", "harness": "local-adapter", "effort": "medium"}
  },
  "tasks": {"orchestrator": {"try": ["external"]}},
  "review_profiles": {"local": {}},
  "review_harnesses": {
    "local-adapter": {"argv": ["/usr/local/bin/review-adapter"], "env": ["PROVIDER_API_KEY"]}
  }
}
```

Install the adapter and its dependencies outside the review trees. Use an
absolute executable path in `argv`. Additional entries are passed as individual
arguments. The adapter runs inside Agent OS isolation, with pinned review trees
and scoped output paths.
`env` is optional and names model API key variables to pass into that process.
The round saves the selected command and variable names with its assignments.

The adapter gets one JSON object on stdin with `model`, `label`, `prompt`,
and the available `effort` and `phase`. It reads the prompt, runs the model or
harness, and prints one JSON object on stdout. Return the model's answer as
`text`. Optionally return the served `model`, applied `effort`, `usage`, or
`cost`. For stages that ask for a JSON answer, put that JSON in the `text`
string. Adapter diagnostics go to stderr.

## Planner

`planner.skip` true skips the planner stage, so rules pack the bundles.

## Finder

*Sizing* in `skills/review.md` gives how zones pack into
bundles and what each finder reads. Its keys:

- `finder.bundle_lines`: the lines one bundle holds, or a map keyed by finder
  model with a `default` entry.
- `finder.bundle_scale`: the share of `finder.bundle_lines` each focus width
  takes, per *Presets* below.
- `finder.second`: false runs framings A and B in one finder over the bundle.
- `finder.effort`: the finders' effort, which setup's `--effort` replaces.
- `finder.tools`: a cap on a finder's tool calls, its sufficiency not yet
  measured.

## Guarantees

A guarantee, passed in `--guarantees` or the planning output's `guarantees`,
is a JSON object per property:

```json
{"id": "supply-cap", "statement": "minted never exceeds the cap",
 "files": ["mint.go", "burn.go"],
 "evidence": "a test minting to the cap from both paths",
 "requires_run": true, "independent": false,
 "formal_proof": [{"tool": "...", "obligation": "...", "assumptions": "...", "coverage": "partial"}]}
```

- `id` is unique and lowercase.
- `files` are repository-relative, and at least one sits in a code finder's
  bundle.
- The first file a code finder's bundle holds picks the owner, its framing B
  finder where the framings run apart.
- The statement is an invariant, held initially and kept by each transition;
  a bound, limiting a value or a resource; or a postcondition, held on return
  or unwind.
- `requires_run` is true unless set false, which lets a read settle it.
- `independent: true` sends it to the owner's twin as well, which needs the
  second model on, and a read settles it only once both reads do.
- `formal_proof` gives the exact property in `obligation` and what the
  proof's model takes for granted in `assumptions`, its `coverage` `full`
  where the proof covers the whole guarantee and `partial` for a subclaim or
  a model that leaves behaviour out.

## Claims and rendered pages (`content_finder`)

The full scope runs separate finders for claims and rendered pages.
`+claims` also requests a claims finder. Both use the finder launch
settings by default. The optional `review_content_finder` task chooses
an independent profile.

## Reflector

*Judging* in `skills/review.md` gives what the reflector
reads. It takes the verifier's launch settings, or the profile of the
`review_reflector` task where `models.json` sets one, and an effort under
`reflector` overrides the verifier's.

## Verifier

*Judging* in `skills/review.md` gives how judges batch and
when a second judge runs. Its keys:

- `budget_lines`: the changed lines one judge reads, the unscaled
  `finder.bundle_lines` while null.
- `budget_candidates`: the candidates one batch holds, a file's candidates
  kept together up to it.
- `budget_candidates_target`: where set, a batch closes before a file that
  would take it past this.
- `budget_score`: where set, replaces the two above: a batch closes on the
  verify work its candidates carry, each its finder's `effort`, 1 to 3, 2
  where none is given, one less where it `shares` a setup key with a
  candidate already in the batch. `workspace.json` sets it as
  `review_budget_score`, a number or a map from the judges' model id to
  one, `default` for any other model.
- The `_critical` form of each, and `effort_critical` beside `effort`, for a
  hot bundle's judges.

## Scopes (`scope_stages`)

Setup's `--scope` selects lean, normal or full from `finder.scopes` and
writes its angles to `finder.angles`. The runner and the projection
both apply the scope's `scope_stages` settings before the preset's settings.
See [Presets in review.md](../../review.md#presets).

The workflow reads `catalog`, `craft`, `claims` and `page` from the scope's
angle names. The projection prices the other names as labels. A list limited
to claims and page runs no code finder.

## Presets

`review tight`, `review standard` and `review wide` set the focus width,
each preset's `finder.bundle_scale`, `standard` by default. The config keeps
`heavy` and `light` as the preset ids of `tight` and `wide`. The plan says
"Bound check" where a finder owns a limit or a guarantee.

The `critical` preset's empty angle list replaces the scope's, and
`args.topics` hands its bounds to the bound finders, per *The critical pass*
in `skills/review.md`.

## Settings awaiting measurement (`_unmeasured`)

These entries flag values set by judgment. The retro in
[review.md](../../review.md) checks each against the round and either keeps
it or proposes a value backed by the round's evidence. Remove the entry once
a measurement backs the setting.

## Projection baseline (`_baseline`)

[review-plan.py](../review-plan.py) projects a round from per-agent output
tokens and minutes measured in an earlier round, as identified in
`_baseline.measured_on`. The measured round's merged candidate count is
`candidates`, from `finders` finders at candidate `cap`. `finder_min`,
`reflect_min`, `verifier_min` and `draft_min` come from the later rounds
`measured_on` names. `verifier_out` was measured before the tool-call budget.
Scaling it by the configured tools relative to the baseline's tool count
remains an estimate until a budgeted round measures it.

The `*_out` values come from [review-retro.py](../review-retro.py) over that
round's workflow directory. From the same transcripts, `stage_turns` records API calls per agent,
`stage_ctx` records mean context per call and `cache_write_share` records
cache writes relative to reads. The projection multiplies agent count,
turns and mean context to estimate cache reads, which account for most of
the round's cost.

The worker USD estimate uses the workspace's `rates.per_million` with its
`write_1h` rate, or planner-only `rates.review_per_million` API reference
rates. Reference rows give `in`, `out`, `read` and `write` in USD per million
tokens and may record `source`, `read_date` and `basis`. Use the full model
ID. The projection uses output and estimated cache reads and writes. It marks API-reference prices
in the preview. Account billing is separate. Missing or invalid worker
rates leave the aggregate estimate unavailable.

### Relative output prices (`_baseline.price`)

The projection's output-token price of each model family, as a ratio to the
one set to 1.0.
