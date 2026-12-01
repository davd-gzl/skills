#!/usr/bin/env python3
# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
"""scripts/init.py in a scratch workspace mounting a copy of this repository as skills/: it writes both configs from
their examples and never over one already there, points both repositories at the hooks, lists every piece the README
names that is missing, and a second run changes nothing."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def run(*args, cwd):
    return subprocess.run(list(args), cwd=cwd, capture_output=True, text=True)


class Init(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.ws)
        skills = self.ws / 'skills'
        (skills / 'scripts').mkdir(parents=True)
        for f in ('README.md', 'models.example.json', 'workspace.example.json', 'scripts/init.py'):
            shutil.copy(ROOT / f, skills / f)
        shutil.copytree(ROOT / 'scripts' / 'git-hooks', skills / 'scripts' / 'git-hooks')
        run('git', 'init', '-q', cwd=skills)
        run('git', 'init', '-q', cwd=self.ws)
        self.init = [str(skills / 'scripts' / 'init.py')]

    def test_a_first_run_sets_up_and_lists_what_is_missing(self):
        r = run(*self.init, cwd=self.ws)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual((self.ws / 'models.json').read_text(), (ROOT / 'models.example.json').read_text())
        self.assertTrue((self.ws / 'workspace.json').exists())
        self.assertEqual(run('git', 'config', 'core.hooksPath', cwd=self.ws).stdout.strip(), 'skills/scripts/git-hooks')
        self.assertEqual(run('git', 'config', 'core.hooksPath', cwd=self.ws / 'skills').stdout.strip(), 'scripts/git-hooks')
        for piece in ('AGENTS.md', '.claude/settings.json', 'scripts/commit', 'scripts/workflows/run-local.mjs', 'scripts/prose-check.py'):
            self.assertIn(f'  {piece} ', r.stdout)
        self.assertNotIn('models.json ', r.stdout.split('missing')[1])

    def test_a_config_already_there_is_kept_and_a_second_run_changes_nothing(self):
        (self.ws / 'models.json').write_text('{"mine": true}\n')
        run(*self.init, cwd=self.ws)
        again = run(*self.init, cwd=self.ws)
        self.assertEqual((self.ws / 'models.json').read_text(), '{"mine": true}\n')
        self.assertNotIn('wrote', again.stdout)
        self.assertNotIn('point at', again.stdout)

    def test_a_hooks_path_set_before_is_kept_and_named(self):
        run('git', 'config', 'core.hooksPath', 'scripts/git-hooks', cwd=self.ws)
        r = run(*self.init, cwd=self.ws)
        self.assertEqual(run('git', 'config', 'core.hooksPath', cwd=self.ws).stdout.strip(), 'scripts/git-hooks')
        self.assertIn('stay at scripts/git-hooks', r.stdout)

    def test_outside_a_workspace_it_refuses_and_writes_nothing(self):
        elsewhere = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, elsewhere)
        r = run(*self.init, cwd=elsewhere)
        self.assertEqual((r.returncode, list(elsewhere.iterdir())), (2, []))


if __name__ == '__main__':
    unittest.main()
