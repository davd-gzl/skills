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
        # Outside the workspace, what is found is whatever mounts this checkout for real, where one does: never the
        # checkout itself, the directory linking to it, or a planted tree.
        evil = self.d / 'evil'; (evil / 'skills' / 'scripts').mkdir(parents=True)
        (evil / 'scripts').mkdir(); shutil.copy(SCRIPT, evil / 'scripts' / 'x')
        for called, cwd in ((self.ws / 'skills' / 'scripts' / 'workspace-root', None), (SCRIPT, evil), (evil / 'scripts' / 'x', evil)):
            self.assertNotIn(self.root(called, cwd=cwd)[1], (str(ROOT), str(self.ws), str(evil)), called)

    def test_a_worktree_of_the_mounted_skills_checkout_finds_the_workspace_mounting_it(self):
        git = lambda *a: subprocess.run(['git', *a], check=True, capture_output=True)
        skills = self.ws / 'skills'; (skills / 'scripts').mkdir(parents=True)
        shutil.copy(SCRIPT, skills / 'scripts' / 'workspace-root')
        git('-C', str(skills), 'init', '-q')
        git('-C', str(skills), '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-qm', 'x', '--allow-empty')
        tree = skills / '.worktrees' / 'fix'
        git('-C', str(skills), 'worktree', 'add', '-q', str(tree))
        (tree / 'scripts').mkdir(); shutil.copy(SCRIPT, tree / 'scripts' / 'workspace-root')
        called = tree / 'scripts' / 'workspace-root'
        r = subprocess.run([str(called), str(called)], capture_output=True, text=True, cwd=tree,
                           env={k: v for k, v in os.environ.items() if k != 'WORKSPACE_ROOT'})
        self.assertEqual((r.returncode, r.stdout.strip()), (0, str(self.ws)))
        # The same from a worktree outside the workspace, the scratch layout of skills/git.md, run from inside it, and
        # from a tree that plants a skills/scripts and a skills/.git naming that worktree's git directory.
        far = self.d / 'scratch' / 'skills-fix'
        git('-C', str(skills), 'worktree', 'add', '-q', '-b', 'far', str(far))
        (far / 'scripts').mkdir(); shutil.copy(SCRIPT, far / 'scripts' / 'workspace-root')
        called = far / 'scripts' / 'workspace-root'
        evil = self.d / 'evil'; (evil / 'skills' / 'scripts').mkdir(parents=True)
        (evil / 'skills' / '.git').write_text(f'gitdir: {skills}/.git/worktrees/skills-fix\n')
        for cwd in (far, evil, evil / 'skills' / 'scripts'):
            r = subprocess.run([str(called), str(called)], capture_output=True, text=True, cwd=cwd,
                               env={k: v for k, v in os.environ.items() if k != 'WORKSPACE_ROOT'})
            self.assertEqual((r.returncode, r.stdout.strip()), (0, str(self.ws)), cwd)
        # A clone named skills/ with no scripts/ beside it, as CI checks one out, or a clone of another name with one
        # beside it, is mounted by no workspace.
        for top, name in (('ci', 'skills'), ('lz', 'loose')):
            clone = self.d / top / name
            git('clone', '-q', str(skills), str(clone))
            (clone / 'scripts').mkdir(exist_ok=True)
            if top == 'lz':
                (self.d / top / 'scripts').mkdir()
            tree = self.d / top / 'fix'
            git('-C', str(clone), 'worktree', 'add', '-q', '-b', 'x', str(tree))
            (tree / 'scripts').mkdir(exist_ok=True); shutil.copy(SCRIPT, tree / 'scripts' / 'workspace-root')
            called = tree / 'scripts' / 'workspace-root'
            r = subprocess.run([str(called), str(called)], capture_output=True, text=True, cwd=self.d,
                               env={k: v for k, v in os.environ.items() if k != 'WORKSPACE_ROOT'})
            self.assertEqual((r.returncode, r.stdout.strip()), (1, ''), top)

    def test_a_worktree_of_a_skills_submodule_finds_the_workspace_from_anywhere(self):
        git = lambda *a: subprocess.run(['git', '-c', 'protocol.file.allow=always', '-c', 'user.name=t', '-c', 'user.email=t@t', *a],
                                        check=True, capture_output=True)
        src = self.d / 'src'; (src / 'scripts').mkdir(parents=True); shutil.copy(SCRIPT, src / 'scripts' / 'workspace-root')
        git('-C', str(src), 'init', '-q'); git('-C', str(src), 'add', '.'); git('-C', str(src), 'commit', '-qm', 'x')
        git('-C', str(self.ws), 'init', '-q')
        git('-C', str(self.ws), 'submodule', 'add', '-q', str(src), 'skills')
        far = self.d / 'scratch' / 'skills-fix'
        git('-C', str(self.ws / 'skills'), 'worktree', 'add', '-q', '-b', 'fix', str(far))
        called = far / 'scripts' / 'workspace-root'
        r = subprocess.run([str(called), str(called)], capture_output=True, text=True, cwd=far,
                           env={k: v for k, v in os.environ.items() if k != 'WORKSPACE_ROOT'})
        self.assertEqual((r.returncode, r.stdout.strip()), (0, str(self.ws)))

if __name__ == '__main__':
    unittest.main()
