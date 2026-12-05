"""review-plan: the round review-pipeline.js runs, priced: its packing, its planner, its judges by proof, and no
merge, writer, text or overview agent."""
import copy, importlib.util, json, pathlib, subprocess, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
_s = importlib.util.spec_from_file_location('review_plan', ROOT / 'scripts' / 'review-plan.py')
rp = importlib.util.module_from_spec(_s); _s.loader.exec_module(rp)
CFG = json.load(open(ROOT / 'scripts' / 'workflows' / 'review-pipeline.json'))
MAT = {'files': 24, 'added_lines': 400, 'deleted_lines': 20, 'test_files': 0, 'prose_lines': 0, 'rollout_files': 0,
       'doc_files': 0, 'page_files': 0}


def plan(*a):
    return subprocess.run([str(ROOT / 'scripts' / 'review-plan.py'), *a], cwd=ROOT, capture_output=True, text=True)


class Packing(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.bundles = pathlib.Path(self.tmp.name) / 'bundles.json'
        # The fixture the runner's own test packs: eight bundles of three code files, 40 changed lines each.
        self.bundles.write_text(json.dumps({'bundles': [{'id': i + 1, 'files': [f'p{i}/a.go', f'p{i}/b.go', f'p{i}/c.go'], 'added': 40, 'deleted': 0,
                                                         'tier': '', 'angles': ['lines', 'reach', 'removed']} for i in range(8)]}))

    def cfg(self, preset, **finder):
        c = rp.apply(copy.deepcopy(CFG), preset); c['finder'].update(finder)
        return c

    def test_the_whole_diff_is_one_group_read_by_two_finders_dealing_the_angles(self):
        packing = rp.finders(str(self.bundles), self.cfg('standard'), MAT)
        # Eight bundles, 960 code lines: still one group, two finders each over every file, the angles dealt.
        self.assertEqual([(p['label'], len(p['files'])) for p in packing], [('find:all:lines+reach+removed', 24), ('find:all:craft', 24)])
        self.assertEqual(len(rp.finders(str(self.bundles), self.cfg('quick'), MAT)), 1, 'quick: one finder carrying every angle')

    def shape_conn(self, tiers=None):
        """A connection package's shape: a group of two code files and the bundle of their two tests, nothing hot unless tiers say."""
        p = pathlib.Path(self.tmp.name) / 'conn.json'
        p.write_text(json.dumps({'bundles': [
            {'id': 1, 'files': ['pkg/conn/a.go', 'pkg/conn/b.go'], 'added': 200, 'deleted': 0, 'tier': '', 'angles': ['lines', 'reach', 'removed']},
            {'id': 2, 'files': ['pkg/conn/a_test.go', 'pkg/conn/b_test.go'], 'added': 840, 'deleted': 0, 'tier': '', 'angles': ['tests']}]}))
        files = [('pkg/conn/a.go', 'code', 100), ('pkg/conn/b.go', 'code', 100),
                 ('pkg/conn/a_test.go', 'test', 420), ('pkg/conn/b_test.go', 'test', 420)]
        risk = {'files': [{'path': f, 'kind': k, 'added': n, 'deleted': 0, 'tier': (tiers or {}).get(f, 'warm')} for f, k, n in files]}
        return str(p), dict(MAT, files=4, test_files=2, added_lines=1040), risk

    def test_conn_gives_two_finders_at_deep_and_one_at_quick_and_none_for_the_tests_alone(self):
        path, m, risk = self.shape_conn()
        deep = rp.finders(path, self.cfg('deep'), m, risk=risk)
        self.assertEqual([p['label'] for p in deep], ['find:all:lines+reach+removed', 'find:all:craft'], 'no tests angle: test-check runs the tests')
        for p in deep:
            self.assertEqual(sorted(p['files']), ['pkg/conn/a.go', 'pkg/conn/a_test.go', 'pkg/conn/b.go', 'pkg/conn/b_test.go'])
            self.assertEqual(p['lines'], 200, 'the tests\' 840 lines count toward no finder')
        self.assertEqual([p['label'] for p in rp.finders(path, self.cfg('quick'), m, risk=risk)], ['find:all:lines+reach+removed'])

    def test_the_catalog_angle_runs_only_where_the_diff_touches_a_section(self):
        path, m, risk = self.shape_conn()
        sections = [{'name': 'P2P transport', 'files': ['pkg/conn/a.go'], 'lines': ['a peer making a read grow without bound']}]
        touched = rp.finders(path, self.cfg('deep'), m, catalog='/w/catalog.md', risk=risk, sections=sections)
        self.assertEqual([p['label'] for p in touched], ['find:all:lines+reach+removed+catalog', 'find:all:craft'])
        none = rp.finders(path, self.cfg('deep'), m, catalog='/w/catalog.md', risk=risk)
        self.assertEqual([p['label'] for p in none], ['find:all:lines+reach+removed', 'find:all:craft'], 'no section touched: no catalog angle')

    def test_the_plan_prices_one_part_and_deals_no_design_which_only_the_planner_knows(self):
        p = pathlib.Path(self.tmp.name) / 'two.json'
        p.write_text(json.dumps({'bundles': [{'id': 1, 'files': ['pkg/a/a.go'], 'added': 40, 'tier': '', 'angles': ['lines', 'reach']},
                                             {'id': 2, 'files': ['lib/z/z.go'], 'added': 40, 'tier': '', 'angles': ['lines', 'reach']}]}))
        self.assertEqual([x['label'] for x in rp.finders(str(p), self.cfg('standard'), MAT)], ['find:all:lines+reach', 'find:all:craft'])
        self.assertEqual([x['label'] for x in rp.finders(str(p), self.cfg('quick'), MAT)], ['find:all:lines+reach'])
        self.assertNotIn('tests', rp.ANGLES)

    def test_claims_runs_on_no_preset_and_on_plus_claims_one_finder_over_the_claim_files(self):
        path, m, risk = self.shape_conn()
        m = dict(m, prose_lines=2, claim_files=['pkg/conn/a_test.go', 'pkg/conn/b.go'])
        for preset in ('quick', 'standard', 'deep'):
            self.assertFalse([p for p in rp.finders(path, self.cfg(preset), m, risk=risk) if p['kind'] == 'claims'], preset)
        named = self.cfg('deep'); named['finder']['angles'] = named['finder']['angles'] + ['claims']
        claims = [p for p in rp.finders(path, named, m, risk=risk) if p['kind'] == 'claims']
        self.assertEqual([(p['label'], p['files']) for p in claims], [('find:all:claims', ['pkg/conn/a_test.go', 'pkg/conn/b.go'])])

    def test_a_topic_group_and_a_loose_topic_each_get_a_finder(self):
        packing = rp.finders(None, self.cfg('critical'), MAT, topics=1, groups=[{'group': 'g', 'topics': [1, 2]}])
        self.assertEqual([p['kind'] for p in packing], ['bound', 'topic'])

    def test_the_plan_prints_one_row_a_finder_inside_the_launch_table(self):
        m = pathlib.Path(self.tmp.name) / 'material.json'; m.write_text(json.dumps(MAT))
        out = plan('--preset', 'standard', '--material', str(m), '--bundles', str(self.bundles))
        self.assertEqual(out.returncode, 0, out.stderr)
        launch = out.stdout[out.stdout.index('| Stage | Model'):out.stdout.index('| Stage | Rules')]
        self.assertEqual(len([l for l in launch.splitlines() if l.startswith('| ') and l[2].isdigit()]), 2, launch)
        self.assertIn('| Finder | Label | Kind | Files | Code lines | Units |', launch)
        self.assertIn('| 1 | find:all:lines+reach+removed | code | 24 | 320 | lines over bundle 1, reach over bundle 1, removed over bundle 1, lines over bundle 2, ', launch)
        self.assertIn('| finder | skills/review-finder/SKILL.md |', out.stdout)


class Stages(unittest.TestCase):
    def cfg(self, preset):
        return rp.apply(copy.deepcopy(CFG), preset)

    def test_planner_runs_on_standard_and_deep_and_not_on_quick_or_critical(self):
        planner = lambda p: next(r for r in rp.project(self.cfg(p), None, None, MAT, 0, 6)[0] if r[0] == 'planner')[5]
        self.assertEqual([planner(p) for p in ('quick', 'standard', 'deep', 'critical')], [0, 1, 1, 0])

    def test_the_agents_are_the_planner_the_finders_and_the_judges_alone(self):
        # The master assembles and writes the draft and the overview in the session.
        for preset in ('quick', 'standard', 'deep'):
            rows, agents = rp.project(self.cfg(preset), 8, None, MAT, 0, 2)[:2]
            self.assertEqual([r[0].split(' ')[0] for r in rows], ['finder', 'verifier', 'planner'], preset)
            self.assertEqual(agents, sum(r[5] for r in rows), preset)

    def test_read_judges_on_a_hot_file_are_priced_on_the_judges_own_model(self):
        cfg = self.cfg('standard'); cfg['verifier']['read_model'] = 'sonnet'
        eq = lambda share: rp.project(dict(copy.deepcopy(cfg), _hot_share=share), 21, None, None, 0, 6)[3]
        self.assertLess(eq(0), eq(0.5)); self.assertLess(eq(0.5), eq(1))
        cfg['verifier'].pop('read_model')
        self.assertEqual(rp.project(dict(copy.deepcopy(cfg), _hot_share=1), 21, None, None, 0, 6)[3], eq(1))

    def test_a_quick_round_has_no_read_judges(self):
        # quick's finders return Criticals and Warnings alone, so every judge is run-shaped.
        rows = rp.project(self.cfg('quick'), None, None, MAT, 0, 4)[0]
        judge = next(r for r in rows if r[0] == 'verifier')
        self.assertGreater(judge[5], 0)
        self.assertEqual(rp.project(self.cfg('quick'), None, None, MAT, 0, 4)[0][0][3].split(',')[0], 'Criticals and Warnings alone')
        q = self.cfg('quick'); q['verifier']['batch_proven'] = 10**6; q['verifier']['batch_scratch'] = 10**6
        self.assertEqual(next(r for r in rp.project(q, None, None, MAT, 0, 4)[0] if r[0] == 'verifier')[5], 1, 'one run judge, no read judge')
        std = self.cfg('standard'); std['verifier']['batch_proven'] = 10**6
        self.assertGreater(next(r for r in rp.project(std, None, None, MAT, 0, 4)[0] if r[0] == 'verifier')[5], 1, 'standard keeps its read judges')

    def test_write_refuses_the_skills_repository_s_own_config(self):
        r = plan('--set', 'finder.cap=5', '--write')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('--write saves to the config --config names', r.stderr)

    def test_the_run_shaped_judges_batch_by_proof(self):
        judges = lambda p: next(r for r in rp.project(self.cfg(p), 24, None, MAT, 0, 6)[0] if r[0] == 'verifier')
        # 24 candidates, a quarter run-shaped: 6 rerun by one judge on standard, by two under deep at three each.
        self.assertIn('6 with the finder\'s artifact or 2 from scratch', judges('standard')[3])
        self.assertEqual(judges('standard')[5], 1 + 2, 'one run-shaped judge of six, two read judges of twelve')
        self.assertEqual(judges('deep')[5], 2 + 3, 'two run-shaped judges of three, three read judges of six')

    def test_an_own_pr_round_drafts_nothing_so_its_clock_holds_no_draft(self):
        cfg = self.cfg('quick')
        mins = rp.project(copy.deepcopy(cfg), 21, None, MAT, 0, 6)[4][0]
        cfg['_own_pr'] = True
        self.assertEqual(mins - rp.project(cfg, 21, None, MAT, 0, 6)[4][0], round(CFG['_baseline']['draft_min'] * min(1.0, max(0.4, 21 / 40))))

    def test_read_model_prices_the_read_judges_at_its_rate_and_moves_no_output(self):
        cfg = self.cfg('standard')
        _, _, out, eq, _, _, _ = rp.project(copy.deepcopy(cfg), 21, None, None, 0, 6)
        cfg['verifier']['read_model'] = 'sonnet'
        rows, _, out2, eq2, _, _, _ = rp.project(cfg, 21, None, None, 0, 6)
        self.assertEqual(out, out2)
        self.assertLess(eq2, eq)
        self.assertIn('reads on sonnet', dict((r[0], r[3]) for r in rows)['verifier'])
        def eq_of(model, read_model):
            c = copy.deepcopy(cfg); c['verifier']['model'] = model; c['verifier']['read_model'] = read_model
            return rp.project(c, 21, None, None, 0, 6)[3]
        self.assertEqual(eq_of('sonnet', 'sonnet'), eq_of('sonnet', None))
        self.assertGreater(eq_of('sonnet', 'opus'), eq_of('sonnet', None))
        cfg['verifier']['read_model'] = 'claude-sonnet-5'
        rows, _, _, eq3, _, _, _ = rp.project(cfg, 21, None, None, 0, 6)
        self.assertEqual(eq3, eq)
        self.assertIn('no price row', dict((r[0], r[3]) for r in rows)['verifier'])


class Arguments(unittest.TestCase):
    def test_a_group_without_topics_refuses_and_a_write_beside_a_group_saves_the_knob_alone(self):
        r = plan('--group', 'EMPTY', '--group', 'B', '--topic', 'B1')
        self.assertNotEqual(r.returncode, 0); self.assertIn("--group 'EMPTY' carries no --topic", r.stderr)
        with tempfile.TemporaryDirectory() as d:
            cfg = pathlib.Path(d) / 'cfg.json'; cfg.write_text((ROOT / 'scripts' / 'workflows' / 'review-pipeline.json').read_text())
            r = plan('--config', str(cfg), '--group', 'G', '--topic', 'T', '--set', 'finder.cap=5', '--write')
            self.assertEqual(r.returncode, 0, r.stderr)
            saved = json.loads(cfg.read_text()); self.assertNotIn('_groups', saved); self.assertEqual(saved['finder']['cap'], 5)

    def test_the_old_shape_s_options_are_gone(self):
        for gone in ('--solo', '--shape', '--brief'):
            self.assertNotEqual(plan(gone, 'x').returncode, 0, gone)


class Material(unittest.TestCase):
    def test_the_page_angle_runs_on_a_rendered_page_alone_and_craft_on_an_added_line(self):
        self.assertNotIn('page', rp.gate(MAT)); self.assertIn('page', rp.gate(dict(MAT, page_files=1)))
        self.assertIn('craft', rp.gate(MAT)); self.assertNotIn('craft', rp.gate(dict(MAT, added_lines=0)))
        self.assertNotIn('refactor', rp.ANGLES)

    def test_a_rendered_file_counts_and_code_does_not(self):
        hit = lambda p: bool(rp.PAGE_FILE.search(p))
        self.assertTrue(hit('deploy/home-site/pages/ecosystem.md'))
        self.assertTrue(hit('deploy/home-site/home.mainnet.md'))
        self.assertTrue(hit('web/components/layouts/head.html'))
        self.assertFalse(hit('vm/pkg/lang/realm.go'))
        self.assertFalse(hit('docs/resources/interrealm-v2.md'))


class BlankTwin(unittest.TestCase):
    """The blanked diff is taken between blanked copies of both sides: comments and docstrings go, code that looks
    like a comment stays, and every hunk header keeps the original diff's line numbers."""
    BASE = {'a.go': 'package a\n\nfunc F(p *int, v int) {\n\tx := 1\n}\n',
            'b.py': 'def f():\n    return 1\n',
            'c.c': 'int x;\n',
            'd.rs': 'struct S;\n'}
    HEAD = {'a.go': 'package a\n\n// F stores v.\nfunc F(p *int, v int) {\n\t*p = v // safe, p is never nil\n\tx := 1\n}\n',
            'b.py': 'def f():\n    """Return one, always."""\n    return 2  # bounded\n',
            'c.c': '#include <stdio.h>\nint x;\n',
            'd.rs': '#[derive(Debug)]\nstruct S;\n'}

    def test_the_twin_keeps_code_and_line_numbers_and_loses_comments(self):
        import re
        with tempfile.TemporaryDirectory() as d:
            git = lambda *a: subprocess.run(['git', '-C', d, '-c', 'user.name=t', '-c', 'user.email=t@t', *a],
                                            capture_output=True, text=True, check=True).stdout.strip()
            git('init', '-q')
            for side in (self.BASE, self.HEAD):
                for name, text in side.items(): pathlib.Path(d, name).write_text(text)
                git('add', '.'); git('commit', '-qm', 'x')
            base, head = git('rev-parse', 'HEAD~1'), git('rev-parse', 'HEAD')
            plain = git('diff', '-U20', '--function-context', base, head)
            twin = rp.blank_diff(d, base, head, '-U20', '--function-context')
        for kept in ('+\t*p = v', '+#include <stdio.h>', '+#[derive(Debug)]', '+    return 2'):
            self.assertIn(kept, twin)
        for gone in ('safe, p is never nil', 'F stores v', 'Return one, always', 'bounded'):
            self.assertNotIn(gone, twin)
        hunks = lambda t: re.findall(r'^diff --git (\S+).*?\n.*?^(@@ [^@]+@@)', t, re.M | re.S)
        self.assertEqual(hunks(twin), hunks(plain))


if __name__ == '__main__': unittest.main()
