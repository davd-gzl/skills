"""models.py: a task picks its first available profile, and each review stage takes its model from models.json alone."""
import contextlib, io, json, pathlib, shutil, subprocess, sys, tempfile, unittest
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

    def test_a_task_skips_unavailable_profiles_and_fills_the_harness(self):
        tries, also, effort = models.task(models.load(path=self.path), 't')
        self.assertEqual([(p['name'], p['harness']) for p in tries], [('a', 'claude'), ('b', 'opencode')])
        self.assertEqual(([p['name'] for p in also], effort), (['b'], 'high'))
        cfg = models.load(path=self.path)
        self.assertEqual((models.first_model('t', cfg), models.first_model('none', cfg), models.first_model('gone', cfg)),
                         ('claude-a', None, None))

    def test_review_default_reports_the_same_codex_orchestrator_as_the_resolver(self):
        cfg = {
            'profiles': {'codex': {'model': 'fixture-codex', 'harness': 'codex', 'effort': 'low'}},
            'tasks': {'orchestrator': {'try': ['codex']}},
        }
        self.path.write_text(json.dumps(cfg))
        self.assertEqual(models.review_orchestrator(cfg),
                         {'model': 'fixture-codex', 'harness': 'codex', 'effort': 'low'})
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(models.main(['review-default', str(self.path)]), 0)
        self.assertEqual(out.getvalue(), 'fixture-codex\tcodex\n')

    def test_a_profile_with_no_model_is_refused(self):
        self.path.write_text(json.dumps({'profiles': {'x': {'harness': 'vibe'}}, 'tasks': {}}))
        with self.assertRaises(ValueError):
            models.load(path=self.path)

    def test_review_adapter_requires_an_absolute_command_and_provider_key_names(self):
        definition = {'argv': ['/opt/custom/review', '--quiet'], 'env': ['MODEL_API_KEY', 'MODEL_API_KEY']}
        self.assertEqual(models.review_adapters({'custom': definition}),
                         {'custom': {'argv': ['/opt/custom/review', '--quiet'], 'env': ['MODEL_API_KEY']}})
        for registry in (
            [], {'codex': definition}, {'constructor': definition}, {'custom': {'argv': ['review']}},
            {'custom': {'argv': ['/bin/review'], 'env': 'MODEL_API_KEY'}},
            *({'custom': {'argv': ['/bin/review'], 'env': [name]}}
              for name in ('GITHUB_API_KEY', 'SSH_API_KEY', 'KEYRING_API_KEY', 'GITHUB_TOKEN', 'SECRET=VALUE')),
        ):
            with self.subTest(registry=registry), self.assertRaises(ValueError):
                models.review_adapters(registry)

    def test_review_stages_take_their_model_from_models_json_alone(self):
        cfg = {**CFG, 'tasks': {**CFG['tasks'], 'review_finder': {'try': ['off', 'a']}, 'review_cross_family': {'try': ['b']}}}
        review = models.review_models({'finder': {'cap': 4}, 'verifier': {}, '_doc': ''}, cfg)
        self.assertEqual(review, {'finder': {'cap': 4, 'model': 'claude-a'}, 'verifier': {}, '_doc': '', 'cross_family': {'model': 'x/b', 'harness': 'opencode'}})
        for bad, tasks in (({'finder': {'model': 'x'}}, {}), ({'finder': {}}, {'review_nope': {'try': ['a']}}),
                           ({'finder': {}, 'verifier': {}}, {'review_read': {'try': ['a']}}),
                           ({'finder': {}}, {'review_judge_light': {'try': ['a']}})):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                models.review_models(bad, {**CFG, 'tasks': tasks})

    def test_a_stage_takes_its_profiles_harness_and_variants_unless_claude(self):
        profiles = {**CFG['profiles'], 'v': {'model': 'mistral-large', 'harness': 'vibe', 'variants': ['low', 'high']}}
        tasks = {'review_finder': {'try': ['v']}, 'review_verifier': {'try': ['a']}}
        review = models.review_models({'finder': {}, 'verifier': {}}, {'profiles': profiles, 'tasks': tasks})
        self.assertEqual(review, {'finder': {'model': 'mistral-large', 'harness': 'vibe', 'variants': ['low', 'high']},
                                  'verifier': {'model': 'claude-a'}})
        # A profile naming no harness on a model off claude still takes its variants; a claude-* one never does.
        profiles = {**profiles, 'n': {'model': 'x/n', 'variants': ['high', 'max']}, 'c': {'model': 'claude-c', 'variants': ['high']}}
        tasks = {'review_finder': {'try': ['n']}, 'review_verifier': {'try': ['c']}}
        review = models.review_models({'finder': {}, 'verifier': {}}, {'profiles': profiles, 'tasks': tasks})
        self.assertEqual(review, {'finder': {'model': 'x/n', 'variants': ['high', 'max']}, 'verifier': {'model': 'claude-c'}})

    def test_the_reflector_profile_sets_its_own_launch_options_on_legacy_config(self):
        profiles = {**CFG['profiles'], 'light': {'model': 'codex-light', 'harness': 'codex',
                                                'variants': ['low', 'medium'], 'effort': 'low'}}
        for profile, effort in (('light', 'low'), ('a', 'medium')):
            with self.subTest(profile=profile):
                tasks = {'review_reflector': {'try': ['off', profile], 'effort': 'medium'}}
                verifier = {'effort': 'high', 'harness': 'opencode'}
                review = models.review_models({'verifier': verifier.copy()}, {'profiles': profiles, 'tasks': tasks})
                want = profiles[profile].copy()
                want.setdefault('harness', 'claude')
                want['effort'] = effort
                self.assertEqual(review, {'reflector': want, 'verifier': verifier})

    def test_a_tier_task_of_a_known_stage_is_left_unread_and_blocks_no_launch(self):
        tasks = {'review_finder_light': {'try': ['a']}, 'review_finder_critical': {'try': ['a']}}
        self.assertEqual(models.review_models({'finder': {}}, {**CFG, 'tasks': tasks}), {'finder': {}})

    def test_workspace_json_sets_the_judges_candidate_cap_and_target(self):
        (self.tmp / 'workspace.json').write_text(json.dumps({'review_budget_candidates_critical': 5, 'review_budget_candidates_target': 3}))
        verifier = models.review_workspace({'verifier': {'budget_candidates_critical': 2}}, self.tmp)['verifier']
        self.assertEqual((verifier['budget_candidates_critical'], verifier['budget_candidates_target']), (5, 3))

    def test_workspace_json_sets_the_judges_score_budget(self):
        (self.tmp / 'workspace.json').write_text(json.dumps({'review_budget_score': 10, 'review_budget_score_critical': 8}))
        verifier = models.review_workspace({'verifier': {'budget_score': None}}, self.tmp)['verifier']
        self.assertEqual((verifier['budget_score'], verifier['budget_score_critical']), (10, 8))

    def test_no_models_json_is_every_step_on_the_session_model(self):
        cfg = models.load(path=self.tmp / 'absent.json')
        self.assertEqual((models.first_model('build', cfg), models.review_models({'finder': {}}, cfg)), (None, {'finder': {}}))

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

    def test_a_consumer_calling_through_its_scripts_link_reads_its_own_models_json(self):
        (self.tmp / 'skills').symlink_to(pathlib.Path(models.__file__).resolve().parents[1])
        (self.tmp / 'scripts').mkdir()
        (self.tmp / 'scripts' / 'models.py').symlink_to('../skills/scripts/models.py')
        for called in ('scripts/models.py', 'skills/scripts/models.py'):
            run = subprocess.run([sys.executable, self.tmp / called, 'pick', 't'], capture_output=True, text=True)
            self.assertEqual((run.returncode, run.stdout), (0, 'a claude-a claude high also:b\n'), called)


if __name__ == '__main__':
    unittest.main()
