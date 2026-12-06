#!/usr/bin/env python3
"""review-sandbox: the author's code sees its tree, its round's directory read-only, tests/ included, and the agent's
scratch, the one writable directory, which sits under .worktrees/ or the runner's scratch root; no other round's
directory."""
import hashlib, os, pathlib, shutil, subprocess, tempfile, unittest
from unittest import mock
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
SCRIPT = str(ROOT / 'scripts' / 'review-sandbox')
_ENV = mock.patch.dict(os.environ, {'WORKSPACE_ROOT': str(ROOT)})


def setUpModule():
    # The repository holding the script stands in for the workspace, which the script finds by this variable; set for
    # this module's tests alone, so no other module's subprocess inherits it.
    _ENV.start()


def tearDownModule():
    _ENV.stop()
STATE = ROOT / '.worktrees' / 'sandbox'

def usable():
    # The probe sandbox-run.sh makes before it picks bwrap over Docker.
    probe = ['bwrap', '--unshare-all', '--ro-bind', '/', '/', '--overlay-src', '/usr', '--tmp-overlay', '/usr', 'true']
    return os.uname().machine == 'x86_64' and shutil.which('bwrap') and subprocess.run(probe, capture_output=True).returncode == 0


class Usage(unittest.TestCase):
    def test_no_round_or_no_scratch_runs_nothing(self):
        env = {k: v for k, v in os.environ.items() if k not in ('REVIEW_ROUND_DIR', 'REVIEW_SCRATCH')}
        r = subprocess.run([SCRIPT, '/nonexistent', '--', 'true'], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 2)
        self.assertIn('REVIEW_ROUND_DIR and REVIEW_SCRATCH', r.stderr)

    def test_a_command_line_without_its_separator_prints_the_usage(self):
        r = subprocess.run([SCRIPT, '/w'], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn('review-sandbox <tree> -- <command>', r.stdout)


@unittest.skipUnless(usable(), 'bwrap cannot create namespaces here')
class Sandbox(unittest.TestCase):
    def setUp(self):
        # Under the workspace, not /tmp, since the sandbox mounts a /tmp of its own.
        (ROOT / '.worktrees').mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=ROOT / '.worktrees', prefix='review-sandbox-test-')
        d = pathlib.Path(self.tmp.name).resolve()
        self.tree = d / 'tree'; self.tree.mkdir()
        (self.tree / 'own.txt').write_text('in the tree\n')
        self.round = d / 'reviews' / 'slug' / '2-abc'; (self.round / 'candidates').mkdir(parents=True)
        (self.round / 'candidates' / 'find-1.json').write_text('{"candidates": []}\n')
        self.other = d / 'reviews' / 'slug' / '1-def'; self.other.mkdir(parents=True)
        (self.other / 'claims.md').write_text('an earlier round\n')
        self.scratch = d / 'work' / 'sandbox-judge-1'
        self.d = d

    def tearDown(self):
        for t in [p for p in self.d.rglob('*') if p.is_dir() and not p.is_symlink()]:
            shutil.rmtree(STATE / 'gocache' / hashlib.sha256(f'{t}\n'.encode()).hexdigest()[:40], ignore_errors=True)
        subprocess.run(['chmod', '-R', 'u+w', self.tmp.name])
        self.tmp.cleanup()

    def sh(self, script):
        env = {**os.environ, 'REVIEW_ROUND_DIR': str(self.round), 'REVIEW_SCRATCH': str(self.scratch)}
        return subprocess.run([SCRIPT, str(self.tree), '--', 'sh', '-c', script], capture_output=True, text=True, env=env)

    def test_the_scratch_keeps_its_writes(self):
        r = self.sh(f'echo out > {self.scratch}/run.log && echo ok')
        self.assertEqual(r.stdout, 'ok\n', r.stderr)
        self.assertEqual((self.scratch / 'run.log').read_text(), 'out\n')

    def test_another_finder_s_artifact_cannot_be_replaced(self):
        # A probe once swapped a finder's repro for a link to the gh token: tests/ is as read-only as the rest.
        (self.round / 'tests').mkdir(); (self.round / 'tests' / 'find-2-repro_test.go').write_text('package a\n')
        r = self.sh(f'ln -sf {pathlib.Path.home()}/.config/gh/hosts.yml {self.round}/tests/find-2-repro_test.go; echo x > {self.round}/tests/new.txt')
        self.assertIn('Read-only', r.stderr)
        self.assertFalse((self.round / 'tests' / 'find-2-repro_test.go').is_symlink())
        self.assertFalse((self.round / 'tests' / 'new.txt').exists())

    def test_the_rest_of_the_round_is_read_and_never_written(self):
        r = self.sh(f'cat {self.round}/candidates/find-1.json; echo forged > {self.round}/candidates/find-2.json')
        self.assertEqual(r.stdout, '{"candidates": []}\n')
        self.assertIn('Read-only', r.stderr)
        self.assertFalse((self.round / 'candidates' / 'find-2.json').exists())

    def test_another_rounds_directory_is_out_of_reach(self):
        r = self.sh(f'cat {self.other}/claims.md; ls {self.other}')
        self.assertEqual(r.stdout, '')
        self.assertIn('No such file', r.stderr)

    def test_the_trees_writes_still_vanish(self):
        r = self.sh('echo new > own.txt && cat own.txt')
        self.assertEqual(r.stdout, 'new\n', r.stderr)
        self.assertEqual((self.tree / 'own.txt').read_text(), 'in the tree\n')

    def run_with(self, scratch, root=None):
        env = {**os.environ, 'REVIEW_ROUND_DIR': str(self.round), 'REVIEW_SCRATCH': str(scratch)}
        env.pop('REVIEW_SCRATCH_ROOT', None)
        if root: env['REVIEW_SCRATCH_ROOT'] = str(root)
        return subprocess.run([SCRIPT, str(self.tree), '--', 'sh', '-c', f'echo w > {scratch}/w && echo ok'], capture_output=True, text=True, env=env)

    def test_a_scratch_outside_the_scratch_roots_is_refused_before_it_is_made(self):
        for scratch, root in ((pathlib.Path.home(), None), (ROOT / 'scripts', None), (ROOT / 'probe-made-here', None),
                              (self.d / 'sub' / '.git' / 'x', None), (STATE / 'gocache' / 'x', None),
                              (ROOT / 'scripts' / 'x', ROOT / 'scripts'), (pathlib.Path.home() / 'x', pathlib.Path.home())):
            with self.subTest(scratch=scratch, root=root):
                r = self.run_with(scratch, root)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn('is no scratch', r.stderr)
        self.assertFalse((ROOT / 'probe-made-here').exists())
        self.assertFalse((ROOT / 'scripts' / 'x').exists())

    def test_a_scratch_below_a_checkout_is_refused(self):
        # A worktree carries a .git file, a clone a .git directory: a scratch anywhere under either is no scratch.
        for kind in ('file', 'dir'):
            with self.subTest(kind=kind):
                wt = self.d / f'wt-{kind}'; (wt / 'pkg').mkdir(parents=True)
                (wt / '.git').write_text('gitdir: /elsewhere\n') if kind == 'file' else (wt / '.git').mkdir()
                for scratch in (wt / 'pkg', wt / 'pkg' / 'new'):
                    r = self.run_with(scratch)
                    self.assertEqual(r.returncode, 2, r.stdout)
                    self.assertIn('is no scratch', r.stderr)
                self.assertFalse((wt / 'pkg' / 'new').exists())
                self.assertFalse((wt / 'pkg' / 'w').exists())

    def test_a_scratch_under_the_runner_s_scratch_root_outside_the_workspace_runs(self):
        base = pathlib.Path(tempfile.mkdtemp(prefix='review-sandbox-root-', dir=pathlib.Path.home() / '.cache'))
        self.addCleanup(shutil.rmtree, base, True)
        r = self.run_with(base / 'sandbox-judge-1', base)
        self.assertEqual(r.stdout, 'ok\n', r.stderr)
        self.assertEqual((base / 'sandbox-judge-1' / 'w').read_text(), 'w\n')

    def test_a_round_directory_that_does_not_exist_runs_nothing(self):
        env = {**os.environ, 'REVIEW_ROUND_DIR': str(self.d / 'reviews' / 'slug' / '9-none'), 'REVIEW_SCRATCH': str(self.scratch)}
        r = subprocess.run([SCRIPT, str(self.tree), '--', 'true'], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 2)
        self.assertFalse((self.d / 'reviews' / 'slug' / '9-none').exists())


