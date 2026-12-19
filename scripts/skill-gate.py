#!/usr/bin/env python3
"""The commit checks.

NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.

A pre-commit hook refuses a gitlink no remote holds and a workflow script that does not parse.

  ./scripts/skill-gate.py pre-commit    the refusals on the commit staged in the repo at cwd

Lives in the skills repository as scripts/skill-gate.py, run by scripts/git-hooks/pre-commit and
pre-merge-commit.
"""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

# An AI-authorship marker, per Invariant 7 of core.md: read by a consumer's scripts that file text, its todo for one.
MARKER = re.compile(r'(?i)co-authored-by:[^\n"]*(?:claude|anthropic|copilot|openai|chatgpt|gemini|\bai\b|\[bot\])'
                    r'|generated with \[?claude|assisted by ai|\U0001F916')


def _git(cwd, *args):
    return subprocess.run(['git', *args], cwd=cwd, capture_output=True, text=True, check=True).stdout


def cmd_pre_commit(cwd):
    top = Path(_git(cwd, 'rev-parse', '--show-toplevel').strip())
    staged = [line for line in _git(cwd, 'diff', '--cached', '--name-only', '--diff-filter=ACMR').splitlines() if line]
    refused = runner_parse_errors(top, staged) + unpushed_gitlinks(top, cwd)
    for line in refused:
        print(f'refused: {line}', file=sys.stderr)
    return 1 if refused else 0


def runner_parse_errors(top, staged):
    """A staged workflow script that does not parse, wrapped as the async function body the harness runs it as: a bare
    backtick in a prompt string once shipped and every launch died before an agent ran, and `node --check` on the raw
    file fails on the top-level return a healthy script carries. Nothing is checked when node is absent."""
    scripts = [p for p in staged if p.startswith('scripts/workflows/') and p.endswith('.js')]
    if not scripts or shutil.which('node') is None:
        return []
    out = []
    for p in scripts:
        src = (top / p).read_text()
        wrapped = '(async()=>{' + re.sub(r'^export const meta', 'const meta', src, count=1, flags=re.M) + '})'
        run = subprocess.run(['node', '-e', 'new (require("vm").Script)(require("fs").readFileSync(0, "utf8"))'],
                             input=wrapped, capture_output=True, text=True)
        if run.returncode != 0:
            first = next((l for l in run.stderr.splitlines() if l.strip()), 'syntax error')
            out.append(f'{p} does not parse as a workflow script: {first.strip()}')
    return out


def _own_repo_env():
    """The environment minus every variable that ties git to the repository at hand, as `git rev-parse --local-env-vars`
    lists them: a hook in a linked worktree gets an absolute GIT_DIR, and a `git -C <submodule>` under it reads the
    parent's object store."""
    local = set(subprocess.run(['git', 'rev-parse', '--local-env-vars'], capture_output=True, text=True).stdout.split())
    local = local or {'GIT_DIR', 'GIT_INDEX_FILE', 'GIT_WORK_TREE', 'GIT_COMMON_DIR', 'GIT_OBJECT_DIRECTORY'}
    return {k: v for k, v in os.environ.items() if k not in local}


def unpushed_gitlinks(top, cwd):
    """A staged submodule pointer at a commit no remote branch of that submodule holds: a clone cannot resolve it and
    every later push of this repository is refused over it, so the submodule is pushed first."""
    out = []
    env = _own_repo_env()
    for line in _git(cwd, 'diff', '--cached', '--raw').splitlines():
        parts = line.split('\t')
        if len(parts) != 2 or not parts[0].startswith(':'):
            continue
        meta, path = parts[0].split(), parts[1]
        if len(meta) < 4 or meta[1] != '160000':
            continue
        sha = meta[3]
        sub = top / path
        if not (sub / '.git').exists():
            continue
        def held():
            r = subprocess.run(['git', '-C', str(sub), 'branch', '-r', '--contains', sha], capture_output=True, text=True,
                               env=env)
            return r.returncode == 0 and r.stdout.strip()
        if held():
            continue
        # A fresh worktree's submodule carries the remote-tracking refs of its clone, stale until fetched.
        # Bounded and non-interactive: the hook runs on every commit, network or not.
        quiet = {**env, 'GIT_TERMINAL_PROMPT': '0', 'GIT_SSH_COMMAND': 'ssh -o BatchMode=yes -o ConnectTimeout=10'}
        try:
            subprocess.run(['git', '-C', str(sub), 'fetch', '-q', 'origin'], capture_output=True, env=quiet,
                           stdin=subprocess.DEVNULL, timeout=20)
        except subprocess.TimeoutExpired:
            pass
        if not held():
            out.append(f'{path} points at {sha[:9]}, which no remote branch of that submodule holds: push the submodule '
                       'first, or fetch it where the push already landed')
    return out


def main(argv, cwd=None):
    if argv != ['pre-commit']:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        return cmd_pre_commit(cwd or os.getcwd())
    except Exception as e:  # a check that cannot decide says so and never blocks
        print(f'skill-gate: {e}', file=sys.stderr)
        return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
