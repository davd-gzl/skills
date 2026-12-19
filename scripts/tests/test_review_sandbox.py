"""Review chooses the round input and a scratch output before invoking the host launcher."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts' / 'review-sandbox'


class ReviewSandbox(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix='review-sandbox-')
        self.addCleanup(directory.cleanup)
        self.workspace = Path(directory.name)
        self.tree = self.workspace / 'head'
        self.round = self.workspace / 'reviews' / 'round'
        self.scratch = self.workspace / '.worktrees' / 'agent scratch'
        self.tree.mkdir()
        self.round.mkdir(parents=True)
        launcher = self.workspace / 'fake-agent-os'
        launcher.write_text(
            '#!/usr/bin/env python3\n'
            'import json, os, sys\n'
            'paths = {k: os.getenv(k) for k in '
            '("WORKSPACE_ROOT", "SANDBOX_RO", "SANDBOX_RW", "SANDBOX_SCRATCH_ROOT")}\n'
            'print(json.dumps({"argv": sys.argv[1:], "paths": paths}))\n'
        )
        launcher.chmod(0o755)
        self.env = {
            **os.environ, 'WORKSPACE_ROOT': str(self.workspace), 'AGENT_OS_BIN': str(launcher),
            'REVIEW_ROUND_DIR': str(self.round), 'REVIEW_SCRATCH': str(self.scratch),
        }
        self.env.pop('REVIEW_SCRATCH_ROOT', None)

    def launch(self, **overrides):
        return subprocess.run(
            [str(SCRIPT), str(self.tree), '--', 'tool', 'a b'], env={**self.env, **overrides},
            cwd=self.workspace, capture_output=True, text=True, check=False,
        )

    def test_launch_forwards_round_and_agent_scoped_scratch(self):
        result = self.launch()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.scratch.is_dir())
        self.assertEqual(json.loads(result.stdout), {
            'argv': ['exec', str(self.tree), '--', 'tool', 'a b'],
            'paths': {
                'WORKSPACE_ROOT': str(self.workspace), 'SANDBOX_RO': str(self.round),
                'SANDBOX_RW': str(self.scratch), 'SANDBOX_SCRATCH_ROOT': '',
            },
        })

    def test_explicit_external_scratch_root_is_forwarded(self):
        with tempfile.TemporaryDirectory(prefix='review-external-') as directory:
            scratch = Path(directory) / 'judge'
            result = self.launch(REVIEW_SCRATCH_ROOT=directory, REVIEW_SCRATCH=str(scratch))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)['paths']['SANDBOX_SCRATCH_ROOT'], directory)
            self.assertTrue(scratch.is_dir())

    def test_missing_round_or_scratch_stops_before_the_launcher(self):
        for overrides in ({'REVIEW_ROUND_DIR': ''}, {'REVIEW_SCRATCH': ''},
                          {'REVIEW_ROUND_DIR': str(self.round / 'missing')}):
            with self.subTest(overrides=overrides):
                result = self.launch(**overrides)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertFalse(result.stdout)
                self.assertFalse(self.scratch.exists())

    def test_unsafe_scratch_is_refused_before_it_is_made(self):
        checkout = self.workspace / '.worktrees' / 'other checkout'
        checkout.mkdir(parents=True)
        (checkout / '.git').write_text('gitdir: /elsewhere\n')
        for scratch in (self.workspace / 'outside', checkout / 'judge',
                        checkout / '.git' / 'judge', self.workspace / '.worktrees' / 'sandbox' / 'judge'):
            with self.subTest(scratch=scratch):
                result = self.launch(REVIEW_SCRATCH=str(scratch))
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn('is no scratch', result.stderr)
                self.assertFalse(result.stdout)
                self.assertFalse(scratch.exists())

    def test_no_workspace_stops_before_the_launcher(self):
        # A checkout under review can create its own skills/scripts lookalike.
        (self.workspace / 'skills' / 'scripts').mkdir(parents=True)
        # GIT_DIR naming no repository: this checkout as a clone no workspace mounts, as CI has it, never a submodule's worktree.
        result = self.launch(WORKSPACE_ROOT='', GIT_DIR=str(self.workspace / 'none'))
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn('no workspace', result.stderr)
        self.assertFalse(result.stdout)


if __name__ == '__main__':
    unittest.main()
