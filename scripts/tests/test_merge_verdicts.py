#!/usr/bin/env python3
# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
"""agents/merger/merge-verdicts.py: a pull request merges only on two MERGE verdicts from two models at the head sha."""
import contextlib
import io
import json
import shutil
import tempfile
import unittest
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / 'agents' / 'merger' / 'merge-verdicts.py'
_l = SourceFileLoader('merge_verdicts', str(SCRIPT))
mv = module_from_spec(spec_from_loader('merge_verdicts', _l)); _l.exec_module(mv)

SHA = 'a' * 40


def verdict(model='m-a', sha=SHA, answer='MERGE'):
    return {'model': model, 'sha': sha, 'answer': answer, 'findings': []}


class MergeVerdicts(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)

    def write(self, name, v):
        p = self.dir / name
        p.write_text(v if isinstance(v, str) else json.dumps(v))
        return str(p)

    def run_main(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            return mv.main(['x', *args]), out.getvalue()

    def pair(self, a=None, b=None):
        return [self.write('a.json', a or verdict('m-a')), self.write('b.json', b or verdict('m-b'))]

    def test_two_merge_verdicts_from_two_models_pass(self):
        self.assertIsNone(mv.check(SHA, self.pair()))
        self.assertEqual(self.run_main(SHA, *self.pair()), (0, 'merge\n'))

    def test_a_malformed_sha_is_refused(self):
        for sha in ('abc1234', 'A' * 40, 'a' * 41):
            with self.subTest(sha=sha):
                self.assertIn('40 lowercase hex', mv.check(sha, self.pair()))

    def test_other_than_two_files_is_refused(self):
        paths = self.pair()
        self.assertIn('exactly two', mv.check(SHA, paths[:1]))
        self.assertIn('exactly two', mv.check(SHA, paths + paths))

    def test_an_unreadable_or_non_object_verdict_is_refused(self):
        self.assertIn('unreadable', mv.check(SHA, [str(self.dir / 'gone.json'), self.pair()[1]]))
        self.assertIn('unreadable', mv.check(SHA, self.pair(a='{not json')))
        self.assertIn('not a JSON object', mv.check(SHA, self.pair(a='[]')))

    def test_a_verdict_at_another_sha_is_refused(self):
        self.assertIn('another sha', mv.check(SHA, self.pair(b=verdict('m-b', sha='b' * 40))))

    def test_an_answer_other_than_merge_is_refused(self):
        for answer in ('HOLD', 'merge', 'MERGE ', None):
            with self.subTest(answer=answer):
                self.assertIn('did not answer MERGE', mv.check(SHA, self.pair(b=verdict('m-b', answer=answer))))

    def test_a_missing_model_is_refused(self):
        for model in (None, '', 3):
            with self.subTest(model=model):
                self.assertIn('names no model', mv.check(SHA, self.pair(b=verdict(model))))

    def test_one_model_twice_is_refused(self):
        self.assertIn('one model', mv.check(SHA, self.pair(b=verdict('m-a'))))

    def test_the_exit_codes_and_output(self):
        self.assertEqual(self.run_main()[0], 2)
        self.assertEqual(self.run_main(SHA), (1, 'need exactly two verdict files\n'))
        self.assertEqual(self.run_main(SHA, *self.pair(b=verdict('m-a'))), (1, 'both verdicts come from one model\n'))


if __name__ == '__main__':
    unittest.main()
