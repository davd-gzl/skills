"""Resolve the workspace's review tasks once, then give preview and setup the same assignments."""

import argparse
import json
import os
from pathlib import Path
import re
import sys
import tempfile

import models


FILENAME = 'review-profile.json'
ROUND = re.compile(r'(\d+)-([0-9a-f]{7,40})\Z')
NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z')
HARNESSES = models.REVIEW_HARNESSES


def read(path):
    if path.is_symlink():
        raise ValueError(f'{path} is a symlink')
    snapshot = json.loads(path.read_text())
    if snapshot.get('version') != 1:
        raise ValueError(f'{path} has an unknown review profile format')
    if 'adapters' in snapshot:
        snapshot['adapters'] = models.review_adapters(snapshot['adapters'])
    return snapshot


def write(path, snapshot):
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, delete=False) as out:
        temporary = Path(out.name)
        try:
            json.dump(snapshot, out, indent=2)
            out.write('\n')
            out.close()
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def resolve(args):
    config = models.load(args.models)
    tasks = config.get('tasks', {})
    overlay = {}
    if args.name:
        try:
            overlay = config.get('review_profiles', {})[args.name]
        except KeyError:
            raise ValueError(f'unknown review profile {args.name!r}') from None
        if not isinstance(overlay, dict) or any(t != 'orchestrator' and not t.startswith('review_') for t in overlay):
            raise ValueError(f'review profile {args.name!r} takes orchestrator and review_* tasks')
        tasks = {**tasks, **overlay}
    config = {**config, 'tasks': tasks}

    adapters = models.review_adapters(config.get('review_harnesses', {}))
    orchestrator = models.review_orchestrator(config, 'orchestrator', adapters=adapters)
    planning = models.review_orchestrator(config, 'review_planner', orchestrator, adapters=adapters)
    drafting = models.review_orchestrator(config, 'review_drafter', orchestrator, adapters=adapters)
    primary = orchestrator['harness']
    runner_harness = args.harness or (primary if primary == 'codex' or primary in adapters else None)
    fallback = runner_harness or 'opencode'

    worker_config = {**config, 'tasks': {t: spec for t, spec in tasks.items()
                                         if t not in ('review_planner', 'review_drafter')}}
    pipeline = models.review_models(json.loads(args.pipeline.read_text()), worker_config)
    stages = {}
    for stage in ('planner', 'finder', 'content_finder', 'verifier', 'reflector', 'cross_family'):
        options = pipeline.get(stage)
        if options is None:
            continue
        worker_model = options.get('model')
        if not worker_model and stage in ('content_finder', 'reflector', 'cross_family'):
            continue  # optional stages keep their runtime fallback unless configured
        model = worker_model or orchestrator['model']
        inferred = 'claude' if model.startswith('claude-') else fallback
        default_harness = fallback if not worker_model and fallback in adapters else inferred
        harness = options.get('harness') or default_harness
        task = 'review_' + stage
        if task in tasks:
            tries, _, effort = models.task(config, task)
            if tries:
                chosen = tries[0]
                if chosen.get('ask'):
                    raise ValueError(f'{stage} profile {chosen["name"]} requires explicit approval')
                if args.name or fallback in adapters or chosen.get('harness') in adapters:
                    harness = chosen.get('harness') or harness
                    if (effort := chosen.get('effort') or effort) and stage != 'cross_family':
                        options['effort'] = effort
        stage_assignment = models.review_assignment(model, harness, adapters)
        for key in ('effort', 'effort_critical', 'variants'):
            if options.get(key):
                stage_assignment[key] = options[key]
        if fallback not in adapters and harness == inferred and not options.get('harness'):
            stage_assignment['implicit_harness'] = True
        # A named profile's review_cross_family task may name the roles its model takes, finder twin and second judge,
        # so the profile runs it with no --second-judge; a top-level task's roles are read by no profile.
        if stage == 'cross_family' and (roles := overlay.get(task, {}).get('roles')) is not None:
            if not roles or not set(roles) <= {'finder', 'judge'}:
                raise ValueError(f'review_cross_family roles {roles!r} takes finder, judge or both')
            stage_assignment['roles'] = list(roles)
        stages[stage] = stage_assignment

    if args.effort:
        stages['finder']['effort'] = args.effort
    used_harnesses = {primary, fallback, *(assignment['harness'] for assignment in (planning, drafting, *stages.values()))}
    pinned = {name: spec for name, spec in adapters.items() if name in used_harnesses}
    return {'version': 1, 'name': args.name, 'head': args.head, 'orchestrator': orchestrator,
            'planning': planning, 'drafting': drafting, 'fallback_harness': fallback,
            'runner_harness': runner_harness, 'stages': stages, **({'adapters': pinned} if pinned else {})}


