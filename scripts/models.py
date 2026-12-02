#!/usr/bin/env python3
# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
"""The model each task runs on, read from the consumer's models.json, per Invariant 11 in core.md.

A profile is one model: `model`, optional `harness` (claude for a claude-* model, else named),
`variants` (the effort levels a non-claude harness takes), `effort` (overrides the task's), `ask` (runs only on the
user's word), `available` (false while the user has no access; every lookup skips it) and `family` (the model
family it belongs to, which scripts/merge-judges.py compares). A task lists profiles to `try`, in order, and ones to run
`also` beside the chosen one, with the task's `effort`; the `merge_judge` task lists instead the `judges` that each
run, per commands/ws/autopilot.md. `modes` name, per task, the profile a flow step starts on from each risk up, and
`mode` picks the one in force. A variant file passed as --models holds only `tasks` and `mode`: each key it gives replaces that
key of the task, the rest kept, and its `try`, `also` and `judges` name only profiles the task already lists.
models.json and metrics/flow-runs.jsonl sit at the consumer's root, the directory this repository is mounted in.

    ./scripts/models.py pick <task> [--models <variant.json>]   the first available `try` profile: model, harness, effort
    ./scripts/models.py compare [<workflow>]                    each configuration's runs from metrics/flow-runs.jsonl
    ./scripts/models.py agreement                               how often each shadow rated a run as its main profile did
    ./scripts/models.py promote <variant.json>                  write the variant's tasks into models.json
"""
import hashlib
import json
import os
import pathlib
import sys

# absolute, not resolve: a skills checkout linked into the consumer still finds the consumer's root.
ROOT = pathlib.Path(__file__).absolute().parents[2]
DEFAULT = ROOT / 'models.json'
RUNS = ROOT / 'metrics' / 'flow-runs.jsonl'


def load(variant=None, path=None):
    """models.json, with a variant's tasks laid over it key by key; ValueError on a malformed file, and on a variant
    naming anything but tasks or giving a task a profile it does not already list: which models may run, and on
    which work, is the user's alone, so a variant only reorders or drops."""
    # No models.json is a workspace running every step on the session's model, never an error.
    base = pathlib.Path(path or DEFAULT)
    cfg = json.loads(base.read_text(encoding='utf-8')) if base.exists() else {'profiles': {}, 'tasks': {}}
    for name, p in cfg.get('profiles', {}).items():
        if not isinstance(p, dict) or 'model' not in p:
            raise ValueError(f'profile {name} in models.json names no model')
    if variant:
        over = json.loads(pathlib.Path(variant).read_text(encoding='utf-8'))
        if not isinstance(over, dict) or set(over) - {'tasks', 'mode'} or not isinstance(over.get('tasks', {}), dict):
            raise ValueError(f'{variant}: a variant is {{"tasks": {{<task>: {{<key>: <value>}}}}, "mode": <mode>}} and nothing else')
        if 'mode' in over:
            if over['mode'] not in cfg.get('modes', {}) or over['mode'].startswith('_'):
                raise ValueError(f'{variant}: mode {over["mode"]} is none of models.json\'s modes')
            cfg['mode'] = over['mode']
        tasks = cfg.setdefault('tasks', {})
        for name, t in over.get('tasks', {}).items():
            if not isinstance(t, dict):
                raise ValueError(f'{variant}: task {name} is not an object')
            base = tasks.get(name, {})
            listed = set(base.get('try', [])) | set(base.get('also', [])) | set(base.get('judges', []))
            if added := (set(t.get('try', [])) | set(t.get('also', [])) | set(t.get('judges', []))) - listed:
                raise ValueError(f'{variant}: task {name} gains {", ".join(sorted(added))}; a variant only reorders '
                                 'or drops the profiles models.json lists for it')
            tasks[name] = {**base, **t}
    return cfg


