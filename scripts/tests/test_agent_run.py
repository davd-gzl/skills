#!/usr/bin/env python3
"""agent-run: a bad agent, a too wide directory or a brief listing what not to report stops before the sandbox; a run
keeps its streamed transcript beside the session's subagents and in the metrics."""
import json, os, pathlib, shutil, subprocess, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
SCRIPT = ROOT / 'scripts' / 'agent-run.sh'


class AgentRun(unittest.TestCase):
    def setUp(self):
        self.d = pathlib.Path(tempfile.mkdtemp(prefix='agent-run-test-')).resolve()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.home = self.d / 'home'; (self.home / '.config').mkdir(parents=True)
        self.ws = self.home / 'proj' / 'ws'; (self.ws / '.claude' / 'agents').mkdir(parents=True)
        (self.ws / '.claude' / 'agents' / 'reader.md').write_text(
            '---\nname: reader\ndescription: Reads.\ntools: Read, Bash\n---\nYou read.\n')
        # A claude that records it ran, so a refusal before the sandbox shows as no record.
        self.bin = self.d / 'bin'; self.bin.mkdir()
        (self.bin / 'claude').write_text(f'#!/bin/sh\ntouch {self.d}/ran\n'); (self.bin / 'claude').chmod(0o755)

    def run_(self, *args, prompt='Review the diff.'):
        env = {**os.environ, 'WORKSPACE_ROOT': str(self.ws), 'HOME': str(self.home),
               'PATH': f'{self.bin}:{os.environ["PATH"]}'}
        return subprocess.run([str(SCRIPT), *args], input=prompt, capture_output=True, text=True, cwd=self.d, env=env)

    def test_bad_arguments_exit_2(self):
        for args in (('missing', '--model', 'm'), ('../x', '--model', 'm'), ('reader', 'm', 'x'),
                     ('reader', '--model', 'm', '--effort'),
                     ('reader', '--model', 'm', '--rw', str(self.d / 'none'))):
            r = self.run_(*args)
            self.assertEqual(r.returncode, 2, args)
        self.assertFalse((self.d / 'ran').exists())

    def test_the_home_a_home_dot_directory_one_outside_the_home_and_one_above_the_workspace_are_refused(self):
        for d in (self.home, self.home / '.config', self.d, self.home / 'proj'):
            r = self.run_('reader', '--model', 'm', '--rw', str(d))
            self.assertEqual(r.returncode, 2, d)
            self.assertIn('--rw', r.stderr)
        self.assertFalse((self.d / 'ran').exists())

    def test_the_streamed_transcript_lands_beside_the_session_and_in_the_metrics(self):
        # The launcher beside a stub sandbox streaming what claude -p --output-format stream-json prints, a stray
        # line among it.
        scripts = self.d / 'scripts'; scripts.mkdir()
        for n in ('agent-run.sh', 'workspace-root', 'brief-gate.py'):
            shutil.copy(ROOT / 'scripts' / n, scripts / n)
        stream = [{'type': 'system', 'subtype': 'init'},
                  {'type': 'assistant', 'message': {'id': 'm1', 'model': 'x', 'usage': {'output_tokens': 7}}},
                  'not json',
                  {'type': 'result', 'result': 'done', 'session_id': 'inner', 'total_cost_usd': 0, 'usage': {},
                   'is_error': False}]
        (scripts / 'agent-sandbox.sh').write_text('#!/bin/sh\ncat <<\'EOF\'\n' + '\n'.join(
            s if isinstance(s, str) else json.dumps(s) for s in stream) + '\nEOF\n')
        (scripts / 'agent-sandbox.sh').chmod(0o755)
        (self.ws / 'scripts').mkdir()
        (self.ws / 'scripts' / 'agent-metrics.py').write_text(f'#!/bin/sh\necho "$@" > {self.d}/metrics\n')
        (self.ws / 'scripts' / 'agent-metrics.py').chmod(0o755)
        session = self.home / '.claude' / 'projects' / 'p'; session.mkdir(parents=True); (session / 'sid.jsonl').write_text('')
        env = {**os.environ, 'WORKSPACE_ROOT': str(self.ws), 'HOME': str(self.home), 'CLAUDE_CODE_SESSION_ID': 'sid',
               'PATH': f'{self.bin}:{os.environ["PATH"]}'}
        r = subprocess.run([str(scripts / 'agent-run.sh'), 'reader', '--model', 'm'], input='Read.',
                           capture_output=True, text=True, cwd=self.d, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('done', r.stdout)
        saved = session / 'sid' / 'subagents' / 'agent-run-inner.jsonl'
        lines = [json.loads(l) for l in saved.read_text().splitlines()]
        self.assertEqual([l['type'] for l in lines], ['user', 'assistant', 'system'])
        self.assertEqual(lines[0]['message']['content'], 'Read.')
        self.assertTrue(lines[0]['timestamp'] <= lines[-1]['timestamp'])
        self.assertEqual((self.d / 'metrics').read_text().split(), ['add', str(saved)])

    def test_a_brief_listing_what_not_to_report_never_reaches_the_agent(self):
        r = self.run_('reader', '--model', 'm', prompt='Known and accepted, do not re-report: the doc.')
        self.assertEqual(r.returncode, 2)
        self.assertIn('brief-gate', r.stderr)
        self.assertFalse((self.d / 'ran').exists())


if __name__ == '__main__':
    unittest.main()
