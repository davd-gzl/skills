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


class Projection(unittest.TestCase):
    def test_plan_shows_cross_bundle_guarantee_owner_and_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            base = pathlib.Path(directory)
            material, risk, guarantees = (base / name for name in ('material.json', 'risk.json', 'guarantees.json'))
            material.write_text(json.dumps(MAT))
            risk.write_text(json.dumps({'files': [
                {'path': name, 'kind': 'code', 'tier': 'hot', 'added': 80, 'deleted': 0}
                for name in ('load/b.go', 'store/a.go')
            ]}))
            guarantees.write_text(json.dumps([{'id': 'reload', 'statement': 'Stored values survive reload',
                'files': ['store/a.go', 'load/b.go'], 'evidence': 'A passing reload check',
                'formal_proof': [{'tool': 'Z3', 'coverage': 'partial', 'obligation': 'Value x | y is unchanged',
                                  'assumptions': 'The key identifies one value'}]}]))
            result = plan('--preset', 'tight', '--material', str(material), '--risk', str(risk),
                          '--guarantees', str(guarantees))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('| Guarantee | Owner | Independent finder | Bundles | Evidence |', result.stdout)
            self.assertRegex(result.stdout, r'(?m)^\| reload — Stored values survive reload \| Finder 2 .* \| — \| 1, 2 \| A passing reload check \|$')
            self.assertIn('| reload | Z3 | partial | Value x \\| y is unchanged | The key identifies one value |', result.stdout)
            mixed = plan('--preset', 'tight', '--material', str(material), '--risk', str(risk),
                         '--guarantees', str(guarantees), '--group', 'Existing bound', '--topic', 'The first limit holds')
            self.assertEqual(mixed.returncode, 0, mixed.stderr)
            self.assertRegex(mixed.stdout, r'(?m)^\| 2 \| (find:store:[^| ]+) \| code \|')
            owner = re.search(r'(?m)^\| 2 \| (find:store:[^| ]+)', mixed.stdout)[1]
            self.assertIn(f'Finder 2 ({owner})', mixed.stdout)
            comparison = plan('--compare', '--material', str(material), '--risk', str(risk),
                              '--guarantees', str(guarantees))
            self.assertEqual(comparison.returncode, 0, comparison.stderr)
            self.assertIn('| wide |', comparison.stdout)
            self.assertIn('The bound-only preset is omitted', comparison.stdout)

    def test_focus_width_names_match_existing_presets(self):
        for width, preset in (('tight', 'heavy'), ('standard', 'standard'), ('wide', 'light')):
            with self.subTest(width=width):
                current = plan('--preset', width, '--topic', 'The bound holds')
                legacy = plan('--preset', preset, '--topic', 'The bound holds')
                self.assertEqual(current.returncode, 0, current.stderr)
                self.assertEqual(current.stdout, legacy.stdout)
                self.assertIn(f'Focus width: {width}, scope: normal', current.stdout)
                self.assertIn('| Bound check |', current.stdout)

    def test_a_custom_default_harness_comes_from_the_pinned_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            pin = pathlib.Path(directory) / 'review-profile.json'
            pin.write_text(json.dumps({
                'version': 1, 'name': 'fixture', 'head': 'a' * 40,
                'adapters': {'fixture-adapter': {'argv': ['/usr/local/bin/review-adapter']}},
                'stages': {},
            }))
            preview = plan('--model', 'claude-fixture', '--harness', 'fixture-adapter', '--review-profile-file', str(pin))
            self.assertEqual(preview.returncode, 0, preview.stderr)
            self.assertIn('| claude-fixture | fixture-adapter |', preview.stdout)
            unpinned = plan('--model', 'claude-fixture', '--harness', 'fixture-adapter')
            self.assertNotEqual(unpinned.returncode, 0)
            self.assertIn("unknown review harness 'fixture-adapter'", unpinned.stderr)

    def test_structured_cost_matches_the_display_and_unknown_cost_is_null(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            projection = root / 'projection.json'
            config = root / 'workspace.json'
            for rate, priced in ((None, False), (2, True), (-0.001, False), (1e308, False)):
                with self.subTest(rate=rate):
                    rates = {} if rate is None else {'claude-opus-5': {'out': rate, 'read': rate, 'write_1h': rate}}
                    config.write_text(json.dumps({'rates': {'per_million': rates}}))
                    run = subprocess.run(
                        [str(ROOT / 'scripts' / 'review-plan.py'), '--model', 'claude-opus-5',
                         '--projection-out', str(projection)],
                        cwd=ROOT, capture_output=True, text=True,
                        env={**os.environ, 'WORKSPACE_ROOT': directory},
                    )
                    self.assertEqual(run.returncode, 0, run.stderr)
                    display = re.search(r'^Projected cost: about \$([\d,]+)', run.stdout, re.M)
                    cost = json.loads(projection.read_text())['estimated_cost_usd']
                    if priced:
                        self.assertIsNotNone(display, run.stdout)
                        self.assertEqual(cost, int(display.group(1).replace(',', '')))
                    else:
                        self.assertIsNone(display)
                        self.assertIsNone(cost)


    def test_worker_cost_uses_each_routed_model_and_requires_its_rates(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            config_path = root / 'pipeline.json'
            config = copy.deepcopy(SHIPPED)
            config['_baseline'].update(finder_out=1_000_000, finder_out_high=1_000_000,
                                       judge_run_out=1_000_000, judge_read_out=1_000_000,
                                       verifier_out=1_000_000, cache_write_share=0.5,
                                       stage_turns={'finder': 1, 'verifier': 1},
                                       stage_ctx={'finder': 1_000_000, 'verifier': 1_000_000})
            config['verifier'].update(budget_candidates=8, budget_candidates_critical=8, budget_candidates_target=8)
            config_path.write_text(json.dumps(config))
            material = root / 'material.json'
            material.write_text(json.dumps({**MAT, 'files': 3, 'doc_files': 1, 'page_files': 1,
                                            'claim_files': ['README.md']}))
            risk = root / 'risk.json'
            risk.write_text(json.dumps({'files': [
                {'path': 'main.go', 'kind': 'code', 'added': 10, 'deleted': 0},
                {'path': 'README.md', 'kind': 'doc', 'added': 10, 'deleted': 0},
                {'path': 'index.html', 'kind': 'doc', 'added': 10, 'deleted': 0},
            ]}))
            models = {
                'finder': 'opencode/runner-code',
                'content_finder': 'runner-content',
                'reflector': 'runner-reflect',
                'verifier': 'runner-check',
                'cross_family': 'runner-secondary',
            }
            (root / 'models.json').write_text(json.dumps({
                'profiles': {stage: {'model': model, 'harness': 'codex'} for stage, model in models.items()},
                'tasks': {f'review_{stage}': {'try': [stage]} for stage in models},
            }))
            rates = {
                'opencode/runner-code': {'out': 2, 'read': 3, 'write_1h': 4},
                'runner-code': {'out': 500, 'read': 500, 'write_1h': 500},
                'runner-content': {'out': 5, 'read': 6, 'write_1h': 7},
                'runner-reflect': {'out': 17, 'read': 18, 'write_1h': 19},
                'runner-check': {'out': 11, 'read': 12, 'write_1h': 13},
                'runner-secondary': {'out': 23, 'read': 24, 'write_1h': 25},
                'unused-session': {'out': 100, 'read': 100, 'write_1h': 100},
            }
            projection_path = root / 'projection.json'
            cmd = [str(ROOT / 'scripts' / 'review-plan.py'), '--config', str(config_path), '--scope', 'full',
                   '--model', 'unused-session', '--candidates', '4', '--critical-path',
                   '--material', str(material), '--risk', str(risk), '--projection-out', str(projection_path)]

            def run(with_second, references=None):
                books = {'per_million': rates}
                if references is not None:
                    books['review_per_million'] = references
                (root / 'workspace.json').write_text(json.dumps({'rates': books}))
                result = subprocess.run([*cmd, *(['--second-judge'] if with_second else [])],
                                        cwd=ROOT, capture_output=True, text=True,
                                        env={**os.environ, 'WORKSPACE_ROOT': directory})
                self.assertEqual(result.returncode, 0, result.stderr)
                return result.stdout, json.loads(projection_path.read_text())

            output, total = run(with_second=True)
            for worker_row in (
                '| opencode/runner-code | Finder | 1 | 1,000,000 | 1,000,000 | 500,000 | $7.00 |',
                '| runner-content | Content finder | 2 | 2,000,000 | 2,000,000 | 1,000,000 | $29.00 |',
                '| runner-reflect | Reflector | 1 | 1,000,000 | 1,000,000 | 500,000 | $44.50 |',
                '| runner-check | Verifier | 1 | 4,000,000 | 1,000,000 | 500,000 | $62.50 |',
                '| runner-secondary | Cross-family finder | 1 | 1,000,000 | 1,000,000 | 500,000 | $59.50 |',
                '| runner-secondary | Cross-family verifier | 1 | 4,000,000 | 1,000,000 | 500,000 | $128.50 |',
            ):
                self.assertIn(worker_row, output)
            self.assertNotIn('| unused-session |', output)
            self.assertIn('Planning, drafting and the judges that follow the reflector', output)
            self.assertEqual(total, {'estimated_cost_usd': 331, 'cost_scope': 'workers', 'unpriced_models': []})

            self.assertNotIn('API reference', output)
            references = {
                'runner-reflect': {'in': 1, 'out': 3, 'read': 0, 'write': 3, 'basis': 'fixture API rates'},
                'runner-code': {'in': 1, 'out': 2, 'read': 2, 'write': 2},
            }
            mixed, total = run(with_second=True, references=references)
            self.assertIn('| runner-reflect | Reflector | 1 | 1,000,000 | 1,000,000 | 500,000 | $4.50 (API reference) |', mixed)
            self.assertIn('| opencode/runner-code | Finder | 1 | 1,000,000 | 1,000,000 | 500,000 | $7.00 |', mixed)
            self.assertIn('Projected cost: about $291 for workers using API-reference estimates where marked', mixed)
            self.assertIn('Account billing is separate.', mixed)
            self.assertEqual(total, {'estimated_cost_usd': 291, 'cost_scope': 'workers', 'unpriced_models': []})

            exact = rates.pop('opencode/runner-code')
            aliased, total = run(with_second=True, references=references)
            self.assertIn('| opencode/runner-code | Finder | 1 | 1,000,000 | 1,000,000 | 500,000 | $1,250.00 |', aliased)
            self.assertEqual(total['estimated_cost_usd'], 1534)

            fallback = rates.pop('runner-code')
            held, total = run(with_second=True, references=references)
            self.assertIn('missing or invalid rates for opencode/runner-code', held)
            self.assertEqual(total, {'estimated_cost_usd': None, 'cost_scope': 'workers',
                                     'unpriced_models': ['opencode/runner-code']})
            rates['runner-code'] = fallback
            rates['opencode/runner-code'] = exact

            for invalid_field, invalid_value in (('write', None), ('in', True), ('read', -1), ('out', 10**400)):
                with self.subTest(invalid_field=invalid_field):
                    invalid = {**references, 'runner-reflect': {**references['runner-reflect'], invalid_field: invalid_value}}
                    held, total = run(with_second=True, references=invalid)
                    self.assertIn('missing or invalid rates for runner-reflect', held)
                    self.assertEqual(total, {'estimated_cost_usd': None, 'cost_scope': 'workers',
                                             'unpriced_models': ['runner-reflect']})

            rates.pop('runner-secondary')
            without_second, total = run(with_second=False)
            self.assertNotIn('| runner-secondary |', without_second)
            self.assertEqual(total['estimated_cost_usd'], 143)
            self.assertEqual(total['unpriced_models'], [])

            rates.pop('runner-content')
            incomplete, total = run(with_second=True)
            self.assertIn('missing or invalid rates for runner-content, runner-secondary', incomplete)
            self.assertNotIn('Projected cost: about $', incomplete)
            self.assertIsNone(total['estimated_cost_usd'])
            self.assertEqual(total['unpriced_models'], ['runner-content', 'runner-secondary'])

    def test_preview_names_the_reflector_profile_and_keeps_the_projection_baseline(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            models = root / 'models.json'
            config = {
                'profiles': {'reflect': {'model': 'codex-light', 'harness': 'codex'}},
                'tasks': {},
            }
            cmd = [str(ROOT / 'scripts' / 'review-plan.py'), '--model', 'claude-example', '--candidates', '7']
            def run():
                models.write_text(json.dumps(config))
                result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                                        env={**os.environ, 'WORKSPACE_ROOT': directory})
                self.assertEqual(result.returncode, 0, result.stderr)
                return result.stdout
            default = run()
            config['tasks']['review_reflector'] = {'try': ['reflect'], 'effort': 'low'}
            selected = run()
            self.assertIn('| reflector |', default)
            self.assertRegex(selected, r'(?m)^\| reflector \| codex-light \| codex \| low \|.* \| 1 \|$')
            self.assertRegex(selected, r'(?m)^\| verifier \| claude-example \| claude \| high \|.* \| 3 \|$')
            projection = r'(?m)^Projected round: .*'
            self.assertEqual(re.search(projection, selected)[0], re.search(projection, default)[0])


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

    def test_the_cross_family_roles_choose_the_twin_and_the_second_judge(self):
        m, risk = self.shape_conn(tiers={'pkg/conn/a.go': 'hot'})
        def run(roles):
            cfg = self.cfg('heavy'); cfg['cross_family'] = {'model': 'other-large', **({'roles': roles} if roles else {})}
            packing, _, (_, seconds), _ = rp.runner_plan(cfg, m, risk=risk)
            return sum(1 for p in packing if ':other-' in p['label'] or '-other-' in p['label']), seconds
        twins, seconds = run(None)
        self.assertEqual((twins, seconds > 0), (2, True), 'a stage naming no roles takes both, as --second-judge')
        self.assertEqual(run(['finder']), (2, 0), 'the finder role alone twins each finder and adds no second judge')
        self.assertEqual(run(['judge']), (0, seconds), 'the judge role alone adds the second judge and no twin')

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

    def test_every_finder_is_priced_at_finder_effort_critical_or_not_and_the_effort_word_moves_them_all(self):
        m, risk = self.shape_conn()
        cfg = self.cfg('standard')
        outs = []
        for critical in (False, True):
            packing = rp.finders(cfg, m, risk=risk, critical_path=critical)
            rows, _, out = rp.project(copy.deepcopy(cfg), None, None, m, 0, len(packing))[:3]
            self.assertEqual(rows[0][2], 'high'); outs.append(out)
        self.assertEqual(outs[0], outs[1], 'critical code takes no other effort')
        word = self.cfg('standard', effort='xhigh')
        packing = rp.finders(word, m, risk=risk)
        rows, _, out = rp.project(copy.deepcopy(word), None, None, m, 0, len(packing))[:3]
        self.assertEqual(rows[0][2], 'xhigh')
        b = CFG['_baseline']
        self.assertEqual(out - outs[0], 2 * (b['finder_out'] - b['finder_out_high']), 'both finders at the word\'s output, the judges the same')

    def shape_conn(self, tiers=None):
        """A connection package's shape: two code files and their two tests, nothing hot unless tiers say."""
        files = [('pkg/conn/a.go', 'code', 100), ('pkg/conn/b.go', 'code', 100),
                 ('pkg/conn/a_test.go', 'test', 420), ('pkg/conn/b_test.go', 'test', 420)]
        risk = {'files': [{'path': f, 'kind': k, 'added': n, 'deleted': 0, 'tier': (tiers or {}).get(f, 'warm')} for f, k, n in files]}
        return dict(MAT, files=4, test_files=2, added_lines=1040), risk

    def test_a_score_budget_batches_judges_on_the_verify_work_their_candidates_carry(self):
        m, risk = self.shape_conn()
        def judges(cands, **verifier):
            cfg = self.cfg('heavy'); cfg['verifier'].update(verifier)
            return rp.runner_plan(cfg, m, risk=risk, candidates=cands)[1]
        on = lambda n, **k: [{'index': i, 'file': 'pkg/conn/a.go', 'line': i + 1, **k} for i in range(n)]
        self.assertEqual(judges(on(6), budget_candidates=3), 2, 'no score budget: the count cap of three, as before')
        self.assertEqual(judges(on(6), budget_candidates=3, budget_score=6), 2, 'unscored candidates weigh two, so six to a judge is three')
        self.assertEqual(judges(on(10, effort=1), budget_candidates=3, budget_score=10), 1, 'ten trivial checks fit one judge past the count cap')
        self.assertEqual(judges(on(4, effort=3), budget_score=10), 2, 'three builds fill a judge, the fourth takes another')
        self.assertEqual(judges(on(5, effort=3, shares='harness'), budget_score=10), 2, 'a shared setup counts one less after the first: 3+2+2+2, then 2')
        self.assertEqual(judges(on(5, effort=3, shares='harness'), budget_score=10), judges(on(5, effort=3, shares='harness'), budget_score=10, budget_candidates_target=1), 'the score replaces the count target')
        two = [{'index': 0, 'file': 'pkg/conn/a.go', 'line': 1, 'effort': 3}] + [{'index': i, 'file': 'pkg/conn/b.go', 'line': i, 'effort': 3, 'shares': 'h'} for i in (1, 2, 3)]
        self.assertEqual(judges(two, budget_score=10), 1, 'a file whose own shared setup fits, 3 + 3+2+2, joins the batch')
        self.assertEqual(judges(on(10, effort=1), model='judge-a', budget_score={'default': 5, 'judge-a': 10}), 1, 'the judge model reads its own score')
        self.assertEqual(judges(on(10, effort=1), model='judge-b', budget_score={'default': 5, 'judge-a': 10}), 2, 'another model reads the default')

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
        self.assertIn('| Finder | Name | Kind | Bundle | Zones | Label | Files | Code lines | Model | Harness | Review effort | Second judge | Angles |', launch)
        self.assertIn('| 1 | find:root:AB-lines+removed+reach | code | 1 | p0, p1, p2, p3, p4, p5, p6, p7 | code | 24 | 312 | session | resolved at launch | high | no | A then B |', launch)
        self.assertIn('Bundles: 1 of at most 400 lines of code, 0 hot, 0 cross-family finders.', launch)
        for old in ('planner', 'lines, reach', 'Angles the word runs'):
            self.assertNotIn(old, launch)
        self.assertNotIn('Angles the word runs', out.stdout)
        self.assertIn('| finder | skills/review-finder/SKILL.md |', out.stdout)
        self.assertIn('The floor, one candidate per finder, is', out.stdout, 'one bundle: the floor shows by its output')
        self.assertIn('Each finder is priced at 38 turns of ~129k context whatever its bundle\'s code lines', out.stdout)
        crit = plan('--preset', 'light', '--material', str(m), '--risk', str(risk), '--critical-path')
        self.assertIn('| 1 | find:root:AB-lines+removed+reach+bounds | code | 1 | p0, p1, p2, p3, p4, p5, p6, p7 | hot | 24 | 312 | session | resolved at launch | xhigh | no | A then B, bound angle |', crit.stdout)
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
        (ws / 'models.json').write_text(json.dumps({
            'profiles': {'x': {'model': 'other-large', 'harness': 'vibe'}, 'judge': {'model': 'opencode/judge'}},
            'tasks': {'review_cross_family': {'try': ['x']}, 'review_verifier': {'try': ['judge']}},
        }))
        for word, second in (([], False), (['--second-judge'], True)):
            r = subprocess.run([str(ROOT / 'scripts' / 'review-plan.py'), '--preset', 'light', '--material', str(m), '--risk', str(risk), '--critical-path',
                                '--model', 'claude-example', '--set', 'finder.effort=xhigh', *word],
                               cwd=ROOT, capture_output=True, text=True, env={**os.environ, 'WORKSPACE_ROOT': str(ws)})
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn(f'1 hot, {1 if second else 0} cross-family finder{"" if second else "s"}. ', r.stdout, word)
            self.assertEqual('other-large judges each hot batch a second time' in r.stdout, second, word)
            finder_rows = [line.split(' | ') for line in r.stdout.splitlines() if re.match(r'^\| \d+ \| find:', line)]
            expected = [['claude-example', 'claude', 'xhigh', 'yes' if second else 'no']]
            if second:
                expected.append(['other-large', 'vibe', 'xhigh', 'yes'])
            self.assertEqual([row[8:12] for row in finder_rows], expected)
            self.assertIn('| verifier | opencode/judge | opencode | xhigh |', r.stdout)
            self.assertEqual('| cross-family verifier | other-large | vibe | xhigh |' in r.stdout, second)

        (ws / 'models.json').write_text('invalid')
        (ws / 'review.json').write_text(json.dumps({
            'profiles': {'main': {'model': 'claude-example'}, 'twin': {'model': 'other-large', 'harness': 'vibe'},
                         'extra': {'model': 'other-judge', 'harness': 'codex'}},
            'tasks': {'orchestrator': {'try': ['main']}, 'review_second_judge': {'try': ['extra']},
                      'review_cross_family': {'try': ['twin'], 'roles': ['finder']}},
        }))
        r = subprocess.run([str(ROOT / 'scripts' / 'review-plan.py'), '--material', str(m), '--risk', str(risk),
                            '--critical-path', '--model', 'claude-example'], cwd=ROOT, capture_output=True,
                           text=True, env={**os.environ, 'WORKSPACE_ROOT': str(ws)})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('twin on other-large', r.stdout)
        self.assertIn('| cross-family verifier | other-judge | codex |', r.stdout)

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
            stage_table = r.stdout.split('| Finder |', 1)[0]
            rows = [line for line in stage_table.splitlines()
                    if line.startswith(('| verifier |', '| cross-family verifier |'))]
            return sum(int(line.rstrip(' |').rsplit('|', 1)[1]) for line in rows)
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


class Stages(unittest.TestCase):
    def cfg(self, preset):
        return rp.apply(copy.deepcopy(CFG), preset)

    def test_the_agents_are_the_finders_and_the_judges_alone(self):
        # A rule cuts the bundles, so no planner row; the master assembles and writes the draft and the overview in the session.
        for preset in ('light', 'standard', 'heavy', 'critical'):
            rows, agents = rp.project(self.cfg(preset), 8, None, MAT, 0, 2)[:2]
            self.assertEqual([r[0].split(' ')[0] for r in rows], ['finder', 'verifier'], preset)
            self.assertEqual(agents, sum(r[5] for r in rows), preset)

    def test_a_reflector_and_a_judge_per_bundle_and_every_split_keeps_every_band(self):
        rows = rp.project(self.cfg('standard'), 7, None, MAT, 0, 4)[0]
        self.assertEqual(next(r for r in rows if r[0] == 'verifier')[5], 3 + 1, 'seven candidates in one bundle, three judges at three a judge, and one reflector')
        rows = rp.project(self.cfg('standard'), 7, None, MAT, 0, 4, bundles=3)[0]
        self.assertEqual(next(r for r in rows if r[0] == 'verifier')[5], 3 + 1, 'one judge a bundle')
        self.assertEqual(rp.project(self.cfg('light'), None, None, MAT, 0, 4)[0][0][3].split(',')[0], 'every band kept')
        self.assertEqual(rp.project(self.cfg('standard'), None, None, MAT, 0, 4)[0][0][3].split(',')[0], 'every band kept')

    def test_a_round_with_no_projected_candidates_still_runs_its_reflector_once(self):
        config = self.cfg('critical')
        reflector = {'model': 'codex-light', 'harness': 'codex', 'effort': 'low'}
        default, unrouted = rp.project(config, None, nfinders=0)[:2]
        selected, routed = rp.project(config, None, nfinders=0, reflector=reflector)[:2]
        self.assertEqual([(row[0], row[5]) for row in default], [('finder x0', 0), ('verifier', 1)])
        self.assertEqual([(row[0], row[5]) for row in selected], [('finder x0', 0), ('reflector', 1), ('verifier', 0)])
        self.assertEqual(unrouted, routed)

    def test_a_second_judge_reruns_each_critical_batch_s_checks_and_reads_its_candidates_again(self):
        # 20 candidates, five of them run-shaped, at five a judge: four first judges. With one of the runner's two
        # batches critical, half the candidates sit on critical batches, judged at verifier.effort_critical, and
        # each critical batch is judged again by a second judge on the cross-family model, who reruns its checks
        # after the first, so the slowest chain's suite time doubles.
        cfg = self.cfg('standard'); cfg['_suite_min'] = 10; cfg['cross_family'] = {'model': 'other-large'}
        cfg['verifier'].update(budget_candidates=5, budget_candidates_critical=None, effort='high', effort_critical='xhigh')  # pinned, so the defaults can move
        b, v = CFG['_baseline'], cfg['verifier']
        plain = rp.project(copy.deepcopy(cfg), 20, None, MAT, 0, 2, bundles=2)
        self.assertEqual(plain, rp.project(copy.deepcopy(cfg), 20, None, MAT, 0, 2, bundles=2, critical=(0, 0)), 'no critical batch, no change')
        crit = rp.project(copy.deepcopy(cfg), 20, None, MAT, 0, 2, bundles=3, critical=(1, 1))
        self.assertEqual((plain[0][1][5], crit[0][1][5]), (4 + 1, 4 + 1), 'the primary judges and reflector share a row')
        self.assertEqual((crit[0][2][0], crit[0][2][1], crit[0][2][5]), ('cross-family verifier', 'other-large', 2),
                         'the two cross-family judges have their own row')
        (lo, hi), (clo, chi) = plain[4], crit[4]
        self.assertEqual((hi - lo, chi - clo), (5 * 10, 2 * 5 * 10), 'the second judge lengthens the slowest chain')
        jo = 5 * b['judge_run_out'] + 15 * b['judge_read_out']
        fo = lambda e: b['finder_out_high'] if e in ('high', 'medium') else b['finder_out']
        first = jo / 2 + jo / 2 * fo(v.get('effort_critical') or v['effort']) / fo(v['effort'])
        self.assertEqual(crit[2] - plain[2], round(first + jo / 2) - jo, 'the critical half at effort_critical, then read again')
        cfg['second_judge'] = {'model': 'extra', 'effort': 'xhigh'}
        extra = rp.project(cfg, 20, None, MAT, 0, 2, bundles=3, critical=(1, 1))
        self.assertEqual(extra[2] - plain[2], round(first + jo / 2 * fo('xhigh') / fo(v['effort'])) - jo)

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
