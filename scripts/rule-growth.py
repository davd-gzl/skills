#!/usr/bin/env python3
# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
"""Refuse a commit that adds words to the rule files, unless the user said it may grow.

    rule-growth.py commit-msg <message file> [<pathspec>...]   from the commit-msg hook
    rule-growth.py pre-push [<pathspec>...]                     from the pre-push hook, ref lines on stdin

*What a new rule displaces* in authoring.md: a commit adding words to the rule
files, across files, carries a line the user's agreement in the turn puts there:

    Grows: <why it may grow>

The template, however wrapped, bare words like `none` or `yes ok`, or a line
with no word of three letters is no answer. A Grows: line covers its whole
commit, so an amend keeping it covers what the amend adds. Words are
whitespace-separated, so a reworded sentence that adds one word grows the rules
too.

The rule files default to the Markdown files at the repository root and
directly under `pr-body/`, any README.md and TODO.md aside: this repository's
layout, and a consumer's root files where its hooksPath points here. A hook
passes its own pathspecs for another layout. A git hook runs whatever harness or model made
the commit.

A commit is measured against HEAD, an amend included, and passes when it only
drops the Grows: line; pre-push measures it against its real parent. A commit
that grows passes where the tree it makes holds no more rule-file words than
both where its branch left origin's default branch and that branch's current
tip: a fix landing after the cut it belongs to. The tip is the last fetch, so a
cut merged since stays counted until the next one. With no such ref, every
commit is measured alone, and an amend adding words to the commit it replaces
is refused even where that commit shrank. A
merge is not measured: what each side added is measured in that side's own
commits, and a resolution that adds words of its own passes. pre-push measures
every commit a push carries, a branch's or a tag's, that neither the remote's
old tip nor a remote-tracking ref holds, so a commit made with `--no-verify`,
by a cherry-pick, a revert or a rebase is measured there; a revert restoring
cut words grows the rules like any other commit. Exit 1 on a refusal, 2 when
git cannot answer.
"""
import os
import re
import subprocess
import sys

DEFAULT = [':(glob)*.md', ':(glob)pr-body/*.md', ':(glob)review/*.md', ':(glob)*/SKILL.md',
           ':(glob)review-finder/*.md', ':(glob)review-judge/*.md', ':(glob)agents/*/*.md', ':(exclude,glob)**/README.md', ':(exclude,glob)**/TODO.md']
LINE = re.compile(r'^\s*grows:(.*)$', re.I)
TEMPLATE = 'whyitmaygrow'   # the reason the refusal prints, letters only; authoring.md prints its start
BARE = {'no', 'none', 'nothing', 'yes', 'ok', 'todo', 'tbd'}
SCISSORS = '------------------------ >8 ------------------------'   # `commit -v` puts the diff below it
DEFAULT_BRANCH = ('refs/remotes/origin/HEAD', 'refs/remotes/origin/main', 'refs/remotes/origin/master')
ASK = ("Get the user's agreement in the turn, per *What a new rule displaces* in authoring.md: a rule they ordered is it; "
       'otherwise ask, one line per changed rule above the question: its file, then what it now says. '
       'Only that agreement adds a `Grows: <why it may grow>` line to the message. '
       'Never cut words from the rules that stay to avoid asking.')


def die(msg):
    print(f'rule-growth: {msg}', file=sys.stderr)
    sys.exit(2)


# A caller's --literal-pathspecs, --icase-pathspecs and the like would change what the pathspecs match.
ENV = {k: v for k, v in os.environ.items() if not (k.startswith('GIT_') and k.endswith('_PATHSPECS'))}


def git(*args, ok=(0,), data=None):
    out = subprocess.run(['git', *args], capture_output=True, input=data, env=ENV)
    if out.returncode not in ok:
        die(f"git {' '.join(args)}: {out.stderr.decode(errors='replace').strip()}")
    return out


def commit(rev):
    out = git('rev-parse', '-q', '--verify', f'{rev}^{{commit}}', ok=(0, 1))
    return out.stdout.decode().strip() if out.returncode == 0 else None


def words(tree, path):
    """Words in <path> at <tree>, a commit, or '' for the index; 0 where it holds none."""
    out = git('cat-file', 'blob', f'{tree or ":0"}:{path}', ok=(0, 128))   # `:0:`, as `:1:x.md` names a stage
    return len(out.stdout.decode('utf-8', errors='replace').split()) if out.returncode == 0 else 0


def growth(new, parent, specs):
    """Net words <new>, a commit or '' for the index, adds over <parent>, a commit or None for the
    empty tree, across the rule files, with the per-file deltas behind it."""
    args = ['diff', '--cached', parent or EMPTY] if new == '' else ['diff-tree', '-r', parent or EMPTY, new]
    out = git(*args, '--name-only', '-z', '--no-renames', '--', *specs)
    deltas = []
    for p in sorted({p for p in out.stdout.decode(errors='surrogateescape').split('\0') if p}):
        d = words(new, p) - (words(parent, p) if parent else 0)
        if d:
            deltas.append((p, d))
    return sum(d for _, d in deltas), deltas


