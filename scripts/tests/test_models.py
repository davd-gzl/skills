"""models.py: a task picks its first available profile, a variant file overrides the task keys it names and keeps the
rest, compare ranks each configuration's recorded runs, and promote writes a variant into the defaults."""
import contextlib, io, json, pathlib, shutil, sys, tempfile, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import models  # noqa: E402

CFG = {'profiles': {'a': {'model': 'claude-a'}, 'b': {'model': 'x/b', 'harness': 'opencode'},
                    'off': {'model': 'claude-off', 'available': False}},
       'tasks': {'t': {'try': ['off', 'a', 'b'], 'also': ['off', 'b'], 'effort': 'high'}, 'none': {'try': ['off']}}}


class Models(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.path = self.tmp / 'models.json'
        self.path.write_text(json.dumps(CFG))

    def variant(self, over):
        p = self.tmp / 'v.json'
        p.write_text(json.dumps(over))
        return p

    def test_a_task_skips_unavailable_profiles_and_fills_the_harness(self):
        tries, also, effort = models.task(models.load(path=self.path), 't')
        self.assertEqual([(p['name'], p['harness']) for p in tries], [('a', 'claude'), ('b', 'opencode')])
        self.assertEqual(([p['name'] for p in also], effort), (['b'], 'high'))
        cfg = models.load(path=self.path)
        self.assertEqual((models.first_model('t', cfg), models.first_model('none', cfg), models.first_model('gone', cfg)),
                         ('claude-a', None, None))

    def test_a_variant_overrides_the_task_keys_it_names_and_keeps_the_rest(self):
        cfg = models.load(self.variant({'tasks': {'t': {'try': ['b']}}}), self.path)
        self.assertEqual(cfg['tasks']['t'], {'try': ['b'], 'also': ['off', 'b'], 'effort': 'high'})
        self.assertEqual((models.first_model('t', cfg), models.first_model('none', cfg)), ('x/b', None))

    def test_a_variant_that_sets_profiles_or_widens_a_task_is_refused(self):
        # Which models may run, and on which work, is the user's: a variant only reorders or drops.
        for over in ({'profiles': {'off': {'model': 'claude-off'}}}, {'tasks': {'none': {'try': ['a']}}},
                     {'tasks': {'none': {'also': ['b']}}}, {'tasks': {'new': {'try': ['a']}}}, {'tasks': {'t': ['a']}}, [],
                     {'tasks': {'none': {'judges': ['a']}}}):
            with self.subTest(over=over), self.assertRaises(ValueError):
                models.load(self.variant(over), self.path)
        self.assertEqual(models.load(self.variant({'tasks': {'t': {'try': ['b', 'a'], 'also': []}}}), self.path)['tasks']['t']['try'], ['b', 'a'])

    def test_a_profile_with_no_model_is_refused(self):
        self.path.write_text(json.dumps({'profiles': {'x': {'harness': 'vibe'}}, 'tasks': {}}))
        with self.assertRaises(ValueError):
            models.load(path=self.path)

    def test_promote_writes_the_variant_into_the_defaults(self):
        models.promote(self.variant({'tasks': {'t': {'try': ['b']}}}), self.path)
        written = json.loads(self.path.read_text())
        self.assertEqual((written['tasks']['t']['try'], written['tasks']['t']['effort'], written['tasks']['none'], written['profiles']),
                         (['b'], 'high', {'try': ['off']}, CFG['profiles']))

    def test_a_config_label_changes_with_its_text_and_the_base_under_it(self):
        v = self.variant({'tasks': {'t': {'try': ['b']}}})
        before, bare = models.label(v, self.path), models.label(path=self.path)
        self.path.write_text(json.dumps({**CFG, 'tasks': {'t': {'try': ['b']}}}))
        self.assertNotEqual(before, models.label(v, self.path))
        self.assertNotEqual(bare, models.label(path=self.path))

    def test_compare_ranks_by_quality_within_a_risk_band_before_cost(self):
        runs = self.tmp / 'runs.jsonl'
        # cheap.json is cheaper but good once in two; models.json costs more and is good every time, so it leads.
        rows = [('models.json', 2.0, True, 5), ('models.json', 2.0, True, 6), ('cheap.json', 0.5, True, 5), ('cheap.json', 0.5, False, 5),
                ('cheap.json', 0.4, True, 1)]
        runs.write_text(''.join(json.dumps({'workflow': 'w', 'config': c, 'mode': 'max', 'exit': 0, 'cost': cost, 'minutes': 2,
                                            'quality': q, 'risk': r}) + '\n' for c, cost, q, r in rows)
                        + json.dumps({'workflow': 'w', 'config': 'cheap.json', 'exit': 0, 'cost': 0, 'minutes': 0, 'quality': True, 'again': True}) + '\n')
        table = models.compare('w', runs).splitlines()
        self.assertEqual(table[2:], ['| w | high | models.json max | 2 | 2/2 (few) | $2.00 | 2.0 | 0 | 0 |',
                                     '| w | high | cheap.json max | 2 | 1/2 (few) | $0.50 | 2.0 | 0 | 0 |',
                                     '| w | low | cheap.json max | 1 | 1/1 (few) | $0.40 | 2.0 | 0 | 0 |'])
        self.assertEqual(models.compare('w', self.tmp / 'missing.jsonl'), 'no runs recorded')

    def test_agreement_counts_each_shadow_against_its_main_profile(self):
        runs = self.tmp / 'runs.jsonl'
        shadow = lambda r, s: {'task': 'rate', 'line': 2, 'main': 'main', 'shadow': 'light', 'risk': r, 'shadow_risk': s}
        runs.write_text(json.dumps({'workflow': 'w', 'shadows': [shadow(5, 5), shadow(6, 4), shadow(2, 3)]}) + '\n')
        self.assertEqual(models.agreement(runs).splitlines()[2], '| rate | main | light | 3 (few) | 1 | 1 | 1 | 1/2 |')

    def test_review_stages_take_their_model_from_models_json_alone(self):
        cfg = {**CFG, 'tasks': {**CFG['tasks'], 'review_finder': {'try': ['off', 'a']}, 'review_read': {'try': ['a']},
                                'review_cross_family': {'try': ['b']}}}
        review = models.review_models({'finder': {'cap': 4}, 'verifier': {}, '_doc': ''}, cfg)
        self.assertEqual(review, {'finder': {'cap': 4, 'model': 'claude-a'}, 'verifier': {'read_model': 'claude-a'}, '_doc': ''})
        for bad, tasks in (({'finder': {'model': 'x'}}, {}), ({'finder': {}}, {'review_nope': {'try': ['a']}})):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                models.review_models(bad, {**CFG, 'tasks': tasks})

    def test_no_models_json_is_every_step_on_the_session_model(self):
        cfg = models.load(path=self.tmp / 'absent.json')
        self.assertEqual((models.first_model('build', cfg), models.review_models({'finder': {}}, cfg)), (None, {'finder': {}}))

    def test_a_variant_may_pick_a_mode_models_json_defines(self):
        self.path.write_text(json.dumps({**CFG, 'modes': {'max': {}}, 'mode': None}))
        self.assertEqual(models.load(self.variant({'mode': 'max'}), self.path)['mode'], 'max')
        with self.assertRaises(ValueError):
            models.load(self.variant({'mode': 'cheapest'}), self.path)

    def test_pick_prints_the_first_available_profile_and_refuses_an_unknown_task(self):
        default = models.DEFAULT
        models.DEFAULT = self.path
        self.addCleanup(setattr, models, 'DEFAULT', default)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(models.main(['pick', 't']), 0)
            self.assertEqual(models.main(['pick', 'none']), 2)
            self.assertEqual(models.main(['pick', 'gone']), 2)
            self.assertEqual(models.main(['pick', 't', '--models']), 2)
        self.assertEqual(out.getvalue(), 'a claude-a claude high also:b\n')
        cfg = json.loads(self.path.read_text())
        cfg['profiles']['a']['effort'] = 'max'
        self.path.write_text(json.dumps(cfg))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(models.main(['pick', 't']), 0)
        self.assertEqual(out.getvalue(), 'a claude-a claude max also:b\n', 'a profile\'s own effort overrides the task\'s')


if __name__ == '__main__':
    unittest.main()
