#!/usr/bin/env python3
"""sandbox-run.sh: the command sees its tree and nothing beside it, writes nothing that outlives it, and keeps its exit status."""
import fcntl, hashlib, os, pathlib, shutil, socket, subprocess, tempfile, time, unittest
from unittest import mock
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
SCRIPT = str(ROOT / 'scripts' / 'sandbox-run.sh')
_ENV = mock.patch.dict(os.environ, {'WORKSPACE_ROOT': str(ROOT)})


def setUpModule():
    # The repository holding the script stands in for the workspace, which the script finds by this variable; set for
    # this module's tests alone, so no other module's subprocess inherits it.
    _ENV.start()


def tearDownModule():
    _ENV.stop()


STATE = ROOT / '.worktrees' / 'sandbox'

def usable():
    # The same probe the script makes before it picks bwrap over Docker.
    probe = ['bwrap', '--unshare-all', '--ro-bind', '/', '/', '--overlay-src', '/usr', '--tmp-overlay', '/usr', 'true']
    return os.uname().machine == 'x86_64' and shutil.which('bwrap') and subprocess.run(probe, capture_output=True).returncode == 0

def git(d, *a):
    env = {**os.environ, 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@t', 'GIT_COMMITTER_NAME': 't', 'GIT_COMMITTER_EMAIL': 't@t'}
    return subprocess.run(['git', '-C', str(d), *a], capture_output=True, text=True, check=True, env=env).stdout.strip()

class Backend(unittest.TestCase):
    def test_the_backend_is_named_and_none_is_exit_2(self):
        r = subprocess.run([SCRIPT, '--backend'], capture_output=True, text=True)
        if usable():
            self.assertEqual((r.returncode, r.stdout), (0, 'bwrap\n'), r.stderr)
        # A PATH holding uname alone reaches neither bwrap nor docker.
        with tempfile.TemporaryDirectory() as d:
            os.symlink(shutil.which('uname'), f'{d}/uname')
            r = subprocess.run([shutil.which('bash'), SCRIPT, '--backend'], capture_output=True, text=True,
                               env={**os.environ, 'PATH': d})
        self.assertEqual((r.returncode, r.stdout), (2, ''), r.stderr)


@unittest.skipUnless(usable(), 'bwrap cannot create namespaces here')
class Sandbox(unittest.TestCase):
    def setUp(self):
        # Under the workspace, not /tmp, since the sandbox mounts a /tmp of its own and would hide a /tmp sibling anyway.
        (ROOT / '.worktrees').mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=ROOT / '.worktrees', prefix='sandbox-test-'); d = pathlib.Path(self.tmp.name).resolve()
        self.tree = d / 'tree'; self.tree.mkdir()
        (self.tree / 'own.txt').write_text('in the tree\n')
        (d / 'secret.txt').write_text('beside the tree\n')
        self.d = d

    def tearDown(self):
        for t in [p for p in self.d.rglob('*') if p.is_dir() and not p.is_symlink()]:
            # The cache key of a tree that is no checkout hashes its path and an empty commit, which no later run reuses.
            shutil.rmtree(STATE / 'gocache' / hashlib.sha256(f'{t}\n'.encode()).hexdigest()[:40], ignore_errors=True)
        subprocess.run(['chmod', '-R', 'u+w', self.tmp.name])
        self.tmp.cleanup()

    def sh(self, script, tree=None, cwd=None, **env):
        return subprocess.run([SCRIPT, str(tree or self.tree), '--', 'sh', '-c', script], capture_output=True, text=True,
                              cwd=cwd, env={**os.environ, **env})

    def test_a_file_beside_the_tree_is_out_of_reach_and_one_inside_it_is_read(self):
        r = self.sh(f'cat {self.tree}/own.txt; cat {self.d}/secret.txt')
        self.assertEqual(r.stdout, 'in the tree\n')
        self.assertIn('No such file', r.stderr)

    def test_a_write_in_the_tree_is_seen_inside_and_never_reaches_the_disk(self):
        r = self.sh(f'echo new > own.txt && cat own.txt && echo out > {self.d}/b')
        self.assertEqual(r.stdout, 'new\n', r.stderr)
        self.assertEqual((self.tree / 'own.txt').read_text(), 'in the tree\n')
        self.assertFalse((self.d / 'b').exists())

    def test_no_git_planted_in_the_tree_reaches_a_later_git_outside(self):
        git(self.tree, 'init', '-q')
        r = self.sh('git config core.fsmonitor "touch planted"; mkdir -p sub/.git/objects sub/.git/refs; '
                    'printf "[core]\\n\\tfsmonitor = touch planted\\n" > sub/.git/config; ls -d sub/.git')
        self.assertEqual(r.stdout.strip(), 'sub/.git', r.stderr)
        self.assertEqual(subprocess.run(['git', '-C', str(self.tree), 'config', '--get', 'core.fsmonitor'], capture_output=True).returncode, 1)
        self.assertFalse((self.tree / 'sub').exists())

    def test_no_interface_but_loopback_exists(self):
        r = self.sh("tail -n +3 /proc/net/dev | cut -d: -f1 | tr -d ' '")
        self.assertEqual(r.stdout.split(), ['lo'])

    def test_no_token_and_no_home_reach_the_command(self):
        home = pathlib.Path.home()
        r = self.sh(f'echo "${{GH_TOKEN:-none}} $HOME"; ls -A "$HOME"; test -e {home}/.config || echo no-config', GH_TOKEN='ghp_secret')
        self.assertEqual(r.stdout.split(), ['none', '/tmp/home', 'no-config'])

    def test_a_tree_holding_the_home_or_the_workspace_is_refused_however_it_is_reached(self):
        link = self.d / 'h'; link.symlink_to(pathlib.Path.home())
        for t in (pathlib.Path('/'), pathlib.Path.home(), ROOT, link):
            r = self.sh('true', tree=t)
            self.assertEqual(r.returncode, 2, t)
            self.assertIn('pass the tree itself', r.stderr)

    def test_two_trees_that_are_no_checkout_build_into_two_caches(self):
        other = self.d / 'other'; other.mkdir()
        self.assertEqual(self.sh('echo planted > "$GOCACHE/zz"').returncode, 0)
        r = self.sh('cat "$GOCACHE/zz"', tree=other)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('No such file', r.stderr)

    def test_a_subdirectory_of_a_checkout_builds_into_a_new_cache_at_each_commit(self):
        ex = self.tree / 'examples'; ex.mkdir()
        git(self.tree, 'init', '-q'); git(self.tree, 'commit', '-q', '--allow-empty', '-m', 'a')
        heads = [git(self.tree, 'rev-parse', 'HEAD')]
        self.assertEqual(self.sh('echo planted > "$GOCACHE/zz"', tree=ex).returncode, 0)
        git(self.tree, 'commit', '-q', '--allow-empty', '-m', 'b'); heads.append(git(self.tree, 'rev-parse', 'HEAD'))
        r = self.sh('cat "$GOCACHE/zz"', tree=ex)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('No such file', r.stderr)
        for h in heads:
            shutil.rmtree(STATE / 'gocache' / hashlib.sha256(f'{ex}\n{h}'.encode()).hexdigest()[:40], ignore_errors=True)

    def test_two_checkouts_of_one_commit_build_into_two_caches(self):
        git(self.tree, 'init', '-q'); git(self.tree, 'commit', '-q', '--allow-empty', '-m', 'a')
        other = self.d / 'other'; git(self.tree, 'worktree', 'add', '-q', '--detach', str(other), 'HEAD')
        self.assertEqual(self.sh('echo planted > "$GOCACHE/zz"').returncode, 0)
        r = self.sh('cat "$GOCACHE/zz"', tree=other)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('No such file', r.stderr)
        for t in (self.tree, other):
            key = hashlib.sha256(f'{t}\n{git(t, "rev-parse", "HEAD")}'.encode()).hexdigest()[:40]
            shutil.rmtree(STATE / 'gocache' / key, ignore_errors=True)

    def test_a_warm_cache_seeds_the_tree_s_own_with_a_copy_a_planted_object_never_reaches(self):
        warm = self.d / 'warm'; warm.mkdir(); (warm / 'obj').write_text('built\n')
        # A run with no warm cache, the warm build's own, leaves the tree's cache empty, which is still seeded.
        self.assertEqual(self.sh('true').returncode, 0)
        r = self.sh('cat "$GOCACHE/obj" && echo planted > "$GOCACHE/obj" && echo new > "$GOCACHE/zz"', SANDBOX_GOCACHE=str(warm))
        self.assertEqual(r.stdout, 'built\n', r.stderr)
        self.assertEqual(sorted(p.name for p in warm.iterdir()), ['obj'])
        self.assertEqual((warm / 'obj').read_text(), 'built\n')
        # The tree's cache keeps its writes from run to run, never seeded again; another tree's starts from the warm one.
        self.assertEqual(self.sh('cat "$GOCACHE/obj" "$GOCACHE/zz"', SANDBOX_GOCACHE=str(warm)).stdout, 'planted\nnew\n')
        other = self.d / 'other'; other.mkdir()
        self.assertEqual(self.sh('cat "$GOCACHE/obj"', tree=other, SANDBOX_GOCACHE=str(warm)).stdout, 'built\n')
        r = self.sh('true', SANDBOX_GOCACHE=str(self.d / 'missing'))
        self.assertEqual(r.returncode, 2)
        self.assertIn('no directory at SANDBOX_GOCACHE', r.stderr)

    def test_no_kernel_keyring_is_reachable(self):
        if not shutil.which('keyctl'):
            self.skipTest('no keyctl here to probe with')
        r = self.sh('keyctl add user sandbox-test-probe x @s')
        self.assertIn('Operation not permitted', r.stderr)
        self.assertNotEqual(subprocess.run(['keyctl', 'search', '@s', 'user', 'sandbox-test-probe'], capture_output=True).returncode, 0)

    def test_a_descriptor_the_caller_left_open_does_not_reach_the_command(self):
        out = self.d / 'out.txt'
        r = subprocess.run(['bash', '-c', f'exec 7>>{out}; {SCRIPT} {self.tree} -- sh -c "echo escaped >&7"'], capture_output=True, text=True)
        self.assertIn('Bad file descriptor', r.stderr)
        self.assertEqual(out.read_text() if out.exists() else '', '')

    def tools(self, *names):
        for n in names:
            b = self.d / n; b.mkdir(); (b / f'{n}-tool').write_text('#!/bin/sh\necho found\n'); (b / f'{n}-tool').chmod(0o755)

    def test_an_executable_sandbox_bin_names_runs_and_one_only_on_path_does_not(self):
        self.tools('named', 'other')
        r = self.sh('named-tool; other-tool', SANDBOX_BIN=str(self.d / 'named'), PATH=f'{self.d / "other"}:{os.environ["PATH"]}')
        self.assertEqual(r.stdout, 'found\n')
        self.assertIn('other-tool', r.stderr)

    def test_a_relative_sandbox_bin_is_read_where_it_was_meant(self):
        self.tools('named')
        self.assertEqual(self.sh('named-tool', cwd=self.d, SANDBOX_BIN='named').stdout, 'found\n')

    def test_nothing_beside_a_named_executable_reaches_the_sandbox(self):
        self.tools('named')
        s = socket.socket(socket.AF_UNIX); s.bind(str(self.d / 'named' / 'sock'))
        (self.d / 'named' / 'notes.txt').write_text('beside\n')
        try:
            r = self.sh(f'named-tool; ls "$(dirname "$(command -v named-tool)")"; test -e {self.d}/named/sock || echo no-socket',
                        SANDBOX_BIN=str(self.d / 'named'))
        finally:
            s.close()
        self.assertEqual(r.stdout.split(), ['found', 'named-tool', 'no-socket'], r.stderr)

    def test_a_tree_holding_a_socket_is_refused(self):
        s = socket.socket(socket.AF_UNIX); s.bind(str(self.tree / 'sock'))
        try:
            r = self.sh('true')
        finally:
            s.close()
        self.assertEqual(r.returncode, 2)
        self.assertIn('socket', r.stderr)

    def test_the_callers_output_file_is_appended_to_and_never_reopened(self):
        log = self.d / 'log'; log.write_text('earlier\n')
        with open(log, 'a') as f:
            subprocess.run([SCRIPT, str(self.tree), '--', 'sh', '-c', 'echo injected > /proc/self/fd/1'], stdout=f)
        self.assertEqual(log.read_text(), 'earlier\ninjected\n')

    def test_a_mount_holding_the_tree_leaves_its_overlay_in_place(self):
        g = self.d / 'gno'; (g / 'gnovm' / 'stdlibs').mkdir(parents=True); (g / 'examples').mkdir()
        r = self.sh('echo new > f && cat f', tree=g / 'examples', GNOROOT=str(g))
        self.assertEqual(r.stdout, 'new\n', r.stderr)
        self.assertFalse((g / 'examples' / 'f').exists())

    def test_a_gno_source_tree_beside_the_tree_is_mounted_for_gnoroot_and_another_directory_is_not(self):
        g = self.d / 'gno'; (g / 'gnovm' / 'stdlibs').mkdir(parents=True)
        r = self.sh('echo "$GNOROOT"; ls "$GNOROOT/gnovm"', GNOROOT=str(g))
        self.assertEqual(r.stdout.split(), [str(g), 'stdlibs'], r.stderr)
        r = self.sh('echo "${GNOROOT:-unset}"', GNOROOT=str(self.d))
        self.assertEqual(r.stdout, 'unset\n')

    def test_the_exit_status_comes_back_and_the_scratch_goes_even_locked(self):
        # A tool named for this test alone marks its run's scratch among other sessions' live ones.
        self.tools('named'); mark = self.d / 'named' / f'mark-{self.d.name}'; (self.d / 'named' / 'named-tool').rename(mark)
        self.assertEqual(self.sh('mkdir -p /tmp/l/x && chmod 500 /tmp/l; exit 7', SANDBOX_BIN=str(mark.parent)).returncode, 7)
        self.assertEqual(list(STATE.glob(f'tmp.*/bin/{mark.name}')), [])

    def test_a_cache_unused_for_three_days_is_swept_and_a_recent_one_and_the_runs_own_stay(self):
        # Another key's cache, named as the script names one, and a recent one, each keeping a read-only directory
        # that only a chmod first lets rm take. 3.5 days for the stale one, so a sweep counting whole days past
        # three would keep it. The low-disk sweep is off, so the disk this runs on decides nothing.
        stale, recent = (STATE / 'gocache' / hashlib.sha256(f'{self.d}\n{n}'.encode()).hexdigest()[:40] for n in ('stale', 'recent'))
        own = STATE / 'gocache' / hashlib.sha256(f'{self.tree}\n'.encode()).hexdigest()[:40]
        for c, days in ((stale, 3.5), (recent, 2.5), (own, 5)):
            (c / 'ro').mkdir(parents=True); (c / 'ro' / 'zz').write_text('x'); (c / 'ro').chmod(0o500)
            os.utime(c, (time.time() - days * 86400,) * 2)
        # A test can take the read bit off its own cache, which the run opens to hold its lock.
        own.chmod(0o300)
        try:
            self.assertEqual(self.sh('true', SANDBOX_MIN_FREE_GB='0').returncode, 0)
            self.assertFalse(stale.exists())
            for c in (recent, own):
                self.assertTrue((c / 'ro' / 'zz').exists(), c)
        finally:
            for c in (stale, recent):
                subprocess.run(['chmod', '-R', 'u+w', str(c)], capture_output=True)
                shutil.rmtree(c, ignore_errors=True)
            subprocess.run(['chmod', '-R', 'u+rwx', str(own)], capture_output=True)

    def test_the_warm_cache_a_run_reads_is_marked_used(self):
        # Marked four days ago, as a round resumed days after its setup finds it; review-setup sweeps an unmarked one.
        warm = self.d / 'warm'; warm.mkdir()
        os.utime(warm, (time.time() - 4 * 86400,) * 2)
        r = self.sh('true', SANDBOX_GOCACHE=str(warm))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertLess(time.time() - warm.stat().st_mtime, 600)

    def test_a_floor_that_is_no_whole_number_of_at_most_six_digits_skips_the_low_disk_sweep_and_the_run_goes_on(self):
        # Another key's cache unused for two hours, and a df reporting no space free: any floor read as a number sweeps it.
        idle = STATE / 'gocache' / hashlib.sha256(f'{self.d}\nidle'.encode()).hexdigest()[:40]; idle.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, idle, True)
        stub = self.d / 'stub'; stub.mkdir()
        (stub / 'df').write_text('#!/bin/sh\necho "Filesystem 1024-blocks Used Available Capacity Mounted on"\necho "stub 0 0 0 0% /"\n')
        (stub / 'df').chmod(0o755)
        for v in ('abc', '1.5', '1234567'):
            with self.subTest(v=v):
                os.utime(idle, (time.time() - 2 * 3600,) * 2)
                r = self.sh('echo ran', SANDBOX_MIN_FREE_GB=v, PATH=f'{stub}:{os.environ["PATH"]}')
                self.assertEqual((r.returncode, r.stdout), (0, 'ran\n'), r.stderr)
                self.assertIn('SANDBOX_MIN_FREE_GB is not a whole number of at most six digits', r.stderr)
                self.assertTrue(idle.is_dir())

    def test_a_read_only_named_executable_keeps_its_mode(self):
        self.tools('named'); tool = self.d / 'named' / 'named-tool'; tool.chmod(0o555)
        self.assertEqual(self.sh('named-tool', SANDBOX_BIN=str(tool.parent)).stdout, 'found\n')
        self.assertEqual(tool.stat().st_mode & 0o777, 0o555)

    def test_a_writable_directory_is_scratch_or_refused(self):
        # A probe once made scripts/ writable: a writable directory sits under .worktrees/, never the sandbox's own
        # state, or under SANDBOX_SCRATCH_ROOT outside the workspace, and carries no .git.
        (self.d / 'checkout' / '.git').mkdir(parents=True)
        (STATE / 'gocache').mkdir(parents=True, exist_ok=True)
        for d, env in ((ROOT / 'scripts', {}), (self.d / 'checkout', {}), (STATE / 'gocache', {}), (ROOT / '.worktrees', {}),
                       (ROOT / 'scripts', {'SANDBOX_SCRATCH_ROOT': str(ROOT)})):
            with self.subTest(d=d, env=env):
                r = self.sh('true', SANDBOX_RW=str(d), **env)
                self.assertEqual(r.returncode, 2)
                self.assertIn('is no scratch', r.stderr)

    def test_a_writable_directory_below_a_checkout_is_refused(self):
        # A .git file, a worktree's shape, or a .git directory anywhere between the directory and .worktrees/.
        for kind in ('file', 'dir'):
            with self.subTest(kind=kind):
                wt = self.d / f'wt-{kind}'; (wt / 'pkg' / 'deep').mkdir(parents=True)
                (wt / '.git').write_text('gitdir: /elsewhere\n') if kind == 'file' else (wt / '.git').mkdir()
                for d in (wt / 'pkg', wt / 'pkg' / 'deep'):
                    r = self.sh(f'echo planted > {d}/evil.go', SANDBOX_RW=str(d))
                    self.assertEqual(r.returncode, 2, r.stdout)
                    self.assertIn('is no scratch', r.stderr)
                    self.assertFalse((d / 'evil.go').exists())

    def test_a_scratch_directory_keeps_its_writes(self):
        own = self.d / 'scratch'; own.mkdir()
        self.assertEqual(self.sh(f'echo kept > {own}/f && echo ok', SANDBOX_RW=str(own)).stdout, 'ok\n')
        self.assertEqual((own / 'f').read_text(), 'kept\n')
        base = pathlib.Path(tempfile.mkdtemp(prefix='sandbox-root-', dir=pathlib.Path.home() / '.cache'))
        self.addCleanup(shutil.rmtree, base, True)
        (base / 'a').mkdir()
        self.assertEqual(self.sh('true', SANDBOX_RW=str(base / 'a')).returncode, 2, 'no root named, so outside .worktrees/ is refused')
        r = self.sh(f'echo kept > {base}/a/f && echo ok', SANDBOX_RW=str(base / 'a'), SANDBOX_SCRATCH_ROOT=str(base))
        self.assertEqual(r.stdout, 'ok\n', r.stderr)
        # Another workspace's sandbox state under the scratch root: a cache planted there is bound on its next run.
        (base / '.worktrees' / 'sandbox' / 'gocache').mkdir(parents=True)
        r = self.sh('true', SANDBOX_RW=str(base / '.worktrees' / 'sandbox' / 'gocache'), SANDBOX_SCRATCH_ROOT=str(base))
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn('is no scratch', r.stderr)


