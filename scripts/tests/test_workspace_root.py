#!/usr/bin/env python3
"""workspace-root: the workspace every script finds the same way, and never one a tree under review plants."""
import os, pathlib, shutil, subprocess, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
SCRIPT = ROOT / 'scripts' / 'workspace-root'


class WorkspaceRoot(unittest.TestCase):
    def setUp(self):
        self.d = pathlib.Path(tempfile.mkdtemp(prefix='workspace-root-test-')).resolve()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.ws = self.d / 'ws'; (self.ws / 'scripts' / 'workflows').mkdir(parents=True)

    def root(self, called, cwd=None, **env):
        base = {k: v for k, v in os.environ.items() if k != 'WORKSPACE_ROOT'}
        r = subprocess.run([str(SCRIPT), str(called)], capture_output=True, text=True, cwd=cwd or self.d, env={**base, **env})
        return r.returncode, r.stdout.strip()

    def test_workspace_root_wins_and_one_naming_no_directory_stops(self):
        link = self.d / 'link'; link.symlink_to(self.ws)
        self.assertEqual(self.root(SCRIPT, WORKSPACE_ROOT=str(link)), (0, str(self.ws)))
        self.assertEqual(self.root(SCRIPT, WORKSPACE_ROOT=str(self.d / 'missing'))[0], 2)

    def test_the_directory_above_the_scripts_link_called_through(self):
        for called in (self.ws / 'scripts' / 'x', self.ws / 'scripts' / 'workflows' / 'x'):
            called.symlink_to(SCRIPT)
            self.assertEqual(self.root(called), (0, str(self.ws)), called)
        # A scripts/ that is itself a link counts as a path through one.
        other = self.d / 'other'; other.mkdir(); (other / 'scripts').symlink_to(ROOT / 'scripts')
        self.assertEqual(self.root(other / 'scripts' / 'workspace-root'), (0, str(other)))

    def test_an_ancestor_mounting_this_skills_checkout_and_never_a_planted_skills_scripts(self):
        (self.ws / 'skills').symlink_to(ROOT); sub = self.ws / 'sub'; sub.mkdir()
        self.assertEqual(self.root(SCRIPT, cwd=sub), (0, str(self.ws)))
        # Called as skills/scripts/<name> through the linked skills/: the skills checkout is no workspace.
        self.assertEqual(self.root(self.ws / 'skills' / 'scripts' / 'workspace-root', cwd=sub), (0, str(self.ws)))
        self.assertEqual(self.root(self.ws / 'skills' / 'scripts' / 'workspace-root'), (1, ''))
        evil = self.d / 'evil'; (evil / 'skills' / 'scripts').mkdir(parents=True)
        self.assertEqual(self.root(SCRIPT, cwd=evil), (1, ''))
        # A plain file in a scripts/ directory, called through no link, is no workspace's either.
        (evil / 'scripts').mkdir(); shutil.copy(SCRIPT, evil / 'scripts' / 'x')
        self.assertEqual(self.root(evil / 'scripts' / 'x', cwd=evil), (1, ''))


if __name__ == '__main__':
    unittest.main()
