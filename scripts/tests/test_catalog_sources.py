"""catalog-sources: a test copy without the lines a target helped source, and each round's hits recorded per line."""
import json, pathlib, subprocess, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
SCRIPT = str(ROOT / 'scripts' / 'catalog-sources.py')

CATALOG = '# c\n\n## Store\nPaths: `store/**`\n- a cache entry outlives its owner\n- gas is charged after the work\n\n## Excluded\nPaths: `docs/**`\n- not a line\n'


class Sources(unittest.TestCase):
    def setUp(self):
        self.dir = pathlib.Path(tempfile.mkdtemp()); self.addCleanup(lambda: subprocess.run(['rm', '-rf', str(self.dir)]))
        self.cat = self.dir / 'catalog.md'; self.cat.write_text(CATALOG)
        self.src = self.dir / 'catalog.sources.json'

    def run_(self, *a):
        return subprocess.run([SCRIPT, *a], capture_output=True, text=True)

    def test_holdout_drops_every_line_the_target_helped_source_and_keeps_the_rest(self):
        self.src.write_text(json.dumps({'a cache entry outlives its owner': {'from': ['12-cache/1-abc#1', '40-evict/1-def#2']},
                                        'gas is charged after the work': {'from': ['28-gas/2-def#3']}}))
        r = self.run_('holdout', str(self.cat), '12-cache')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn('outlives', r.stdout, 'a line another target shares still goes')
        self.assertIn('- gas is charged after the work', r.stdout)
        self.assertIn('- not a line', r.stdout)

    def test_holdout_refuses_a_line_with_no_sources(self):
        self.src.write_text(json.dumps({'a cache entry outlives its owner': {'from': ['12-cache/1-abc#1']}}))
        r = self.run_('holdout', str(self.cat), '12-cache')
        self.assertEqual(r.returncode, 1)
        self.assertIn('no sources: gas is charged after the work', r.stderr)

    def test_record_adds_each_hit_once_and_offers_a_refuted_only_line(self):
        res = self.dir / 'result.json'
        res.write_text(json.dumps({'catalog_hits': [{'catalog_line': 'gas is charged after the work', 'index': 4, 'state': 'REFUTED'},
                                                    {'catalog_line': 'a line since reworded', 'index': 5, 'state': 'CONFIRMED'}]}))
        r = self.run_('record', str(self.cat), str(res), 'r/1-abc')
        self.assertEqual(r.returncode, 1)
        self.assertIn('not in the catalog: a line since reworded', r.stderr)
        self.assertIn('refuted only, offered for cutting: gas is charged after the work', r.stdout)
        self.run_('record', str(self.cat), str(res), 'r/1-abc')
        self.assertEqual(json.loads(self.src.read_text())['gas is charged after the work']['led_to'], [{'round': 'r/1-abc', 'index': 4, 'state': 'REFUTED'}])


if __name__ == '__main__':
    unittest.main()
