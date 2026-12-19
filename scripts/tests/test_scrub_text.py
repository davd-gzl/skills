"""scrub-text: text bound for a public repository reads private_names from the workspace's own workspace.json, found by
the link it was called through or by an ancestor mounting this skills checkout, never by a nested worktree's or a
planted directory's; with no workspace it sends nothing."""
import json, os, pathlib, shutil, stat, subprocess, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
SCRIPT = ROOT / 'scripts' / 'scrub-text'
FAKE_GH = '#!/bin/sh\n[ "$*" = "api repos/o/r --jq .private" ] && { echo "${GH_PRIVATE:-false}"; exit 0; }\nexit 9\n'


class Root(unittest.TestCase):
    def setUp(self):
        self.d = pathlib.Path(tempfile.mkdtemp(prefix='scrub-text-test-')).resolve()
        self.addCleanup(shutil.rmtree, self.d, True)
        gh = self.d / 'bin' / 'gh'; gh.parent.mkdir(); gh.write_text(FAKE_GH); gh.chmod(gh.stat().st_mode | stat.S_IEXEC)

    def workspace(self, path, names):
        path.mkdir(parents=True, exist_ok=True)
        (path / 'workspace.json').write_text(json.dumps({'private_names': names}))
        return path

    def scrub(self, script, cwd, **env):
        base = {k: v for k, v in os.environ.items() if k not in ('WORKSPACE_ROOT', 'SCRUB_NAMES')}
        base.update(PATH=f"{self.d / 'bin'}:{os.environ['PATH']}", **env)
        return subprocess.run([str(script), 'o/r'], input='As Hushname does it.\n', capture_output=True, text=True, cwd=cwd, env=base)

    def test_no_workspace_sends_nothing(self):
        # GIT_DIR naming no repository: this checkout as a clone no workspace mounts, as CI has it, never a submodule's worktree.
        r = self.scrub(SCRIPT, self.d, GIT_DIR=str(self.d / 'none'))
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn('no workspace', r.stderr)

    def test_a_private_repository_needs_no_workspace(self):
        self.assertEqual(self.scrub(SCRIPT, self.d, GH_PRIVATE='true').returncode, 0)

    def test_the_link_called_names_the_workspace_and_a_nested_worktree_does_not(self):
        ws = self.workspace(self.d / 'ws', ['hushname'])
        (ws / 'scripts').mkdir(); (ws / 'scripts' / 'scrub-text').symlink_to(SCRIPT)
        nested = self.workspace(ws / '.worktrees' / 'wt', [])
        (nested / 'skills' / 'scripts').mkdir(parents=True)
        r = self.scrub(ws / 'scripts' / 'scrub-text', nested)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn('private name Hushname', r.stderr)

    def test_a_planted_skills_scripts_is_no_workspace(self):
        evil = self.workspace(self.d / 'evil', [])
        (evil / 'skills' / 'scripts').mkdir(parents=True)
        # GIT_DIR naming no repository: this checkout as a clone no workspace mounts, as CI has it, never a submodule's worktree.
        r = self.scrub(SCRIPT, evil, GIT_DIR=str(self.d / 'none'))
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn('no workspace', r.stderr)

    def test_an_ancestor_mounting_this_skills_checkout_is_the_workspace(self):
        ws = self.workspace(self.d / 'ws', ['hushname'])
        (ws / 'skills').symlink_to(ROOT); (ws / 'sub').mkdir()
        r = self.scrub(SCRIPT, ws / 'sub')
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn('private name Hushname', r.stderr)


if __name__ == '__main__':
    unittest.main()