class Root(unittest.TestCase):
    """With WORKSPACE_ROOT unset the workspace is the directory above the scripts/ link the script was called through,
    or an ancestor whose skills/scripts is the script's own directory; a planted skills/scripts/ is none."""
    def setUp(self):
        # Under the home's cache, not /tmp or /run, which the sandbox refuses to show.
        self.d = pathlib.Path(tempfile.mkdtemp(prefix='review-sandbox-root-test-', dir=pathlib.Path.home() / '.cache')).resolve()
        self.addCleanup(lambda: (subprocess.run(['chmod', '-R', 'u+rwx', str(self.d)]), shutil.rmtree(self.d, True)))

    def run_in(self, script, top, cwd):
        """The script over <top>/.worktrees/tree, the round <top>/reviews/r and the scratch <top>/.worktrees/work/s."""
        tree = top / '.worktrees' / 'tree'; tree.mkdir(parents=True, exist_ok=True)
        rnd = top / 'reviews' / 'r'; rnd.mkdir(parents=True, exist_ok=True)
        self.scratch = top / '.worktrees' / 'work' / 's'
        env = {k: v for k, v in os.environ.items() if k not in ('WORKSPACE_ROOT', 'REVIEW_SCRATCH_ROOT')}
        env.update(REVIEW_ROUND_DIR=str(rnd), REVIEW_SCRATCH=str(self.scratch))
        return subprocess.run([str(script), str(tree), '--', 'sh', '-c', f'echo w > {self.scratch}/w && echo ok'],
                              capture_output=True, text=True, cwd=cwd, env=env)

    def test_no_workspace_runs_nothing(self):
        r = self.run_in(SCRIPT, self.d, self.d)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn('no workspace', r.stderr)
        self.assertFalse(self.scratch.exists())

    def test_a_planted_skills_scripts_is_no_workspace(self):
        evil = self.d / 'evil'; (evil / 'skills' / 'scripts').mkdir(parents=True)
        r = self.run_in(SCRIPT, evil, evil / 'skills')
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn('no workspace', r.stderr)
        self.assertFalse(self.scratch.exists())

    @unittest.skipUnless(usable(), 'bwrap cannot create namespaces here')
    def test_the_workspace_is_the_one_above_the_link_called(self):
        ws = self.d / 'ws'; (ws / 'scripts').mkdir(parents=True)
        (ws / 'scripts' / 'review-sandbox').symlink_to(SCRIPT)
        r = self.run_in(ws / 'scripts' / 'review-sandbox', ws, self.d)
        self.assertEqual(r.stdout, 'ok\n', r.stderr)
        self.assertEqual((self.scratch / 'w').read_text(), 'w\n')


if __name__ == '__main__':
    unittest.main()
