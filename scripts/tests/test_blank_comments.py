"""blank-comments.py: every comment goes through its language's own tooling, a comment-looking string stays, lines keep their numbers."""
import importlib.util, os, pathlib, shutil, subprocess, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
SCRIPT = ROOT / 'scripts' / 'blank-comments.py'
spec = importlib.util.spec_from_file_location('blank_comments', SCRIPT)
bc = importlib.util.module_from_spec(spec); spec.loader.exec_module(bc)

GO = '''package a

// A says hello.
/* a block
   over two lines */
func A() string {
\ts := "http://x // not a comment" // trailing
\tr := `/* raw */ // raw`
\tn := 1 /* inline */ + 2
\treturn s + r + string(rune('/')) + string(rune(n))
}
'''
GO_WANT = '''package a




func A() string {
\ts := "http://x // not a comment"
\tr := `/* raw */ // raw`
\tn := 1              + 2
\treturn s + r + string(rune('/')) + string(rune(n))
}
'''
PY = '''#!/usr/bin/env python3
"""Module docstring."""
import re  # trailing
URL = "http://x # not a comment"


class C:
    """Class
    docstring."""
    def f(self):
        \'\'\'Function docstring.\'\'\'
        x = "kept, not a docstring"
        return x  # why
'''
PY_WANT = '''#!/usr/bin/env python3

import re
URL = "http://x # not a comment"


class C:


    def f(self):

        x = "kept, not a docstring"
        return x
'''
JS = '''#!/usr/bin/env node
// header
const a = '// in a string'; // trailing
const t = `${a} // template text ${'/* in */'} more`;
const re = /\\/\\//g; /* block */
const d = 4 / 2 / 1; // after a division
'''
JS_WANT = '''#!/usr/bin/env node

const a = '// in a string';
const t = `${a} // template text ${'/* in */'} more`;
const re = /\\/\\//g;
const d = 4 / 2 / 1;
'''
TSX = '''export const P = (n: number): JSX.Element => (
  // a comment
  <p title="// attr">// jsx text {n /* inner */}</p>
);
'''
TSX_WANT = '''export const P = (n: number): JSX.Element => (

  <p title="// attr">// jsx text {n            }</p>
);
'''
SH = '''#!/bin/sh
# a full-line comment
echo hi # a trailing one stays on the full-line rule
'''
SH_WANT = '''#!/bin/sh

echo hi # a trailing one stays on the full-line rule
'''


DIRECTIVES = '''//go:build linux
// +build linux

// Package c says hello.
package c

// #include <stdio.h>
// static void hi(void) { puts("hi"); }
import "C"

//go:generate stringer -type=T
//line gen.go:1
//export Hi
func Hi() { C.hi() } // trailing
'''
DIRECTIVES_WANT = '''//go:build linux
// +build linux


package c

// #include <stdio.h>
// static void hi(void) { puts("hi"); }
import "C"

//go:generate stringer -type=T
//line gen.go:1
//export Hi
func Hi() { C.hi() }
'''
MJS = '''// gone
run(); // a trailing one
'''


class Blank(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = pathlib.Path(tempfile.mkdtemp(prefix='blank-comments-test-'))
        src = cls.dir / 'src'; src.mkdir()
        for name, text in {'a.go': GO, 'b.gno': GO, 'c.py': PY, 'd.js': JS, 'e.tsx': TSX, 'f.sh': SH,
                           'g.mjs': MJS, 'h.go': DIRECTIVES}.items():
            (src / name).write_text(text)
        subprocess.run(['git', '-C', str(src), 'init', '-q'], check=True)
        subprocess.run(['git', '-C', str(src), 'add', '.'], check=True)
        cls.dst = cls.dir / 'dst'
        cls.res = subprocess.run([str(SCRIPT), str(src), str(cls.dst)], capture_output=True, text=True)
        cls.ts = bc.typescript()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir, True)

    def out(self, name):
        return (self.dst / name).read_text()

    def test_the_output_line_keeps_its_layout(self):
        self.assertEqual(self.res.returncode, 0, self.res.stderr)
        self.assertEqual(self.res.stdout.splitlines()[-1], f'{self.dst}: 8 files blanked, line counts kept')

    @unittest.skipUnless(shutil.which('go'), 'go is not on PATH')
    def test_go_and_gno_go_through_go_scanner(self):
        self.assertEqual(self.out('a.go'), GO_WANT)
        self.assertEqual(self.out('b.gno'), GO_WANT)

    @unittest.skipUnless(shutil.which('go'), 'go is not on PATH')
    def test_go_directives_and_the_cgo_preamble_stay(self):
        self.assertEqual(self.out('h.go'), DIRECTIVES_WANT)

    def test_typescript_comes_from_the_global_npm_root_alone(self):
        g = subprocess.run(['npm', 'root', '-g'], capture_output=True, text=True).stdout.strip() if shutil.which('npm') else ''
        self.assertEqual(self.ts, os.path.join(g, 'typescript') if self.ts else None)
        if not self.ts:
            self.assertIn('3 JavaScript and TypeScript file(s) on the full-line rule, no typescript package found', self.res.stderr)

    def test_an_mjs_file_without_the_tool_keeps_the_full_line_rule(self):
        self.assertEqual(self.out('g.mjs'), '\nrun();\n' if self.ts else '\nrun(); // a trailing one\n')

    def test_python_loses_comments_and_docstrings_and_keeps_strings(self):
        self.assertEqual(self.out('c.py'), PY_WANT)

    def test_javascript_keeps_slashes_in_strings_templates_and_regexes(self):
        if not self.ts: self.skipTest('no typescript package on this machine')
        self.assertEqual(self.out('d.js'), JS_WANT)

    def test_tsx_keeps_jsx_text_and_attributes(self):
        if not self.ts: self.skipTest('no typescript package on this machine')
        self.assertEqual(self.out('e.tsx'), TSX_WANT)

    def test_a_language_with_no_tool_keeps_the_full_line_rule(self):
        self.assertEqual(self.out('f.sh'), SH_WANT)

    def test_every_file_keeps_its_line_count(self):
        for name, text in {'a.go': GO, 'c.py': PY, 'd.js': JS, 'e.tsx': TSX, 'f.sh': SH}.items():
            self.assertEqual(self.out(name).count('\n'), text.count('\n'), name)


class Ranges(unittest.TestCase):
    def test_a_trailing_comment_leaves_no_whitespace_and_crlf_survives(self):
        self.assertEqual(bc.blank_ranges(b'x = 1  # c\r\ny\r\n', [(7, 10)]), b'x = 1\r\ny\r\n')

    def test_a_block_over_lines_keeps_every_newline(self):
        self.assertEqual(bc.blank_ranges(b'a /* 1\n2\n3 */ b\n', [(2, 13)]), b'a\n\n     b\n')

    def test_a_python_file_tokenize_refuses_takes_the_full_line_rule(self):
        d = pathlib.Path(tempfile.mkdtemp(prefix='blank-comments-test-')); self.addCleanup(shutil.rmtree, d, True)
        (d / 'src').mkdir(); (d / 'src' / 'bad.py').write_text('# gone\nx = (1,  # kept\n')
        r = subprocess.run([str(SCRIPT), str(d / 'src'), str(d / 'dst')], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('1 Python file(s) on the full-line rule', r.stderr)
        self.assertEqual((d / 'dst' / 'bad.py').read_text(), '\nx = (1,  # kept\n')


if __name__ == '__main__':
    unittest.main()
