#!/usr/bin/env python3
"""Where each line of a review catalog came from and what it led to, per review/catalog.md.

    ./scripts/catalog-sources.py holdout <catalog> <target>... > <copy>
        the catalog with every line any of whose sources names one of the targets left out, for a test round on
        those targets, since a line other findings share can still carry a clause only the target taught; exits 1
        naming each line the sources file lacks, since its origin is unknown
    ./scripts/catalog-sources.py record <catalog> <result.json> <round dir>
        adds each row of the runner result's catalog_hits to its line's led_to, then prints each line whose led_to
        holds refuted findings and no confirmed one, offered for cutting; exits 1 naming each hit whose line the
        catalog no longer holds

The sources file sits beside the catalog, `<catalog stem>.sources.json`: {"<line, word for word>": {"from":
["<target>/<round>#<finding>", ...], "led_to": [{"round": ..., "index": ..., "state": ...}, ...]}}. A target is the
review directory's name for the pull request or branch. Exits 2 on usage.
"""
import json
import pathlib
import sys


def catalog_lines(text):
    """Every `- ` line of a section, the Excluded one aside, without its dash."""
    out, section = [], ''
    for line in text.splitlines():
        if line.startswith('## '):
            section = line[3:].strip()
        elif line.startswith('- ') and section and section != 'Excluded':
            out.append(line[2:].strip())
    return out


def sources_path(catalog):
    p = pathlib.Path(catalog)
    return p.with_name(p.stem + '.sources.json')


def load(catalog):
    p = sources_path(catalog)
    return json.loads(p.read_text()) if p.exists() else {}


def holdout(catalog, targets):
    text, src = pathlib.Path(catalog).read_text(), load(catalog)
    unknown, kept, cut = [], [], 0
    lines = set(catalog_lines(text))
    for line in text.splitlines(keepends=True):
        body = line[2:].strip() if line.startswith('- ') else None
        if body in lines:
            if body not in src:
                unknown.append(body)
            if any(f.split('/')[0] in targets for f in (src.get(body) or {}).get('from') or []):
                cut += 1
                continue
        kept.append(line)
    sys.stdout.write(''.join(kept))
    print(f'{cut} line(s) held out for {", ".join(sorted(targets))}', file=sys.stderr)
    for u in unknown:
        print(f'no sources: {u}', file=sys.stderr)
    return 1 if unknown else 0


def record(catalog, result, round_dir):
    src, lines = load(catalog), set(catalog_lines(pathlib.Path(catalog).read_text()))
    hits = json.loads(pathlib.Path(result).read_text()).get('catalog_hits') or []
    missing = []
    for h in hits:
        line = (h.get('catalog_line') or '').strip()
        if line not in lines:
            missing.append(line)
            continue
        entry = src.setdefault(line, {'from': [], 'led_to': []})
        row = {'round': round_dir, 'index': h.get('index'), 'state': h.get('state')}
        if row not in entry.setdefault('led_to', []):
            entry['led_to'].append(row)
    sources_path(catalog).write_text(json.dumps(src, indent=1, sort_keys=True) + '\n')
    for line, e in sorted(src.items()):
        states = {r.get('state') for r in e.get('led_to') or []}
        if 'REFUTED' in states and 'CONFIRMED' not in states:
            print(f'refuted only, offered for cutting: {line}')
    for m in missing:
        print(f'not in the catalog: {m}', file=sys.stderr)
    return 1 if missing else 0


def main(argv):
    if len(argv) >= 3 and argv[0] == 'holdout':
        return holdout(argv[1], set(argv[2:]))
    if len(argv) == 4 and argv[0] == 'record':
        return record(argv[1], argv[2], argv[3])
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
