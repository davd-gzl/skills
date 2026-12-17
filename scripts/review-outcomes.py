#!/usr/bin/env python3
"""What became of a posted review's findings, one row per inline comment.

    ./scripts/review-outcomes.py <comment_<model>.md> [--write]

Reads every posted comment URL in the draft, asks GitHub for the thread each
one opened, and prints a table: section, band, outcome, replies. Outcome is
`resolved, changed` when the thread is resolved and its lines have changed since
it was posted, `resolved` when resolved with the lines unchanged, `changed` when
the lines changed under a thread nobody resolved, and `open` when neither
happened. No state says fixed: GitHub's `isOutdated` proves the lines changed,
which a rebase or any later edit to them also does, never that the defect left,
so the row says what the forge shows and no more. Whether a finding was fixed
takes its own check rerun at the merge. --write replaces the
Outcomes section of the claims.md beside the draft. The table is what tuning
the pipeline, batch sizes, tiers and caps, is measured against; every number
without it comes from someone else's task.

-h or --help prints this text and exits 0. Exit codes: 0, the table printed,
and written with --write; 1, no draft named, which prints this text, a draft
with no posted comment URL, or a gh call to GitHub failing, its error on stderr.
"""
import json, os, re, subprocess, sys

URL = re.compile(r'https://github\.com/([^/\s]+)/([^/\s]+)/pull/(\d+)#discussion_r(\d+)')


def gql(query, variables):
    out = subprocess.run(['gh', 'api', 'graphql', '-f', f'query={query}'] + sum((['-F', f'{k}={v}'] for k, v in variables.items()), []),
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)['data']


def threads(owner, repo, number):
    q = '''query($owner:String!,$repo:String!,$n:Int!,$after:String){repository(owner:$owner,name:$repo){pullRequest(number:$n){
      author{login} reviewThreads(first:100,after:$after){pageInfo{hasNextPage endCursor}
      nodes{isResolved isOutdated comments(first:50){nodes{databaseId author{login}}}}}}}}'''
    after, rows, author = None, [], None
    while True:
        v = {'owner': owner, 'repo': repo, 'n': number}
        if after: v['after'] = after
        pr = gql(q, v)['repository']['pullRequest']
        author = pr['author']['login']
        rt = pr['reviewThreads']
        rows += rt['nodes']
        if not rt['pageInfo']['hasNextPage']: break
        after = rt['pageInfo']['endCursor']
    return author, rows


def main():
    if sys.argv[1:2] in (['-h'], ['--help']): print(__doc__.strip()); return
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if len(args) != 1: sys.exit(__doc__)
    draft = args[0]
    text = open(draft).read()
    sections, bands, cur = {}, {}, None
    for line in text.splitlines():
        m = re.match(r'^##+\s+(.*)', line)
        if m:
            cur = re.split(r'\s+\[', m.group(1).strip(), maxsplit=1)[0]
        elif cur and line.strip().lstrip('>').strip() and cur not in bands:
            # The band opens the header fold's summary, or, on a draft written before the fold, the first sentence.
            o = re.match(r'(?:>\s*<details><summary>)?(?:Related )?(Critical|Nit|Suggestion|Refactor|Missing test|Test)\b',
                         line.strip())
            bands[cur] = o.group(1) if o else 'Warning'
        for u in URL.finditer(line):
            sections[int(u.group(4))] = (cur or '?', u.group(1), u.group(2), int(u.group(3)))
    if not sections:
        sys.exit('no posted comment URL in the draft')
    owner, repo, number = next(iter(sections.values()))[1:]
    author, rows = threads(owner, repo, number)
    by_id = {}
    for t in rows:
        for c in t['comments']['nodes']:
            by_id[c['databaseId']] = t
    out = ['| Section | Band | Outcome | Replies | Author replied |', '| --- | --- | --- | --- | --- |']
    for cid, (sec, *_rest) in sections.items():
        band = bands.get(sec, 'Warning')
        t = by_id.get(cid)
        if not t:
            out.append(f'| {sec} | {band} | gone | | |'); continue
        # Four states, not three: a thread nobody resolved whose lines the head has since moved read as
        # `open`, hiding that the code under it changed. Each state names the two facts the forge holds,
        # resolved and outdated, and stops there: an outdated line is one a rebase or any edit moved,
        # never proof the defect left, so no state is called `fixed`.
        outcome = ('resolved, changed' if t['isResolved'] and t['isOutdated'] else 'resolved' if t['isResolved']
                   else 'changed' if t['isOutdated'] else 'open')
        cs = t['comments']['nodes']
        out.append(f"| {sec} | {band} | {outcome} | {len(cs) - 1} | {'yes' if any(c['author'] and c['author']['login'] == author for c in cs[1:]) else 'no'} |")
    table = '\n'.join(out)
    print(table)
    if '--write' in sys.argv:
        claims = os.path.join(os.path.dirname(draft), 'claims.md')
        body = open(claims).read() if os.path.exists(claims) else ''
        body = re.sub(r'\n## Outcomes\n.*?(?=\n## |\Z)', '', body, flags=re.S).rstrip('\n')
        open(claims, 'w').write(f'{body}\n\n## Outcomes\n\n{table}\n')
        print(f'written to {claims}')


if __name__ == '__main__':
    main()
