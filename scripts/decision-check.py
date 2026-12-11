#!/usr/bin/env python3
# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
"""Refuse a decision record that breaks its format.

    decision-check.py [--staged]

The record is the file the `user_decisions` key of the consumer's workspace.json
names, relative to the workspace root, which the consumer loads into each
session. After its header, it holds entries alone, each exactly:

    ## U<n> <the decision>
    Date: <YYYY-MM-DD> · Scope: <all, or directories under projects/, comma-separated>

    "<the user's own words>", as many quotes as it takes
    — <where they came from, a Markdown link to each file quoted, else the session they were said in>

A quote is checked against the files its entry links; one said in a session
and kept in no file is checked by no one, so its entry says no more than it.

Exit 1 naming each entry whose heading, Date line, scope, quote or source breaks
the format, a quote its linked files do not hold among them, each fence in the
record and each other heading after the first entry; 0 when none does; 2 when the record cannot
be read. --staged reads the record, and each source its repository tracks, from
git's index, as the pre-commit hook does on a commit staging it: a source left
untracked there is no file.
"""
import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HEAD = re.compile(r'^## (U\d+) (\S.*)$')
META = re.compile(r'^Date: (\d{4}-\d{2}-\d{2}) · Scope: ([^\s,]+(?:, [^\s,]+)*)$')
QUOTE = re.compile(r'"([^"]+)"')
LINK = re.compile(r'\]\(([^)\s]+)\)')
FENCE = re.compile(r'^\s*(```|~~~)')


def entries(text):
    """Yield (id, scopes, body lines) for each entry; the header before the first `## ` line is no entry.
    Scopes is None where the Date line under the heading misses its form."""
    block = None
    for line in text.splitlines() + ['## end']:
        if line.startswith('## '):
            if block:
                head, meta = HEAD.match(block[0]), META.match(block[1]) if len(block) > 1 else None
                yield head[1] if head else '', set(meta[2].split(', ')) if meta else None, block[2:]
            block = [line]
        elif block:
            block.append(line)


def on_disk(path):
    """The text of the file at path, None where there is none."""
    if not os.path.isfile(path):
        return None
    with open(path, encoding='utf-8', errors='replace') as fh:
        return fh.read()


def in_index(root):
    """A source reader for --staged: a file of root's repository as git's index holds it, None where the index
    holds none and the file sits untracked in it; a file of another repository or none, from the disk."""
    def read(path):
        if os.path.islink(path):
            return on_disk(path)  # the index holds a link's target path, never the text it points at
        rel = os.path.relpath(path, root)
        shown = subprocess.run(['git', '-C', root, 'show', f':{rel}'], capture_output=True)
        if shown.returncode == 0:
            return shown.stdout.decode('utf-8', errors='replace')
        untracked = subprocess.run(['git', '-C', root, 'ls-files', '--others', '--exclude-standard', '--', rel],
                                   capture_output=True, text=True).stdout.strip()
        return None if untracked else on_disk(path)
    return read


def problems(text, base, projects, source=on_disk):
    """One line per way the record breaks the format, naming the entry; source(path) reads a linked file."""
    out, seen, started, read = [], set(), False, {}
    for n, line in enumerate(text.splitlines(), 1):
        started = started or line.startswith('## ')
        if FENCE.match(line):
            out.append(f'line {n}: a fence, which the record holds none of')
        elif started and line.startswith('#') and not HEAD.match(line):
            out.append(f'line {n}: a heading that is no `## U<n> <decision>` entry: {line[:60]}')
    for eid, scopes, body in entries(text):
        if not eid:
            continue
        if eid in seen:
            out.append(f'{eid}: a second entry with this id')
        seen.add(eid)
        if scopes is None:
            out.append(f'{eid}: the line under the heading is no `Date: <YYYY-MM-DD> · Scope: <scopes>` line')
        for s in sorted((scopes or set()) - {'all'} - projects):
            out.append(f'{eid}: scope {s} is neither `all` nor a directory under projects/')
        quotes = QUOTE.findall(' '.join(l for l in body if not l.startswith('— ')))
        if not quotes:
            out.append(f'{eid}: no quoted words of the user')
        sources = [l for l in body if l.startswith('— ')]
        if not sources:
            out.append(f'{eid}: no `— ` line saying where the words came from')
        files = [f.split('#')[0] for l in sources for f in LINK.findall(l) if '://' not in f and f.split('#')[0]]
        for f in files:
            if f not in read and (held := source(os.path.join(base, f))) is not None:
                read[f] = ' '.join(held.split())
            if f not in read:
                out.append(f'{eid}: the source {f} is no file')
        held = ' '.join(read.get(f, '') for f in files)
        for q in quotes if files else []:
            if ' '.join(q.split()) not in held:
                out.append(f'{eid}: "{q[:50]}" is in none of its linked sources')
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--staged', action='store_true')
    args = ap.parse_args()
    try:
        base = subprocess.run([os.path.join(HERE, 'workspace-root'), sys.argv[0]], capture_output=True, text=True,
                              check=True).stdout.strip()
        with open(os.path.join(base, 'workspace.json')) as f:
            rel = json.load(f)['user_decisions']
        if args.staged:
            text = subprocess.run(['git', '-C', base, 'show', f':{rel}'], capture_output=True, text=True,
                                  check=True).stdout
        else:
            with open(os.path.join(base, rel)) as f:
                text = f.read()
    except (subprocess.CalledProcessError, OSError, ValueError, KeyError) as e:
        print(f'decision-check: no decision record read: {getattr(e, "stderr", None) or e!r}', file=sys.stderr)
        return 2
    proj = os.path.join(base, 'projects')
    projects = {d for d in os.listdir(proj) if os.path.isdir(os.path.join(proj, d))} if os.path.isdir(proj) else set()
    found = problems(text, os.path.dirname(os.path.join(base, rel)), projects,
                     in_index(base) if args.staged else on_disk)
    for p in found:
        print(f'{rel}: {p}')
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())
