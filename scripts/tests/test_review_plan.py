"""review-plan: the round review-pipeline.js runs, priced: its packing, its planner, its judges by proof, and no
merge, writer, text or overview agent."""
import copy, importlib.util, json, os, pathlib, re, subprocess, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
_s = importlib.util.spec_from_file_location('review_plan', ROOT / 'scripts' / 'review-plan.py')
rp = importlib.util.module_from_spec(_s); _s.loader.exec_module(rp)
SHIPPED = json.load(open(ROOT / 'scripts' / 'workflows' / 'review-pipeline.json'))
# The pair shape, finder.second true, which the packing tests below exercise; SHIPPED is one finder a bundle.
CFG = copy.deepcopy(SHIPPED); CFG['finder']['second'] = True
# Every preset at scale 1 too, so those tests read the same bundles whatever the importance word.
for _p in CFG['presets'].values():
    if isinstance(_p, dict) and (_p.get('finder') or {}).get('bundle_scale'): _p['finder']['bundle_scale'] = 1
MAT = {'files': 24, 'added_lines': 400, 'deleted_lines': 20, 'test_files': 0, 'prose_lines': 0, 'rollout_files': 0,
       'doc_files': 0, 'page_files': 0}


def plan(*a):
    # An empty workspace, so a consumer's own models.json, met by walking up from a skills checkout it mounts, sets
    # no model here: a test naming a model writes its own and passes WORKSPACE_ROOT itself.
    empty = tempfile.mkdtemp()
    return subprocess.run([str(ROOT / 'scripts' / 'review-plan.py'), *a], cwd=ROOT, capture_output=True, text=True,
                          env={**os.environ, 'WORKSPACE_ROOT': empty})


class Unmeasured(unittest.TestCase):
    def test_every_number_the_retro_reconsiders_is_a_key_the_config_holds(self):
        for path in (k for k in CFG['_unmeasured'] if not k.startswith('_')):
            stage, key = path.split('.')
            self.assertIn(key, CFG.get(stage, {}), f'{path} is listed under _unmeasured but the config has no such key')


