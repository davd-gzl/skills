#!/usr/bin/env python3
"""Copy a worktree with its comments blanked, line numbers unchanged.

    ./scripts/blank-comments.py <head-worktree> <dst>

The finders that read code rather than the author's claims read the copy, so a
comment calling something safe or bounded is not read as a premise. Each
language's own tooling finds the comments, never a pattern, so a // or a # in a
string survives: Go and Gno through go/scanner, scripts/blank-comments-go/;
Python through tokenize, its docstrings through ast; JavaScript and TypeScript
through the TypeScript compiler, scripts/blank-comments-ts/, from the global
npm root alone, never a project's node_modules. Every comment goes, a trailing
one and a block one included: its characters become spaces, its newlines stay,
and a line it leaves holding only whitespace is emptied, so every file:line in
the copy is the head's. A #! line stays, and so do Go's directives, a //go:,
// +build, //export or //line comment and the cgo preamble, the comments
directly above import "C", since they are code. A language whose tool is
missing, and every other language, keeps the full-line rule, a line opening
with // or #, and a /* ... */ block that opens a line, each fallback named on
stderr. The copy carries no .git, so nothing runs or commits there.

-h or --help prints this text and exits 0.

Exit codes: 0, the copy written; 1, a usage error, which prints this text, a <dst> that already exists, or a file
that cannot be read or written, its error on stderr.
"""
import ast, bisect, io, json, os, re, shutil, subprocess, sys, tokenize

# realpath: called through a consumer's link to this file, the helpers still sit beside the file itself.
HERE = os.path.dirname(os.path.realpath(__file__))
GO = {'.go', '.gno'}
TS = {'.js', '.jsx', '.ts', '.tsx', '.mjs', '.cjs', '.mts', '.cts'}
PY = {'.py'}
SLASH = {'.go', '.gno', '.js', '.jsx', '.ts', '.tsx', '.mjs', '.cjs', '.mts', '.cts',
         '.c', '.h', '.cc', '.cpp', '.rs', '.java', '.kt', '.swift', '.proto'}
HASH = {'.py', '.sh', '.bash', '.fish', '.yaml', '.yml', '.toml', '.rb', '.mk', '.cfg', '.ini'}


def blank(lines, ext):
    """The full-line rule, for a language no tool here reads."""
    out, block = [], False
    for i, line in enumerate(lines):
        s = line.lstrip()
        if ext in SLASH:
            if block:
                out.append('\n'); block = '*/' not in line; continue
            if s.startswith('//'):
                out.append('\n'); continue
            if s.startswith('/*'):
                out.append('\n'); block = '*/' not in s[2:]; continue
        elif ext in HASH:
            if s.startswith('#') and not (i == 0 and s.startswith('#!')):
                out.append('\n'); continue
        out.append(line)
    return out


def blank_ranges(data, ranges):
    """Spaces over each byte range but its newlines; a touched line loses its trailing whitespace."""
    buf = bytearray(data)
    nl = [m.start() for m in re.finditer(b'\n', data)]
    touched = set()
    for s, e in ranges:
        buf[s:e] = re.sub(rb'[^\r\n]', b' ', data[s:e])
        touched.update(range(bisect.bisect_left(nl, s), bisect.bisect_left(nl, e) + 1))
    out = []
    for n, line in enumerate(bytes(buf).split(b'\n')):
        if n in touched:
            cr = line.endswith(b'\r')
            line = line.rstrip(b'\r').rstrip(b' \t') + (b'\r' if cr else b'')
        out.append(line)
    return b'\n'.join(out)


def python_ranges(data):
    """Each comment through tokenize and each docstring through ast, as byte ranges."""
    text = data.decode('utf-8')
    starts, at = [], 0
    for line in data.split(b'\n'):
        starts.append(at); at += len(line) + 1
    lines = text.split('\n')
    byte = lambda row, col: starts[row - 1] + len(lines[row - 1][:col].encode('utf-8'))
    out = []
    for tok in tokenize.generate_tokens(io.StringIO(text, newline='\n').readline):
        if tok.type == tokenize.COMMENT and not (tok.start == (1, 0) and tok.string.startswith('#!')):
            out.append((byte(*tok.start), byte(*tok.end)))
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return out
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            d = node.body[0]
            if isinstance(d, ast.Expr) and isinstance(d.value, ast.Constant) and isinstance(d.value.value, str):
                # ast's columns are already UTF-8 byte offsets.
                out.append((starts[d.lineno - 1] + d.col_offset, starts[d.end_lineno - 1] + d.end_col_offset))
    return out


def version(pkg):
    """A typescript package's version, or None where it lacks the compiler API: 7, the native port, ships none."""
    if not os.path.isfile(os.path.join(pkg, 'lib', 'typescript.js')):
        return None
    try:
        with open(os.path.join(pkg, 'package.json')) as fh:
            v = json.load(fh)['version']
    except (OSError, ValueError, KeyError):
        return None
    return tuple(int(x) for x in re.findall(r'\d+', v.split('-')[0])[:3])


