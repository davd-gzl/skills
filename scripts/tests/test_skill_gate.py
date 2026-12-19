# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
#
# Behaviour of scripts/skill-gate.py: the pre-commit refusals.
#
#   python3 -m unittest discover -s skills/scripts/tests

import importlib.util
import io
import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / 'skill-gate.py'
spec = importlib.util.spec_from_file_location('skill_gate', SCRIPT)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)

SKILLS = ['review', 'review-comment', 'writing-style', 'shortcuts', 'short-form', 'issue',
          'pr-body', 'change', 'authoring', 'git']


class GateCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        (self.root / 'skills').mkdir()
        for name in SKILLS:
            (self.root / 'skills' / f'{name}.md').write_text(f'# {name}\n')
        (self.root / 'projects' / 'meet').mkdir(parents=True)
        (self.root / 'projects' / 'meet' / 'AGENTS.md').write_text('# meet\n')
        (self.root / 'projects' / 'bare').mkdir(parents=True)
        (self.root / 'workspace.md').write_text('# workspace\n')
        os.environ['SKILL_GATE_ROOT'] = str(self.root)
        os.environ['CLAUDE_CODE_SESSION_ID'] = 'session-a'

    def tearDown(self):
        os.environ.pop('SKILL_GATE_ROOT', None)
        os.environ.pop('CLAUDE_CODE_SESSION_ID', None)
        self.tmp.cleanup()


class PreCommitRefusals(GateCase):
    def _repo(self):
        repo = self.root
        subprocess.run(['git', 'init', '-q', str(repo)], check=True)
        return repo

    def test_a_workflow_script_with_a_bare_backtick_is_refused(self):
        if shutil.which('node') is None:
            self.skipTest('node absent')
        repo = self._repo()
        script = repo / 'scripts/workflows/x.js'
        script.parent.mkdir(parents=True)
        script.write_text('export const meta = { name: "x" }\nconst p = `a ` b`\nreturn p\n')
        subprocess.run(['git', '-C', str(repo), 'add', 'scripts/workflows/x.js'], check=True)
        err = io.StringIO()
        with redirect_stderr(err):
            rc = gate.main(['pre-commit'], cwd=str(repo))
        self.assertEqual(rc, 1)
        self.assertIn('scripts/workflows/x.js does not parse as a workflow script', err.getvalue())
        script.write_text('export const meta = { name: "x" }\nconst p = `a \\` b`\nreturn p\n')
        subprocess.run(['git', '-C', str(repo), 'add', 'scripts/workflows/x.js'], check=True)
        with redirect_stderr(io.StringIO()):
            self.assertEqual(gate.main(['pre-commit'], cwd=str(repo)), 0, 'a top-level return parses once wrapped')

    def test_a_gitlink_no_remote_holds_is_refused(self):
        repo = self._repo()
        sub = repo / 'sub'
        subprocess.run(['git', 'init', '-q', str(sub)], check=True)
        (sub / 'f').write_text('x')
        env = {**os.environ, 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@x', 'GIT_COMMITTER_NAME': 't', 'GIT_COMMITTER_EMAIL': 't@x'}
        subprocess.run(['git', '-C', str(sub), 'add', 'f'], check=True)
        subprocess.run(['git', '-C', str(sub), 'commit', '-qm', 'one'], check=True, env=env)
        sha = subprocess.run(['git', '-C', str(sub), 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
        subprocess.run(['git', '-C', str(repo), 'update-index', '--add', '--cacheinfo', f'160000,{sha},sub'], check=True)
        err = io.StringIO()
        with redirect_stderr(err):
            rc = gate.main(['pre-commit'], cwd=str(repo))
        self.assertEqual(rc, 1)
        self.assertIn('sub points at', err.getvalue())
        self.assertIn('push the submodule first', err.getvalue())
        subprocess.run(['git', '-C', str(sub), 'update-ref', 'refs/remotes/origin/main', sha], check=True)
        with redirect_stderr(io.StringIO()):
            self.assertEqual(gate.main(['pre-commit'], cwd=str(repo)), 0, 'held by a remote branch, the pointer passes')

    def test_a_gitlink_the_remote_holds_passes_once_stale_refs_are_fetched(self):
        repo = self._repo()
        env = {**os.environ, 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@x', 'GIT_COMMITTER_NAME': 't', 'GIT_COMMITTER_EMAIL': 't@x'}
        origin = self.root / 'origin'
        subprocess.run(['git', 'init', '-q', '-b', 'main', str(origin)], check=True)
        subprocess.run(['git', '-C', str(origin), 'commit', '-q', '--allow-empty', '-m', 'one'], check=True, env=env)
        sub = repo / 'sub'
        subprocess.run(['git', 'clone', '-q', str(origin), str(sub)], check=True)
        # the remote moves after the clone: the submodule's refs do not know the new commit yet
        subprocess.run(['git', '-C', str(origin), 'commit', '-q', '--allow-empty', '-m', 'two'], check=True, env=env)
        sha = subprocess.run(['git', '-C', str(origin), 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
        subprocess.run(['git', '-C', str(repo), 'update-index', '--add', '--cacheinfo', f'160000,{sha},sub'], check=True)
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(gate.main(['pre-commit'], cwd=str(repo)), 0, err.getvalue())

    def test_a_held_gitlink_passes_from_a_linked_worktree(self):
        repo = self._repo()
        env = {**os.environ, 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@x', 'GIT_COMMITTER_NAME': 't', 'GIT_COMMITTER_EMAIL': 't@x'}
        subprocess.run(['git', '-C', str(repo), 'commit', '-q', '-n', '--allow-empty', '-m', 'base'], check=True, env=env)
        wt = self.root / 'wt'
        subprocess.run(['git', '-C', str(repo), 'worktree', 'add', '-q', '--detach', str(wt)], check=True)
        sub = wt / 'sub'
        subprocess.run(['git', 'init', '-q', str(sub)], check=True)
        subprocess.run(['git', '-C', str(sub), 'commit', '-q', '--allow-empty', '-m', 'one'], check=True, env=env)
        sha = subprocess.run(['git', '-C', str(sub), 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
        subprocess.run(['git', '-C', str(sub), 'update-ref', 'refs/remotes/origin/main', sha], check=True)
        subprocess.run(['git', '-C', str(wt), 'update-index', '--add', '--cacheinfo', f'160000,{sha},sub'], check=True)
        # What git hands a pre-commit hook in a linked worktree: an absolute GIT_DIR and index.
        hook_env = {'GIT_DIR': str(repo / '.git' / 'worktrees' / 'wt'),
                    'GIT_INDEX_FILE': str(repo / '.git' / 'worktrees' / 'wt' / 'index')}
        err = io.StringIO()
        with mock.patch.dict(os.environ, hook_env), redirect_stderr(err):
            rc = gate.main(['pre-commit'], cwd=str(wt))
        self.assertEqual(rc, 0, err.getvalue())


if __name__ == '__main__':
    unittest.main()
