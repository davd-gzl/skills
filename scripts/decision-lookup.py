#!/usr/bin/env python3
# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
"""Print the entries of the user's decision record a question may concern, for the agent to judge.

    decision-lookup.py [--project <name>] <question>...   the candidates, best first
    decision-lookup.py --check [--staged]                 refuse a record that breaks the format below
    decision-lookup.py --hook                             Stop hook: hold once a reply asking what an entry may answer

The record is the file the `user_decisions` key of the consumer's workspace.json
names, relative to the workspace root. After its header, it holds entries alone,
each exactly:

    ## U<n> <the decision>
    Date: <YYYY-MM-DD> · Scope: <all, or directories under projects/, comma-separated>

    "<the user's own words>", as many quotes as it takes
    — <where they came from, a Markdown link to each file quoted>

A lookup keeps the entries scoped `all` or to `--project`, a directory under
projects/, an entry whose Date line it cannot read, and every entry without
`--project`. It ranks them by the words each shares with the question, compared
on their first five letters, prints the three best whole and every other one by
its heading, and never decides which one covers the question: the agent reads
them. Exit 0 with entries printed, 1 when the scope holds none, 2 when the
record or the project cannot be read.

--check exits 1 naming each entry whose heading, Date line, scope, quote or
source breaks the format, a quote its linked files do not hold among them, and
each fence or other heading after the first entry, which the lookup would
misread; --staged reads the record from git's index, as the pre-commit hook
does on a commit staging it.

--hook reads the harness's Stop JSON. Where the assistant's text since the
user's last message ends on a question and an entry shares two words with it,
it prints the entries' headings and exits 2, once: the agent answers from the
one that covers it and carries on, or says why none does.
"""
import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STOP = set('''the and for are but not you all any can had has her was one our out his how its may who did
yes get use why this that with from have will what when where which should would could does into than then them they
there their about after also each more most much must only other some such were your without before just need make
here want like keep take give ask asked let still being been very same'''.split())
HEAD = re.compile(r'^## (U\d+) (\S.*)$')
META = re.compile(r'^Date: (\d{4}-\d{2}-\d{2}) · Scope: ([^\s,]+(?:, [^\s,]+)*)$')
QUOTE = re.compile(r'"([^"]+)"')
LINK = re.compile(r'\]\(([^)\s]+)\)')
FENCE = re.compile(r'^\s*(```|~~~)')


def stems(text):
    return {w[:5] for w in re.findall(r'[a-z0-9]+', text.lower()) if len(w) >= 3 and w not in STOP}


def entries(text):
    """Yield (id, heading, date, scopes, body lines, whole entry) for each entry; the header before the first
    `## ` line is no entry. Scopes is None where the Date line misses its form, which --check refuses and a
    lookup keeps in every scope rather than drop unseen."""
    block = None
    for line in text.splitlines() + ['## end']:
        if line.startswith('## '):
            if block:
                head, meta = HEAD.match(block[0]), META.match(block[1]) if len(block) > 1 else None
                yield (head[1] if head else '', block[0], meta[1] if meta else '',
                       set(meta[2].split(', ')) if meta else None, block[2:], '\n'.join(block).rstrip())
            block = [line]
        elif block:
            block.append(line)


def problems(text, base, projects):
    """One line per way the record breaks the format, naming the entry."""
    out, seen, started = [], set(), False
    for n, line in enumerate(text.splitlines(), 1):
        started = started or line.startswith('## ')
        if FENCE.match(line):
            out.append(f'line {n}: a fence, which the record holds none of')
        elif started and line.startswith('#') and not HEAD.match(line):
            out.append(f'line {n}: a heading that is no `## U<n> <decision>` entry: {line[:60]}')
    for eid, heading, date, scopes, body, _ in entries(text):
        name = eid or heading[:40]
        if not eid:
            continue
        if eid in seen:
            out.append(f'{name}: a second entry with this id')
        seen.add(eid)
        if scopes is None:
            out.append(f'{name}: the line under the heading is no `Date: <YYYY-MM-DD> · Scope: <scopes>` line')
        for s in sorted((scopes or set()) - {'all'} - projects):
            out.append(f'{name}: scope {s} is neither `all` nor a directory under projects/')
        words = ' '.join(l for l in body if not l.startswith('— '))
        quotes = QUOTE.findall(words)
        if not quotes:
            out.append(f'{name}: no quoted words of the user')
        sources = [l for l in body if l.startswith('— ')]
        if not sources:
            out.append(f'{name}: no `— ` line saying where the words came from')
        files = [f for l in sources for f in LINK.findall(l) if '://' not in f]
        held = ''
        for f in files:
            path = os.path.join(base, f.split('#')[0])
            if not os.path.isfile(path):
                out.append(f'{name}: the source {f} is no file')
            else:
                with open(path, encoding='utf-8', errors='replace') as f:
                    held += ' ' + f.read()
        held = ' '.join(held.split())
        for q in quotes if files else []:
            if ' '.join(q.split()) not in held:
                out.append(f'{name}: "{q[:50]}" is in none of its linked sources')
    return out