def typescript():
    """The global typescript package, or None.

    Never a project's node_modules, the head's own or a checkout's: that is code nobody installed for this
    tool, and this runs outside the sandbox."""
    g = subprocess.run(['npm', 'root', '-g'], capture_output=True, text=True) if shutil.which('npm') else None
    if g and g.returncode == 0 and version(os.path.join(g.stdout.strip(), 'typescript')):
        return os.path.join(g.stdout.strip(), 'typescript')
    return None


def helper(cmd, paths, cwd=None, env=None):
    """One run of a helper over every path; None where it cannot run, else each path's ranges or None."""
    try:
        r = subprocess.run(cmd, input=b''.join(p.encode() + b'\0' for p in paths), capture_output=True,
                           cwd=cwd, env=env)
    except OSError as e:
        return None, str(e)
    lines = r.stdout.decode().split('\n')[:len(paths)]
    if r.returncode or len(lines) != len(paths):
        return None, (r.stderr.decode().strip().splitlines() or ['exit %d' % r.returncode])[-1]
    return [None if l.startswith('!') else [tuple(map(int, x.split('-'))) for x in l.split()] for l in lines], None


def main():
    if sys.argv[1:2] in (['-h'], ['--help']):
        print(__doc__.strip()); return
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    src, dst = sys.argv[1], sys.argv[2]
    if os.path.exists(dst):
        sys.exit(f'{dst} exists; remove it first')
    # Tracked files only: a build the head worktree ran leaves ignored trees behind, a read-only
    # module cache among them, which a whole-tree copy then fails to blank.
    ls = subprocess.run(['git', '-C', src, 'ls-files', '-z'], capture_output=True)
    if ls.returncode:
        shutil.copytree(src, dst, symlinks=True, ignore=shutil.ignore_patterns('.git'))
    tracked = [] if ls.returncode else [r for r in ls.stdout.decode().split('\0') if r]
    for rel in tracked:
        s, d = os.path.join(src, rel), os.path.join(dst, rel)
        if not os.path.lexists(s):
            continue
        os.makedirs(os.path.dirname(d), exist_ok=True)
        if os.path.islink(s):
            os.symlink(os.readlink(s), d)
        elif os.path.isfile(s):
            shutil.copy2(s, d)
    files = {}
    for root, _, names in os.walk(dst):
        for f in names:
            ext = os.path.splitext(f)[1]
            p = os.path.join(root, f)
            if (ext in SLASH or ext in HASH or ext in TS) and not os.path.islink(p):
                try:
                    with open(p, 'rb') as fh:
                        data = fh.read()
                    data.decode('utf-8')
                except (UnicodeDecodeError, OSError):
                    continue
                files[p] = (ext, data)

    # Each language's ranges, by its own tool; a file left without them takes the full-line rule.
    ranges, fallback = {}, {}
    go = [p for p, (e, _) in files.items() if e in GO]
    if go:
        got, why = (None, 'go is not on PATH') if not shutil.which('go') else helper(
            ['go', 'run', 'main.go'], go, cwd=os.path.join(HERE, 'blank-comments-go'),
            env=dict(os.environ, GOTOOLCHAIN='local', GOWORK='off', GOFLAGS=''))
        if got is None: fallback['Go'] = (len(go), why)
        else: ranges.update((p, r) for p, r in zip(go, got) if r is not None)
    tsf = [p for p, (e, _) in files.items() if e in TS]
    if tsf:
        pkg = typescript()
        if not shutil.which('node'): got, why = None, 'node is not on PATH'
        elif not pkg: got, why = None, 'no typescript package found'
        else: got, why = helper(['node', os.path.join(HERE, 'blank-comments-ts', 'main.cjs'), pkg], tsf)
        if got is None: fallback['JavaScript and TypeScript'] = (len(tsf), why)
        else: ranges.update((p, r) for p, r in zip(tsf, got) if r is not None)
    bad = 0
    for p, (e, data) in files.items():
        if e in PY:
            try:
                ranges[p] = python_ranges(data)
            except (tokenize.TokenError, SyntaxError):
                bad += 1
    if bad: fallback['Python'] = (bad, 'tokenize refused them')
    for lang, (k, why) in fallback.items():
        print(f'{dst}: {k} {lang} file(s) on the full-line rule, {why}', file=sys.stderr, flush=True)

    n = 0
    for p, (ext, data) in files.items():
        if p in ranges:
            new = blank_ranges(data, ranges[p])
        elif ext in SLASH or ext in HASH:
            # Read and written as before the tools: universal newlines in, '\n' out.
            new = ''.join(blank(io.StringIO(data.decode('utf-8'), newline=None).readlines(), ext)).encode('utf-8')
        else:
            continue
        if new != data:
            with open(p, 'wb') as fh:
                fh.write(new)
            n += 1
    print(f'{dst}: {n} files blanked, line counts kept')


if __name__ == '__main__':
    main()
