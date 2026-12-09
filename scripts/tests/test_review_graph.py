"""review-graph: the zones a change's Go and Gno functions fall into, and the counts each zone carries, on a fixture
whose calls, shared state and copies are known."""
import json, os, pathlib, shutil, subprocess, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
TOOL = ROOT / 'scripts' / 'review-graph'

# Weigh's body, long enough for jscpd's default token floor, copied into weighOld in another package.
LOOP = '''	total := 0
	for i, x := range xs {
		if x%2 == 0 {
			total += x * i
		} else {
			total -= x
		}
		if total > 1000 {
			total = total / 3
		}
	}
	return total
'''

GO_BASE = {
    'go.mod': 'module example.com/fx\n\ngo 1.22\n',
    'p/counter.go': '''package p

var total int

type Counter struct{ n, last int }

type Adder interface{ Add(x int) }

func (c *Counter) Add(x int) {
	c.n += x
	c.last = x
}

func (c *Counter) Reset() { c.n = 0 }

func Sum(xs []int) int {
	c := &Counter{last: -1}
	for _, x := range xs {
		c.Add(x)
	}
	return c.n
}

func Report() int { return Sum([]int{1, 2}) }

// Feed reaches Add through the interface alone: no Counter flows to it here.
func Feed(a Adder) { a.Add(1) }
''',
    'p/parse.go': '''package p

func Parse(s string) int {
	return len(trim(s))
}

func trim(s string) string { return s }

func Weigh(xs []int) int {
''' + LOOP + '}\n',
    'q/old.go': 'package q\n\nfunc weighOld(xs []int) int {\n' + LOOP + '}\n',
    # Callers under a tests/ directory are test code, never counted.
    'tests/use.go': 'package tests\n\nimport "example.com/fx/p"\n\nfunc Use() int { return p.Report() }\n',
}

GO_HEAD = {
    'p/counter.go': GO_BASE['p/counter.go'].replace('\tc.n += x\n', '\tc.n += x\n\ttotal += x\n'),
    'p/parse.go': GO_BASE['p/parse.go'].replace('len(trim(s))', 'len(trim(s)) + 1').replace('{ return s }', '{ return s + "" }')
        .replace('return total\n}', 'return total + 1\n}'),
    'q/old.go': GO_BASE['q/old.go'].replace('return total\n}', 'return total + 1\n}'),
    'p/counter_test.go': 'package p\n\nfunc helper() { Report() }\n',
}

GNO_BASE = {
    'gno/util/gnomod.toml': 'module = "gno.land/p/fx/util"\ngno = "0.9"\n',
    'gno/util/util.gno': '''package util

func Double(n int) int { return n * 2 }

func Half(n int) int { return n / 2 }
''',
    # A package under tests/ is never loaded: this one, which fails to type-check, never reaches skipped.
    'gno/tests/uses/gnomod.toml': 'module = "gno.land/r/fx/uses"\ngno = "0.9"\n',
    'gno/tests/uses/uses.gno': 'package uses\n\nimport "gno.land/p/fx/util"\n\nfunc Use() int { return util.Double(\"x\") }\n',
    'gno/counter/gnomod.toml': 'module = "gno.land/r/fx/counter"\ngno = "0.9"\n',
    'gno/counter/counter.gno': '''package counter

import "gno.land/p/fx/util"

var count int

func init(cur realm) { count = 1 }

func Incr(cur realm) {
	count++
}

func Reset(cur realm) { count = 0 }

func Render(path string) string {
	return show(util.Double(count))
}

func show(n int) string { return "" }
''',
}

GNO_HEAD = {
    'gno/util/util.gno': GNO_BASE['gno/util/util.gno'].replace('n * 2', 'n + n').replace('n / 2', 'n >> 1'),
    'gno/counter/counter.gno': GNO_BASE['gno/counter/counter.gno']
        .replace('var count int\n', 'var count int\n\nvar label = "c"\n')
        .replace('\tcount++\n', '\tcount++\n\tcount = util.Double(count)\n'),
    'gno/counter/counter_filetest.gno': 'package main\n\nfunc main() { println(1) }\n',
}


