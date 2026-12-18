"""review-retro: the measured cost line says why it prints no figure, never a silent or zero one."""
import collections, importlib.util, json, os, pathlib, subprocess, tempfile, unittest
from unittest import mock
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
_s = importlib.util.spec_from_file_location('review_retro', ROOT / 'scripts' / 'review-retro.py')
rr = importlib.util.module_from_spec(_s); _s.loader.exec_module(rr)
AGENTS = {'a': {'by_model': {'other-large': collections.Counter({'out': 1000, 'read': 5000})}}}


class Cost(unittest.TestCase):
    def test_no_workspace_names_the_variable_to_set(self):
        # GIT_DIR naming no repository: this checkout as a clone no workspace mounts, as CI has it, never a submodule's worktree.
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {'GIT_DIR': d}, clear=False):
            os.environ.pop('WORKSPACE_ROOT', None)
            cwd = os.getcwd(); os.chdir(d)
            try: line = rr.cost_line(AGENTS, 'claude-x')
            finally: os.chdir(cwd)
        self.assertTrue(line.startswith('Measured cost: none, since no workspace was found'), line)
        self.assertIn('set WORKSPACE_ROOT', line)

    def test_a_model_with_no_rates_row_names_it_rather_than_pricing_it_at_zero(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {'WORKSPACE_ROOT': d}):
            rates = {'per_million': {'claude-x': {'in': 1, 'out': 1, 'read': 1, 'write_1h': 1}}}
            pathlib.Path(d, 'workspace.json').write_text(json.dumps({'rates': rates}))
            self.assertEqual(rr.cost_line(AGENTS, None), 'Measured cost: none, since workspace.json has no rates row for other-large and --model names no model')
            self.assertIn('priced at claude-x', rr.cost_line(AGENTS, 'claude-x'))
            pathlib.Path(d, 'workspace.json').write_text('{}')
            self.assertIn('holds no rates.per_million table', rr.cost_line(AGENTS, 'claude-x'))


class RunnerRecords(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.round = pathlib.Path(temporary.name)
        (self.round / 'models.json').write_text(json.dumps({
            'finder': {
                'harness': 'codex', 'model': 'fixture-codex', 'effective_effort': 'medium',
                'elapsed_ms': 1800, 'attempts': 2, 'code': 0,
                'usage': {'input_tokens': 100, 'cached_input_tokens': 74, 'cache_write_input_tokens': 0,
                          'output_tokens': 12},
            },
            'judge': {
                'harness': 'claude', 'model': 'claude-fixture', 'cost': 0.26, 'code': 0,
                'usage': {'input_tokens': 3, 'cache_read_input_tokens': 28, 'cache_creation_input_tokens': 10,
                          'output_tokens': 4},
            },
            'replay': {'harness': 'codex', 'model': 'fixture-codex', 'cached': True,
                       'cost': 9, 'usage': {'input_tokens': 99, 'cached_input_tokens': 7}},
        }))
        (self.round / 'result.json').write_text(json.dumps({
            'candidates': 2, 'confirmed': 1, 'refuted': 1, 'stopped': 'fixture hold',
        }))

    def retro(self, *flags):
        return subprocess.run([str(ROOT / 'scripts' / 'review-retro.py'), str(self.round), *flags],
                              capture_output=True, text=True)

    def test_reads_the_isolated_run_without_a_transcript(self):
        report = self.retro()
        self.assertEqual(report.returncode, 0, report.stderr)
        self.assertIn('| finder | codex | fixture-codex | medium | 1.80 | 2 | 26 | 74 | 0 | 12 | recorded |', report.stdout)
        self.assertIn('| judge | claude | claude-fixture | — | — | — | 3 | 28 | 10 | 4 | recorded |', report.stdout)
        self.assertIn('| replay | codex | fixture-codex | — | — | 0 | — | — | — | — | replayed |', report.stdout)
        self.assertIn('Provider-reported cost: $0.26 across 1 of 2 live calls.', report.stdout)
        self.assertIn('Round outcome: candidates 2, confirmed 1, refuted 1.', report.stdout)
        self.assertIn('Round stopped: fixture hold.', report.stdout)

    def test_planning_and_drafting_records_surround_the_runner_calls(self):
        (self.round / 'plan.metrics.json').write_text(json.dumps({
            'phase': 'planning', 'model': 'fixture-codex', 'harness': 'codex',
            'effort': 'low', 'elapsed_ms': 1200, 'attempts': 1,
        }))
        (self.round / 'draft.metrics.json').write_text(json.dumps({
            'phase': 'drafting', 'model': 'claude-fixture', 'harness': 'claude',
            'elapsed_ms': 2200, 'attempts': 1, 'cost': 0.04,
        }))
        result = self.retro()
        self.assertEqual(result.returncode, 0, result.stderr)
        labels = [line.split('|')[1].strip() for line in result.stdout.splitlines() if line.startswith('| ')]
        self.assertEqual(labels[2:], ['planning', 'finder', 'judge', 'replay', 'drafting'])
        self.assertIn('Provider-reported cost: $0.30 across 2 of 4 live calls.', result.stdout)
        (self.round / 'models.json').unlink()
        (self.round / 'result.json').unlink()
        held = self.retro()
        self.assertEqual(held.returncode, 0, held.stderr)
        self.assertIn('Round outcome: result.json unavailable.', held.stdout)

    def test_requested_models_do_not_satisfy_served_model_checks(self):
        result = self.retro('--model', 'fixture-codex')
        self.assertEqual(result.returncode, 1)
        self.assertIn('--model requires agent transcripts', result.stderr)

    def test_absent_usage_is_not_reported_as_zero(self):
        (self.round / 'models.json').write_text(json.dumps({
            'only': {'harness': 'codex', 'model': 'fixture'},
        }))
        report = self.retro()
        self.assertIn('| only | codex | fixture | — | — | — | — | — | — | — | recorded |', report.stdout)
        self.assertIn('Provider-reported cost: unavailable.', report.stdout)


if __name__ == '__main__': unittest.main()