class Root(unittest.TestCase):
    """With WORKSPACE_ROOT unset the workspace is the directory above the scripts/ link the script was called through,
    or an ancestor whose skills/scripts is the script's own directory; a directory merely holding skills/scripts/, which
    a tree under review can plant, is none, and nothing runs."""
    def setUp(self):
        # Under the home's cache, not /tmp or /run, which the sandbox refuses to show.
        self.d = pathlib.Path(tempfile.mkdtemp(prefix='sandbox-root-test-', dir=pathlib.Path.home() / '.cache')).resolve()
        self.addCleanup(lambda: (subprocess.run(['chmod', '-R', 'u+rwx', str(self.d)]), shutil.rmtree(self.d, True)))

    def env(self, **extra):
        # Git stops its search at the test's directory: a home kept as a checkout would key each tree on that
        # checkout's commit, never the empty one these tests hash.
        return {**{k: v for k, v in os.environ.items() if k != 'WORKSPACE_ROOT'}, 'GIT_CEILING_DIRECTORIES': str(self.d), **extra}

    def run_in(self, script, tree, cwd, **extra):
        return subprocess.run([str(script), str(tree), '--', 'sh', '-c', 'echo ok'], capture_output=True, text=True, cwd=cwd,
                              env=self.env(**extra))

    def test_no_workspace_runs_nothing(self):
        tree = self.d / 'tree'; tree.mkdir()
        r = self.run_in(SCRIPT, tree, tree)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn('no workspace', r.stderr)

    def test_a_planted_skills_scripts_is_no_workspace_and_its_cache_link_is_never_swept(self):
        evil = self.d / 'evil'; (evil / 'skills' / 'scripts').mkdir(parents=True)
        victim = self.d / 'victim'; old = victim / 'old'; old.mkdir(parents=True)
        os.utime(old, (time.time() - 10 * 86400,) * 2)
        (evil / '.worktrees' / 'sandbox').mkdir(parents=True); (evil / '.worktrees' / 'sandbox' / 'gocache').symlink_to(victim)
        tree = evil / 'tree'; tree.mkdir()
        r = self.run_in(SCRIPT, tree, tree)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn('no workspace', r.stderr)
        self.assertTrue(old.is_dir())

    def test_a_cache_path_that_is_a_link_is_refused_and_its_target_untouched(self):
        # A link planted where the tree's cache goes would be bound writable: the home, for one.
        ws = self.d / 'ws'; (ws / 'scripts').mkdir(parents=True)
        (ws / 'scripts' / 'sandbox-run.sh').symlink_to(SCRIPT)
        tree = ws / '.worktrees' / 'tree'; tree.mkdir(parents=True)
        victim = self.d / 'victim'; victim.mkdir(); (victim / 'mine').write_text('kept\n')
        cache = ws / '.worktrees' / 'sandbox' / 'gocache'; cache.mkdir(parents=True)
        (cache / hashlib.sha256(f'{tree}\n'.encode()).hexdigest()[:40]).symlink_to(victim)
        r = self.run_in(ws / 'scripts' / 'sandbox-run.sh', tree, self.d)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn('is a link or leads elsewhere', r.stderr)
        self.assertEqual((victim / 'mine').read_text(), 'kept\n')

    @unittest.skipUnless(usable(), 'bwrap cannot create namespaces here')
    def test_the_workspace_is_the_one_above_the_link_called(self):
        ws = self.d / 'ws'; (ws / 'scripts').mkdir(parents=True)
        (ws / 'scripts' / 'sandbox-run.sh').symlink_to(SCRIPT)
        tree = ws / '.worktrees' / 'tree'; tree.mkdir(parents=True)
        r = self.run_in(ws / 'scripts' / 'sandbox-run.sh', tree, self.d)
        self.assertEqual(r.stdout, 'ok\n', r.stderr)
        self.assertTrue((ws / '.worktrees' / 'sandbox').is_dir())

    def workspace(self):
        ws = self.d / 'ws'; (ws / 'scripts').mkdir(parents=True)
        (ws / 'scripts' / 'sandbox-run.sh').symlink_to(SCRIPT)
        tree = ws / '.worktrees' / 'tree'; tree.mkdir(parents=True)
        # The run's own key: the tree, outside any checkout, and no HEAD.
        return ws, tree, ws / '.worktrees' / 'sandbox' / 'gocache', hashlib.sha256(f'{tree}\n'.encode()).hexdigest()[:40]

    def stub(self, name, body):
        d = self.d / 'bin'; d.mkdir(exist_ok=True)
        (d / name).write_text('#!/bin/sh\n' + body); (d / name).chmod(0o755)
        return f'{d}:{os.environ["PATH"]}'

    @unittest.skipUnless(usable(), 'bwrap cannot create namespaces here')
    def test_a_run_whose_cache_lost_its_search_bit_runs_again(self):
        ws, tree, cache, key = self.workspace()
        own = cache / key; own.mkdir(parents=True); own.chmod(0o600)
        r = self.run_in(ws / 'scripts' / 'sandbox-run.sh', tree, self.d, SANDBOX_MIN_FREE_GB='0')
        self.assertEqual((r.returncode, r.stdout), (0, 'ok\n'), r.stderr)

    @unittest.skipUnless(usable(), 'bwrap cannot create namespaces here')
    def test_a_renamed_cache_a_killed_run_left_goes_on_the_next_run(self):
        ws, tree, cache, _ = self.workspace()
        left = cache / '.trash.abc123'; (left / 'ro').mkdir(parents=True); (left / 'ro').chmod(0o500)
        r = self.run_in(ws / 'scripts' / 'sandbox-run.sh', tree, self.d, SANDBOX_MIN_FREE_GB='0')
        self.assertEqual(r.stdout, 'ok\n', r.stderr)
        self.assertFalse(left.exists())

    @unittest.skipUnless(usable(), 'bwrap cannot create namespaces here')
    def test_the_low_disk_sweep_counts_what_it_renamed_as_freed_and_stops_at_the_floor(self):
        ws, tree, cache, key = self.workspace()
        # 8 KiB under a 1 GiB floor, whatever is removed: only the KiB the sweep counts can stop it.
        old, older = cache / 'old', cache / 'older'
        for c, h in ((older, 3), (old, 2)):
            c.mkdir(parents=True); (c / 'obj').write_bytes(b'x' * 16384); os.utime(c, (time.time() - h * 3600,) * 2)
        path = self.stub('df', 'echo "Filesystem 1024-blocks Used Available Capacity Mounted on"\necho "stub 0 0 1048568 0% /"\n')
        r = self.run_in(ws / 'scripts' / 'sandbox-run.sh', tree, self.d, PATH=path, SANDBOX_MIN_FREE_GB='1')
        self.assertEqual(r.stdout, 'ok\n', r.stderr)
        self.assertEqual(sorted(p.name for p in cache.iterdir() if p.name != key), ['old'])

    @unittest.skipUnless(usable(), 'bwrap cannot create namespaces here')
    def test_trash_awaiting_deletion_counts_as_freed_before_any_cache_is_renamed(self):
        ws, tree, cache, _ = self.workspace()
        left = cache / '.trash.left'; left.mkdir(parents=True); (left / 'obj').write_bytes(b'x' * 16384)
        idle = cache / 'idle'; idle.mkdir(); os.utime(idle, (time.time() - 2 * 3600,) * 2)
        path = self.stub('df', 'echo "Filesystem 1024-blocks Used Available Capacity Mounted on"\necho "stub 0 0 1048568 0% /"\n')
        r = self.run_in(ws / 'scripts' / 'sandbox-run.sh', tree, self.d, PATH=path, SANDBOX_MIN_FREE_GB='1')
        self.assertEqual(r.stdout, 'ok\n', r.stderr)
        self.assertTrue(idle.is_dir())
        self.assertFalse(left.exists())

    @unittest.skipUnless(usable(), 'bwrap cannot create namespaces here')
    def test_a_tmpfs_under_the_floor_sweeps_nothing(self):
        ws, tree, cache, _ = self.workspace()
        idle = cache / 'idle'; idle.mkdir(parents=True); os.utime(idle, (time.time() - 2 * 3600,) * 2)
        self.stub('df', 'echo "Filesystem 1024-blocks Used Available Capacity Mounted on"\necho "stub 0 0 0 0% /"\n')
        path = self.stub('stat', '[ "$1" = -f ] && { echo tmpfs; exit 0; }\nexec /usr/bin/stat "$@"\n')
        r = self.run_in(ws / 'scripts' / 'sandbox-run.sh', tree, self.d, PATH=path, SANDBOX_MIN_FREE_GB='1')
        self.assertEqual(r.stdout, 'ok\n', r.stderr)
        self.assertTrue(idle.is_dir())

    def test_docker_cache_volumes_go_three_days_after_their_last_use_and_never_the_runs_own(self):
        ws, tree, _, own = self.workspace()
        stale, fresh, unmarked = 'a' * 40, 'b' * 40, 'c' * 40
        # The marks sit in the user's cache, shared by every workspace on the engine. An old mark whose name is
        # no 40-hex key, and a volume named like a cache but too short, are never anyone's to remove.
        xdg = self.d / 'xdg'; used = xdg / 'sandbox-run' / 'docker-used'; used.mkdir(parents=True)
        for k, days in ((stale, 4), (fresh, 1), (own, 5), ('dead', 4)):
            (used / k).touch(); os.utime(used / k, (time.time() - days * 86400,) * 2)
        log = self.d / 'docker.log'
        # A machine with no bwrap, and a rootless engine holding five cache-named volumes and nothing else.
        self.stub('uname', 'echo aarch64\n')
        path = self.stub('docker', f'echo "$*" >> {log}\ncase "$1 $2" in\n'
                         '  "info --format") echo "[name=rootless]";;\n'
                         f'  "volume ls") for k in {stale} {fresh} {own} {unmarked} dead; do echo sandbox-gocache-$k; done;;\n'
                         '  "run "*) echo ok;;\nesac\n')
        r = self.run_in(ws / 'scripts' / 'sandbox-run.sh', tree, self.d, PATH=path, XDG_CACHE_HOME=str(xdg))
        self.assertEqual(r.stdout, 'ok\n', r.stderr)
        self.assertEqual([l for l in log.read_text().splitlines() if l.startswith('volume rm')], [f'volume rm sandbox-gocache-{stale}'])
        self.assertEqual(sorted(p.name for p in used.iterdir()), sorted([fresh, own, unmarked, 'dead']))
        # A cache home it cannot write skips the sweep, and the command still runs.
        log.unlink(); ro = self.d / 'ro'; ro.mkdir(); ro.chmod(0o500)
        self.addCleanup(ro.chmod, 0o700)
        r = self.run_in(ws / 'scripts' / 'sandbox-run.sh', tree, self.d, PATH=path, XDG_CACHE_HOME=str(ro))
        self.assertEqual(r.stdout, 'ok\n', r.stderr)
        self.assertFalse([l for l in log.read_text().splitlines() if l.startswith('volume')])

    @unittest.skipUnless(usable(), 'bwrap cannot create namespaces here')
    def test_a_cache_marked_in_the_future_counts_as_unused(self):
        # The sandbox owns its cache's mtime: a run can set it a century ahead, past every -mmin test.
        ws = self.d / 'ws'; (ws / 'scripts').mkdir(parents=True)
        (ws / 'scripts' / 'sandbox-run.sh').symlink_to(SCRIPT)
        tree = ws / '.worktrees' / 'tree'; tree.mkdir(parents=True)
        ahead = ws / '.worktrees' / 'sandbox' / 'gocache' / 'ahead'; ahead.mkdir(parents=True)
        os.utime(ahead, (time.time() + 100 * 365 * 86400,) * 2)
        # Floor 0 turns the low-disk sweep off, so the three-day sweep alone removes it.
        r = self.run_in(ws / 'scripts' / 'sandbox-run.sh', tree, self.d, SANDBOX_MIN_FREE_GB='0')
        self.assertEqual(r.stdout, 'ok\n', r.stderr)
        self.assertFalse(ahead.exists())

    @unittest.skipUnless(usable(), 'bwrap cannot create namespaces here')
    def test_a_short_disk_sweeps_caches_unused_for_an_hour_oldest_first_and_never_the_runs_own_or_a_held_one(self):
        ws = self.d / 'ws'; (ws / 'scripts').mkdir(parents=True)
        (ws / 'scripts' / 'sandbox-run.sh').symlink_to(SCRIPT)
        tree = ws / '.worktrees' / 'tree'; tree.mkdir(parents=True)
        cache = ws / '.worktrees' / 'sandbox' / 'gocache'
        own = cache / hashlib.sha256(f'{tree}\n'.encode()).hexdigest()[:40]
        # Hours since each cache's last use: the run's own is the oldest, so only its key keeps it.
        hours = {own: 5, cache / 'a': 4, cache / 'b': 3, cache / 'c': 2, cache / 'recent': 0.5}
        for c, h in hours.items():
            (c / 'ro').mkdir(parents=True); (c / 'ro' / 'zz').write_text('x'); (c / 'ro').chmod(0o500)
            os.utime(c, (time.time() - h * 3600,) * 2)
        # A df whose free space is 6 GiB less 1 GiB per cache left, so each removal frees 1 GiB.
        stub = self.d / 'bin'; stub.mkdir()
        (stub / 'df').write_text(f'#!/bin/sh\nn=$(ls {cache} | wc -l)\necho "Filesystem 1024-blocks Used Available Capacity Mounted on"\n'
                                 'echo "stub 0 0 $(( (6 - n) * 1048576 )) 0% /"\n')
        (stub / 'df').chmod(0o755)
        path = f'{stub}:{os.environ["PATH"]}'
        # 1 GiB free under a 2 GiB floor: the oldest other cache goes, which brings the disk to the floor.
        r = self.run_in(ws / 'scripts' / 'sandbox-run.sh', tree, self.d, PATH=path, SANDBOX_MIN_FREE_GB='2')
        self.assertEqual(r.stdout, 'ok\n', r.stderr)
        self.assertEqual(sorted(p.name for p in cache.iterdir()), sorted([own.name, 'b', 'c', 'recent']))
        # A sandbox still running on another tree, its cache marked days ago, as a long test run leaves it.
        busy = ws / '.worktrees' / 'busy'; busy.mkdir()
        held = cache / hashlib.sha256(f'{busy}\n'.encode()).hexdigest()[:40]
        running = subprocess.Popen([str(ws / 'scripts' / 'sandbox-run.sh'), str(busy), '--', 'sleep', '30'], env=self.env(SANDBOX_MIN_FREE_GB='0'),
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(running.wait); self.addCleanup(running.terminate)
        while True:
            if held.is_dir():
                fd = os.open(held, os.O_RDONLY)
                try: fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB); fcntl.flock(fd, fcntl.LOCK_UN)
                except BlockingIOError: break
                finally: os.close(fd)
            self.assertIsNone(running.poll(), 'the busy sandbox ended before it held its cache')
            time.sleep(0.05)
        os.utime(held, (time.time() - 4 * 86400,) * 2)
        # Under a 9 GiB floor every other cache unused for an hour goes, but the one the running sandbox holds,
        # which four days put in reach of both sweeps.
        r = self.run_in(ws / 'scripts' / 'sandbox-run.sh', tree, self.d, PATH=path, SANDBOX_MIN_FREE_GB='9')
        self.assertEqual(r.stdout, 'ok\n', r.stderr)
        self.assertEqual(sorted(p.name for p in cache.iterdir()), sorted([own.name, held.name, 'recent']))

    @unittest.skipUnless(usable(), 'bwrap cannot create namespaces here')
    def test_an_ancestor_mounting_this_skills_checkout_is_the_workspace(self):
        ws = self.d / 'ws'; ws.mkdir(); (ws / 'skills').symlink_to(ROOT)
        tree = ws / '.worktrees' / 'tree'; tree.mkdir(parents=True)
        r = self.run_in(SCRIPT, tree, tree)
        self.assertEqual(r.stdout, 'ok\n', r.stderr)
        self.assertTrue((ws / '.worktrees' / 'sandbox').is_dir())


if __name__ == '__main__':
    unittest.main()
