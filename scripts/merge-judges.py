#!/usr/bin/env python3
# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
"""Whether the judges of an `autopilot merge` let a fix land, per commands/ws/autopilot.md.

    merge-judges.py <models.json> <writer model> <sha> <verdict.json>...

<models.json> is the consumer's model config: `profiles` maps a name to {"model", "family", "available", "ask"},
and the `merge_judge` task's `judges` lists the profiles that each judge. <writer model> is the model that wrote the
fix; its family is read from the profiles naming it, which must agree. Each <verdict.json> is one judge's answer,
{"model", "sha", "answer"}.

A listed profile that is unavailable, asks before it runs, or shares the writer's family does not judge. Exit 0
when the judges left span two families or more and each answered `APPROVE MECHANICAL` at <sha>. Exit 2 when the
config cannot let anything land, exit 1 when a verdict holds the fix; either prints why, and the fix stays with
the user.
"""
import json
import re
import sys

APPROVE = 'APPROVE MECHANICAL'


# The keys a judge's profile may carry; any other, a misspelled flag included, holds every fix.
PROFILE_KEYS = {'model', 'family', 'available', 'ask', 'harness', 'variants', 'effort'}


def family(p):
    """The profile's family, its letters and digits alone, case aside; empty when unset or blank."""
    v = p.get('family') if isinstance(p, dict) else None
    return re.sub(r'[^0-9a-z]', '', v.lower()) if isinstance(v, str) else ''


def judges(config, writer):
    """(the judging profiles, None), or (None, why the config lets nothing land)."""
    try:
        return _judges(config, writer)
    except (AttributeError, TypeError, KeyError) as e:
        return None, f'models.json has an unexpected shape: {e}'


def _judges(config, writer):
    if not isinstance(config, dict):
        return None, 'models.json is not an object'
    profiles = config.get('profiles') or {}
    listed = ((config.get('tasks') or {}).get('merge_judge') or {}).get('judges')
    if not isinstance(profiles, dict) or not isinstance(listed, list) or not listed:
        return None, 'models.json has no merge_judge task listing its judges by profile name'
    for name in listed:
        p = profiles.get(name) if isinstance(name, str) else None
        if not isinstance(p, dict) or not isinstance(p.get('model'), str) or not p['model'] or not family(p):
            return None, f'merge_judge lists {name}, which has no profile with both a model and a family'
        if set(p) - PROFILE_KEYS or any(k in p and not isinstance(p[k], bool) for k in ('available', 'ask')):
            return None, f'the profile {name} carries a key it should not, or a flag that is not true or false'
    mine = {family(p) for p in profiles.values() if isinstance(p, dict) and p.get('model') == writer}
    if len(mine) != 1 or '' in mine:
        return None, f'the profiles naming the writer model {writer} give no single family'
    mine = mine.pop()
    chosen = [profiles[n] for n in listed
              if profiles[n].get('available', True) and not profiles[n].get('ask', False) and family(profiles[n]) != mine]
    if len({p['model'] for p in chosen}) < len(chosen):
        return None, 'merge_judge lists one model twice'
    if len({family(p) for p in chosen}) < 2:
        return None, 'the judges left name fewer than two families other than the writer\'s'
    return chosen, None


def refusal(config, writer, sha, verdicts):
    """(exit code, reason) when the fix stays, else None."""
    chosen, why = judges(config, writer)
    if why:
        return 2, why
    for j in chosen:
        mine = [v for v in verdicts if v.get('model') == j['model']]
        if len(mine) != 1:
            return 1, f'{j["model"]} gave {len(mine)} verdicts, not one'
        v = mine[0]
        if v.get('sha') != sha:
            return 1, f'{j["model"]} judged {v.get("sha")}, not {sha}'
        if v.get('answer') != APPROVE:
            return 1, f'{j["model"]} answered {v.get("answer")!r}'
    return None


def main(argv):
    if len(argv) < 4:
        print(__doc__, file=sys.stderr)
        return 2
    config_path, writer, sha, *paths = argv
    try:
        with open(config_path, encoding='utf-8') as f:
            config = json.load(f)
    except (OSError, ValueError) as e:
        print(f'held: models.json unreadable: {e}', file=sys.stderr)
        return 2
    verdicts = []
    for p in paths:
        try:
            with open(p, encoding='utf-8') as f:
                v = json.load(f)
        except (OSError, ValueError) as e:
            print(f'held: verdict {p} unreadable: {e}', file=sys.stderr)
            return 1
        verdicts.append(v if isinstance(v, dict) else {})
    held = refusal(config, writer, sha, verdicts)
    if held:
        print(f'held: {held[1]}', file=sys.stderr)
        return held[0]
    print(f'lands: {len(judges(config, writer)[0])} judges approved {sha}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
