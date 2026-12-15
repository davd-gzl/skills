"""test-check: coverage of the changed lines by the diff's own tests, and the pin check of each changed test at the base,
over a two-commit Go module."""
import json, os, pathlib, shutil, subprocess, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
SCRIPT = ROOT / 'scripts' / 'test-check'
ENV = {**os.environ, 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@t', 'GIT_COMMITTER_NAME': 't', 'GIT_COMMITTER_EMAIL': 't@t',
       'GOTOOLCHAIN': 'local', 'GOFLAGS': '', 'GOPROXY': 'off'}

BASE = {
    'go.mod': 'module example.com/m\n\ngo 1.21\n',
    'calc/calc.go': 'package calc\n\nfunc Double(x int) int {\n\treturn 2 * x\n}\n',
}
SIGN = '''
// Sign names the sign of x.
func Sign(x int) string {
	if x < 0 {
		return "neg"
	}
	return "nonneg"
}
'''
# Covers the negative branch alone, and fails to build at the base, which has no Sign.
SIGN_NEG_TEST = 'package calc\n\nimport "testing"\n\nfunc TestSignNeg(t *testing.T) {\n\tif Sign(-1) != "neg" {\n\t\tt.Fatal("want neg")\n\t}\n}\n'
SIGN_ALL_TEST = SIGN_NEG_TEST + '\nfunc TestSignNonNeg(t *testing.T) {\n\tif Sign(1) != "nonneg" {\n\t\tt.Fatal("want nonneg")\n\t}\n}\n'
# Tests code the base already has, so it passes there.
DOUBLE_TEST = 'package calc\n\nimport "testing"\n\nfunc TestDouble(t *testing.T) {\n\tif Double(2) != 4 {\n\t\tt.Fatal("want 4")\n\t}\n}\n'
# Spin's body is filled with a return or with FOREVER, a loop that never ends.
SPIN = 'package calc\n\nfunc Spin() int {\n\t%s\n}\n'
# Prints an unended line first, which go test's timeout panic and its PASS line then run into.
SPIN_TEST = ('package calc\n\nimport (\n\t"fmt"\n\t"testing"\n)\n\nfunc TestSpin(t *testing.T) {\n\tfmt.Print(".")\n'
             '\tif Spin() != 1 {\n\t\tt.Fatal("want 1")\n\t}\n}\n')
FOREVER = 'for {\n\t}'
# Sleeps 2s and checks Double, whose argument the head and the base pick apart, so the test changes and the code does not.
SLOW_TEST = ('package calc\n\nimport (\n\t"testing"\n\t"time"\n)\n\nfunc TestSlow(t *testing.T) {\n\ttime.Sleep(2 * time.Second)\n'
             '\tif Double(%d) == 0 {\n\t\tt.Fatal("want nonzero")\n\t}\n}\n')


def git(cwd, *a):
    return subprocess.run(['git', '-C', str(cwd), *a], capture_output=True, text=True, check=True, env=ENV).stdout.strip()


