"""review-retro: the measured cost line says why it prints no figure, never a silent or zero one."""
import collections, importlib.util, json, os, pathlib, tempfile, unittest
from unittest import mock
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
_s = importlib.util.spec_from_file_location('review_retro', ROOT / 'scripts' / 'review-retro.py')
rr = importlib.util.module_from_spec(_s); _s.loader.exec_module(rr)
AGENTS = {'a': {'by_model': {'other-large': collections.Counter({'out': 1000, 'read': 5000})}}}


class Cost(unittest.TestCase):
    def test_no_workspace_names_the_variable_to_set(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {}, clear=False):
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


if __name__ == '__main__': unittest.main()
