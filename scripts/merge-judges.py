#!/usr/bin/env python3
# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
"""Whether the judges of an `autopilot merge` let a fix land, per commands/ws/autopilot.md.

    merge-judges.py <config.json> <writer vendor> <sha> <verdict.json>...

<config.json> is the consumer's config: its `models.merge_judges` lists the judges, each {"model", "vendor"}.
<writer vendor> is the vendor of the model that wrote the fix, spelled as the config spells vendors, case aside.
Each <verdict.json> is one judge's answer,
{"model", "sha", "answer"}.

Exit 0 when the judges name two vendors or more, none the writer's, and every judge answered
`APPROVE MECHANICAL` at <sha>. Exit 2 when the config cannot let anything land, exit 1 when a verdict
holds the fix; either prints why, and the fix stays with the user.
"""
import json
import sys

APPROVE = 'APPROVE MECHANICAL'


def refusal(config, writer, sha, verdicts):
    """(exit code, reason) when the fix stays, else None."""
    judges = (config.get('models') or {}).get('merge_judges') or []
    if not isinstance(judges, list) or not all(isinstance(j, dict) and j.get('model') and j.get('vendor') for j in judges):
        return 2, 'models.merge_judges is unset or holds an entry without both a model and a vendor'
    if len({j['model'] for j in judges}) < len(judges):
        return 2, 'models.merge_judges lists one model twice'
    if not writer.strip():
        return 2, 'the vendor of the model that wrote the fix is empty'
    vendors = {j['vendor'].strip().lower() for j in judges}
    if writer.strip().lower() in vendors:
        return 2, f'a judge shares the vendor of the model that wrote the fix, {writer}'
    if len(vendors) < 2:
        return 2, 'models.merge_judges names fewer than two vendors'
    for j in judges:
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
    with open(config_path, encoding='utf-8') as f:
        config = json.load(f)
    verdicts = []
    for p in paths:
        with open(p, encoding='utf-8') as f:
            verdicts.append(json.load(f))
    held = refusal(config, writer, sha, verdicts)
    if held:
        print(f'held: {held[1]}', file=sys.stderr)
        return held[0]
    print(f'lands: {len(verdicts)} judges approved {sha}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
