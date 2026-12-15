"""Resolve custom review harnesses for every role and retain them across retries."""
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import review_profile  # noqa: E402


class ReviewProfile(unittest.TestCase):
    def setUp(self):
        fixture = tempfile.TemporaryDirectory()
        self.addCleanup(fixture.cleanup)
        self.root = Path(fixture.name)
        self.config = {
            'profiles': {
                'external': {'model': 'claude-example-from-custom', 'harness': 'fixture', 'effort': 'medium'},
                'external-draft': {'model': 'custom/writer', 'harness': 'fixture-draft'},
                'built-in': {'model': 'claude-ordinary', 'harness': 'claude'},
            },
            'tasks': {'orchestrator': {'try': ['external']}},
            'review_profiles': {'mixed': {
                'review_planner': {'try': ['external']},
                'review_drafter': {'try': ['external-draft']},
                'review_finder': {'try': ['external'], 'effort': 'high'},
                'review_verifier': {'try': ['built-in']},
            }},
            'review_harnesses': {
                'fixture': {'argv': ['/opt/review/adapter'], 'env': ['PROVIDER_API_KEY']},
                'fixture-draft': {'argv': ['/opt/review/draft', '--json']},
                'unused': {'argv': ['/opt/review/unused']},
            },
        }
        self.args = SimpleNamespace(
            models=self.root / 'models.json', pipeline=self.root / 'pipeline.json',
            slug=self.root / 'rounds', head='a' * 40, scratch=self.root / 'preview',
            name='mixed', harness=None, effort=None, preview=True, legacy=False,
        )
        self.args.pipeline.write_text(json.dumps({stage: {} for stage in ('planner', 'finder', 'verifier')}))
        self.args.models.write_text(json.dumps(self.config))

    def test_custom_preview_matches_the_run_and_retry_after_config_changes(self):
        preview = review_profile.select(self.args)
        self.assertFalse(Path(preview['round_dir']).exists())
        self.assertEqual(preview['runner_harness'], 'fixture')
        self.assertEqual(preview['planning']['harness'], 'fixture')
        self.assertEqual(preview['drafting']['harness'], 'fixture-draft')
        self.assertEqual(preview['stages']['finder']['effort'], 'medium')
        self.assertEqual(preview['stages']['verifier']['harness'], 'claude')
        self.assertEqual(set(preview['adapters']), {'fixture', 'fixture-draft'})
        self.args.preview = False
        first = review_profile.select(self.args)
        self.assertEqual(first['adapters'], preview['adapters'])
        self.config['review_harnesses']['fixture']['argv'][0] = '/different/adapter'
        self.config['review_profiles'].pop('mixed')
        self.args.models.write_text(json.dumps(self.config))
        self.assertEqual(review_profile.select(self.args), first)

        stages = json.loads(self.args.pipeline.read_text())
        review_profile.apply_profile(stages, first['file'])
        self.assertEqual(stages['review_adapters'], preview['adapters'])
        self.assertEqual(stages['finder']['harness'], 'fixture')
        self.assertEqual(stages['verifier']['harness'], 'claude')

    def test_inherited_model_uses_its_custom_harness_even_with_a_claude_name(self):
        self.args.name = None
        snapshot = review_profile.select(self.args)
        self.assertEqual(snapshot['stages']['finder']['model'], 'claude-example-from-custom')
        stages = {}
        review_profile.apply_profile(stages, snapshot['file'])
        self.assertEqual(stages['finder']['harness'], 'fixture')
        self.assertEqual(stages['verifier']['harness'], 'fixture')

    def test_an_explicit_claude_worker_overrides_the_default_custom_harness(self):
        for model in ('claude-example-from-custom', 'provider/claude-ordinary'):
            with self.subTest(model=model):
                self.args.name = None
                self.config['profiles']['built-in']['model'] = model
                self.config['tasks']['review_verifier'] = {'try': ['built-in']}
                self.args.models.write_text(json.dumps(self.config))
                snapshot = review_profile.select(self.args)
                stages = {}
                review_profile.apply_profile(stages, snapshot['file'])
                self.assertEqual(stages['finder']['harness'], 'fixture')
                self.assertEqual(stages['verifier']['harness'], 'claude')


if __name__ == '__main__':
    unittest.main()
