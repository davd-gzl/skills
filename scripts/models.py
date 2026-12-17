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
import re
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
REVIEW_HARNESSES = ('claude', 'codex', 'opencode', 'vibe')
ADAPTER_NAME = re.compile(r'[a-z][a-z0-9_-]{0,63}')
PROVIDER_KEY = re.compile(r'[A-Z][A-Z0-9_]*_API_KEY')
PUBLISHING_KEY_PREFIXES = ('GIT', 'GH_', 'SSH_', 'KEYRING_', 'CI_', 'DOCKER_', 'NPM_', 'AWS_', 'GCP_', 'AZURE_',
                           'SLACK_', 'DISCORD_', 'GLAB_', 'BITBUCKET_', 'PYPI_', 'TWINE_')


def review_adapters(registry):
    """Validate workspace or pinned review adapter definitions without reading their commands or environment."""
    if not isinstance(registry, dict):
        raise ValueError('review_harnesses must be an object of named adapters')
    adapters = {}
    for name, spec in registry.items():
        if (not isinstance(name, str) or not ADAPTER_NAME.fullmatch(name)
                or name in (*REVIEW_HARNESSES, 'constructor', 'prototype')):
            raise ValueError(f'invalid custom review harness name {name!r}')
        if not isinstance(spec, dict) or set(spec) - {'argv', 'env'}:
            raise ValueError(f'review harness {name} must define argv and optional env')
        argv = spec.get('argv')
        if (not isinstance(argv, list) or not argv
                or any(not isinstance(arg, str) or '\0' in arg for arg in argv)
                or not pathlib.Path(argv[0]).is_absolute()):
            raise ValueError(f'review harness {name} needs argv starting with an absolute executable path')
        env = spec.get('env', [])
        if not isinstance(env, list) or any(
            not isinstance(key, str) or not PROVIDER_KEY.fullmatch(key) or key.startswith(PUBLISHING_KEY_PREFIXES)
            for key in env
        ):
            raise ValueError(f'review harness {name} env takes only model provider API key names')
        adapters[name] = {'argv': list(argv)}
        if env:
            adapters[name]['env'] = list(dict.fromkeys(env))
    return adapters


def review_assignment(model, harness, adapters=()):
    if not isinstance(model, str) or not model or model.startswith('-') or any(c.isspace() for c in model):
        raise ValueError(f'invalid review model {model!r}')
    if not isinstance(harness, str) or (harness not in REVIEW_HARNESSES and harness not in adapters):
        raise ValueError(f'unknown review harness {harness!r}')
    return {'model': model, 'harness': harness}


def review_orchestrator(config, role='orchestrator', fallback=None, adapters=None):
    if role not in config.get('tasks', {}):
        if fallback:
            return fallback
        raise ValueError('models.json has no orchestrator task')
    tries, _, effort = task(config, role)
    if not tries:
        raise ValueError(f'{role} has no available profile')
    chosen = tries[0]
    if chosen.get('ask'):
        raise ValueError(f'{role} profile {chosen["name"]} requires explicit approval')
    if adapters is None:
        adapters = review_adapters(config.get('review_harnesses', {}))
    harness = chosen.get('harness')
    result = review_assignment(chosen['model'], harness, adapters)
    if harness not in ('claude', 'codex') and harness not in adapters:
        raise ValueError(f'{role} takes a claude, codex or configured review harness')
    if effort := chosen.get('effort') or effort:
        result['effort'] = effort
    return result


def review_models(review, models=None):
    """The review pipeline's config with each stage's model from models.json: task review_<stage> sets that stage's
    model, the harness its profile names where not claude and its variants where the model runs off claude,
    review_cross_family the model of each finder's twin and of each critical batch's second judge, as
    stages.cross_family. An optional review_reflector task supplies the reflector's model, harness and effort.
    ValueError on a model key in the review config itself, so a model is set in one file, and on a review_ task naming
    no stage, a stage's tier task, review_<stage>_<tier>, aside. A stage no task names runs on the session's model, as
    before. The reflector inherits the verifier's settings when it has no override."""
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
        tries, _, effort = task(models, name)
        if not tries:
            continue
        stage = name[len('review_'):]
        if stage == 'cross_family':
            review['cross_family'] = {'model': tries[0]['model'], **{k: tries[0][k] for k in ('harness', 'variants') if tries[0].get(k)}}
        elif stage == 'reflector':
            chosen = tries[0]
            reflector = review.setdefault(stage, {})
            reflector.update({key: chosen[key] for key in ('model', 'harness', 'variants') if chosen.get(key)})
            if selected_effort := chosen.get('effort') or effort:
                reflector['effort'] = selected_effort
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


def cross_family_words(review, twins, second_judge):
    """The review pipeline's config with stages.cross_family kept only on the user's word: twins, the `mistral` word and
    --cross-family, keeps it for each finder's twin; second_judge, the `second-judge` word and --second-judge, keeps it
    and sets its second_judge, for a second judge on each critical batch. Without either it goes."""
    if not (twins or second_judge):
        review.pop('cross_family', None)
    elif second_judge and isinstance(review.get('cross_family'), dict):
        review['cross_family']['second_judge'] = True
    return review


def main(argv):
    if argv[:1] == ['review-default'] and len(argv) == 2:
        try:
            selected = review_orchestrator(load(argv[1]))
        except (KeyError, ValueError, TypeError, AttributeError, OSError) as e:
            print(f'models: {e}', file=sys.stderr)
            return 2
        print(f'{selected["model"]}\t{selected["harness"]}')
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
