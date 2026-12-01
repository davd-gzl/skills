#!/usr/bin/env python3
# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
"""scripts/merge-judges.py: a fix lands only on two vendors' approvals, neither the writer's, at the sha pushed."""
import unittest
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / 'merge-judges.py'
_l = SourceFileLoader('merge_judges', str(SCRIPT))
mj = module_from_spec(spec_from_loader('merge_judges', _l)); _l.exec_module(mj)

SHA = 'abc1234'
JUDGES = [{'model': 'm-a', 'vendor': 'A'}, {'model': 'm-b', 'vendor': 'B'}]


def config(judges=JUDGES):
    return {'models': {'merge_judges': judges}}


def ok(model, answer=mj.APPROVE, sha=SHA):
    return {'model': model, 'sha': sha, 'answer': answer}


class MergeJudges(unittest.TestCase):
    def held(self, cfg=None, writer='W', verdicts=None):
        r = mj.refusal(cfg or config(), writer, SHA, [ok('m-a'), ok('m-b')] if verdicts is None else verdicts)
        return r and r[0]

    def test_two_vendors_approving_at_the_sha_land(self):
        self.assertIsNone(self.held())

    def test_the_config_alone_can_hold_every_fix(self):
        self.assertEqual(self.held(cfg={'models': {}}), 2, 'unset')
        self.assertEqual(self.held(cfg=config([{'model': 'm-a'}, {'model': 'm-b', 'vendor': 'B'}])), 2, 'no vendor')
        self.assertEqual(self.held(cfg=config([JUDGES[0], {'model': 'm-c', 'vendor': 'a'}])), 2, 'one vendor twice')
        self.assertEqual(self.held(writer='b'), 2, 'a judge from the writer\'s vendor')
        self.assertEqual(self.held(writer=' '), 2, 'no writer vendor')
        self.assertEqual(self.held(cfg=config([JUDGES[0], {'model': 'm-a', 'vendor': 'B'}]), verdicts=[ok('m-a')]), 2,
                         'one model listed under two vendors')

    def test_any_verdict_short_of_approval_holds_the_fix(self):
        self.assertEqual(self.held(verdicts=[ok('m-a')]), 1, 'a judge missing')
        self.assertEqual(self.held(verdicts=[ok('m-a'), ok('m-b'), ok('m-b')]), 1, 'a judge twice')
        self.assertEqual(self.held(verdicts=[ok('m-a'), ok('m-b', sha='def5678')]), 1, 'another sha')
        for answer in ('DESIGN two shapes', 'BLOCK off by one', 'APPROVE', None):
            self.assertEqual(self.held(verdicts=[ok('m-a'), ok('m-b', answer=answer)]), 1, answer)


if __name__ == '__main__':
    unittest.main()