def label(variant=None, path=None):
    """What a run's configuration is called in flow-runs.jsonl: its file and a hash of its text and of models.json
    under it, so a file edited between runs, or two files of one name, never pool in compare."""
    base = pathlib.Path(path or DEFAULT).resolve()
    f = pathlib.Path(variant).resolve() if variant else base
    name = os.path.relpath(f, ROOT) if f.is_relative_to(ROOT) else str(f)
    text = (base.read_bytes() if base.exists() else b'') + (f.read_bytes() if variant else b'')
    return f'{name}@{hashlib.sha256(text).hexdigest()[:8]}'


def profile(models, name):
    """The named profile with its name and harness filled in; KeyError on a name no profile has."""
    p = dict(models['profiles'][name])
    p['name'] = name
    p.setdefault('harness', 'claude' if p['model'].startswith('claude-') else None)
    return p


def task(models, name):
    """(try, also, effort) of a task, unavailable profiles dropped; KeyError on an unknown task or profile."""
    t = models['tasks'][name]
    keep = lambda names: [p for p in (profile(models, n) for n in names) if p.get('available', True)]
    return keep(t.get('try', [])), keep(t.get('also', [])), t.get('effort')


def first_model(name, models=None):
    """The model of a task's first available profile, or None where models.json names no such task."""
    models = models or load()
    if name not in models.get('tasks', {}):
        return None
    tries, _, _ = task(models, name)
    return tries[0]['model'] if tries else None


BANDS = ((0, 2, 'low'), (3, 4, 'mid'), (5, 6, 'high'))
FEW = 5  # runs below which a row's share says little


def band(risk):
    """A run's risk band; a run with no `rate` line has no risk and is its own row, never low."""
    if risk is None:
        return 'unrated'
    return next((name for lo, hi, name in BANDS if lo <= risk <= hi), 'high')


def review_models(review, models=None):
    """The review pipeline's config with each stage's model from models.json: task review_<stage> sets that stage's
    model, review_read the read judges' cheaper tier. ValueError on a model key in the review config itself, so a
    model is set in one file. A stage no task names runs on the session's model, as before."""
    models = models or load()
    # A preset lays its own stage keys over the config after this, so a model there would slip past too.
    presets = [(f'{p}.{st}', s) for p, stages in review.get('presets', {}).items() if isinstance(stages, dict)
               for st, s in stages.items()]
    for stage, s in list(review.items()) + presets:
        if isinstance(s, dict) and not stage.startswith('_') and {'model', 'read_model'} & set(s):
            raise ValueError(f'review-pipeline.json sets a model on {stage}: set it as the review_{stage.split(".")[-1]} or '
                             'review_read task in models.json instead')
    for name in models.get('tasks', {}):
        if not name.startswith('review_') or name == 'review_cross_family':
            continue
        tries, _, _ = task(models, name)
        if not tries:
            continue
        stage = name[len('review_'):]
        if stage == 'read':
            review.setdefault('verifier', {})['read_model'] = tries[0]['model']
        elif isinstance(review.get(stage), dict):
            review[stage]['model'] = tries[0]['model']
        else:
            raise ValueError(f'models.json task {name} names no stage of review-pipeline.json')
    return review


def compare(workflow=None, path=RUNS):
    """Per workflow, risk band and configuration: the share of runs whose QUALITY held, then mean cost and minutes,
    handovers and upgrades asked. Rows rank on that share first, cost only breaking ties, so a cheap configuration
    leads only where it is as good."""
    rows = {}
    for line in path.read_text(encoding='utf-8').splitlines() if path.exists() else []:
        r = json.loads(line)
        # A replay with --again pays only for what it reran, so it would lower its configuration's mean cost.
        if (workflow and r['workflow'] != workflow) or r.get('again'):
            continue
        key = (r['workflow'], band(r.get('risk')), f'{r["config"]} {r.get("mode") or "-"}')
        s = rows.setdefault(key, {'runs': 0, 'rated': 0, 'good': 0, 'cost': 0.0, 'minutes': 0.0, 'handovers': 0, 'upgrades': 0})
        s['runs'] += 1
        s['rated'] += 'quality' in r
        s['good'] += r.get('quality') is True
        s['cost'] += r.get('cost') or 0
        s['minutes'] += r.get('minutes') or 0
        s['handovers'] += r.get('handovers') or 0
        s['upgrades'] += r['exit'] == 3
    share = lambda s: s['good'] / s['rated'] if s['rated'] else -1
    out = ['| Workflow | Risk | Config and mode | Runs | Good | Mean cost | Mean minutes | Handovers | Upgrades asked |',
           '| --- | --- | --- | --- | --- | --- | --- | --- | --- |']
    for (wf, b, conf), s in sorted(rows.items(), key=lambda kv: (kv[0][0], kv[0][1], -share(kv[1]), kv[1]['cost'] / kv[1]['runs'])):
        n = s['runs']
        good = f'{s["good"]}/{s["rated"]}' + (' (few)' if s['rated'] < FEW else '') if s['rated'] else 'no QUALITY line'
        out.append(f'| {wf} | {b} | {conf} | {n} | {good} | ${s["cost"] / n:.2f} | {s["minutes"] / n:.1f} | {s["handovers"]} | {s["upgrades"]} |')
    return '\n'.join(out) if rows else 'no runs recorded'


