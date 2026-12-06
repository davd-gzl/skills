#!/usr/bin/env python3
"""tools-cargo: every worktree of a clone builds tools/ into one target directory, and keeps its own binaries."""
import os, pathlib, shutil, subprocess, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent

# A cargo answering any subcommand: it records its arguments and target directory, and a build writes both binaries
# into that directory's profile, each naming the manifest it built.
FAKE_CARGO = '''#!/bin/sh
echo "$CARGO_TARGET_DIR $*" >> "$CARGO_LOG"
[ "$1" = build ] || exit 0
p=debug; for a in "$@"; do [ "$a" = --release ] && p=release; done
mkdir -p "$CARGO_TARGET_DIR/$p/deps"
for b in round rules; do echo "$3" > "$CARGO_TARGET_DIR/$p/$b"; done
'''


def git(cwd, *a):
    env = {**os.environ, 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@t', 'GIT_COMMITTER_NAME': 't', 'GIT_COMMITTER_EMAIL': 't@t'}
    subprocess.run(['git', '-C', str(cwd), *a], capture_output=True, check=True, env=env)


class ToolsCargo(unittest.TestCase):
    def setUp(self):
        self.d = pathlib.Path(tempfile.mkdtemp(prefix='tools-cargo-test-')).resolve()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.clone = self.d / 'clone'; (self.clone / 'scripts').mkdir(parents=True); (self.clone / 'tools').mkdir()
        shutil.copy(ROOT / 'scripts' / 'tools-cargo', self.clone / 'scripts')
        (self.clone / 'tools' / 'Cargo.toml').write_text('[package]\n')
        git(self.clone, 'init', '-q'); git(self.clone, 'add', '.'); git(self.clone, 'commit', '-qm', 'one')
        self.wt = self.d / 'wt'; git(self.clone, 'worktree', 'add', '-q', '--detach', str(self.wt))
        b = self.d / 'bin'; b.mkdir(); (b / 'cargo').write_text(FAKE_CARGO); (b / 'cargo').chmod(0o755)
        self.log = self.d / 'cargo.log'
        self.env = {**{k: v for k, v in os.environ.items() if k != 'CARGO_TARGET_DIR'}, 'PATH': f'{b}:{os.environ["PATH"]}', 'CARGO_LOG': str(self.log)}

    def cargo(self, tree, *a, **env):
        return subprocess.run([str(tree / 'scripts' / 'tools-cargo'), *a], capture_output=True, text=True, env={**self.env, **env})

    def test_every_worktree_builds_into_the_common_git_dir_and_keeps_its_own_binaries(self):
        shared = self.clone / '.git' / 'tools-target'
        for tree, build in ((self.wt, ['build', '--release']), (self.clone, ['build'])):
            r = self.cargo(tree, *build)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual((tree / 'tools' / 'target' / 'release' / 'round').read_text().strip(), str(tree / 'tools' / 'Cargo.toml'))
            self.assertEqual(sorted(p.name for p in (tree / 'tools' / 'target' / 'release').iterdir()), ['round', 'rules'], 'no deps/ in the tree')
        self.assertEqual([l.split()[0] for l in self.log.read_text().splitlines()], [str(shared)] * 2)
        # The worktree's binary is its own, not the one the clone built last into the shared directory.
        self.assertEqual((self.wt / 'tools' / 'target' / 'release' / 'round').read_text().strip(), str(self.wt / 'tools' / 'Cargo.toml'))

    def test_a_test_copies_nothing_its_arguments_follow_the_manifest_and_a_set_target_dir_wins(self):
        r = self.cargo(self.wt, 'test', '--release', '--', '--nocapture', CARGO_TARGET_DIR=str(self.d / 'own'))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.log.read_text().split(), [str(self.d / 'own'), 'test', '--manifest-path', str(self.wt / 'tools' / 'Cargo.toml'), '--release', '--', '--nocapture'])
        self.assertFalse((self.wt / 'tools' / 'target').exists())
        self.assertEqual(self.cargo(self.wt).returncode, 2)
        # A build of one binary or another profile would copy binaries it did not build.
        for build in (['build', '--bin', 'round'], ['build', '-r'], ['build', '--profile', 'dev']):
            self.assertEqual(self.cargo(self.wt, *build).returncode, 2, build)
        self.assertEqual(len(self.log.read_text().splitlines()), 1, 'a refused build runs no cargo')


if __name__ == '__main__':
    unittest.main()
