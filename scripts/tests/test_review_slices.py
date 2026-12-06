"""review-slices: each changed function at the head and the merge base, its removed lines, its callers and the callees
its package defines, tests left out."""
import pathlib, subprocess, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent

BASE = 'package p\n\nfunc F(x int) int {\n\treturn h(x)\n}\n\nfunc h(x int) int { return x }\n'
HEAD = 'package p\n\nfunc F(x int) int {\n\tif x < 0 {\n\t\treturn 0\n\t}\n\treturn h(x) + 1\n}\n\nfunc h(x int) int { return x }\n'
CALLER = 'package p\n\nfunc G() int {\n\treturn F(3)\n}\n'


class Slices(unittest.TestCase):
    def setUp(self):
        self.repo = pathlib.Path(tempfile.mkdtemp()); self.addCleanup(lambda: subprocess.run(['rm', '-rf', str(self.repo)]))
        git = lambda *a: subprocess.run(['git', '-C', str(self.repo), *a], check=True, capture_output=True, text=True).stdout.strip()
        git('init', '-q'); git('config', 'user.email', 't@t'); git('config', 'user.name', 't')
        (self.repo / 'p').mkdir()
        (self.repo / 'p' / 'a.go').write_text(BASE); (self.repo / 'p' / 'g.go').write_text(CALLER)
        git('add', '-A'); git('commit', '-qm', 'base'); self.base = git('rev-parse', 'HEAD')
        (self.repo / 'p' / 'a.go').write_text(HEAD)
        (self.repo / 'p' / 'a_test.go').write_text('package p\n\nfunc TestF(t *T) { F(1) }\n')
        git('add', '-A'); git('commit', '-qm', 'head'); self.head = git('rev-parse', 'HEAD')

    def test_a_changed_function_comes_with_both_bodies_its_callers_and_its_callees(self):
        out = self.repo / 'slices.md'
        r = subprocess.run([str(ROOT / 'scripts' / 'review-slices.py'), str(self.repo), self.base, self.head, str(out)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        text = out.read_text()
        self.assertIn('## p/a.go: F', text)
        self.assertIn('### At the head\n```go\nfunc F(x int) int {\n\tif x < 0 {', text)
        self.assertIn('### At the merge base\n```go\nfunc F(x int) int {\n\treturn h(x)\n}', text)
        self.assertIn('- p/g.go:4:\treturn F(3)'.replace('\t', ''), text.replace('\t', ''))
        self.assertIn('- p/a.go:10:func h(x int) int { return x }', text)
        self.assertIn('## p/a.go: removed lines\n```go\n\treturn h(x)\n```', text)
        self.assertNotIn('TestF', text, 'a test is no slice, and calls from it are no callers')


if __name__ == '__main__':
    unittest.main()