class Packing(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        # Eight directories of three code files, 13 changed lines each.
        self.risk = {'files': [{'path': f'p{i}/{n}.go', 'kind': 'code', 'added': 13, 'deleted': 0} for i in range(8) for n in 'abc']}

    def cfg(self, preset, **finder):
        c = rp.apply(copy.deepcopy(CFG), preset); c['finder'].update(finder)
        return c

    def shipped(self, preset, scope='normal'):
        return rp.apply(copy.deepcopy(SHIPPED), preset, scope)

    def test_a_change_under_the_cap_is_one_bundle_read_by_one_finder_at_every_split_and_finder_second_gives_two(self):
        # 24 code files of 13 lines: 312 lines over eight directories, under the cap, one bundle.
        packing = rp.finders(self.cfg('standard'), MAT, risk=self.risk)
        self.assertEqual([(p['label'], len(p['files']), p['cells']) for p in packing], [('find:root:A-lines+removed', 24, ['A']), ('find:root:B-reach', 24, ['B'])])
        for preset in ('light', 'standard', 'heavy'):
            packing = rp.finders(self.shipped(preset), MAT, risk=self.risk)
            self.assertEqual({p['slot'] for p in packing}, {'AB'}, preset)
            self.assertEqual(len(packing), len({p['bundle'] for p in packing}), f'{preset}: one finder a bundle')

    def test_the_split_scales_the_bundles_and_the_scope_picks_the_angles(self):
        self.assertEqual([len(rp.finders(self.shipped(p), MAT, risk=self.risk)) for p in ('light', 'standard', 'heavy')], [1, 2, 4], '312 lines at 400, 200 and 100')
        self.assertEqual(self.shipped('standard')['finder']['angles'], SHIPPED['finder']['scopes']['normal'])
        self.assertIn('craft', self.shipped('heavy', 'full')['finder']['angles'])
        self.assertEqual(self.shipped('critical', 'full')['finder']['angles'], [], 'the critical preset keeps its own empty list')
        lean, normal = self.shipped('standard', 'lean'), self.shipped('standard')
        self.assertEqual((lean['finder']['serious_only'], normal['finder']['serious_only']), (True, False))
        self.assertEqual(lean['finder']['angles'], normal['finder']['angles'])
        r = plan('--preset', 'standard', '--scope', 'wide')
        self.assertNotEqual(r.returncode, 0); self.assertIn("no scope 'wide'", r.stderr + r.stdout)

    def test_each_finder_takes_a_cross_family_twin(self):
        m, risk = self.shape_conn(tiers={'pkg/conn/a.go': 'hot'})
        xf = self.cfg('heavy'); xf['cross_family'] = {'model': 'other-large'}
        self.assertEqual([p['label'] for p in rp.finders(xf, m, risk=risk)], ['find:pkg-conn:A-lines+removed', 'find:pkg-conn:B-reach+bounds',
                                                                         'find:pkg-conn:other-A-lines+removed', 'find:pkg-conn:other-B-reach+bounds'])
        self.assertEqual([p['label'] for p in rp.finders(self.cfg('heavy'), m, risk=risk)], ['find:pkg-conn:A-lines+removed', 'find:pkg-conn:B-reach+bounds'])

    def test_the_critical_path_makes_a_bundle_critical_as_a_hot_file_does(self):
        m, risk = self.shape_conn()
        xf = self.cfg('standard'); xf['cross_family'] = {'model': 'other-large'}
        cold = rp.finders(xf, m, risk=risk)
        self.assertEqual([(p['label'], p['critical'], p['framing']) for p in cold], [('find:pkg-conn:A-lines+removed', False, 'A'), ('find:pkg-conn:B-reach', False, 'B'),
                                                                                     ('find:pkg-conn:other-A-lines+removed', False, 'A, on other-large'), ('find:pkg-conn:other-B-reach', False, 'B, on other-large')])
        hot = rp.finders(xf, m, risk=risk, critical_path=True)
        self.assertEqual([(p['label'], p['critical'], p['framing']) for p in hot],
                         [('find:pkg-conn:A-lines+removed', True, 'A'), ('find:pkg-conn:B-reach+bounds', True, 'B, bound angle'),
                          ('find:pkg-conn:other-A-lines+removed', True, 'A, on other-large'), ('find:pkg-conn:other-B-reach+bounds', True, 'B, on other-large, bound angle')])
        light = rp.finders(self.shipped('light'), m, risk=risk, critical_path=True)
        self.assertEqual([p['framing'] for p in light], ['A then B, bound angle'])

    def test_every_finder_is_priced_at_its_rung_of_the_effort_ladder_a_hot_one_a_step_up_and_the_word_moves_them_all(self):
        m, risk = self.shape_conn()
        cfg = self.cfg('standard')
        outs = []
        for critical in (False, True):
            packing, _, _, efforts, _ = rp.runner_plan(cfg, m, risk=risk, critical_path=critical)
            self.assertEqual({p['effort'] for p in packing}, {'xhigh' if critical else 'high'})
            rows, _, out = rp.project(copy.deepcopy(cfg), None, None, m, 0, len(packing), efforts={**efforts, 'finders': [p['effort'] for p in packing]})[:3]
            self.assertEqual(rows[0][2], 'xhigh' if critical else 'high'); outs.append(out)
        b = CFG['_baseline']
        self.assertEqual(outs[1] - outs[0], 2 * (b['finder_out'] - b['finder_out_high']), 'critical code a step up, both finders at xhigh, the judges the same')
        word = self.cfg('standard', effort='xhigh')
        packing, _, _, efforts, _ = rp.runner_plan(word, m, risk=risk)
        self.assertEqual(efforts, {'finder': 'xhigh', 'judge': 'xhigh', 'judge_critical': 'xhigh', 'reflect': 'xhigh', 'grouper': 'high'})
        rows, _, out = rp.project(copy.deepcopy(word), None, None, m, 0, len(packing))[:3]
        self.assertEqual(rows[0][2], 'xhigh')
        self.assertEqual(out - outs[0], 2 * (b['finder_out'] - b['finder_out_high']), 'both finders at the word\'s output, the judges the same')

    def shape_conn(self, tiers=None):
        """A connection package's shape: two code files and their two tests, nothing hot unless tiers say."""
        files = [('pkg/conn/a.go', 'code', 100), ('pkg/conn/b.go', 'code', 100),
                 ('pkg/conn/a_test.go', 'test', 420), ('pkg/conn/b_test.go', 'test', 420)]
        risk = {'files': [{'path': f, 'kind': k, 'added': n, 'deleted': 0, 'tier': (tiers or {}).get(f, 'warm')} for f, k, n in files]}
        return dict(MAT, files=4, test_files=2, added_lines=1040), risk

    def test_conn_gives_two_finders_at_deep_and_one_at_light_and_none_for_the_tests_alone(self):
        m, risk = self.shape_conn()
        deep = rp.finders(self.cfg('heavy'), m, risk=risk)
        self.assertEqual([p['label'] for p in deep], ['find:pkg-conn:A-lines+removed', 'find:pkg-conn:B-reach'], 'no tests angle: test-check runs the tests')
        for p in deep:
            self.assertEqual(sorted(p['files']), ['pkg/conn/a.go', 'pkg/conn/a_test.go', 'pkg/conn/b.go', 'pkg/conn/b_test.go'])
            self.assertEqual(p['lines'], 200, 'the tests\' 840 lines count toward no finder')
        self.assertEqual([p['label'] for p in rp.finders(self.shipped('light'), m, risk=risk)], ['find:pkg-conn:AB-lines+removed+reach'])

    def test_an_excluded_file_and_a_claims_only_list_project_no_code_finder_as_in_the_runner(self):
        m, risk = self.shape_conn()
        excl = rp.finders(self.cfg('heavy'), m, risk=risk, excluded={'pkg/conn/b.go'})
        self.assertEqual([p['lines'] for p in excl], [100, 100], 'the excluded file counts toward no bundle')
        claims_only = rp.finders(self.cfg('critical', angles=['claims']), m, risk=risk)
        self.assertEqual([p['label'] for p in claims_only if p.get('kind') == 'code'], [], 'the claims finder alone')

    def test_a_generated_or_excluded_file_is_in_no_finder_s_files_as_the_runner_s_diff_files_drop_them(self):
        m, risk = self.shape_conn()
        risk['files'].append({'path': 'pkg/conn/conn.pb.go', 'kind': 'generated', 'added': 900, 'deleted': 0, 'tier': 'cold'})
        named = self.cfg('heavy'); named['finder']['angles'] = named['finder']['angles'] + ['claims']
        m = dict(m, prose_lines=1, claim_files=['pkg/conn/b.go', 'pkg/conn/conn.pb.go'])
        packing = rp.finders(named, m, risk=risk, excluded={'pkg/conn/b.go'})
        self.assertEqual([(p['label'], sorted(p['files'])) for p in packing],
                         [('find:pkg-conn:A-lines+removed', ['pkg/conn/a.go', 'pkg/conn/a_test.go', 'pkg/conn/b_test.go']),
                          ('find:pkg-conn:B-reach',['pkg/conn/a.go', 'pkg/conn/a_test.go', 'pkg/conn/b_test.go'])],
                         'no claims finder: both its files are dropped')

    def test_the_catalog_angle_runs_only_where_the_diff_touches_a_section(self):
        m, risk = self.shape_conn()
        sections = [{'name': 'P2P transport', 'files': ['pkg/conn/a.go'], 'lines': ['a peer making a read grow without bound']}]
        touched = rp.finders(self.cfg('heavy'), m, catalog='/w/catalog.md', risk=risk, sections=sections)
        self.assertEqual([p['label'] for p in touched], ['find:pkg-conn:A-lines+removed+catalog', 'find:pkg-conn:B-reach'])
        none = rp.finders(self.cfg('heavy'), m, catalog='/w/catalog.md', risk=risk)
        self.assertEqual([p['label'] for p in none], ['find:pkg-conn:A-lines+removed', 'find:pkg-conn:B-reach'],'the catalog adds no finder')

    def test_one_small_file_a_bundle_takes_one_finder_and_no_design_which_only_the_planner_knows(self):
        risk = {'files': [{'path': p, 'kind': 'code', 'added': 40, 'deleted': 0} for p in ('pkg/a/a.go', 'lib/z/z.go')]}
        self.assertEqual([x['label'] for x in rp.finders(self.cfg('standard'), MAT, risk=risk)], ['find:root:A-lines+removed', 'find:root:B-reach'], '80 lines in two directories: one bundle')
        self.assertEqual([x['label'] for x in rp.finders(self.shipped('light'), MAT, risk=risk)], ['find:root:AB-lines+removed+reach'])
        self.assertNotIn('tests', rp.ANGLES)

    def test_claims_runs_on_no_preset_and_on_plus_claims_one_finder_over_the_claim_files(self):
        m, risk = self.shape_conn()
        m = dict(m, prose_lines=2, claim_files=['pkg/conn/a_test.go', 'pkg/conn/b.go'])
        for preset in ('light', 'standard', 'heavy'):
            self.assertFalse([p for p in rp.finders(self.cfg(preset), m, risk=risk) if p['kind'] == 'claims'], preset)
        named = self.cfg('heavy'); named['finder']['angles'] = named['finder']['angles'] + ['claims']
        claims = [p for p in rp.finders(named, m, risk=risk) if p['kind'] == 'claims']
        self.assertEqual([(p['label'], p['files'], p['cells']) for p in claims], [('find:all:claims', ['pkg/conn/a_test.go', 'pkg/conn/b.go'], ['claims'])])

    def test_a_topic_group_and_a_loose_topic_each_get_a_finder(self):
        packing = rp.finders(self.cfg('critical'), MAT, topics=1, groups=[{'group': 'g', 'topics': [1, 2]}])
        self.assertEqual([p['kind'] for p in packing], ['bound', 'topic'])

    def test_the_plan_prints_one_row_a_finder_inside_the_launch_table(self):
        m = pathlib.Path(self.tmp.name) / 'material.json'; m.write_text(json.dumps(MAT))
        risk = pathlib.Path(self.tmp.name) / 'risk.json'
        risk.write_text(json.dumps({'files': [{'path': f'p{i}/{n}.go', 'kind': 'code', 'added': 13, 'deleted': 0} for i in range(8) for n in 'abc']}))
        out = plan('--preset', 'light', '--material', str(m), '--risk', str(risk))
        self.assertEqual(out.returncode, 0, out.stderr)
        launch = out.stdout[out.stdout.index('| Stage | Model'):out.stdout.index('| Stage | Rules')]
        self.assertEqual(len([l for l in launch.splitlines() if l.startswith('| ') and l[2].isdigit()]), 1, launch)
        self.assertIn('| Finder | Name | Kind | Bundle | Zones | Label | Files | Code lines | Effort | Second judge | Framing |', launch)
        self.assertIn('| 1 | find:root:AB-lines+removed+reach | code | 1 | p0, p1, p2, p3, p4, p5, p6, p7 | code | 24 | 312 | high | no | A then B |', launch)
        self.assertIn('Bundles: 1 of at most 400 lines of code, 0 hot, 0 cross-family finders.', launch)
        for old in ('planner', 'lines, reach', 'Angles'):
            self.assertNotIn(old, launch)
        self.assertNotIn('Angles', out.stdout)
        self.assertIn('| finder | skills/review-finder/SKILL.md |', out.stdout)
        self.assertIn('The floor, one candidate per finder, is', out.stdout, 'one bundle: the floor shows by its output')
        self.assertIn('Each finder is priced at 38 turns of ~129k context whatever its bundle\'s code lines', out.stdout)
        crit = plan('--preset', 'light', '--material', str(m), '--risk', str(risk), '--critical-path')
        self.assertIn('| 1 | find:root:AB-lines+removed+reach+bounds | code | 1 | p0, p1, p2, p3, p4, p5, p6, p7 | hot | 24 | 312 | xhigh | no | A then B, bound angle |', crit.stdout)
        self.assertIn('Bundles: 1 of at most 400 lines of code, 1 hot, 0 cross-family finders.', crit.stdout)
        self.assertNotIn('one more finder on framing A', crit.stdout, 'no cross-family model, no such finder')
        cfg = json.loads((ROOT / 'scripts' / 'workflows' / 'review-pipeline.json').read_text())
        cfg['finder']['bundle_lines'] = {'default': 400, 'small-model': 100}
        per_model = pathlib.Path(self.tmp.name) / 'per-model.json'; per_model.write_text(json.dumps(cfg))
        for model, line in (('small-model', 'Bundles: 4 of at most 100 lines'), ('other-model', 'Bundles: 1 of at most 400 lines')):
            r = plan('--preset', 'light', '--material', str(m), '--risk', str(risk), '--config', str(per_model), '--model', model)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn(line, r.stdout, model)
        own = pathlib.Path(self.tmp.name) / 'own'; own.mkdir()
        (own / 'workspace.json').write_text(json.dumps({'review_bundle_lines': {'default': 400, 'small-model': 100}}))
        r = subprocess.run([str(ROOT / 'scripts' / 'review-plan.py'), '--preset', 'light', '--material', str(m), '--risk', str(risk), '--model', 'small-model'],
                           cwd=ROOT, capture_output=True, text=True, env={**os.environ, 'WORKSPACE_ROOT': str(own)})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('Bundles: 4 of at most 100 lines', r.stdout, 'workspace.json review_bundle_lines replaces the config')
        ws = pathlib.Path(self.tmp.name) / 'ws'; ws.mkdir()
        (ws / 'models.json').write_text(json.dumps({'profiles': {'x': {'model': 'other-large'}}, 'tasks': {'review_cross_family': {'try': ['x']}}}))
        for word, second in (([], False), (['--second-judge'], True)):
            r = subprocess.run([str(ROOT / 'scripts' / 'review-plan.py'), '--preset', 'light', '--material', str(m), '--risk', str(risk), '--critical-path',
                                '--set', 'finder.effort=xhigh', *word], cwd=ROOT, capture_output=True, text=True, env={**os.environ, 'WORKSPACE_ROOT': str(ws)})
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn(f'1 hot, {1 if second else 0} cross-family finder{"" if second else "s"}. ', r.stdout, word)
            self.assertEqual('other-large judges each hot batch a second time' in r.stdout, second, word)
            self.assertIn(f'| xhigh | {"yes" if second else "no"} |', r.stdout, word)

    def test_the_judges_are_the_batches_the_runner_cuts_split_by_the_line_budget_the_cross_family_candidates_included(self):
        # 24 code files of 13 lines, one bundle: the runner's batches() packs files whole up to verifier.budget_lines.
        m = pathlib.Path(self.tmp.name) / 'material.json'; m.write_text(json.dumps(MAT))
        risk = pathlib.Path(self.tmp.name) / 'risk.json'; risk.write_text(json.dumps(self.risk))
        ws = pathlib.Path(self.tmp.name) / 'ws'; ws.mkdir()
        (ws / 'models.json').write_text(json.dumps({'profiles': {'x': {'model': 'other-large'}}, 'tasks': {'review_cross_family': {'try': ['x']}}}))
        # An empty workspace unless a call names one, so a consumer's workspace.json, met by walking up from a skills
        # checkout it mounts, moves no count below, as plan() keeps it.
        empty = pathlib.Path(self.tmp.name) / 'empty'; empty.mkdir()
        def judges(*a, env=None, cap='0'):
            r = subprocess.run([str(ROOT / 'scripts' / 'review-plan.py'), '--preset', 'light', '--material', str(m), '--risk', str(risk), '--candidates', '30',
                                '--set', f'verifier.budget_candidates={cap}', '--set', f'verifier.budget_candidates_critical={cap}', *a],
                               cwd=ROOT, capture_output=True, text=True, env={**os.environ, 'WORKSPACE_ROOT': str(empty), **(env or {})})
            self.assertEqual(r.returncode, 0, r.stderr)
            row = next(l for l in r.stdout.splitlines() if l.startswith('| verifier |'))
            # The grouper, and the reflector where the plan prices one: a hot bundle's bounds feed it on the critical path.
            return int(row.rstrip(' |').rsplit('|', 1)[1]) - (2 if 'a grouper beside a reflector' in row else 1)
        self.assertEqual(judges(), 1, 'one bundle under the budget, one judge, with no candidate cap')
        self.assertEqual(judges(cap='5'), 6, '30 candidates, five a judge, more than the 24 files\' ceiling cuts')
        self.assertEqual(judges('--candidates', '12', cap='5'), 5, 'fewer candidates than files: the ceiling\'s batches')
        self.assertEqual(judges('--set', 'verifier.budget_candidates_target=3', cap='5'), 10, '30 candidates, three a judge under the cap of five')
        clock = lambda *a: subprocess.run([str(ROOT / 'scripts' / 'review-plan.py'), '--preset', 'light', '--material', str(m), '--risk', str(risk), '--candidates', '30',
                                           '--suite-min', '5', '--set', 'verifier.budget_candidates=5', *a], cwd=ROOT, capture_output=True, text=True,
                                          env={**os.environ, 'WORKSPACE_ROOT': str(empty)}).stdout
        high = lambda out: re.search(r'to ~(\d+) min wall clock', out).group(1)
        self.assertEqual(high(clock('--set', 'verifier.budget_candidates_target=3')), high(clock()), 'one judge still reruns a whole file up to the cap')
        self.assertEqual(judges('--set', 'verifier.budget_lines=26'), 12, 'two files of 13 lines a judge')
        self.assertEqual(judges('--set', 'verifier.budget_lines=1'), 24, 'a file is never split')
        self.assertEqual(judges('--set', 'finder.effort=xhigh', env={'WORKSPACE_ROOT': str(ws)}), 1, 'without --second-judge, no second judge at any effort')
        self.assertEqual(judges('--second-judge', env={'WORKSPACE_ROOT': str(ws)}), 1, 'on --second-judge a batch off the critical path takes no second judge')
        self.assertEqual(judges('--second-judge', '--critical-path', env={'WORKSPACE_ROOT': str(ws)}), 2, 'on --second-judge a critical batch takes a second judge on the cross-family model')
        self.assertEqual(judges('--second-judge', '--critical-path', '--set', 'verifier.budget_lines=26', env={'WORKSPACE_ROOT': str(ws)}), 24, 'twelve critical batches, each judged twice')

    def test_a_set_the_workspace_replaces_is_said_once(self):
        m = pathlib.Path(self.tmp.name) / 'material.json'; m.write_text(json.dumps(MAT))
        risk = pathlib.Path(self.tmp.name) / 'risk.json'; risk.write_text(json.dumps(self.risk))
        ws = pathlib.Path(self.tmp.name) / 'ws5'; ws.mkdir()
        (ws / 'workspace.json').write_text(json.dumps({'review_budget_candidates': 5}))
        run = lambda *a: subprocess.run([str(ROOT / 'scripts' / 'review-plan.py'), '--preset', 'light', '--material', str(m), '--risk', str(risk), '--candidates', '30', *a],
                                        cwd=ROOT, capture_output=True, text=True, env={**os.environ, 'WORKSPACE_ROOT': str(ws)})
        r = run('--set', 'verifier.budget_candidates=4', '--set', 'verifier.budget_candidates=3')
        self.assertEqual(r.returncode, 0, r.stderr)
        said = [l for l in r.stdout.splitlines() if l.startswith('verifier.budget_candidates:')]
        self.assertEqual(len(said), 1, 'a key --set names twice is said once')
        self.assertIn(f'{ws / "workspace.json"} replaces the --set 3 with 5', said[0])
        r = run('--set', 'verifier.budget_candidates=5')
        self.assertNotIn('replaces the --set', r.stdout, 'a workspace value equal to the --set is no replacement')

    def test_compare_prices_a_preset_as_its_own_plan_does_and_the_floor_shows_on_one_bundle(self):
        m = pathlib.Path(self.tmp.name) / 'material.json'; m.write_text(json.dumps(MAT))
        risk = pathlib.Path(self.tmp.name) / 'risk.json'; risk.write_text(json.dumps(self.risk))
        ws = pathlib.Path(self.tmp.name) / 'ws'; ws.mkdir()
        (ws / 'models.json').write_text(json.dumps({'profiles': {'x': {'model': 'other-large'}}, 'tasks': {'review_cross_family': {'try': ['x']}}}))
        plan = lambda *a: subprocess.run([str(ROOT / 'scripts' / 'review-plan.py'), '--material', str(m), '--risk', str(risk), *a],
                                         cwd=ROOT, capture_output=True, text=True, env={**os.environ, 'WORKSPACE_ROOT': str(ws)}).stdout
        one = plan('--preset', 'standard')
        agents = re.search(r'Projected round: (\d+) agents', one).group(1)
        self.assertIn(f'| standard | {agents} |', plan('--compare'), 'the same count in both')
        self.assertIn('The floor, one candidate per finder, is', one, 'one bundle, the floor shows by its output')

    def test_a_reflector_is_priced_only_where_a_touched_section_s_catalog_lines_or_a_bound_finder_s_list_feed_it(self):
        m = pathlib.Path(self.tmp.name) / 'material.json'; m.write_text(json.dumps(MAT))
        risk = pathlib.Path(self.tmp.name) / 'risk.json'; risk.write_text(json.dumps(self.risk))
        sec = pathlib.Path(self.tmp.name) / 'sections.json'
        sec.write_text(json.dumps({'sections': [{'name': 'VM', 'files': ['p0/a.go'], 'lines': ['a cap one path skips']}], 'excluded': []}))
        def row(*a):
            r = subprocess.run([str(ROOT / 'scripts' / 'review-plan.py'), '--material', str(m), '--risk', str(risk), '--candidates', '3', *a],
                               cwd=ROOT, capture_output=True, text=True, env={**os.environ, 'WORKSPACE_ROOT': self.tmp.name})
            self.assertEqual(r.returncode, 0, r.stderr)
            line = next(l for l in r.stdout.splitlines() if l.startswith('| verifier |'))
            return line, int(line.rstrip(' |').rsplit('|', 1)[1])
        quick = ('--preset', 'light', '--scope', 'lean')  # setup's quick
        (bare, n), (cat, nc) = row(*quick), row(*quick, '--sections', str(sec))
        self.assertIn('a reflector only on a cell the finders leave thin', bare, 'no catalog line, no bound finder')
        self.assertIn('a grouper beside a reflector', cat, 'a touched section\'s catalog lines')
        self.assertEqual(nc, n + 1, 'one agent more, the reflector')
        self.assertIn('a grouper beside a reflector', row(*quick, '--critical-path')[0], 'a bound finder\'s list')
        # The critical preset packs bound finders by group and no code finder: no bound angle, no catalog, no reflector.
        self.assertIn('a reflector only on a cell', row('--preset', 'critical', '--critical-path', '--sections', str(sec), '--group', 'g', '--topic', 't')[0])

    def test_set_effort_moves_one_agent_s_line_a_number_a_step_and_a_word_fixed_and_low_is_priced_as_high(self):
        m = pathlib.Path(self.tmp.name) / 'm.json'; m.write_text(json.dumps(MAT))
        risk = pathlib.Path(self.tmp.name) / 'risk.json'; risk.write_text(json.dumps(self.risk))
        def plan(*a):
            r = subprocess.run([str(ROOT / 'scripts' / 'review-plan.py'), '--material', str(m), '--risk', str(risk), '--candidates', '3', *a],
                               cwd=ROOT, capture_output=True, text=True, env={**os.environ, 'WORKSPACE_ROOT': self.tmp.name})
            self.assertEqual(r.returncode, 0, r.stderr)
            # The stage table's rows, before the rules table, which names the stages again.
            rows = {}
            for l in r.stdout.splitlines():
                if l.startswith(('| finder x', '| verifier |')): rows.setdefault(l.split('|')[1].strip().split(' ')[0], l.split('|')[3].strip())
            return rows, r.stdout
        rows, out = plan('--set', 'effort.judge=+1', '--set', 'effort.grouper=medium', '--set', 'effort.reflector=0')
        self.assertEqual(rows['verifier'], 'xhigh', 'judge one step over high')
        self.assertIn('(grouper medium, reflector high)', out, 'a word fixes the grouper, a 0 keeps the reflector at the word')
        rows, out = plan('--set', 'finder.effort=low', '--set', 'effort.judge_min=low')
        self.assertEqual((rows['finder'], rows['verifier']), ('low', 'low'))
        self.assertIn('An agent at low is priced as at high', out)
        self.assertNotIn('An agent at low', plan()[1])
        self.assertNotIn('An agent at low', plan('--set', 'finder.effort=low', '--critical-path')[1], 'every finder a step up at medium, the judges at high')
        r = subprocess.run([str(ROOT / 'scripts' / 'review-plan.py'), '--set', 'verifier.effort=xhigh'], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 2); self.assertIn('the effort block replaced effort_steps and verifier.effort', r.stderr)


class Stages(unittest.TestCase):
    def cfg(self, preset):
        return rp.apply(copy.deepcopy(CFG), preset)

    def test_the_agents_are_the_finders_and_the_judges_alone(self):
        # A rule cuts the bundles, so no planner row; the master assembles and writes the draft and the overview in the session.
        for preset in ('light', 'standard', 'heavy', 'critical'):
            rows, agents = rp.project(self.cfg(preset), 8, None, MAT, 0, 2)[:2]
            self.assertEqual([r[0].split(' ')[0] for r in rows], ['finder', 'verifier'], preset)
            self.assertEqual(agents, sum(r[5] for r in rows), preset)

    def test_a_grouper_a_reflector_on_its_input_and_a_judge_per_bundle_and_every_split_keeps_every_band(self):
        rows = rp.project(self.cfg('standard'), 7, None, MAT, 0, 4)[0]
        self.assertEqual(next(r for r in rows if r[0] == 'verifier')[5], 3 + 1, 'seven candidates in one bundle, three judges at three a judge, one grouper, no reflector with no catalog line')
        rows = rp.project(self.cfg('standard'), 7, None, MAT, 0, 4, reflector=True)[0]
        self.assertEqual(next(r for r in rows if r[0] == 'verifier')[5], 3 + 2, 'input the plan sees adds the reflector')
        rows = rp.project(self.cfg('standard'), 7, None, MAT, 0, 4, bundles=3)[0]
        self.assertEqual(next(r for r in rows if r[0] == 'verifier')[5], 3 + 1, 'one judge a bundle')
        rows = rp.project(self.cfg('standard'), 1, None, MAT, 0, 4)[0]
        self.assertEqual(next(r for r in rows if r[0] == 'verifier')[5], 1, 'one candidate: no grouper and no reflector, one judge')
        self.assertEqual(rp.project(self.cfg('light'), None, None, MAT, 0, 4)[0][0][3].split(',')[0], 'every band kept')
        self.assertEqual(rp.project(self.cfg('standard'), None, None, MAT, 0, 4)[0][0][3].split(',')[0], 'every band kept')

    def test_a_second_judge_reruns_each_critical_batch_s_checks_and_reads_its_candidates_again(self):
        # 20 candidates, five of them run-shaped, at five a judge: four first judges. With one of the runner's two
        # batches critical, half the candidates sit on critical batches, judged a step up the effort ladder, and
        # each critical batch is judged again by a second judge on the cross-family model, who reruns its checks
        # after the first, so the slowest chain's suite time doubles.
        cfg = self.cfg('standard'); cfg['_suite_min'] = 10; cfg['cross_family'] = {'model': 'other-large'}
        cfg['verifier'].update(budget_candidates=5, budget_candidates_critical=None)  # pinned, so the defaults can move
        b, v = CFG['_baseline'], cfg['verifier']
        plain = rp.project(copy.deepcopy(cfg), 20, None, MAT, 0, 2, bundles=2)
        self.assertEqual(plain, rp.project(copy.deepcopy(cfg), 20, None, MAT, 0, 2, bundles=2, critical=(0, 0)), 'no critical batch, no change')
        # A critical bundle's finder takes the bound angle, whose list feeds the reflector; its judges run a rung up.
        crit = rp.project(copy.deepcopy(cfg), 20, None, MAT, 0, 2, bundles=3, critical=(1, 1), reflector=True,
                          efforts={'judge': 'high', 'judge_critical': 'xhigh'})
        self.assertEqual((plain[0][1][5], crit[0][1][5]), (4 + 1, 4 + 2 + 2), 'a second judge on each critical batch, beside the grouper and the reflector its bounds feed')
        self.assertTrue(crit[0][1][1].endswith(', other-large x2'), crit[0][1][1])
        (lo, hi), (clo, chi) = plain[4], crit[4]
        self.assertEqual((hi - lo, chi - clo), (5 * 10, 2 * 5 * 10), 'the second judge lengthens the slowest chain')
        jo = 5 * b['judge_run_out'] + 15 * b['judge_read_out']
        fo = lambda e: b['finder_out_high'] if e in ('high', 'medium') else b['finder_out']
        first = jo / 2 + jo / 2 * fo('xhigh') / fo('high')  # the measured judges ran at high
        self.assertEqual(crit[2] - plain[2], round(first + jo / 2) - jo, 'the critical half a rung up, then read again')
        word = rp.project(copy.deepcopy(cfg), 20, None, MAT, 0, 2, bundles=2, efforts={'judge': 'xhigh', 'finders': ['xhigh', 'high']})
        self.assertEqual(word[0][1][2], 'xhigh'); self.assertEqual(word[0][0][2], 'xhigh x1, high x1', 'each finder at its own rung')
        self.assertGreater(word[2], plain[2], 'a judge over the measured high is priced over it')
        # The second judges run at the judge line, never judge_hot: the cell counts them there, and their output scales with it.
        self.assertEqual(crit[0][1][2], 'high x4, xhigh x2', 'two cold first judges and the two second judges at high, the two critical ones at xhigh')
        hot = rp.project(copy.deepcopy(cfg), 20, None, MAT, 0, 2, bundles=3, critical=(1, 1), reflector=True,
                         efforts={'judge': 'xhigh', 'judge_critical': 'xhigh'})
        self.assertEqual(hot[0][1][2], 'xhigh', 'every judge, the second ones included, at xhigh')
        self.assertEqual(hot[2] - plain[2], round(jo * fo('xhigh') / fo('high') + jo / 2 * fo('xhigh') / fo('high')) - jo,
                         'the second judges priced at the judge line too')
        # On a harness other than claude the second judges run at the variant their profile lists, high at the top.
        capped = copy.deepcopy(cfg); capped['cross_family'] = {'model': 'other-large', 'harness': 'opencode', 'variants': ['low', 'medium', 'high']}
        top = rp.project(capped, 20, None, MAT, 0, 2, bundles=3, critical=(1, 1), reflector=True, efforts={'judge': 'xhigh', 'judge_critical': 'xhigh'})
        self.assertEqual(top[0][1][2], 'xhigh x4, high x2', 'the second judges at the high variant their harness runs')
        self.assertEqual(top[2] - plain[2], round(jo * fo('xhigh') / fo('high') + jo / 2) - jo, 'and priced there')

    def test_the_plan_hands_the_runner_the_preset_so_the_critical_preset_s_second_judge_on_every_batch_is_counted(self):
        cfg = rp.apply(copy.deepcopy(CFG), 'critical'); cfg['cross_family'] = {'model': 'xf-model'}
        risk = {'files': [{'path': 'pkg/a.go', 'kind': 'code', 'tier': 'cold', 'added': 10, 'deleted': 0}], 'hot': [], 'warm': [], 'cold': ['pkg/a.go']}
        _, judges, (crit, seconds), _, _ = rp.runner_plan(cfg, None, False, 1, (), risk)
        self.assertEqual((judges, crit, seconds), (2, 0, 1), 'one cold batch, its second judge counted under the critical preset')

    def test_write_refuses_the_skills_repository_s_own_config(self):
        r = plan('--set', 'finder.max_per_bundle=5', '--write')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('--write saves to the config --config names', r.stderr)

    def test_a_set_key_the_stage_holds_nowhere_is_refused_by_name(self):
        r = plan('--set', 'finder.unit_lines=10')
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("--set finder.unit_lines: the finder stage holds no key 'unit_lines'", r.stderr)
        # A key only a preset's entry carries is still one the runner reads.
        self.assertEqual(plan('--set', 'finder.second=false').returncode, 0)

    def test_an_own_pr_round_drafts_nothing_so_its_clock_holds_no_draft(self):
        cfg = self.cfg('light')
        mins = rp.project(copy.deepcopy(cfg), 21, None, MAT, 0, 6)[4][0]
        cfg['_own_pr'] = True
        self.assertEqual(mins - rp.project(cfg, 21, None, MAT, 0, 6)[4][0], round(CFG['_baseline']['draft_min'] * min(1.0, max(0.4, 21 / 40))))


class Arguments(unittest.TestCase):
    def test_a_group_without_topics_refuses_and_a_write_beside_a_group_saves_the_knob_alone(self):
        r = plan('--group', 'EMPTY', '--group', 'B', '--topic', 'B1')
        self.assertNotEqual(r.returncode, 0); self.assertIn("--group 'EMPTY' carries no --topic", r.stderr)
        with tempfile.TemporaryDirectory() as d:
            cfg = pathlib.Path(d) / 'cfg.json'; cfg.write_text((ROOT / 'scripts' / 'workflows' / 'review-pipeline.json').read_text())
            r = plan('--config', str(cfg), '--group', 'G', '--topic', 'T', '--set', 'finder.max_per_bundle=4', '--write')
            self.assertEqual(r.returncode, 0, r.stderr)
            saved = json.loads(cfg.read_text()); self.assertNotIn('_groups', saved); self.assertEqual(saved['finder']['max_per_bundle'], 4)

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
