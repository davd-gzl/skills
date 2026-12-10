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


# One Go module, each file a case the diff reader or the graph once got wrong.
EDGE_BASE = {
    'go.mod': 'module ex\n\ngo 1.22\n',
    # Head deletes g, the file's last function: f, above it, stays untouched.
    'p/x.go': 'package p\n\nfunc f() int {\n\treturn 1\n}\n\nfunc g() int {\n\treturn 2\n}\n',
    # git C-quotes a non-ASCII path in the diff header.
    'p/café.go': 'package p\n\nfunc Cafe() int { return 1 }\n',
    # Head adds the content line '++ x', which the diff prints as '+++ x'.
    'p/raw.go': 'package p\n\nvar banner = `\nx\n`\n\nfunc Second() int { return 1 }\n',
    'p/seen.go': 'package p\n\nvar seen = map[string]int{}\n\nfunc Mark(k string) { seen[k] = 1 }\n\nfunc Bump(k string) { seen[k]++ }\n',
    'p/handle.go': 'package p\n\ntype S struct{}\n\nfunc (s *S) handle() int { return 1 }\n\n'
                   'func run(f func() int) int { return f() }\n\nfunc Use(s *S) int { return run(s.handle) }\n',
    # r is ill-typed only through its import.
    'broken/b.go': 'package broken\n\nfunc P() int { return "x" }\n',
    'r/r.go': 'package r\n\nimport "ex/broken"\n\nfunc R() int {\n\treturn broken.P()\n}\n',
}

EDGE_HEAD = {
    'p/x.go': 'package p\n\nfunc f() int {\n\treturn 1\n}\n',
    'p/café.go': 'package p\n\nfunc Cafe() int { return 2 }\n',
    'p/raw.go': 'package p\n\nvar banner = `\nx\n++ x\n`\n\nfunc Second() int { return 2 }\n',
    'p/seen.go': EDGE_BASE['p/seen.go'].replace('seen[k] = 1', 'seen[k] = 2'),
    'p/handle.go': EDGE_BASE['p/handle.go'].replace('{ return 1 }', '{ return 2 }'),
    'r/r.go': EDGE_BASE['r/r.go'].replace('return broken.P()', 'return broken.P() + 1'),
}

# Module b requires module a through a replace, so loading b type-checks a a second time.
TWO_MODULES_BASE = {
    'a/go.mod': 'module ex/a\n\ngo 1.22\n',
    'a/a.go': 'package a\n\nfunc F() int { return 1 }\n',
    'b/go.mod': 'module ex/b\n\ngo 1.22\n\nrequire ex/a v0.0.0\n\nreplace ex/a => ../a\n',
    'b/b.go': 'package b\n\nimport "ex/a"\n\nfunc G() int { return a.F() }\n',
}

TWO_MODULES_HEAD = {
    'a/a.go': 'package a\n\nfunc F() int { return 2 }\n',
    'b/b.go': 'package b\n\nimport "ex/a"\n\nfunc G() int { return a.F() + 1 }\n',
}

# A realm calling counter.Incr the way Gno spells a cross-realm call, and a stdlib as gnovm/stdlibs holds
# one: no gnomod.toml, a native declaration without a body.
GNO_CALLER = {
    'gno/caller/gnomod.toml': 'module = "gno.land/r/fx/caller"\ngno = "0.9"\n',
    'gno/caller/caller.gno': 'package caller\n\nimport "gno.land/r/fx/counter"\n\nfunc Bump(cur realm) { counter.Incr(cross(cur)) }\n',
}

GNO_STDLIB = {
    'gnovm/stdlibs/chain/runtime/runtime.gno':
        'package runtime\n\nfunc ChainHeight() int64\n\nfunc Height() int { return int(ChainHeight()) }\n',
}


