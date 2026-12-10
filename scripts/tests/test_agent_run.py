#!/usr/bin/env python3
"""agent-run: a bad agent, a bad or too wide directory, or a brief listing what not to report stops before the sandbox."""
import os, pathlib, shutil, subprocess, tempfile, unittest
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

    def test_a_brief_listing_what_not_to_report_never_reaches_the_agent(self):
        r = self.run_('reader', '--model', 'm', prompt='Known and accepted, do not re-report: the doc.')
        self.assertEqual(r.returncode, 2)
        self.assertIn('brief-gate', r.stderr)
        self.assertFalse((self.d / 'ran').exists())


if __name__ == '__main__':
    unittest.main()
