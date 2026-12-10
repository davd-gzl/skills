#!/usr/bin/env python3
"""What each finder angle earned across review rounds: one row per angle.

    ./scripts/review-tally.py <dir>... [--metrics <agents.jsonl>] [--json]

Each <dir> is a round directory or any directory above several; every directory
holding a candidates/ directory is one round. A finder is one file under
candidates/, its angle the kind of the one most of its rows carry, the text
before a colon with a trailing number dropped, so topic3 counts as topic; with
no row, the file's stem. The reflector's additions, verdicts/reflect.json,
count as the angle reflect.

Per angle: the rounds it ran in, its finders, the findings it raised, and of those
the ones a judge left CONFIRMED as a Critical or a Warning, the share no other
angle of the same round raised within three lines (unique), the ones judged
REFUTED, and the ones the author acted on, read from the Outcomes table that
./scripts/review-outcomes.py --write puts in claims.md: fixed, resolved or
changed. A finding takes the strongest verdict within three lines of it,
CONFIRMED over PLAUSIBLE over UNVERIFIED over REFUTED; where the runner's
result.json names the finder behind each confirmed finding, confirmed_by, that
record counts instead. Acted on counts only posted findings, and no table here
sees a defect no finder raised.

--metrics joins each finder row of the consumer's agent metrics to its round by
the candidates path its transcript's first prompt names, and adds its mean turns,
mean context and output tokens per finder. --json prints the rows as JSON.

-h or --help prints this text and exits 0. Exit codes: 0, the table printed; 1, no
directory named, which prints this text, or no round found under the ones named.
"""
import collections, glob, json, os, re, sys

RANK = {'CONFIRMED': 3, 'PLAUSIBLE': 2, 'UNVERIFIED': 1, 'REFUTED': 0}
SERIOUS = {'Critical', 'Warning'}
ACTED = {'fixed', 'resolved', 'changed', 'resolved, changed'}
# Two finders citing one defect rarely name the same line; three lines apart is still one place.
NEAR = 3
# A finder's prompt tells it where to write what it returns; a judge's names verdicts/ instead. The metrics label is
# no witness: a workflow agent can be recorded as `?`.
CANDS = re.compile(r'\bto (\S+)/candidates/([^/\s]+)\.json')