def agreement(path=RUNS):
    """Per task and shadow profile: ratings shadowed, how many gave the same risk as the main profile, how many
    lower and how many higher. A shadow that matches on every rating, the high ones above all, can replace it."""
    rows = {}
    for line in path.read_text(encoding='utf-8').splitlines() if path.exists() else []:
        r = json.loads(line)
        for s in [] if r.get('again') else r.get('shadows', []):
            row = rows.setdefault((s['task'], s['main'], s['shadow']), {'n': 0, 'same': 0, 'lower': 0, 'higher': 0, 'high_same': 0, 'high': 0})
            row['n'] += 1
            row['same' if s['shadow_risk'] == s['risk'] else 'lower' if s['shadow_risk'] < s['risk'] else 'higher'] += 1
            if band(s['risk']) == 'high':
                row['high'] += 1
                row['high_same'] += s['shadow_risk'] == s['risk']
    out = ['| Task | Main | Shadow | Ratings | Same | Lower | Higher | Same where high |', '| --- | --- | --- | --- | --- | --- | --- | --- |']
    for (task, main, shadow), r in sorted(rows.items()):
        out.append(f'| {task} | {main} | {shadow} | {r["n"]}{" (few)" if r["n"] < FEW else ""} | {r["same"]} | {r["lower"]} | '
                   f'{r["higher"]} | {r["high_same"]}/{r["high"]} |')
    return '\n'.join(out) if rows else 'no shadow ratings recorded'


def promote(variant, path=DEFAULT):
    """Write a variant's tasks into models.json, keeping every other key as it stands."""
    cfg = load(variant, path)
    pathlib.Path(path).write_text(json.dumps(cfg, indent=2) + '\n', encoding='utf-8')


def main(argv):
    if argv[:1] == ['pick'] and len(argv) in (2, 4) and argv[2:3] in ([], ['--models']):
        variant = argv[3] if len(argv) == 4 else None
        try:
            tries, also, effort = task(load(variant), argv[1])
        except KeyError as e:
            print(f'models: no task or profile {e}', file=sys.stderr)
            return 2
        except ValueError as e:
            print(f'models: {e}', file=sys.stderr)
            return 2
        if not tries:
            print(f'models: task {argv[1]} has no available profile', file=sys.stderr)
            return 2
        p = tries[0]
        print(f'{p["name"]} {p["model"]} {p["harness"]} {p.get("effort") or effort or "-"}'
              + ''.join(f' also:{q["name"]}' for q in also))
        return 0
    if argv[:1] == ['compare']:
        print(compare(argv[1] if len(argv) > 1 else None))
        return 0
    if argv == ['agreement']:
        print(agreement())
        return 0
    if argv[:1] == ['promote'] and len(argv) == 2:
        try:
            promote(argv[1])
        except ValueError as e:
            print(f'models: {e}', file=sys.stderr)
            return 2
        print(f'models: {argv[1]} written into models.json')
        return 0
    print(__doc__.strip().split('\n\n')[2], file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