# A and C each call the helper h and a callee of their own, so neither joins the other's zone, yet the
# two look alike; B, between them in path order, shares nothing with either.
ALIKE_BASE = {
    'go.mod': 'module ex\n\ngo 1.22\n',
    'p/h.go': 'package p\n\nfunc h() int { return 1 }\n\nfunc ownA() int { return 2 }\n\nfunc ownC() int { return 3 }\n',
    'p/a.go': 'package p\n\nfunc A() int {\n\treturn h() + ownA()\n}\n',
    'p/b.go': 'package p\n\nfunc B() int {\n\treturn 4\n}\n',
    'p/c.go': 'package p\n\nfunc C() int {\n\treturn h() + ownC()\n}\n',
}

ALIKE_HEAD = {
    'p/a.go': ALIKE_BASE['p/a.go'].replace('ownA()', 'ownA() + 1'),
    'p/b.go': ALIKE_BASE['p/b.go'].replace('4', '5'),
    'p/c.go': ALIKE_BASE['p/c.go'].replace('ownC()', 'ownC() + 1'),
}


# Three unlinked functions of 2, 3 and 2 changed lines in path order: at a budget of 4, packing each
# into the first group with room holds them in two groups, where packing only neighbours takes three.
PACK_BASE = {
    'go.mod': 'module ex\n\ngo 1.22\n',
    'p/a.go': 'package p\n\nfunc F1() int {\n\treturn 1\n}\n',
    'p/b.go': 'package p\n\nfunc F2() int {\n\treturn 2\n}\n',
    'p/c.go': 'package p\n\nvar seed = 0\n\nfunc F3() int {\n\treturn 3\n}\n',
}

PACK_HEAD = {
    'p/a.go': PACK_BASE['p/a.go'].replace('return 1', 'return 10'),
    'p/b.go': PACK_BASE['p/b.go'].replace('\treturn 2\n', '\tx := 2\n\treturn x\n'),
    'p/c.go': PACK_BASE['p/c.go'].replace('return 3', 'return 30'),
}


