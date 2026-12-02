#!/usr/bin/env python3
# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
"""Whether two judges' verdicts let a pull request merge, per the SKILL.md beside it.

    merge-verdicts.py <head sha> <verdict.json> <verdict.json>

Each verdict is {"model", "sha", "answer", "findings"}. Exit 0 and print `merge` only when the sha is 40 lowercase hex,
both verdicts name that sha and answer exactly MERGE, and their two models are present and different. Exit 1 prints
the first reason, exit 2 a usage error.
"""
import json
import re
import sys


def check(sha, paths):
    """The first reason the verdicts do not allow a merge, or None."""
    if not re.fullmatch(r'[0-9a-f]{40}', sha):
        return 'the sha is not 40 lowercase hex'
    if len(paths) != 2:
        return 'need exactly two verdict files'
    models = []
    for path in paths:
        try:
            with open(path) as f:
                v = json.load(f)
        except (OSError, ValueError) as e:
            return f'{path} is unreadable: {e}'
        if not isinstance(v, dict):
            return f'{path} is not a JSON object'
        if v.get('sha') != sha:
            return f'{path} judged another sha'
        if v.get('answer') != 'MERGE':
            return f'{path} did not answer MERGE'
        models.append(v.get('model'))
    if not all(isinstance(m, str) and m for m in models):
        return 'a verdict names no model'
    if models[0] == models[1]:
        return 'both verdicts come from one model'
    return None


def main(argv):
    if len(argv) < 2:
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 2
    why = check(argv[1], argv[2:])
    print(why or 'merge')
    return 1 if why else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
