# Review pipeline settings

[review-setup.sh](../review-setup.sh) loads [review-pipeline.json](review-pipeline.json)
into `args.stages` for [review-pipeline.js](review-pipeline.js). Set stage
models through the `review_<stage>` tasks in the workspace's `models.json`.
Stages inherit the session model by default. The optional
`review_cross_family` task supplies `stages.cross_family` when setup receives
`--second-judge`.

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

`planner.skip` is true. Rules pack the bundles after experiments with an
LLM planner showed no measured gain.

## Finder

Finders use the [finder skill](../../review-finder/SKILL.md). The risk table's
changed code files group into zones in catalog order. The first touched
catalog section that names a file owns it. A directory groups files with
no catalog section. Zones merge into bundles up to `finder.bundle_lines`,
which defaults to 400. The setting can also be a map keyed by finder model,
with a `default` entry. The selected focus width multiplies that size by
`finder.bundle_scale`. Config, docs and tests ride with their code. A change
without code can get one finder capped at high effort, and its twin when
`--second-judge` is active.

With `finder.second` false, one finder reads the whole bundle. Framing A
asks what the change does wrong, then framing B asks who it reaches. A hot
file or `args.critical_path` makes the bundle critical and adds the bound angle.
With a cross-family model active, each finder over a bundle gets a twin
with the same framing and job.

Code finders work without the author's words. They look for Criticals and
Warnings, and include any Nits they encounter, quoting the relevant line
and naming a check. Code finders leave execution to the judges. A finder
that dies gets one retry.
Unfinished or unread work, leads, and bounds with no recorded run go to
the reflector and the result's `thin` record. The finder does not rerun
that work.

`finder.effort` defaults to high and setup's `--effort` replaces it.
`finder.tools` caps tool calls. Its sufficiency is still unmeasured.

### Claims and rendered pages (`content_finder`)

The full scope runs separate finders for claims and rendered pages.
`+claims` also requests a claims finder. Both use the finder launch
settings by default. The optional `review_content_finder` task chooses
an independent profile.

## Reflector

Once the finders finish, one fresh agent on the
[judge skill](../../review-judge/SKILL.md) reads their union. It first writes
groups of candidates naming the same defect. Judges can start on those
groups while the reflector continues, with one judgment per group. The
reflector then checks the leads and the parts of the change the finders did
not cover, including catalog lines no candidate addresses. A second wave
judges the candidates the reflector adds alongside the first wave.

The reflector inherits the verifier's launch settings by default. The
`review_reflector` task in `models.json` can give it a separate profile.
An effort set under `reflector` overrides the verifier's effort.

## Verifier

Each wave assigns one judge per bundle, subject to the batch limits.
A candidate whose file is outside the bundles joins the bundle nearest by
directory. Each candidate gets its own run.

- `budget_lines` caps the changed lines a judge reads. When null, it
  follows the unscaled `finder.bundle_lines`.
- `budget_candidates` caps the candidates per batch at three by default.
  The line and candidate caps determine when a bundle splits. A file's
  candidates stay together up to the candidate cap.
- `budget_candidates_target` is null by default. Set it to close a batch
  before adding a file that would take it past the target, while keeping
  that file's candidates together up to the candidate cap.
- Critical bundles use the corresponding `_critical` limits. The default
  critical candidate cap is two. Those judges use `effort_critical` and
  the ordinary judges use `effort`. Both default to high.

With a cross-family model active, critical batches on a change with code
get an independent second judge, including each batch of the critical
preset's pass. A disagreement goes to a third judge on the first judge's
model. An additional defect a judge reports on a line no candidate covers
goes to one more wave. That wave's own reports stay in `other_bugs`.

## Scopes (`scope_stages`)

Setup's `--scope` selects lean, normal or full from `finder.scopes` and
writes its angles to `finder.angles`. The runner and the projection
both apply the scope's `scope_stages` settings before the preset's settings.
See [Presets in review.md](../../review.md#presets).

The workflow reads `catalog`, `craft`, `claims` and `page` from the scope's
angle names. The projection prices the other names as labels. A list limited
to claims and page runs no code finder.

## Presets

`review tight`, `review standard`, and `review wide` select focus width.
Standard is the default. The `finder.bundle_scale` values are 0.25, 0.5,
and 1 respectively. The config keeps `heavy` and `light` as preset IDs
for tight and wide. The plan says **Bound check** when a finder owns a
specific limit or guarantee.

A security concern selects critical. The preset's empty angle list
supersedes the scope's list. `args.topics` supplies the bounds to the
bound finders, one finder per group. Coverage requires a run with its
output quoted.

## Settings awaiting measurement (`_unmeasured`)

These entries flag values set by judgment. The retro in
[review.md](../../review.md) checks each against the round and either keeps
it or proposes a value backed by the round's evidence. Remove the entry once
a measurement backs the setting.

## Projection baseline (`_baseline`)

[review-plan.py](../review-plan.py) projects a round from per-agent output
tokens and minutes measured in an earlier round, as identified in
`_baseline.measured_on`. The measured round's merged candidate count is
`candidates`, from `finders` finders at candidate `cap`. `verifier_min`
records the slowest verifier. It and `verifier_out` were measured before the
tool-call budget. Scaling them by the configured tools relative to the
baseline's tool count remains an estimate until a budgeted round measures it.

The `*_out` values come from [review-retro.py](../review-retro.py) over that
round's workflow directory. The earlier regex count read about twice as
high. From the same transcripts, `stage_turns` records API calls per agent,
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

These are output-token price ratios relative to Opus for the projection.
