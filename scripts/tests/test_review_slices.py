"""review-slices: each changed function at the head and the merge base, its removed lines, its callers and the callees
its package defines, tests left out, in Go, Python and TypeScript alike."""
import pathlib, subprocess, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent

BASE = 'package p\n\nfunc F(x int) int {\n\treturn h(x)\n}\n\nfunc h(x int) int { return x }\n'
HEAD = 'package p\n\nfunc F(x int) int {\n\tif x < 0 {\n\t\treturn 0\n\t}\n\treturn h(x) + 1\n}\n\nfunc h(x int) int { return x }\n'
CALLER = 'package p\n\nfunc G() int {\n\treturn F(3)\n}\n'

PY_BASE = 'class A:\n    def __init__(self):\n        self.n = 0\n\n\nclass B:\n    def __init__(self):\n        self.n = 1\n\n    def total(\n        self,\n        k,\n    ):\n        return clamp(k)\n\n\ndef clamp(k): return k\n'
PY_HEAD = PY_BASE.replace('        self.n = 1\n', '        self.n = 2\n').replace('        return clamp(k)\n', '        if k < 0:\n            return 0\n        # the sum\n\n        return clamp(k) + self.n\n')
PY_CALLER = 'from p.a import B\n\n\ndef run():\n    return B().total(3)\n'

TS_BASE = 'export function total(k: number): number {\n  return clamp(k);\n}\n\nexport const clamp = (k: number) => k;\n\nexport class Box {\n  size(n: number): number {\n    return n;\n  }\n}\n'
TS_HEAD = TS_BASE.replace('  return clamp(k);\n', '  if (k < 0) {\n    return 0;\n  }\n  return clamp(k) + 1;\n').replace('    return n;\n', '    return n * 2;\n')
TS_CALLER = 'import { total } from "./a";\n\nexport const view = () => total(3);\n'


