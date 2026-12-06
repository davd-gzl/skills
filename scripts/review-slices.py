#!/usr/bin/env python3
"""The slice pack a review round's finders and judges read first, written once per round.

    ./scripts/review-slices.py <head worktree> <base sha> <head sha> <out.md>

For each Go or Gno function a hunk of the diff touches outside the tests: the function whole at the head and at the merge base, the
lines the diff removed from it, its callers one hop out, each `file:line` and the line itself, and the functions it
calls that the module defines, each with its signature line. A function the merge base lacks reads `absent`; a removed
function keeps its base body. Callers and callees stop at MAX_HITS each, the cut named. Data-flow slices are not built.
Reads git only; exits 0 having written <out.md>, even with no function to show, and 2 on usage.
"""
import re, subprocess, sys

MAX_HITS = 12
FUNC = re.compile(r'^func\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)\s*[\[(]')
CALL = re.compile(r'\b([A-Za-z_]\w*)\s*\(')
# Test code, by round risk's path rule: a test's functions are no slice of the change.
TEST = re.compile(r'(_test\.(go|gno)$|_filetest\.gno$|(^|/)tests?/|(^|/)testdata/)')
KEYWORDS = set('if for switch return func go defer select case make new len cap append copy delete panic recover print println string int uint byte rune float64 bool error'.split())

def git(repo, *a):
    return subprocess.run(['git', '-C', repo, *a], capture_output=True, text=True).stdout


def spans(text):
    """Each top-level function: name, first line, last line, one-based, from `func` to the closing brace at column 0."""
    lines, out, cur = text.split('\n'), [], None
    for i, l in enumerate(lines, 1):
        m = FUNC.match(l)
        if m: cur = [m.group(1), i]
        elif cur and l.startswith('}'):
            out.append((cur[0], cur[1], i)); cur = None
    return out


def hunks(repo, base, head):
    """Per changed .go or .gno file: the head lines added or changed, the base lines removed, and the removed text."""
    out = {}
    diff = git(repo, 'diff', '-U0', base, head, '--', '*.go', '*.gno')
    path = None
    for l in diff.split('\n'):
        if l.startswith('+++ '):
            path = l[6:] if l.startswith('+++ b/') else None
            if path: out[path] = {'head': set(), 'base': set(), 'removed': []}
        elif l.startswith('@@') and path:
            m = re.match(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', l)
            b0, bn, h0, hn = int(m.group(1)), int(m.group(2) or 1), int(m.group(3)), int(m.group(4) or 1)
            out[path]['base'].update(range(b0, b0 + bn)); out[path]['head'].update(range(h0, h0 + max(hn, 1)))
        elif l.startswith('-') and not l.startswith('---') and path:
            out[path]['removed'].append(l[1:])
    return out


def main():
    if len(sys.argv) != 5: sys.exit(__doc__)
    repo, base, head, dest = sys.argv[1:]
    parts = ['# Slice pack', '', f'Head {head[:12]}, merge base {base[:12]}. Each changed function whole at both, the lines the diff removed, its callers and its callees.', '']
    for path, h in sorted(hunks(repo, base, head).items()):
        if TEST.search(path): continue
        pkg = path.rsplit('/', 1)[0] if '/' in path else '.'
        ht, bt = git(repo, 'show', f'{head}:{path}'), git(repo, 'show', f'{base}:{path}')
        hs, bs = spans(ht), spans(bt)
        names = [n for n, a, z in hs if any(a <= x <= z for x in h['head'])] + [n for n, a, z in bs if any(a <= x <= z for x in h['base'])]
        for name in dict.fromkeys(names):
            parts.append(f'## {path}: {name}')
            for label, text, ss in (('head', ht, hs), ('merge base', bt, bs)):
                body = next(('\n'.join(text.split('\n')[a - 1:z]) for n, a, z in ss if n == name), None)
                parts.append(f'### At the {label}\n' + (f'```go\n{body}\n```' if body else 'absent'))
            calls = git(repo, 'grep', '-n', '-E', rf'(^|[^A-Za-z0-9_]){name}\s*\(', head, '--', '*.go', '*.gno').split('\n')
            calls = [c.split(':', 1)[1] for c in calls if c and not FUNC.match(c.split(':', 3)[-1]) and not TEST.search(c.split(':', 2)[1])]
            parts.append(f'### Callers, one hop\n' + ('\n'.join(f'- {c.strip()[:200]}' for c in calls[:MAX_HITS]) or '- none found by name')
                         + (f'\n- and {len(calls) - MAX_HITS} more, cut' if len(calls) > MAX_HITS else ''))
            body = next(('\n'.join(ht.split('\n')[a - 1:z]) for n, a, z in hs if n == name), '')
            callees = [c for c in dict.fromkeys(CALL.findall(body)) if c not in KEYWORDS and c != name]
            rows = []
            for c in callees[:MAX_HITS]:
                d = [x for x in git(repo, 'grep', '-n', '-E', rf'^func\s+(\([^)]*\)\s*)?{c}\s*[\[(]', head, '--', f'{pkg}/*.go', f'{pkg}/*.gno').split('\n') if x and not TEST.search(x.split(':', 2)[1])]
                if d: rows.append(f'- {d[0].split(":", 1)[1].strip()[:200]}')
            parts.append('### Callees its package defines\n' + ('\n'.join(rows) or '- none'))
        if h['removed']:
            parts.append(f'## {path}: removed lines\n```go\n' + '\n'.join(h['removed'][:200]) + '\n```')
    open(dest, 'w').write('\n'.join(parts) + '\n')


if __name__ == '__main__':
    main()
