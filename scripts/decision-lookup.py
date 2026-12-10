#!/usr/bin/env python3
# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
"""Print the entries of the user's decision record that cover a question, best first.

    decision-lookup.py [--project <name>] <question>...

The record is the file the `user_decisions` key of the consumer's workspace.json
names, relative to the workspace root. Each entry is a `## <id> <title>` heading,
then a `Date: <YYYY-MM-DD> · Scope: <all or a project>` line, then the user's
own words, then a line opening on `— ` that cites their source, up to the next
heading.

An entry scoped `all` always counts; with `--project`, so does one scoped to
that project, and without it every entry does. An entry scores one point per
distinct word of the question its title or text carries, a word of three
letters or more outside a short stop list, compared on its first five letters
so `judges` meets `judged`; an entry sharing a single word with a question of
several covers nothing. Ties go to the newer date. Exit 0 with the three best
entries printed whole, 1 when none scores, 2 when the record cannot be read.
"""
import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('sections', os.path.join(HERE, 'sections.py'))
sections = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(sections)

STOP = set('''the and for are but not you all any can had has her was one our out his how its may who did
yes get use why this that with from have will what when where which should would could does into than then them they
there their about after also each more most much must only other some such were your'''.split())
META = re.compile(r'^Date:\s*(\d{4}-\d{2}-\d{2})\s*\S?\s*Scope:\s*(.+?)\s*$')


def stems(text):
    return {w[:5] for w in re.findall(r'[a-z0-9]+', text.lower()) if len(w) >= 3 and w not in STOP}


def entries(text):
    """Yield (id, date, scopes, scored text, whole entry) for each `## ` heading, a fenced one aside; the
    scored text leaves out the Date line, the first non-blank line under the heading, and the `— ` source
    line. A Scope may name several projects, comma-separated."""
    lines = text.splitlines()
    starts = [i for i, depth, _ in sections.headings(text) if depth == 2] + [len(lines)]
    for a, b in zip(starts, starts[1:]):
        block = lines[a:b]
        at = next((i for i in range(1, len(block)) if block[i].strip()), None)
        meta = META.match(block[at]) if at is not None else None
        date, scope = (meta[1], frozenset(re.split(r'[\s,]+', meta[2]))) if meta else ('', frozenset())
        scored = '\n'.join(line for i, line in enumerate(block)
                           if not (meta and i == at) and not line.startswith('— '))
        yield block[0][3:].split(' ', 1)[0], date, scope, scored, '\n'.join(block).rstrip()


def lookup(text, question, project=None, limit=3):
    want = stems(question)
    hits = []
    for eid, date, scope, scored, whole in entries(text):
        if project and not scope & {'all', project}:
            continue
        score = len(want & stems(scored))
        if score and score >= min(2, len(want)):
            hits.append((score, date, eid, whole))
    hits.sort(key=lambda h: (h[0], h[1]), reverse=True)
    return hits[:limit]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--project')
    ap.add_argument('question', nargs='+')
    args = ap.parse_args()
    try:
        root = subprocess.run([os.path.join(HERE, 'workspace-root'), sys.argv[0]], capture_output=True, text=True,
                              check=True).stdout.strip()
        with open(os.path.join(root, 'workspace.json')) as f:
            path = os.path.join(root, json.load(f)['user_decisions'])
        with open(path) as f:
            text = f.read()
    except (subprocess.CalledProcessError, OSError, ValueError, KeyError) as e:
        print(f'decision-lookup: no decision record read: {getattr(e, "stderr", None) or e!r}', file=sys.stderr)
        sys.exit(2)
    hits = lookup(text, ' '.join(args.question), args.project)
    if not hits:
        print(f'decision-lookup: no entry of {path} covers this; ask, and record the answer', file=sys.stderr)
        sys.exit(1)
    for score, _, _, whole in hits:
        print(f'{whole}\n\n(score {score})\n')


if __name__ == '__main__':
    main()
