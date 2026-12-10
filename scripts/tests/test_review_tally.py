"""review-tally: per angle, what it raised, what judges confirmed, what only it found, and what the author acted on."""
import contextlib, importlib.util, io, json, pathlib, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
_s = importlib.util.spec_from_file_location('review_tally', ROOT / 'scripts' / 'review-tally.py')
rt = importlib.util.module_from_spec(_s); _s.loader.exec_module(rt)


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value if isinstance(value, str) else json.dumps(value))


class Tally(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        r = self.root / 'reviews' / 'pr' / '1-abc'
        self.round = r
        c = lambda f, l, a: {'file': f, 'line': l, 'angle': a, 'band': 'Warning'}
        write(r / 'candidates' / 'find-1.json', {'candidates': [c('a.go', 10, 'A'), c('a.go', 40, 'A')]})
        write(r / 'candidates' / 'find-2.json', {'candidates': [c('a.go', 12, 'B'), c('b.go', 5, 'B')]})
        write(r / 'candidates' / 'find-3.json', {'candidates': [], 'dropped': [{'file': 'a.go', 'line': 1, 'angle': 'B'}]})
        write(r / 'verdicts' / 'judge-1.json', {'verdicts': [
            {'file': 'a.go', 'line': 10, 'state': 'CONFIRMED', 'band': 'Warning'},
            {'file': 'a.go', 'line': 12, 'state': 'REFUTED', 'band': 'Warning'},
            {'file': 'a.go', 'line': 12, 'state': 'CONFIRMED', 'band': 'Warning'},
            {'file': 'a.go', 'line': 40, 'state': 'REFUTED', 'band': 'Warning'},
            {'file': 'b.go', 'line': 5, 'state': 'CONFIRMED', 'band': 'Critical'},
            {'file': 'c.go', 'line': 2, 'state': 'CONFIRMED', 'band': 'Warning'}]})
        write(r / 'verdicts' / 'reflect.json', {'other_bugs': [{'file': 'c.go', 'line': 2, 'summary': 's', 'check': 'c'}]})
        write(r / 'claims.md', '# Claims\n\n## Outcomes\n\n| Section | Band | Outcome | Replies |\n| --- | --- | --- | --- |\n'
                               '| b.go:4-6 | Critical | fixed | 0 |\n| a.go:10 | Warning | open | 0 |\n')

    def tearDown(self):
        self.tmp.cleanup()

    def rows(self, **kw):
        return {r['angle']: r for r in rt.tally(rt.rounds_under([str(self.root)]), **kw)}

    def test_each_angle_counts_its_lines_the_strongest_verdict_and_what_only_it_found(self):
        rows = self.rows()
        self.assertEqual(sorted(rows), ['A', 'B', 'reflect'], 'a finder with only dropped rows takes their angle')
        a, b, r = rows['A'], rows['B'], rows['reflect']
        self.assertEqual((a['finders'], a['raised'], a['confirmed'], a['refuted']), (1, 2, 1, 1))
        self.assertEqual(a['unique'], 0, 'B raised a.go:12, within three lines of a.go:10')
        self.assertEqual((b['finders'], b['raised'], b['confirmed'], b['unique']), (2, 2, 2, 1), 'CONFIRMED wins over REFUTED on one line')
        self.assertEqual((r['raised'], r['confirmed'], r['unique']), (1, 1, 1))

    def test_an_angle_counts_by_its_kind(self):
        self.assertEqual([rt.kind(a) for a in ('topic3', 'topic: a deadline', 'catalog: VM semantics', 'reach', 'A')],
                         ['topic', 'topic', 'catalog', 'reach', 'A'])

    def test_acted_on_reads_the_outcomes_table_by_file_and_line_range(self):
        rows = self.rows()
        self.assertEqual((rows['B']['acted'], rows['A']['acted']), (1, 0), 'b.go:5 sits in b.go:4-6, fixed; a.go:10 is open')

    def test_metrics_join_a_finder_to_its_round_by_the_candidates_path_its_prompt_names(self):
        t = self.root / 't.jsonl'
        write(t, json.dumps({'message': f'You are finder 2. Write it to {self.round}/candidates/find-2.json'}) + '\n')
        j = self.root / 'j.jsonl'
        write(j, json.dumps({'message': f'Candidate a.go:10 from {self.round}/candidates/find-1.json. Write your verdicts to {self.round}/verdicts/g1.json'}) + '\n')
        m = self.root / 'agents.jsonl'
        write(m, json.dumps({'label': '?', 'transcript': str(t), 'turns': 20, 'ctx_mean': 90000, 'out': 30000}) + '\n'
                 + json.dumps({'label': 'judge', 'transcript': str(j), 'turns': 9}) + '\n')
        rows = self.rows(metrics=rt.metrics_of(str(m)))
        self.assertEqual((rows['B']['measured'], rows['B']['turns'], rows['B']['ctx'], rows['B']['out']), (1, 20.0, 90000, 30000))
        self.assertIsNone(rows['A']['turns'], 'a judge naming a candidates file it reads is no finder')

    def test_findings_on_one_line_count_apart_and_join_a_verdict_a_few_lines_off(self):
        write(self.round / 'verdicts' / 'reflect.json', {'other_bugs': [{'file': 'd.go', 'line': 311}, {'file': 'd.go', 'line': 311}]})
        write(self.round / 'verdicts' / 'judge-2.json', {'verdicts': [
            {'file': 'd.go', 'line': 314, 'state': 'CONFIRMED', 'band': 'Warning'}]})
        r = self.rows()['reflect']
        self.assertEqual((r['raised'], r['confirmed']), (2, 2), 'two mechanisms on one line are two findings')

    def test_the_runner_record_of_who_raised_each_confirmed_finding_wins(self):
        write(self.round / 'result.json', {'confirmed_by': [
            {'file': 'c.go', 'line': 2, 'band': 'Warning', 'by': 'reflect'},
            {'file': 'b.go', 'line': 5, 'band': 'Critical', 'by': 'find:all:B'},
            {'file': 'z.go', 'line': 9, 'band': 'Warning', 'by': 'find:all:A:xf'},
            {'file': 'y.go', 'line': 4, 'band': 'Warning', 'by': 'find:p:B-2'},
            {'file': 'x.go', 'line': 3, 'band': 'Warning', 'by': 'find:p:B-reach+bounds'},
            {'file': 'w.go', 'line': 7, 'band': 'Warning', 'by': 'find:p:mistral-A-lines+removed'}]})
        rows = self.rows()
        self.assertEqual((rows['reflect']['confirmed'], rows['B']['confirmed'], rows['A']['confirmed']), (1, 3, 2),
                         'the record replaces the line join: a.go:10 and a.go:12 are not in it, z.go:9 counts for A, '
                         'B-2, a split bundle\'s second B, counts for B, and a label naming its angles counts for its '
                         'slot, the cross-family one for A')
        self.assertNotIn('B-', rows)
        self.assertNotIn('B-reach+bounds', rows)

    def test_a_line_takes_the_state_round_assemble_ships_in_rows_json_over_any_raw_verdict(self):
        write(self.round / 'candidates' / 'find-1.json', {'candidates': [{'file': 'q.go', 'line': 10, 'angle': 'A', 'band': 'Warning'}]})
        write(self.round / 'verdicts' / 'judge-1.json', {'verdicts': [{'index': 1, 'file': 'q.go', 'line': 10, 'state': 'CONFIRMED', 'band': 'Warning'}]})
        self.assertEqual(self.rows()['A']['confirmed'], 1, 'a round with no rows.json reads its raw verdicts')
        write(self.round / 'rows.json', [{'index': 1, 'file': 'q.go', 'line': 10, 'state': 'PLAUSIBLE', 'band': 'Warning', 'angle': 'A'}])
        self.assertEqual((self.rows()['A']['confirmed'], self.rows()['A']['refuted']), (0, 0), 'round assemble shipped a split PLAUSIBLE')

    def test_a_line_judged_on_its_own_keeps_its_verdict_beside_a_confirmed_neighbour(self):
        write(self.round / 'candidates' / 'find-1.json', {'candidates': [
            {'file': 'q.go', 'line': 10, 'angle': 'A', 'band': 'Warning'}, {'file': 'q.go', 'line': 12, 'angle': 'A', 'band': 'Warning'}]})
        write(self.round / 'verdicts' / 'judge-1.json', {'verdicts': [
            {'file': 'q.go', 'line': 10, 'state': 'CONFIRMED', 'band': 'Warning'},
            {'file': 'q.go', 'line': 12, 'state': 'REFUTED', 'band': 'Warning'}]})
        a = self.rows()['A']
        self.assertEqual((a['raised'], a['confirmed'], a['refuted']), (2, 1, 1))

    def test_exits_1_with_no_directory_or_no_round(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(rt.main([]), 1)
            self.assertEqual(rt.main([str(self.root / 'nothing')]), 1)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(rt.main([str(self.root)]), 0)
        self.assertIn('| B | 1 | 2 | 2 | 2 | 1 | 0 | 1 |', out.getvalue())


if __name__ == '__main__':
    unittest.main()