def lookup(text, question, project=None):
    """(score, date, id, heading, whole) for every entry in scope, best first."""
    want = stems(question)
    found = []
    for eid, heading, date, scopes, body, whole in entries(text):
        if project and scopes is not None and not scopes & {'all', project}:
            continue
        found.append((len(want & stems(heading + ' ' + ' '.join(l for l in body if not l.startswith('— ')))),
                      date, eid, heading, whole))
    return sorted(found, key=lambda h: (h[0], h[1]), reverse=True)


def root():
    return subprocess.run([os.path.join(HERE, 'workspace-root'), sys.argv[0]], capture_output=True, text=True,
                          check=True).stdout.strip()


def record(staged=False):
    """(record path, its text, the directories under projects/); the text git's index holds where staged."""
    base = root()
    with open(os.path.join(base, 'workspace.json')) as f:
        rel = json.load(f)['user_decisions']
    path = os.path.join(base, rel)
    if staged:
        text = subprocess.run(['git', '-C', base, 'show', f':{rel}'], capture_output=True, text=True,
                              check=True).stdout
    else:
        with open(path) as f:
            text = f.read()
    proj = os.path.join(base, 'projects')
    return path, text, {d for d in os.listdir(proj) if os.path.isdir(os.path.join(proj, d))} if os.path.isdir(proj) else set()


def last_reply(transcript):
    """The text the assistant wrote since the user's last message, tool calls, their results and side chains
    aside."""
    reply = ''
    with open(transcript, encoding='utf-8', errors='replace') as f:
        rows = f.readlines()
    for raw in rows:
        try:
            row = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(row, dict) or row.get('isSidechain') or row.get('type') not in ('user', 'assistant'):
            continue
        content = (row.get('message') or {}).get('content')
        if isinstance(content, list):
            if any(isinstance(x, dict) and x.get('type') == 'tool_result' for x in content):
                continue
            content = '\n'.join(x.get('text', '') for x in content if isinstance(x, dict) and x.get('type') == 'text')
        if not isinstance(content, str) or not content.strip():
            continue
        reply = content if row['type'] == 'assistant' else ''
    return reply


def question(reply):
    """The reply's last two non-blank lines where one ends on a question mark, markup aside, else ''."""
    lines = [l.rstrip(' *_`)>') for l in reply.splitlines() if l.strip()][-2:]
    return ' '.join(lines) if any(l.endswith('?') for l in lines) else ''


def hook():
    try:
        event = json.load(sys.stdin)
        if event.get('stop_hook_active') or not event.get('transcript_path'):
            return 0
        asked = question(last_reply(event['transcript_path']))
        if not asked:
            return 0
        _, text, _ = record()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError):
        return 0
    hits = [h for h in lookup(text, asked) if h[0] >= 2][:3]
    if not hits:
        return 0
    print('This reply ends on a question the user may already have answered in the decision record: '
          + '; '.join(h[3][3:] for h in hits) + '. Read them with skills/scripts/decision-lookup.py, then answer'
          ' from the one that covers the question, citing its id, and carry on with the work, or say in one line'
          ' why none does, per *Consent* in skills/consent.md.', file=sys.stderr)
    return 2


def main():
    if sys.argv[1:] == ['--hook']:
        return hook()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--project')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--staged', action='store_true')
    ap.add_argument('question', nargs='*')
    args = ap.parse_args()
    try:
        path, text, projects = record(args.staged)
    except (subprocess.CalledProcessError, OSError, ValueError, KeyError) as e:
        print(f'decision-lookup: no decision record read: {getattr(e, "stderr", None) or e!r}', file=sys.stderr)
        return 2
    if args.check:
        found = problems(text, os.path.dirname(path), projects)
        for p in found:
            print(f'{os.path.basename(path)}: {p}')
        return 1 if found else 0
    if not args.question:
        ap.error('a question, or --check')
    if args.project and args.project not in projects:
        print(f'decision-lookup: no directory {args.project} under projects/, the names a Scope takes', file=sys.stderr)
        return 2
    hits = lookup(text, ' '.join(args.question), args.project)
    if not hits:
        print(f'decision-lookup: no entry of {path} is in scope; ask, and record the answer', file=sys.stderr)
        return 1
    for score, _, _, _, whole in hits[:3]:
        print(f'{whole}\n\n(shares {score} words with the question)\n')
    if hits[3:]:
        print('Every other entry in scope:\n' + '\n'.join(h[3] for h in hits[3:]))
    print('\nThese are candidates: take one only where it answers the question, and cite its id.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