def branch_shrank(new, rev, specs):
    """True where <new>, a commit or '' for the index over <rev>, holds no more rule-file words than where
    <rev> left origin's default branch nor than that branch's tip; False with no such ref or no shared commit."""
    tip = next((t for t in map(commit, DEFAULT_BRANCH) if t), None)
    base = git('merge-base', rev, tip, ok=(0, 1)).stdout.decode().strip() if tip and rev else ''
    # The tip catches a cut that already landed, by a squash for one; the fork point, words the tip gained meanwhile.
    return bool(base) and all(growth(new, b, specs)[0] <= 0 for b in (base, tip))


def message_text(raw):
    """A message file up to its first line ending in the scissors mark, whatever comment string leads it.
    A message quoting that line before its Grows: line is refused here, though git would store it whole."""
    lines = []
    for line in raw.split('\n'):    # git breaks lines on newlines alone
        if line.rstrip().endswith(SCISSORS):
            break
        lines.append(line)
    return '\n'.join(lines)


def answered(message):
    """True where a message, as git stores it, carries a Grows: line giving a reason, not the template."""
    for line in message.split('\n'):
        m = LINE.match(line)
        if not m:
            continue
        reason = m.group(1).strip().rstrip('.')
        if (not TEMPLATE.startswith(re.sub(r'[^a-z]', '', reason.lower())) and re.search(r'[^\W\d_]{3,}', reason)
                and not set(re.findall(r'\w+', reason.lower())) <= BARE):
            return True
    return False


def parents_of(sha):
    return git('rev-list', '--parents', '-n', '1', sha).stdout.decode().split()[1:]


def show(deltas):
    shown = (p.encode(errors='surrogateescape').decode(errors='backslashreplace').encode('unicode_escape').decode()
             for p, _ in deltas)
    return ', '.join(f'{p} {d:+d}' for p, (_, d) in zip(shown, deltas))


def commit_msg(msgfile, specs):
    if commit('MERGE_HEAD'):
        return 0
    head = commit('HEAD')
    net, deltas = growth('', head, specs)
    if net <= 0 or branch_shrank('', head, specs):
        return 0
    try:
        raw = open(msgfile, encoding='utf-8', errors='replace', newline='').read()   # a lone \r stays, as git keeps it
    except OSError as e:
        die(f'cannot read {msgfile}: {e}')
    if answered(message_text(raw)):
        return 0
    print(f'rule-growth: this commit adds {net} words to the rule files ({show(deltas)}).\n{ASK}', file=sys.stderr)
    return 1


def pre_push(specs, lines):
    refused, seen = [], set()
    graft = git('rev-parse', '--git-path', 'shallow').stdout.decode().strip()
    boundary = set(open(graft).read().split()) if os.path.exists(graft) else set()
    for line in lines:
        parts = line.rsplit(b' ', 3)    # the source may be typed with spaces; the last three fields never hold one
        if len(parts) != 4:
            continue
        local, remote = parts[1].decode(errors='replace'), parts[3].decode(errors='replace')
        if not local.strip('0'):
            continue    # a delete pushes no commit
        have = [remote] if remote.strip('0') and commit(remote) else []
        span = git('rev-list', '--reverse', '--no-merges', local, '--not', *have, '--remotes')
        for sha in span.stdout.decode().split():
            if sha in boundary or sha in seen:
                continue    # a shallow clone's edge, or a commit an earlier ref of this push measured
            seen.add(sha)
            parents = parents_of(sha)
            net, deltas = growth(sha, parents[0] if parents else None, specs)
            if net > 0 and not branch_shrank(sha, sha, specs) and \
                    not answered(git('log', '-1', '--format=%B', sha).stdout.decode(errors='replace')):
                subject = git('log', '-1', '--format=%s', sha).stdout.decode(errors='replace').strip()
                refused.append(f'  {sha[:10]} {subject}: +{net} words ({show(deltas)})')
    if not refused:
        return 0
    print('rule-growth: these commits add words to the rule files:', file=sys.stderr)
    print('\n'.join(refused), file=sys.stderr)
    print(f'Rework each one before the push. {ASK}', file=sys.stderr)
    return 1


def main():
    global EMPTY
    args = sys.argv[1:]
    if not (args[:1] == ['commit-msg'] and len(args) >= 2 or args[:1] == ['pre-push']):
        die('usage: rule-growth.py commit-msg <message file> [<pathspec>...] | pre-push [<pathspec>...]')
    EMPTY = git('hash-object', '-t', 'tree', '--stdin', data=b'').stdout.decode().strip()
    if args[0] == 'commit-msg':
        sys.exit(commit_msg(args[1], args[2:] or DEFAULT))
    sys.exit(pre_push(args[1:] or DEFAULT, sys.stdin.buffer.read().split(b'\n')))


if __name__ == '__main__':
    main()
