#!/usr/bin/env python3
"""The slice pack a review round's finders and judges read first, written once per round.

    ./scripts/review-slices.py <head worktree> <base sha> <head sha> <out.md>

For each Go, Gno, Python or TypeScript function a hunk of the diff touches outside the tests: the function whole at the
head and at the merge base, the lines the diff removed from it, its callers one hop out, each `file:line` and the line
itself, and the functions it calls that its directory defines, each with its signature line. A function the merge base
lacks reads `absent`; a removed function keeps its base body, and a body of MAX_BODY lines or more is named by its line
range instead. Callers, found by name in files of the same language, and callees stop at MAX_HITS each, the cut named.
Data-flow slices are not built. Reads git only; exits 0 having written <out.md>, even with no function to show, and 2
on usage.
"""
import re, subprocess, sys

MAX_HITS = 12
MAX_BODY = 150
CALL = re.compile(r'\b([A-Za-z_]\w*)\s*\(')
# Test code, by round risk's path rule: a test's functions are no slice of the change.
TEST = re.compile(r'(_test\.(go|rs|gno)$|_filetest\.gno$|(^|/)test_[^/]*\.py$|\.(test|spec)\.[cm]?[jt]sx?$|(^|/)tests?/|(^|/)testdata/)')
# Per language, its key naming its code fence: the files it covers, the signature lines that open a function, each
# capturing its indent and its name, whether a closing brace ends one, and the call-shaped words that are no callee.
LANGS = {
    'go': {'globs': ('*.go', '*.gno'), 'braces': True,
           'sigs': [r'^(?P<ind>)func\s+(?:\([^)]*\)\s*)?(?P<name>[A-Za-z_]\w*)\s*[\[(]'],
           'keywords': 'if for switch return func go defer select case make new len cap append copy delete panic recover print println string int uint byte rune float64 bool error'},
    'python': {'globs': ('*.py',), 'braces': False,
               'sigs': [r'^(?P<ind>[ \t]*)(?:async\s+)?def\s+(?P<name>[A-Za-z_]\w*)\s*\('],
               'keywords': 'if elif while for return print len range str int float bool dict list set tuple isinstance super not and or in lambda yield await assert with except'},
    'ts': {'globs': ('*.ts', '*.tsx'), 'braces': True,
           'sigs': [r'^(?P<ind>[ \t]*)(?:export\s+)?(?:default\s+)?(?:async\s+)?function\*?\s+(?P<name>[A-Za-z_$][\w$]*)\s*[<(]',
                    r'^(?P<ind>[ \t]*)(?:export\s+)?(?:const|let)\s+(?P<name>[A-Za-z_$][\w$]*)\s*(?::[^=]+)?=\s*(?:async\s+)?(?:function\b|\(|<|[A-Za-z_$][\w$]*\s*=>)',
                    r'^(?P<ind>[ \t]+)(?:(?:public|private|protected|static|readonly|override|async|get|set)\s+)*(?P<name>[A-Za-z_$][\w$]*)\s*(?:<[^>]*>)?\((?!.*(?:=>\s*\{\s*$|\bfunction\b)).*\)\s*(?::[^={;]+)?\{\s*$'],
           'keywords': 'if for while switch return function typeof catch await super new'},
}
for v in LANGS.values(): v['sigs'] = [re.compile(p) for p in v['sigs']]; v['keywords'] = set(v['keywords'].split())
LANG_OF = {g[1:]: k for k, v in LANGS.items() for g in v['globs']}
GLOBS = [g for v in LANGS.values() for g in v['globs']]


def git(repo, *a):
    return subprocess.run(['git', '-C', repo, *a], capture_output=True, text=True).stdout


def signature(lang, line):
    """The indent and the name a line opens a function with, or None; a keyword never names one."""
    for s in LANGS[lang]['sigs']:
        m = s.match(line)
        if m and m.group('name') not in LANGS[lang]['keywords']:
            return m.group('ind'), m.group('name')
    return None


def name_at(lang, line):
    return (signature(lang, line) or (None, None))[1]


def indented_end(lines, start, ind, comment):
    """The last line after start, zero-based, before the next one indented no deeper than ind, blank lines, comments
    and the inside of a triple-quoted string passing."""
    end, quote = start, None
    for j in range(start + 1, len(lines)):
        s = lines[j].strip()
        if not quote:
            if not s or s.startswith(comment): continue
            if len(lines[j]) - len(lines[j].lstrip()) <= len(ind): break
        for q in ('"""', "'''"):
            if (quote in (None, q)) and lines[j].count(q) % 2: quote = None if quote else q
        end = j
    return end


