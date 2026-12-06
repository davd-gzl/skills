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


def git(cwd, *a):
    return subprocess.run(['git', '-C', str(cwd), *a], capture_output=True, text=True, check=True, env=ENV).stdout.strip()


@unittest.skipUnless(shutil.which('go'), 'go is not on PATH')
class TestCheck(unittest.TestCase):
    def setUp(self):
        self.dir = pathlib.Path(tempfile.mkdtemp(prefix='test-check-test-'))
        self.addCleanup(shutil.rmtree, self.dir, True)

    def run_check(self, head_files):
        repo, base, rnd = self.dir / 'repo', self.dir / 'base', self.dir / 'round'
        rnd.mkdir()
        repo.mkdir()
        git(repo, 'init', '-q', '-b', 'main')
        for files in (BASE, head_files):
            for p, text in files.items():
                (repo / p).parent.mkdir(parents=True, exist_ok=True)
                (repo / p).write_text(text)
            git(repo, 'add', '-A'); git(repo, 'commit', '-qm', 'c')
        git(repo, 'worktree', 'add', '-q', '--detach', str(base), 'HEAD~1')
        r = subprocess.run([str(SCRIPT), str(repo), str(base), str(rnd)], capture_output=True, text=True, env=ENV)
        self.assertNotIn('test-check-pin-', git(repo, 'worktree', 'list'), 'the scratch worktree of the pin check stays behind')
        path = rnd / 'candidates' / 'tests.json'
        cands = json.loads(path.read_text())['candidates'] if path.exists() else None
        return r, cands

    def test_uncovered_branch_and_unpinned_test(self):
        r, cands = self.run_check({'calc/calc.go': BASE['calc/calc.go'] + SIGN, 'calc/sign_test.go': SIGN_NEG_TEST,
                                   'calc/double_test.go': DOUBLE_TEST})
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

    def test_covered_and_pinned(self):
        r, cands = self.run_check({'calc/calc.go': BASE['calc/calc.go'] + SIGN, 'calc/sign_test.go': SIGN_ALL_TEST})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(cands, [])

    def test_no_go_change(self):
        r, cands = self.run_check({'README.md': 'x\n'})
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIsNone(cands)


if __name__ == '__main__':
    unittest.main()
