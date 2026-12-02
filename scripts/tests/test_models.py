"""models.py: a task picks its first available profile, and each review stage takes its model from models.json alone."""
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

    def test_a_task_skips_unavailable_profiles_and_fills_the_harness(self):
        tries, also, effort = models.task(models.load(path=self.path), 't')
        self.assertEqual([(p['name'], p['harness']) for p in tries], [('a', 'claude'), ('b', 'opencode')])
        self.assertEqual(([p['name'] for p in also], effort), (['b'], 'high'))
        cfg = models.load(path=self.path)
        self.assertEqual((models.first_model('t', cfg), models.first_model('none', cfg), models.first_model('gone', cfg)),
                         ('claude-a', None, None))

    def test_a_profile_with_no_model_is_refused(self):
        self.path.write_text(json.dumps({'profiles': {'x': {'harness': 'vibe'}}, 'tasks': {}}))
        with self.assertRaises(ValueError):
            models.load(path=self.path)

    def test_review_stages_take_their_model_from_models_json_alone(self):
        cfg = {**CFG, 'tasks': {**CFG['tasks'], 'review_finder': {'try': ['off', 'a']}, 'review_read': {'try': ['a']},
                                'review_cross_family': {'try': ['b']}}}
        review = models.review_models({'finder': {'cap': 4}, 'verifier': {}, '_doc': ''}, cfg)
        self.assertEqual(review, {'finder': {'cap': 4, 'model': 'claude-a'}, 'verifier': {'read_model': 'claude-a'}, '_doc': ''})
        with self.assertRaises(ValueError):
            models.review_models({'finder': {'model': 'x'}}, {**CFG, 'tasks': {}})

    def test_a_task_naming_a_stage_of_the_other_config_is_skipped(self):
        # review_scouting is a stage of review-pipeline-next.json alone, review_triage of review-pipeline.json alone.
        cfg = {**CFG, 'tasks': {'review_scouting': {'try': ['a']}, 'review_triage': {'try': ['a']}}}
        self.assertEqual(models.review_models({'finder': {}, 'triage': {}}, cfg), {'finder': {}, 'triage': {'model': 'claude-a'}})
        self.assertEqual(models.review_models({'finder': {}, 'scouting': {}}, cfg), {'finder': {}, 'scouting': {'model': 'claude-a'}})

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


if __name__ == '__main__':
    unittest.main()
