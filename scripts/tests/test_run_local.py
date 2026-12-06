#!/usr/bin/env python3
"""run-local.mjs: the run's result lands in the round directory, where round status reads its stop reason."""
import json, os, pathlib, shutil, subprocess, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
RUN_LOCAL = ROOT / 'scripts' / 'workflows' / 'run-local.mjs'


class RunLocal(unittest.TestCase):
    def setUp(self):
        self.d = pathlib.Path(tempfile.mkdtemp(prefix='run-local-test-')).resolve()
        self.addCleanup(shutil.rmtree, self.d, True)
        (self.d / 'ws').mkdir(); (self.d / 'ws' / 'opencode.json').write_text('{}\n')
        self.round = self.d / 'round'
        (self.d / 'args.json').write_text(json.dumps({'round_dir': str(self.round), 'scratch': str(self.d / 's'), 'head_worktree': str(self.d)}))

    def run_with(self, body):
        (self.d / 'runner.js').write_text(body)
        return subprocess.run(['node', str(RUN_LOCAL), str(self.d / 'args.json'), '--model', 'claude-x', '--runner', str(self.d / 'runner.js')],
                              capture_output=True, text=True, cwd=self.d, env={**os.environ, 'WORKSPACE_ROOT': str(self.d / 'ws')})

    def test_the_result_and_a_runner_s_failure_are_written_as_result_json(self):
        r = self.run_with("return { stopped: 'disk under 1024 MB: disk: 200 MB free' }")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads((self.round / 'result.json').read_text()), {'stopped': 'disk under 1024 MB: disk: 200 MB free'})
        r = self.run_with("throw new Error('boom')")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(json.loads((self.round / 'result.json').read_text()), {'stopped': 'runner stopped: boom'})


if __name__ == '__main__':
    unittest.main()