def apply_profile(cfg, path):
    """Lay the recorded assignments on the current review rules and budget."""
    snapshot = read(Path(path))
    models.review_models(cfg, {'profiles': {}, 'tasks': {}})
    if snapshot.get('adapters'):
        cfg['review_adapters'] = snapshot['adapters']
    for stage, options in snapshot['stages'].items():
        options = dict(options)
        if options.pop('implicit_harness', False):
            options.pop('harness', None)
        cfg.setdefault(stage, {}).update(options)
    return snapshot


def finished(round_dir):
    """A source-only round is finished once it wrote its comment.md: one cut short or stopped before that, the
    runner, assemble or the draft, is resumed, and its cache replays what finished."""
    return (round_dir / 'comment.md').is_file()


def select(args):
    """Caller holds the per-target allocation lock and the selected scratch lock. With --new-round only the
    newest round at this head with the same name and pins is resumed, where it is unfinished: any other case opens a
    new round."""
    rounds = []
    if args.slug.is_dir():
        rounds = [p for p in args.slug.iterdir() if p.is_dir() and ROUND.fullmatch(p.name)]
    rounds.sort(key=lambda p: int(p.name.split('-', 1)[0]))
    next_number = int(rounds[-1].name.split('-', 1)[0]) + 1 if rounds else 1
    target = args.slug / f'{next_number}-{args.head[:9]}'
    snapshot = None
    previous_legacy = None
    for round_dir in reversed(rounds):
        if not args.head.startswith(round_dir.name.split('-', 1)[1]):
            continue
        path = round_dir / FILENAME
        if path.exists() or path.is_symlink():
            saved = read(path)
            if saved['head'] != args.head or saved['name'] != args.name or args.legacy:
                continue
            if getattr(args, 'new_round', False):
                pinned = ((not args.harness or saved['fallback_harness'] == args.harness)
                          and (not args.effort or saved['stages']['finder'].get('effort') == args.effort))
                if pinned and not finished(round_dir):
                    target, snapshot = round_dir, saved
                break
            if args.harness and saved['fallback_harness'] != args.harness:
                raise ValueError(f'{path} already pins the runner harness to {saved["fallback_harness"]}')
            if args.effort and saved['stages']['finder'].get('effort') != args.effort:
                raise ValueError(f'{path} already pins the finder effort to {saved["stages"]["finder"].get("effort")}')
            target, snapshot = round_dir, saved
            break
        if not args.name and previous_legacy is None:
            previous_legacy = round_dir
    if snapshot is None and previous_legacy is not None:
        target = previous_legacy

    profile_path = None
    if not args.legacy:
        snapshot = snapshot or resolve(args)
        profile_path = (args.scratch if args.preview else target) / FILENAME
        if args.preview or not profile_path.exists():
            profile_path.parent.mkdir(parents=True, exist_ok=True)
            write(profile_path, snapshot)
    if not args.preview:
        target.mkdir(parents=True, exist_ok=True)
    return {'round_dir': str(target), 'file': str(profile_path) if profile_path else None, **(snapshot or {})}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('models', type=Path)
    parser.add_argument('pipeline', type=Path)
    parser.add_argument('slug', type=Path)
    parser.add_argument('head')
    parser.add_argument('scratch', type=Path)
    parser.add_argument('--name')
    parser.add_argument('--harness', choices=HARNESSES)
    parser.add_argument('--effort', choices=('medium', 'high', 'xhigh'))
    parser.add_argument('--preview', action='store_true')
    parser.add_argument('--legacy', action='store_true')
    parser.add_argument('--new-round', action='store_true')
    args = parser.parse_args()
    if args.name is not None and not NAME.fullmatch(args.name):
        parser.error('a review profile name takes 1–64 letters, digits, dots, underscores or dashes and starts with a letter or digit')
    try:
        print(json.dumps(select(args)))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        parser.exit(2, f'review-profile: {error}\n')


if __name__ == '__main__':
    main()
