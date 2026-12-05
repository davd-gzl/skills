#!/usr/bin/env python3
"""Move every code link of a markdown file from one commit to another, its line anchors carried.

    ./scripts/repin-links.py <file.md> <worktree> <old-sha> <new-sha>

Rewrites, in place, each `https://github.com/<owner>/<repo>/blob/<old-sha>/<path>[#L<a>[-L<b>]]`
to the new commit, and each pull request diff link,
`https://github.com/<owner>/<repo>/pull/<n>/files#diff-<sha256 of path>[R<a>[-R<b>]]`, to the
same lines in the new head. Every anchor moves to where the same lines sit there. A file renamed
between the commits takes its new path, whether the link names the old path or the new one. Exits 1
listing each range that holds a line the change touched: its anchor is moved to the nearest
surviving line and must be read and re-anchored by hand. Both shas are resolved in <worktree>.

-h or --help prints this text and exits 0. Exit codes: 0, every link moved; 1, a range the change touched,
listed to re-anchor, a usage error, which prints the usage line, a sha <worktree> cannot resolve, or a file that
cannot be read or written, its error on stderr.
"""
import difflib
import hashlib
import re
import subprocess
import sys


def lines_at(worktree, sha, path):
    out = subprocess.run(['git', '-C', worktree, 'show', f'{sha}:{path}'],
                         capture_output=True, text=True)
    return out.stdout.splitlines() if out.returncode == 0 else None


def line_map(old, new, edited=False):
    """Old line number to new, for every line the change left equal.

    With edited, also each line rewritten in place, a block of lines replaced by as many: a rename
    keeps its line, so an anchor on it stays there rather than sliding to the next equal line.
    """
    moved = {}
    matcher = difflib.SequenceMatcher(None, old, new, autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == 'equal' or (edited and tag == 'replace' and i2 - i1 == j2 - j1):
            for k in range(i2 - i1):
                moved[i1 + k + 1] = j1 + k + 1
    return moved


def renames(worktree, old_sha, new_sha):
    """Old path to new path, for every file git sees as renamed between the commits."""
    out = subprocess.run(['git', '-C', worktree, 'diff', '--name-status', '-M',
                          old_sha, new_sha], capture_output=True, text=True, check=True)
    return {cols[1]: cols[2] for cols in (line.split('\t') for line in out.stdout.splitlines())
            if cols[0].startswith('R')}


def tree(worktree, sha):
    out = subprocess.run(['git', '-C', worktree, 'ls-tree', '-r', '--name-only', sha],
                         capture_output=True, text=True, check=True)
    return out.stdout.split()


def repin(text, worktree, old_sha, new_sha):
    """The text with every link moved, and the (path, a, b) ranges that need reading."""
    maps, touched = {}, []
    renamed = renames(worktree, old_sha, new_sha)
    # A link may pin the commit by any prefix of seven or more characters; one naming another
    # commit is left alone, and the new commit is written at the length the link used.
    blob = re.compile(r'(https://github\.com/[^/\s]+/[^/\s]+/blob/)([0-9a-f]{7,40})'
                      r'/([^)#?\s]+)(\?plain=1)?(?:#L(\d+)(?:-L(\d+))?)?')
    diff = re.compile(r'(https://github\.com/[^/\s]+/[^/\s]+/pull/\d+/files#diff-)'
                      r'([0-9a-f]{64})(?:R(\d+)(?:-R(\d+))?)?')
    by_hash = {}

    def paths(path):
        """The file's path at each commit: a link to the old name or the new one follows the rename."""
        old_path = next((o for o, n in renamed.items() if n == path), path)
        return old_path, renamed.get(old_path, path)

    def place(path, a, b):
        """The new path, and the range a-b moved there; a range the change touched is noted."""
        old_path, new_path = paths(path)
        if path not in maps:
            old = lines_at(worktree, old_sha, old_path) or []
            new = lines_at(worktree, new_sha, new_path) or []
            maps[path] = line_map(old, new), line_map(old, new, edited=True)
        moved, placed = maps[path]
        first, last = int(a), int(b or a)
        whole = all(n in moved for n in range(first, last + 1)) and \
            moved.get(last, 0) - moved.get(first, 0) == last - first
        if not whole:
            touched.append((path, first, last))
        near = lambda n: placed.get(n) or next((placed[k] for k in sorted(placed) if k > n), n)
        return new_path, near(first), near(last)

    def move_blob(m):
        base, sha, path, plain, a, b = m.groups()
        if not old_sha.startswith(sha):
            return m.group(0)
        pin = new_sha[:max(len(sha), 9)]
        if not a:
            return f'{base}{pin}/{paths(path)[1]}{plain or ""}'
        new_path, first, last = place(path, a, b)
        return f'{base}{pin}/{new_path}{plain or ""}#L{first}' + (f'-L{last}' if b else '')

    def move_diff(m):
        base, digest, a, b = m.groups()
        if not by_hash:
            for p in tree(worktree, old_sha) + tree(worktree, new_sha):
                by_hash[hashlib.sha256(p.encode()).hexdigest()] = p
        path = by_hash.get(digest)
        if not path:
            return m.group(0)
        if not a:
            return base + hashlib.sha256(paths(path)[1].encode()).hexdigest()
        new_path, first, last = place(path, a, b)
        new_digest = hashlib.sha256(new_path.encode()).hexdigest()
        return f'{base}{new_digest}R{first}' + (f'-R{last}' if b else '')

    return diff.sub(move_diff, blob.sub(move_blob, text)), touched


def main(argv):
    if argv[1:2] in (['-h'], ['--help']):
        print(__doc__.strip()); return 0
    if len(argv) != 5:
        raise SystemExit(__doc__.strip().splitlines()[2].strip())
    path, worktree, old, new = argv[1:]
    resolve = lambda r: subprocess.run(['git', '-C', worktree, 'rev-parse', r],
                                       capture_output=True, text=True, check=True).stdout.strip()
    old, new = resolve(old), resolve(new)
    with open(path, encoding='utf-8') as f:
        text, touched = repin(f.read(), worktree, old, new)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)
    for p, a, b in touched:
        print(f'read and re-anchor: {p}#L{a}' + (f'-L{b}' if b != a else ''))
    return 1 if touched else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
