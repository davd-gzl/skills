#!/usr/bin/env python3
# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
"""The model each task runs on, read from the consumer's models.json, per Invariant 11 in core.md.

A profile is one model: `model`, optional `harness` (claude for a claude-* model, else named),
`variants` (the effort levels a non-claude harness takes), `effort` (overrides the task's), `ask` (runs only on the
user's word), `available` (false while the user has no access; every lookup skips it). A task lists profiles to `try`, in order, and ones to run
`also` beside the chosen one, with the task's `effort`. models.json sits at the consumer's root, the directory this repository is
mounted in.

    ./scripts/models.py pick <task>    the first available `try` profile: model, harness, effort
    ./scripts/models.py review-default <models.json>    the configured orchestrator model and CLI
"""
import json
import pathlib
import sys

# absolute, not resolve: a skills checkout linked into the consumer still finds the consumer's root. Called through a
# consumer's scripts/models.py link, the root is the directory above that scripts/.
_CALLED = pathlib.Path(__file__).absolute()
ROOT = _CALLED.parents[1] if _CALLED.is_symlink() and _CALLED.parent.name == 'scripts' else _CALLED.parents[2]
DEFAULT = ROOT / 'models.json'


def load(path=None):
    """models.json; ValueError on a profile naming no model."""
    # No models.json is a workspace running every step on the session's model, never an error.
    base = pathlib.Path(path or DEFAULT)
    cfg = json.loads(base.read_text(encoding='utf-8')) if base.exists() else {'profiles': {}, 'tasks': {}}
    for name, p in cfg.get('profiles', {}).items():
        if not isinstance(p, dict) or 'model' not in p:
            raise ValueError(f'profile {name} in models.json names no model')
    return cfg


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


# The model tiers a review task may name after its stage, review_finder_light: a consumer may set them ahead of the
# runner that reads them, and a launch must not fail on them meanwhile.
TIERS = ('light', 'critical')


def review_models(review, models=None):
    """The review pipeline's config with each stage's model from models.json: task review_<stage> sets that stage's
    model, the harness its profile names where not claude and its variants where the model runs off claude,
    review_cross_family the model of each finder's twin and of each critical batch's second judge, as
    stages.cross_family.
    ValueError on a model key in the review config itself, so a model is set in one file, and on a review_ task naming
    no stage, a stage's tier task, review_<stage>_<tier>, aside. A stage no task names runs on the session's model, as
    before."""
    models = models or load()
    # A preset or a scope lays its own stage keys over the config after this, so a model there would slip past too.
    presets = [(f'{p}.{st}', s) for table in ('presets', 'scope_stages') for p, stages in (review.get(table) or {}).items()
               if isinstance(stages, dict) for st, s in stages.items()]
    for stage, s in list(review.items()) + presets:
        if isinstance(s, dict) and not stage.startswith('_') and {'model', 'read_model'} & set(s):
            raise ValueError(f'review-pipeline.json sets a model on {stage}: set it as the review_{stage.split(".")[-1]} '
                             'task in models.json instead')
    for name in models.get('tasks', {}):
        if not name.startswith('review_'):
            continue
        tries, _, _ = task(models, name)
        if not tries:
            continue
        stage = name[len('review_'):]
        if stage == 'cross_family':
            review['cross_family'] = {'model': tries[0]['model'], **{k: tries[0][k] for k in ('harness', 'variants') if tries[0].get(k)}}
        elif isinstance(review.get(stage), dict):
            review[stage]['model'] = tries[0]['model']
            # A claude harness stays implicit: run-local runs a claude-* model on claude, and a stage naming none keeps
            # its label's effort. A model off claude takes its variants, whether its profile names its harness or not.
            harness = tries[0].get('harness')
            if harness not in (None, 'claude'):
                review[stage]['harness'] = harness
            if tries[0].get('variants') and (harness not in (None, 'claude') or not tries[0]['model'].startswith('claude-')):
                review[stage]['variants'] = tries[0]['variants']
        elif stage.rpartition('_')[2] in TIERS and isinstance(review.get(stage.rpartition('_')[0]), dict):
            continue  # a model tier's task, review_finder_light, which a runner without tiers leaves unread
        else:
            raise ValueError(f'models.json task {name} names no stage of review-pipeline.json')
    return review


def review_workspace(review, root):
    """The review pipeline's config with the consumer's workspace.json review_bundle_lines, a line count or a map from
    model id to one, as finder.bundle_lines, and review_budget_candidates, a candidate count or such a map, as
    verifier.budget_candidates, its _critical and _target keys the same way, and review_slots, the agents run-local.mjs
    runs at once, as slots; unchanged where that file or key is missing."""
    path = pathlib.Path(root) / 'workspace.json'
    ws = json.loads(path.read_text()) if path.is_file() else {}
    for key, stage, name in (('review_bundle_lines', 'finder', 'bundle_lines'), ('review_budget_candidates', 'verifier', 'budget_candidates'),
                             ('review_budget_candidates_critical', 'verifier', 'budget_candidates_critical'),
                             ('review_budget_candidates_target', 'verifier', 'budget_candidates_target')):
        if ws.get(key) is not None:
            review.setdefault(stage, {})[name] = ws[key]
    if ws.get('review_slots') is not None:
        review['slots'] = ws['review_slots']
    return review


def main(argv):
    if argv[:1] == ['review-default'] and len(argv) == 2:
        try:
            cfg = load(argv[1])
            if 'orchestrator' not in cfg.get('tasks', {}):
                raise ValueError('models.json has no orchestrator task')
            tries, _, _ = task(cfg, 'orchestrator')
            if not tries:
                raise ValueError('the orchestrator task has no available profile')
            chosen = tries[0]
            if chosen.get('ask'):
                raise ValueError(f'orchestrator profile {chosen["name"]} requires explicit approval')
            if chosen.get('harness') != 'claude':
                raise ValueError('the current review orchestrator requires a profile with the claude harness')
            model = chosen['model']
            if not isinstance(model, str) or not model or any(c.isspace() for c in model) or model.startswith('-'):
                raise ValueError('the orchestrator profile has no valid model id')
        except (KeyError, ValueError, AttributeError, OSError) as e:
            print(f'models: {e}', file=sys.stderr)
            return 2
        print(f'{model}\t{chosen["harness"]}')
        return 0

    if argv[:1] == ['pick'] and len(argv) == 2:
        try:
            tries, also, effort = task(load(), argv[1])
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
    print(__doc__.strip().split('\n\n')[2], file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