def spans(lang, lines):
    """Each function, nested ones included: name, first line, last line, one-based. A brace language's function ends at
    the lone closing brace at its signature's indent; one whose value opens on `(` at the lone `)`, an arrow whose body
    starts on the next line at the last line indented deeper, and one opening no brace, with its parameters closed, on
    its own line. A Python
    one starts at its first decorator and ends at the last line before the next one indented no deeper."""
    out = []
    for i, l in enumerate(lines):
        sig = signature(lang, l)
        if not sig: continue
        ind, name, tail, start = *sig, l.rstrip(), i
        if LANGS[lang]['braces']:
            if re.search(r'=>?\s*\($', tail): close = r'\)'
            elif tail.endswith('=>'): out.append((name, i + 1, indented_end(lines, i, ind, '//') + 1)); continue
            # One line: braces it opens and closes, or no brace and a closed parameter list, a stub or an overload.
            elif '{' in l and l.count('{') <= l.count('}') or '{' not in l and l.count('(') == l.count(')'): out.append((name, i + 1, i + 1)); continue
            else: close = r'\}'
            close = re.compile(re.escape(ind) + close + r'[);,\s]*$')
            end = next((j for j in range(i + 1, len(lines)) if close.match(lines[j])), None)
        else:
            while start and lines[start - 1].strip().startswith('@'): start -= 1
            if re.search(r'\)\s*(->[^:]+)?:\s*[^\s#]', l): out.append((name, start + 1, i + 1)); continue
            sig_end = next((j for j in range(i, len(lines)) if lines[j].split('#')[0].rstrip().endswith(':')), len(lines) - 1)
            end = indented_end(lines, sig_end, ind, '#')
        if end is not None: out.append((name, start + 1, end + 1))
    return out


def hunks(repo, base, head):
    """Per changed file of a sliced language: the head lines added or changed, the base lines removed, and the removed text."""
    out = {}
    diff = git(repo, 'diff', '-U0', base, head, '--', *GLOBS)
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
        lang = LANG_OF['.' + path.rsplit('.', 1)[-1]]
        globs = LANGS[lang]['globs']
        pkg = path.rsplit('/', 1)[0] if '/' in path else '.'
        sides, keys = {}, {}
        for label, sha, hit in (('head', head, h['head']), ('merge base', base, h['base'])):
            lines = git(repo, 'show', f'{sha}:{path}').split('\n')
            # A function is keyed by its name and its rank among the file's functions of that name, so the second
            # __init__ at the head pairs with the second at the merge base.
            ranked = {}
            for n, a, z in spans(lang, lines): ranked.setdefault(n, []).append((a, z))
            sides[label] = (lines, ranked)
            for n, ss in ranked.items():
                for k, (a, z) in enumerate(ss):
                    if any(a <= x <= z for x in hit): keys[(n, k)] = None
        for name, k in keys:
            parts.append(f'## {path}: {name}')
            for label, (lines, ranked) in sides.items():
                got = ranked.get(name, [])
                a, z = got[k] if k < len(got) else (0, 0)
                body = '\n'.join(lines[a - 1:z]) if a else ''
                if label == 'head': head_body = body
                if not a: parts.append(f'### At the {label}\nabsent')
                # A body of MAX_BODY lines or more, a page component, is named by its lines: quoting it twice outweighs the file.
                elif z - a + 1 >= MAX_BODY: parts.append(f'### At the {label}\n{z - a + 1} lines, {path}:{a}-{z} at the {label}')
                else: parts.append(f'### At the {label}\n```{lang}\n{body}\n```')
            calls = git(repo, 'grep', '-n', '-E', rf'(^|[^A-Za-z0-9_$]){re.escape(name)}\s*\(', head, '--', *globs).split('\n')
            calls = [c.split(':', 1)[1] for c in calls if c and name_at(lang, c.split(':', 3)[-1]) != name and not TEST.search(c.split(':', 2)[1])]
            parts.append(f'### Callers, one hop\n' + ('\n'.join(f'- {c.strip()[:200]}' for c in calls[:MAX_HITS]) or '- none found by name')
                         + (f'\n- and {len(calls) - MAX_HITS} more, cut' if len(calls) > MAX_HITS else ''))
            callees = [c for c in dict.fromkeys(CALL.findall(head_body)) if c not in LANGS[lang]['keywords'] and c != name]
            # One grep for every callee's word, kept where the line defines it: the first definition of each, in call order.
            found = {}
            if callees:
                hits = git(repo, 'grep', '-n', '-w', '-F', *(x for c in callees for x in ('-e', c)), head, '--', *(f'{pkg}/{g}' for g in globs))
                for x in hits.split('\n'):
                    if x and not TEST.search(x.split(':', 2)[1]): found.setdefault(name_at(lang, x.split(':', 3)[-1]), x.split(':', 1)[1].strip()[:200])
            rows = [f'- {found[c]}' for c in callees if c in found][:MAX_HITS]
            parts.append('### Callees its package defines\n' + ('\n'.join(rows) or '- none'))
        if h['removed']:
            parts.append(f'## {path}: removed lines\n```{lang}\n' + '\n'.join(h['removed'][:200]) + '\n```')
    open(dest, 'w').write('\n'.join(parts) + '\n')


if __name__ == '__main__':
    main()