@unittest.skipUnless(shutil.which('go'), 'go is not on PATH')
class TestCheck(unittest.TestCase):
    def setUp(self):
        self.dir = pathlib.Path(tempfile.mkdtemp(prefix='test-check-test-'))
        self.addCleanup(shutil.rmtree, self.dir, True)

    def run_check(self, head_files, *extra, base_files=BASE, env=ENV):
        repo, base, rnd = self.dir / 'repo', self.dir / 'base', self.dir / 'round'
        rnd.mkdir()
        repo.mkdir()
        git(repo, 'init', '-q', '-b', 'main')
        for files in (base_files, head_files):
            for p, text in files.items():
                (repo / p).parent.mkdir(parents=True, exist_ok=True)
                (repo / p).write_text(text)
            git(repo, 'add', '-A'); git(repo, 'commit', '-qm', 'c')
        git(repo, 'worktree', 'add', '-q', '--detach', str(base), 'HEAD~1')
        r = subprocess.run([str(SCRIPT), str(repo), str(base), str(rnd), *extra], capture_output=True, text=True, env=env)
        self.assertNotIn('test-check-pin-', git(repo, 'worktree', 'list'), 'the scratch worktree of the pin check stays behind')
        path = rnd / 'candidates' / 'tests.json'
        cands = json.loads(path.read_text())['candidates'] if path.exists() else None
        return r, cands

    def fake_sandbox(self, warm_cache=True):
        """A stand-in sandbox of backend that logs the warm cache it is given to read and the directories it may
        write, and runs the command in place. Returns the log, the sandbox and a warm cache path."""
        log, sandbox, warm = self.dir / 'sandbox.log', self.dir / 'sandbox', self.dir / 'warm'
        sandbox.write_text(f'#!/bin/sh\n[ "$1" = --supports-warm-cache ] && exit {0 if warm_cache else 1}\n'
                           f'echo "read=$SANDBOX_GOCACHE write=$SANDBOX_RW" >> {log}\necho "bin=$SANDBOX_BIN" >> {log}.bin\n'
                           'shift 2\nexec "$@"\n'); sandbox.chmod(0o755)
        return log, sandbox, warm

    def test_uncovered_branch_and_unpinned_test(self):
        r, cands = self.run_check({'calc/calc.go': BASE['calc/calc.go'] + SIGN, 'calc/sign_test.go': SIGN_NEG_TEST,
                                   'calc/double_test.go': DOUBLE_TEST}, '--pin')
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual([c['index'] for c in cands], [8001, 8002])
        cover, pin = cands
        line = (BASE['calc/calc.go'] + SIGN).splitlines().index('\treturn "nonneg"') + 1
        self.assertEqual((cover['file'], cover['line']), ('calc/calc.go', line))
        self.assertIn(f'line {line} ', cover['summary'] + ' ')
        # Both changed tests of the package run for its coverage, and nothing else of it.
        self.assertIn("go test -run '^(TestDouble|TestSignNeg)$' -coverprofile=<tmp> ./calc: ok", cover['evidence'])
        self.assertEqual((pin['file'], pin['line']), ('calc/double_test.go', 5))
        self.assertIn('TestDouble passes at the base', pin['summary'])
        self.assertIn('--- PASS: TestDouble', pin['evidence'])
        for c in cands:
            self.assertEqual((c['angle'], c['band'], c['checked'], c['run']), ('tests', 'Missing test', True, True))

    def test_without_pin_no_test_runs_at_the_base(self):
        # TestDouble passes at the base, which only a pin run would see.
        r, cands = self.run_check({'calc/calc.go': BASE['calc/calc.go'] + SIGN, 'calc/sign_test.go': SIGN_NEG_TEST,
                                   'calc/double_test.go': DOUBLE_TEST})
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual([c['file'] for c in cands], ['calc/calc.go'])
        self.assertNotIn('at the base', r.stderr)

    def test_covered_and_pinned(self):
        r, cands = self.run_check({'calc/calc.go': BASE['calc/calc.go'] + SIGN, 'calc/sign_test.go': SIGN_ALL_TEST}, '--pin')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(cands, [])

    def test_a_warm_cache_is_built_first_and_named_to_every_sandboxed_run(self):
        log, sandbox, warm = self.fake_sandbox()
        # Two packages sharing a last path element, which one go test -c -o refuses together.
        util = 'package util\n\nfunc F() int {\n\treturn 1\n}\n'
        util_test = 'package util\n\nimport "testing"\n\nfunc TestF(t *testing.T) {\n\tif F() != 1 {\n\t\tt.Fatal("want 1")\n\t}\n}\n'
        r, cands = self.run_check({'calc/calc.go': BASE['calc/calc.go'] + SIGN, 'calc/sign_test.go': SIGN_ALL_TEST,
                                   'a/util/u.go': util, 'a/util/u_test.go': util_test, 'b/util/u.go': util, 'b/util/u_test.go': util_test},
                                  '--sandbox', str(sandbox), '--warm', str(warm), '--pin')
        self.assertEqual((r.returncode, cands), (0, []), r.stderr)
        self.assertIn(':: warm: go test -c over 3 package(s)\n', r.stderr)
        self.assertTrue(any(p.is_file() for p in warm.rglob('*-a')), 'the build left no action output in the cache')
        runs = log.read_text().splitlines()
        # The warm build writes the cache and reads none; every test run after it reads it.
        self.assertEqual(runs[0], f'read= write={warm}')
        self.assertEqual(set(runs[1:]), {f'read={warm} write='})
        r = subprocess.run([str(SCRIPT), str(self.dir), str(self.dir), str(self.dir), '--warm', str(warm)], capture_output=True, text=True, env=ENV)
        self.assertEqual(r.returncode, 2, 'a warm cache with no sandbox to read it')
        self.assertIn('./scripts/test-check <head worktree>', r.stderr, 'refused as a usage error')

    def test_warm_only_builds_the_cache_and_runs_no_test(self):
        log, sandbox, warm = self.fake_sandbox()
        # A caller's bin directory, which the build must not put before the toolchain.
        r, cands = self.run_check({'calc/calc.go': BASE['calc/calc.go'] + SIGN, 'calc/sign_test.go': SIGN_NEG_TEST},
                                  '--sandbox', str(sandbox), '--warm', str(warm), '--warm-only', env={**ENV, 'SANDBOX_BIN': str(self.dir)})
        self.assertEqual((r.returncode, cands), (0, None), r.stderr)
        self.assertIn(':: warm: go test -c over 1 package(s)\n', r.stderr)
        self.assertTrue(any(p.is_file() for p in warm.rglob('*-a')), 'the build left no action output in the cache')
        # The build alone ran: no coverage run read the cache after it.
        self.assertEqual(log.read_text().splitlines(), [f'read= write={warm}'])
        self.assertEqual(pathlib.Path(f'{log}.bin').read_text().splitlines(), ['bin='])
        r = subprocess.run([str(SCRIPT), str(self.dir), str(self.dir), str(self.dir), '--sandbox', str(sandbox), '--warm-only'],
                           capture_output=True, text=True, env=ENV)
        self.assertEqual(r.returncode, 2, 'a warm-only run with no cache to build')
        self.assertIn('./scripts/test-check <head worktree>', r.stderr, 'refused as a usage error')

    def test_no_warm_cache_is_built_without_launcher_support(self):
        log, sandbox, warm = self.fake_sandbox(warm_cache=False)
        r, cands = self.run_check({'calc/calc.go': BASE['calc/calc.go'] + SIGN, 'calc/sign_test.go': SIGN_ALL_TEST},
                                  '--sandbox', str(sandbox), '--warm', str(warm), '--pin')
        self.assertEqual((r.returncode, cands), (0, []), r.stderr)
        self.assertIn(':: warm: skipped, the launcher does not support a warm cache\n', r.stderr)
        self.assertEqual(list(warm.iterdir()), [])
        self.assertFalse(any(l.endswith(f'write={warm}') for l in log.read_text().splitlines()))

    def test_warm_only_reports_unavailable_launcher(self):
        _, sandbox, warm = self.fake_sandbox()
        sandbox.write_text('#!/bin/sh\necho launcher-unavailable >&2\nexit 2\n')
        result, _ = self.run_check(
            {'calc/calc.go': BASE['calc/calc.go'] + SIGN, 'calc/sign_test.go': SIGN_NEG_TEST},
            '--sandbox', str(sandbox), '--warm', str(warm), '--warm-only',
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn('could not check warm-cache support: launcher-unavailable', result.stderr)

    def test_a_test_that_never_ends_at_the_base_times_out_and_pins(self):
        # Spin loops forever at the base; the head returns, so the changed test passes there and hangs at the base.
        r, cands = self.run_check({'calc/spin.go': SPIN % 'return 1', 'calc/spin_test.go': SPIN_TEST},
                                  '--pin', base_files={**BASE, 'calc/spin.go': SPIN % FOREVER}, env={**ENV, 'TEST_CHECK_TIMEOUT': '3s'})
        self.assertEqual((r.returncode, cands), (0, []), r.stderr)
        self.assertIn(':: ./calc: TestSpin times out after 3s at the base\n', r.stderr)

    def test_a_test_slow_at_both_sides_is_unsettled(self):
        # TestSlow outlasts the timeout at the base and the head alike, so nothing says whether it pins.
        r, cands = self.run_check({'calc/slow_test.go': SLOW_TEST % 4}, '--pin', base_files={**BASE, 'calc/slow_test.go': SLOW_TEST % 2},
                                  env={**ENV, 'TEST_CHECK_TIMEOUT': '1s'})
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual([(c['file'], c['summary']) for c in cands],
                         [('calc/slow_test.go', 'TestSlow runs past 1s at the base and does not pass within it at the head, so whether it pins the change is unsettled')])
        self.assertIn('panic: test timed out after 1s', cands[0]['evidence'])

    def test_a_zero_timeout_is_a_go_duration(self):
        # go test reads -timeout 0 as no timeout at all.
        r, cands = self.run_check({'calc/calc.go': BASE['calc/calc.go'] + SIGN, 'calc/sign_test.go': SIGN_ALL_TEST},
                                  '--pin', env={**ENV, 'TEST_CHECK_TIMEOUT': '0'})
        self.assertEqual((r.returncode, cands), (0, []), r.stderr)

    def test_a_timeout_that_is_no_go_duration_is_refused(self):
        r, cands = self.run_check({'calc/spin.go': SPIN % 'return 1', 'calc/spin_test.go': SPIN_TEST},
                                  '--pin', env={**ENV, 'TEST_CHECK_TIMEOUT': '120'})
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn('''go test refuses TEST_CHECK_TIMEOUT '120': invalid value "120" for flag -timeout''', r.stderr)
        self.assertIsNone(cands)

    def test_a_timeout_is_refused_under_a_go_mod_naming_a_newer_go(self):
        # The temp directory sits below a go.mod needing go 1.99, which GOTOOLCHAIN=auto would switch to, and GOPROXY=off
        # fails to fetch, before parsing any flag.
        tmp = self.dir / 'newer' / 'tmp'
        tmp.mkdir(parents=True)
        (tmp.parent / 'go.mod').write_text('module newer\n\ngo 1.99\n')
        r, cands = self.run_check({'calc/spin.go': SPIN % 'return 1', 'calc/spin_test.go': SPIN_TEST},
                                  '--pin', env={**ENV, 'GOTOOLCHAIN': 'auto', 'TMPDIR': str(tmp), 'TEST_CHECK_TIMEOUT': '120'})
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn('invalid value "120" for flag -timeout', r.stderr)

    def test_a_test_skipped_at_the_base_does_not_pin(self):
        # Ready is false at the base, where TestReady skips, and true at the head.
        ready = 'package calc\n\nfunc Ready() bool {\n\treturn %s\n}\n'
        ready_test = 'package calc\n\nimport "testing"\n\nfunc TestReady(t *testing.T) {\n\tif !Ready() {\n\t\tt.Skip("not ready")\n\t}\n}\n'
        r, cands = self.run_check({'calc/ready.go': ready % 'true', 'calc/ready_test.go': ready_test},
                                  '--pin', base_files={**BASE, 'calc/ready.go': ready % 'false'})
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual([(c['file'], c['summary']) for c in cands],
                         [('calc/ready_test.go', 'TestReady is skipped or never run at the base, so it does not pin the change')])
        self.assertIn('--- SKIP: TestReady', cands[0]['evidence'])

    def test_no_go_change(self):
        r, cands = self.run_check({'README.md': 'x\n'})
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIsNone(cands)


if __name__ == '__main__':
    unittest.main()