def repo(base, head):
    d = pathlib.Path(tempfile.mkdtemp())
    git = lambda *a: subprocess.run(['git', '-C', str(d), *a], check=True, capture_output=True, text=True).stdout.strip()
    git('init', '-q'); git('config', 'user.email', 't@t'); git('config', 'user.name', 't')
    for files in (base, head):
        for name, text in files.items():
            (d / name).parent.mkdir(parents=True, exist_ok=True); (d / name).write_text(text)
        git('add', '-A'); git('commit', '-qm', 'c')
    return d, git('rev-parse', 'HEAD~1')


@unittest.skipUnless(shutil.which('go') and (os.environ.get('REVIEW_GRAPH_JSCPD') or shutil.which('npx')), 'go or npx is not on PATH')
class Graph(unittest.TestCase):
    maxDiff = None

    def run_tool(self, base, head):
        d, sha = repo(base, head)
        self.addCleanup(shutil.rmtree, d)
        r = subprocess.run(['go', 'run', '.', str(d), sha], cwd=TOOL, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out['base'], sha)
        return out

    def zones(self, out):
        """Each zone as its changed functions' short names, mapped to its counts."""
        return {tuple(f['name'].rsplit('/', 1)[-1] for f in z['functions']): z['counts'] for z in out['zones']}

    def test_go_zones_follow_calls_state_and_copies(self):
        out = self.run_tool(GO_BASE, GO_HEAD)
        self.assertEqual(self.zones(out), {
            # Sum calls Add, Feed reaches it through Adder by cha alone, Report calls Sum: two callers, two levels.
            # Reset writes Counter.n too. total and Counter.last are Add's alone: Sum's last: -1 writes its own new Counter.
            ('p.*Counter.Add',): {'changed_functions': 1, 'changed_lines': 1, 'callers_in': 2, 'dependencies_out': 0,
                                  'shared_state': 1, 'propagation_depth': 2, 'copies': 0},
            # Parse calls trim, both changed: a call inside the zone is neither a caller in nor a dependency out.
            ('p.Parse', 'p.trim'): {'changed_functions': 2, 'changed_lines': 4, 'callers_in': 0, 'dependencies_out': 0,
                                    'shared_state': 0, 'propagation_depth': 0, 'copies': 0},
            # No call joins Weigh and its copy weighOld in another package, the clone alone.
            ('p.Weigh', 'q.weighOld'): {'changed_functions': 2, 'changed_lines': 4, 'callers_in': 0,
                                        'dependencies_out': 0, 'shared_state': 0, 'propagation_depth': 0, 'copies': 2},
        })
        self.assertEqual(out['unplaced'], {}, 'a changed test file counts nowhere')
        self.assertEqual(out['skipped'], [])

    def test_gno_type_checks_with_the_shims_and_follows_imports(self):
        out = self.run_tool(GNO_BASE, GNO_HEAD)
        self.assertEqual(out['skipped'], [], 'init(cur realm) and realm type-check as gotypecheck.go has them')
        self.assertEqual(self.zones(out), {
            # init, Incr and Reset all write count, two state edges against Incr's one call into Double, so Incr
            # joins the writers and Double its callers; Incr's call still counts on both sides, across packages.
            ('counter.Incr',): {'changed_functions': 1, 'changed_lines': 1, 'callers_in': 0, 'dependencies_out': 1,
                                'shared_state': 1, 'propagation_depth': 0, 'copies': 0},
            # Half shares nothing with Double but its file, which is enough where nothing else places it.
            ('util.Double', 'util.Half'): {'changed_functions': 2, 'changed_lines': 4, 'callers_in': 2,
                                           'dependencies_out': 0, 'shared_state': 0, 'propagation_depth': 1,
                                           'copies': 0},
        })
        self.assertEqual(out['unplaced'], {'gno/counter/counter.gno': 2}, 'the new package-level var and its blank line')


if __name__ == '__main__':
    unittest.main()