class Slices(unittest.TestCase):
    def build(self, base, head):
        """A repository whose two commits hold base and head, each a {path: text}; returns the pack written over them."""
        repo = pathlib.Path(tempfile.mkdtemp()); self.addCleanup(lambda: subprocess.run(['rm', '-rf', str(repo)]))
        git = lambda *a: subprocess.run(['git', '-C', str(repo), *a], check=True, capture_output=True, text=True).stdout.strip()
        git('init', '-q'); git('config', 'user.email', 't@t'); git('config', 'user.name', 't')
        shas = []
        for files in (base, head):
            for path, text in files.items():
                (repo / path).parent.mkdir(parents=True, exist_ok=True); (repo / path).write_text(text)
            git('add', '-A'); git('commit', '-qm', 'c'); shas.append(git('rev-parse', 'HEAD'))
        out = repo / 'slices.md'
        r = subprocess.run([str(ROOT / 'scripts' / 'review-slices.py'), str(repo), *shas, str(out)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return out.read_text().replace('\t', '')

    def test_a_changed_function_comes_with_both_bodies_its_callers_and_its_callees(self):
        text = self.build({'p/a.go': BASE, 'p/g.go': CALLER}, {'p/a.go': HEAD, 'p/a_test.go': 'package p\n\nfunc TestF(t *T) { F(1) }\n'})
        self.assertIn('## p/a.go: F', text)
        self.assertIn('### At the head\n```go\nfunc F(x int) int {\nif x < 0 {', text)
        self.assertIn('### At the merge base\n```go\nfunc F(x int) int {\nreturn h(x)\n}', text)
        self.assertIn('- p/g.go:4:return F(3)', text)
        self.assertIn('- p/a.go:10:func h(x int) int { return x }', text)
        self.assertIn('## p/a.go: removed lines\n```go\nreturn h(x)\n```', text)
        self.assertNotIn('TestF', text, 'a test is no slice, and calls from it are no callers')

    def test_a_python_method_takes_its_class_s_body_its_callers_and_its_callees(self):
        text = self.build({'p/a.py': PY_BASE, 'p/run.py': PY_CALLER},
                          {'p/a.py': PY_HEAD, 'p/test_a.py': 'from p.a import B\n\n\ndef test_total():\n    B().total(1)\n'})
        self.assertIn('## p/a.py: total', text)
        self.assertIn('### At the head\n```python\n    def total(\n        self,\n        k,\n    ):\n        if k < 0:', text)
        self.assertIn('        return clamp(k) + self.n\n```', text, 'a comment and a blank line inside the body do not end it')
        self.assertIn('### At the merge base\n```python\n    def total(\n        self,\n        k,\n    ):\n        return clamp(k)\n```', text)
        self.assertIn('### At the head\n```python\n    def __init__(self):\n        self.n = 2\n```', text, "B's __init__, the one the diff touched, never A's")
        self.assertIn('- p/run.py:5:    return B().total(3)', text)
        self.assertIn('- p/a.py:', text); self.assertIn(':def clamp(k): return k', text)
        self.assertNotIn('test_total', text, 'a test is no slice, and calls from it are no callers')

    def test_a_typescript_function_and_method_take_their_bodies_their_callers_and_their_callees(self):
        text = self.build({'web/a.ts': TS_BASE, 'web/view.tsx': TS_CALLER},
                          {'web/a.ts': TS_HEAD, 'web/a.test.ts': 'import { total } from "./a";\n\ntest("t", () => total(1));\n'})
        self.assertIn('## web/a.ts: total', text)
        self.assertIn('### At the head\n```ts\nexport function total(k: number): number {\n  if (k < 0) {\n    return 0;\n  }\n  return clamp(k) + 1;\n}\n```', text)
        self.assertIn('### At the merge base\n```ts\nexport function total(k: number): number {\n  return clamp(k);\n}\n```', text)
        self.assertIn('## web/a.ts: size', text)
        self.assertIn('### At the head\n```ts\n  size(n: number): number {\n    return n * 2;\n  }\n```', text)
        self.assertIn('- web/view.tsx:3:export const view = () => total(3);', text)
        self.assertIn(':export const clamp = (k: number) => k;', text)
        self.assertNotIn('## web/a.ts: if', text, 'a keyword opens no function')
        self.assertNotIn('test("t"', text, 'a test is no slice, and calls from it are no callers')

    def test_python_spans_take_their_decorators_and_pass_a_string_at_column_zero_and_two_same_named_methods_pair_by_rank(self):
        base = 'import x\n\n\n@login_required\ndef q():\n    s = """\nSELECT 1\n"""\n    return run(s)\n\n\nclass A:\n    def __init__(self):\n        self.a = 0\n\n\nclass B:\n    def __init__(self):\n        self.b = 0\n'
        head = base.replace('@login_required\n', '').replace('    return run(s)\n', '    return run(s, 1)\n').replace('        self.b = 0\n', '        self.b = 0\n        self.c = 1\n')
        text = self.build({'p/q.py': base}, {'p/q.py': head})
        self.assertIn('### At the head\n```python\ndef q():\n    s = """\nSELECT 1\n"""\n    return run(s, 1)\n```', text)
        self.assertIn('### At the merge base\n```python\n@login_required\ndef q():', text)
        self.assertEqual(text.count('## p/q.py: __init__'), 1, "only B's __init__ changed")
        self.assertIn('### At the head\n```python\n    def __init__(self):\n        self.b = 0\n        self.c = 1\n```\n### At the merge base\n```python\n    def __init__(self):\n        self.b = 0\n```', text)

    def test_typescript_arrows_without_a_brace_body_and_getters_end_where_their_body_does(self):
        base = 'export const View = ({ a }: Props) => (\n  <div>{a}</div>\n)\n\nexport const c = (x: number) => x + 1\n\nexport const f = (a: number) =>\n  a + 1\n\nexport function d(x: number): number {\n  return c(x)\n}\n\nexport class K {\n  get v(): number {\n    return 1\n  }\n  run() {\n    setTimeout(function () {\n      tick()\n    })\n  }\n}\n'
        head = base.replace('<div>{a}</div>', '<span>{a}</span>').replace('  return c(x)\n', '  return c(x) * 2\n').replace('    return 1\n', '    return 2\n').replace('  a + 1\n', '  a + 2\n').replace('      tick()\n', '      tick(1)\n')
        text = self.build({'w/a.tsx': base}, {'w/a.tsx': head})
        self.assertIn('### At the head\n```ts\nexport const View = ({ a }: Props) => (\n  <span>{a}</span>\n)\n```', text)
        self.assertIn('### At the head\n```ts\nexport const f = (a: number) =>\n  a + 2\n```', text)
        self.assertIn('### At the head\n```ts\nexport function d(x: number): number {\n  return c(x) * 2\n}\n```', text)
        self.assertNotIn('## w/a.tsx: c\n', text, 'a one-line arrow with no semicolon ends on its line')
        self.assertIn('### At the head\n```ts\n  get v(): number {\n    return 2\n  }\n```', text)
        self.assertIn('## w/a.tsx: run', text); self.assertNotIn('## w/a.tsx: setTimeout', text, 'a call taking a callback opens no function')

    def test_a_stub_or_a_parenthesised_value_stays_on_its_line_and_a_method_taking_a_callback_type_is_sliced(self):
        go = 'package p\n\nfunc add(a, b int) int\n\nfunc F() int {\n\treturn 1\n}\n'
        text = self.build({'p/a.go': go}, {'p/a.go': go.replace('return 1', 'return 2')})
        self.assertNotIn('## p/a.go: add', text, 'a body-less stub holds no other function')
        ts = 'const total = (2 + 3) * 2\n\nexport class E {\n  on(cb: (x: number) => void) {\n    this.cbs.push(cb)\n  }\n}\n\nexport function g(y: number) {\n  return y\n}\n'
        text = self.build({'w/a.ts': ts}, {'w/a.ts': ts.replace('return y\n', 'return y + 1\n').replace('push(cb)', 'unshift(cb)')})
        self.assertNotIn('## w/a.ts: total', text, 'a value in parentheses is no function')
        self.assertIn('## w/a.ts: on\n### At the head\n```ts\n  on(cb: (x: number) => void) {\n    this.cbs.unshift(cb)\n  }\n```', text)

    def test_a_component_closing_its_props_at_column_zero_runs_to_its_lone_brace_and_a_long_one_is_named_by_its_lines(self):
        page = lambda n, x: f'export const Page = ({{\n  a,\n}}: Props) => {{\n' + '  use(a)\n' * n + f'  return {x}\n}}\n'
        text = self.build({'web/p.tsx': page(3, 1)}, {'web/p.tsx': page(3, 2)})
        self.assertIn('### At the head\n```ts\nexport const Page = ({\n  a,\n}: Props) => {\n  use(a)\n  use(a)\n  use(a)\n  return 2\n}\n```', text)
        text = self.build({'web/p.tsx': page(200, 1)}, {'web/p.tsx': page(200, 2)})
        self.assertIn('### At the head\n205 lines, web/p.tsx:1-205 at the head\n### At the merge base\n205 lines, web/p.tsx:1-205 at the merge base', text)


if __name__ == '__main__':
    unittest.main()
