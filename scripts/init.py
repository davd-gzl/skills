#!/usr/bin/env python3
# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
"""Set up a workspace for these skills, then list what it still lacks.

    skills/scripts/init.py      run from the workspace root, a git repository mounting this one as skills/

It copies workspace.example.json and models.example.json to the root where no workspace.json or models.json is
there yet, never overwriting one; points the workspace and skills/ at the git hooks where no hooks path is set,
naming one set elsewhere rather than replacing it; and prints every piece the
README's *What the workspace provides* names that the workspace lacks, with what it is for. Run it again after
adding pieces: it changes nothing already set up, and exits 0 once nothing is missing, 1 while something is.
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

SKILLS = Path(__file__).resolve().parent.parent
SECTION = '## What the workspace provides'


def rows(readme):
    """(path, what it is for) for each piece and script the README's section names, templated paths left out."""
    start = readme.index(SECTION)
    out, scripts = [], False
    for line in readme[start:readme.index('\n## ', start + 1)].splitlines():
        if not line.startswith('| ') or line.startswith('| ---'):
            continue
        cells = [c.strip() for c in line.strip('|').split('|')]
        if cells[0] in ('Piece', 'Script'):
            scripts = cells[0] == 'Script'
            continue
        what = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', cells[1]).replace('`', '')
        for name in re.findall(r'`([^`]+)`', cells[0]):
            if '<' not in name and not name.endswith('.example.json'):
                out.append(('scripts/' + name if scripts else name, what))
    return out


def git(*args):
    return subprocess.run(['git', *args], capture_output=True, text=True)


def main():
    ws = Path.cwd()
    if (ws / 'skills').resolve() != SKILLS or git('-C', str(ws), 'rev-parse', '--show-toplevel').returncode:
        print('init: run from the root of a git repository that mounts this one as skills/:\n'
              '  git init && git submodule add <this repository> skills && skills/scripts/init.py', file=sys.stderr)
        return 2
    for name in ('workspace', 'models'):
        if not (ws / f'{name}.json').exists():
            shutil.copyfile(SKILLS / f'{name}.example.json', ws / f'{name}.json')
            print(f'init: wrote {name}.json from skills/{name}.example.json; set its values, its _doc says what each is')
    for repo, path in ((ws, 'skills/scripts/git-hooks'), (SKILLS, 'scripts/git-hooks')):
        which = 'skills/' if repo == SKILLS else 'the workspace'
        now = git('-C', str(repo), 'config', 'core.hooksPath').stdout.strip()
        if not now:
            git('-C', str(repo), 'config', 'core.hooksPath', path)
            print(f'init: git hooks of {which} point at {path}')
        elif now != path:
            # A workspace with hooks of its own keeps them; they should call these, as the README's git hooks say.
            print(f'init: git hooks of {which} stay at {now}, set before; these skills ship theirs at {path}')
    missing = [(p, what) for p, what in rows((SKILLS / 'README.md').read_text(encoding='utf-8')) if not (ws / p).exists()]
    if not (SKILLS / 'tools' / 'target' / 'release' / 'rules').exists():
        missing.append(('skills/tools/target/release/', 'the lint and round tools: cargo build --release --manifest-path skills/tools/Cargo.toml'))
    if not missing:
        print('init: nothing missing')
        return 0
    print(f'init: {len(missing)} missing, each described in skills/README.md under *What the workspace provides*:')
    width = max(len(p) for p, _ in missing)
    for p, what in missing:
        print(f'  {p.ljust(width)}  {what}')
    return 1


if __name__ == '__main__':
    sys.exit(main())