def load(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def rows_of(value, key):
    v = value.get(key) if isinstance(value, dict) else None
    return [r for r in v if isinstance(r, dict)] if isinstance(v, list) else []


def at(r):
    try:
        return str(r.get('file') or ''), int(r.get('line') or 0)
    except (TypeError, ValueError):
        return str(r.get('file') or ''), 0


def rounds_under(dirs):
    found = set()
    for d in dirs:
        for root, subdirs, _ in os.walk(d):
            if 'candidates' in subdirs:
                found.add(os.path.normpath(root))
    return sorted(found)


def kind(angle):
    """An angle's kind, the text before a colon and a trailing number dropped: topic3 and `topic: a deadline` are topic."""
    return re.sub(r'\d+$', '', angle.split(':', 1)[0]).strip() or angle


def finders_of(rnd):
    """{stem: (angle, [(file, line)])} for each candidates file, the reflector's additions as reflect."""
    out = {}
    for path in sorted(glob.glob(os.path.join(rnd, 'candidates', '*.json'))):
        value = load(path)
        cands = rows_of(value, 'candidates')
        angles = collections.Counter(str(r.get('angle')) for r in cands + rows_of(value, 'dropped') if r.get('angle'))
        stem = os.path.splitext(os.path.basename(path))[0]
        out[stem] = (kind(angles.most_common(1)[0][0]) if angles else stem, [at(r) for r in cands])
    reflect = rows_of(load(os.path.join(rnd, 'verdicts', 'reflect.json')), 'other_bugs')
    if reflect:
        out['reflect'] = ('reflect', [at(r) for r in reflect])
    return out


def shipped(rnd):
    """[verdict] as round assemble ships them: the files read oldest first, a later verdict on an index replacing the
    earlier, a second- verdict standing only on an index no other judge settled, and a row whose first and
    second-family judges split on CONFIRMED or REFUTED reading PLAUSIBLE, unless a settle- judge's CONFIRMED or REFUTED
    or a zz-master- verdict settled it last."""
    paths = sorted(glob.glob(os.path.join(rnd, 'verdicts', '*.json')))
    paths.sort(key=os.path.getmtime)
    raw = [(os.path.basename(p), v) for p in paths for v in rows_of(load(p), 'verdicts')]
    out, where = [], {}
    for name, v in [r for r in raw if not r[0].startswith('second-')] + [r for r in raw if r[0].startswith('second-')]:
        i = v.get('index')
        if i is not None and i in where:
            if not name.startswith('second-'):
                out[where[i]] = (name, v)
            continue
        if i is not None:
            where[i] = len(out)
        elif name.startswith('second-'):
            continue
        out.append((name, v))
    rows = []
    for name, v in out:
        on = [(n, r) for n, r in raw if v.get('index') is not None and r.get('index') == v.get('index')]
        seconds = [r for n, r in on if n.startswith('second-') and r.get('file') == v.get('file')]
        firsts = [r for n, r in on if not n.startswith(('second-', 'settle-', 'zz-master-'))]
        decided = name.startswith('settle-') and v.get('state') in ('CONFIRMED', 'REFUTED')
        if (not name.startswith(('second-', 'zz-master-')) and seconds and firsts and not decided
                and seconds[-1].get('state') in ('CONFIRMED', 'REFUTED') and seconds[-1].get('state') != firsts[-1].get('state')):
            v = dict(firsts[-1], state='PLAUSIBLE')
        rows.append(v)
    return rows


def states_of(rnd):
    """{(file, line): (state, band)}, the strongest verdict round assemble ships on each line."""
    best = {}
    for v in shipped(rnd):
        state, key = str(v.get('state') or ''), at(v)
        if state in RANK and (key not in best or RANK[state] > RANK[best[key][0]]):
            best[key] = (state, str(v.get('band') or ''))
    return best


def outcomes_of(rnd):
    """[(file, first, last, outcome)] from the Outcomes table of claims.md."""
    try:
        with open(os.path.join(rnd, 'claims.md')) as f:
            text = f.read()
    except OSError:
        return []
    m = re.search(r'\n## Outcomes\n(.*?)(?=\n## |\Z)', text, re.S)
    out = []
    for line in (m.group(1) if m else '').splitlines():
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        anchor = re.match(r'(.+?):(\d+)(?:-(\d+))?$', cells[0]) if len(cells) >= 3 else None
        if anchor:
            first = int(anchor.group(2))
            out.append((anchor.group(1), first, int(anchor.group(3) or first), cells[2]))
    return out


def near(a, b):
    return a[0] == b[0] and abs(a[1] - b[1]) <= NEAR


def state_near(states, key):
    """The verdict on key's own line, else the strongest within NEAR lines on its file: a judge often anchors a line or
    two off the one raised, but a line judged on its own keeps its own verdict."""
    if key in states:
        return states[key]
    hits = [v for k, v in states.items() if near(k, key)]
    return max(hits, key=lambda v: RANK[v[0]]) if hits else ('', '')


def confirmed_by(rnd):
    """[(angle, (file, line), band)] from the runner's result.json, which names the finder behind each confirmed
    finding; None where the round has no such record. A finder's label counts as its slot: find:<bundle>:A in older
    rounds, find:<bundle>:A-lines+removed, B-reach+bounds or <model>-A-lines+removed for the cross-family A now."""
    rows = load(os.path.join(rnd, 'result.json')).get('confirmed_by') if os.path.exists(os.path.join(rnd, 'result.json')) else None
    if not isinstance(rows, list):
        return None
    out = []
    for r in rows:
        if isinstance(r, dict):
            by = str(r.get('by') or '')
            # find:<bundle>:<slot>, the slot numbered -2 where a split directory's second bundle repeats it, and the
            # angles after it, A-lines+removed, reduced to the slot the candidates' angle names.
            slot = re.sub(r'-\d+$', '', by.split(':', 2)[2]) if by.startswith('find:') and by.count(':') >= 2 else by
            framing = re.match(r'(?:[a-z0-9]+-)?(AB|A|B)(?:-|$)', slot)
            slot = framing.group(1) if framing else slot
            out.append((kind(slot), at(r), str(r.get('band') or '')))
    return out


def metrics_of(path):
    """{(round dir, stem): [turns, ctx_mean, out]} for each row whose transcript tells it to write a candidates file."""
    out = {}
    try:
        with open(path) as f:
            lines = f.read().splitlines()
    except OSError:
        return out
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        try:
            with open(row.get('transcript') or '') as f:
                head = f.read(200000)
        except OSError:
            continue
        m = CANDS.search(head)
        if m:
            out[(os.path.realpath(m.group(1)), m.group(2))] = [row.get('turns') or 0, row.get('ctx_mean') or 0, row.get('out') or 0]
    return out


def tally(rounds, metrics=None):
    agg = collections.OrderedDict()
    new = lambda angle: agg.setdefault(angle, {'angle': angle, 'rounds': set(), 'finders': 0, 'raised': 0, 'confirmed': 0,
                                                'unique': 0, 'refuted': 0, 'acted': 0, 'turns': [], 'ctx': [], 'out': 0})
    for rnd in rounds:
        finders, states, outcomes, record = finders_of(rnd), states_of(rnd), outcomes_of(rnd), confirmed_by(rnd)
        by_angle = collections.defaultdict(list)
        for angle, lines in finders.values():
            by_angle[angle].extend(lines)
        alone = lambda angle, key: not any(near(key, k) for o, ks in by_angle.items() if o != angle for k in ks)
        for stem, (angle, lines) in finders.items():
            a = new(angle)
            a['rounds'].add(rnd)
            a['finders'] += 1
            for key in lines:
                a['raised'] += 1
                state, band = state_near(states, key)
                if state == 'REFUTED':
                    a['refuted'] += 1
                if record is None and state == 'CONFIRMED' and band in SERIOUS:
                    a['confirmed'] += 1
                    a['unique'] += alone(angle, key)
                if any(f == key[0] and lo - NEAR <= key[1] <= hi + NEAR and o in ACTED for f, lo, hi, o in outcomes):
                    a['acted'] += 1
            m = (metrics or {}).get((os.path.realpath(rnd), stem))
            if m:
                a['turns'].append(m[0]); a['ctx'].append(m[1]); a['out'] += m[2]
        # Where the runner recorded which finder raised each confirmed finding, that record counts, not the line join.
        for angle, key, band in record or []:
            if band in SERIOUS:
                a = new(angle)
                a['rounds'].add(rnd)
                a['confirmed'] += 1
                a['unique'] += alone(angle, key)
    rows = []
    for a in agg.values():
        n = len(a['turns'])
        rows.append({'angle': a['angle'], 'rounds': len(a['rounds']), 'finders': a['finders'], 'raised': a['raised'],
                     'confirmed': a['confirmed'], 'unique': a['unique'], 'refuted': a['refuted'], 'acted': a['acted'],
                     'measured': n, 'turns': round(sum(a['turns']) / n, 1) if n else None,
                     'ctx': round(sum(a['ctx']) / n) if n else None, 'out': a['out'] if n else None})
    return sorted(rows, key=lambda r: (-r['confirmed'], r['angle']))


def table(rows):
    cols = ['angle', 'rounds', 'finders', 'raised', 'confirmed', 'unique', 'refuted', 'acted', 'measured', 'turns', 'ctx', 'out']
    out = ['| ' + ' | '.join(cols) + ' |', '| ' + ' | '.join('---' for _ in cols) + ' |']
    for r in rows:
        out.append('| ' + ' | '.join('' if r[c] is None else str(r[c]) for c in cols) + ' |')
    return '\n'.join(out)


def main(argv):
    if argv[:1] in (['-h'], ['--help']):
        print(__doc__.strip())
        return 0
    metrics, dirs, as_json, i = None, [], False, 0
    while i < len(argv):
        if argv[i] == '--metrics' and i + 1 < len(argv):
            metrics, i = argv[i + 1], i + 2
        elif argv[i] == '--json':
            as_json, i = True, i + 1
        else:
            dirs.append(argv[i]); i += 1
    if not dirs:
        print(__doc__.strip(), file=sys.stderr)
        return 1
    rounds = rounds_under(dirs)
    if not rounds:
        print('review-tally: no round under ' + ', '.join(dirs), file=sys.stderr)
        return 1
    rows = tally(rounds, metrics_of(metrics) if metrics else None)
    print(json.dumps(rows, indent=1) if as_json else table(rows))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