def uses_stdlib(files):
    """files with counter.gno importing chain/runtime and calling it."""
    return {**files, 'gno/counter/counter.gno': files['gno/counter/counter.gno']
            .replace('import "gno.land/p/fx/util"\n', 'import (\n\t"chain/runtime"\n\n\t"gno.land/p/fx/util"\n)\n')
            .replace('{ return "" }', '{ _ = runtime.Height(); return "" }')}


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

    def run_tool(self, base, head, env=None, budget=None):
        d, sha = repo(base, head)
        self.addCleanup(shutil.rmtree, d)
        flags = ['-budget', str(budget)] if budget else []
        r = subprocess.run(['go', 'run', '.', *flags, str(d), sha], cwd=TOOL, capture_output=True, text=True,
                           env={**os.environ, **(env or {})})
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

    def zone_of(self, out, name):
        """The counts of the zone holding the function whose short name is name."""
        return next(c for names, c in self.zones(out).items() if name in names)

    def test_go_edge_cases_land_in_their_zones(self):
        out = self.run_tool(EDGE_BASE, EDGE_HEAD)
        names = {n for names in self.zones(out) for n in names}
        self.assertEqual(names, {'p.Cafe', 'p.Second', 'p.Mark', 'p.*S.handle'}, 'each changed function once, f untouched')
        self.assertEqual(out['unplaced'], {'p/x.go': 4, 'p/raw.go': 1, 'r/r.go': 2},
                         "g's deletion is no change to f; '++ x' is a content line, not a header")
        self.assertIn('ex/r: imports a package that fails to type-check', out['skipped'])
        self.assertEqual(self.zone_of(out, 'p.Mark')['shared_state'], 1, 'Bump writes the same map by key')
        self.assertEqual(self.zone_of(out, 'p.*S.handle')['callers_in'], 1, 'run calls handle through a method value')

    def test_the_users_git_config_changes_nothing(self):
        config = pathlib.Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, config)
        (config / 'gitconfig').write_text('[diff]\n\tmnemonicPrefix = true\n\texternal = false\n[color]\n\tui = always\n')
        plain = self.run_tool(GO_BASE, GO_HEAD)
        configured = self.run_tool(GO_BASE, GO_HEAD, {'GIT_CONFIG_GLOBAL': str(config / 'gitconfig')})
        self.assertEqual(self.zones(configured), self.zones(plain))
        self.assertEqual(configured['unplaced'], plain['unplaced'])

    def test_a_module_two_loads_reach_counts_once(self):
        out = self.run_tool(TWO_MODULES_BASE, TWO_MODULES_HEAD)
        self.assertEqual(sorted(n for names in self.zones(out) for n in names), ['a.F', 'b.G'])

    def test_gno_cross_call_and_stdlib_import_type_check(self):
        out = self.run_tool({**GNO_BASE, **GNO_CALLER, **GNO_STDLIB}, uses_stdlib({**GNO_BASE, **GNO_HEAD}))
        self.assertEqual(out['skipped'], [], 'cross(cur) and chain/runtime type-check as gno has them')
        self.assertEqual(self.zone_of(out, 'counter.Incr')['callers_in'], 1, 'Bump calls Incr(cross(cur))')

    def short(self, group):
        return sorted(f.rsplit('/', 1)[-1] for f in group['functions'])

    def test_groups_hold_every_changed_line_within_the_budget(self):
        out = self.run_tool(EDGE_BASE, EDGE_HEAD)
        total = sum(z['counts']['changed_lines'] for z in out['zones']) + sum(out['unplaced'].values())
        self.assertEqual(len(out['groups']), 1, 'the whole change fits the default 400 lines')
        self.assertEqual(out['groups'][0]['lines'], total)
        self.assertEqual(sorted(out['groups'][0]['unplaced']), sorted(out['unplaced']))
        out = self.run_tool(EDGE_BASE, EDGE_HEAD, budget=3)
        self.assertEqual(sum(g['lines'] for g in out['groups']), total)
        self.assertLessEqual(max(g['lines'] for g in out['groups']), 4, "only x.go's 4 deleted lines, one file, pass 3")

    def test_alike_zones_share_a_group(self):
        out = self.run_tool(ALIKE_BASE, ALIKE_HEAD, budget=4)
        self.assertEqual(sorted(n for names in self.zones(out) for n in names), ['p.A', 'p.B', 'p.C'])
        self.assertEqual(len(self.zones(out)), 3, 'each its own zone')
        self.assertIn(['p.A', 'p.C'], [self.short(g) for g in out['groups']], 'A and C call h alike; B sits between them')

    def test_unlinked_groups_pack_into_the_first_with_room(self):
        out = self.run_tool(PACK_BASE, PACK_HEAD, budget=4)
        self.assertEqual(sorted(g['lines'] for g in out['groups']), [3, 4], 'F1 with F3, F2 alone')

    def test_a_files_unplaced_lines_join_its_functions(self):
        head = {**PACK_HEAD, 'p/c.go': PACK_HEAD['p/c.go'].replace('var seed = 0', 'var seed = 1')}
        out = self.run_tool(PACK_BASE, head, budget=4)
        holding = [g for g in out['groups'] if 'p/c.go' in g['unplaced']]
        self.assertEqual([self.short(g) for g in holding], [['p.F3']], "c.go's var line goes with F3, not into F2's room")

    def test_a_zone_over_the_budget_splits_into_parts(self):
        out = self.run_tool(GO_BASE, GO_HEAD, budget=3)
        holding = [g for g in out['groups'] if 'p.Parse' in self.short(g) or 'p.trim' in self.short(g)]
        self.assertEqual(len(holding), 2, 'Parse and trim, 2 changed lines each, are one zone of 4')
        for g in out['groups']:
            self.assertEqual(g['zones'], sorted(set(g['zones'])), 'a zone is named once in a group')


if __name__ == '__main__':
    unittest.main()
