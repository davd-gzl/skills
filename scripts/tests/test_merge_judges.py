#!/usr/bin/env python3
# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
"""scripts/merge-judges.py: a fix lands only on two families' approvals, neither the writer's, at the sha pushed."""
import copy
import unittest
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / 'merge-judges.py'
_l = SourceFileLoader('merge_judges', str(SCRIPT))
mj = module_from_spec(spec_from_loader('merge_judges', _l)); _l.exec_module(mj)

SHA = 'abc1234'
WRITER = 'w-1'
MODELS = {
    'profiles': {
        'main': {'model': WRITER, 'family': 'W'},
        'w2': {'model': 'w-2', 'family': 'w'},
        'a': {'model': 'm-a', 'family': 'A'},
        'b': {'model': 'm-b', 'family': 'B'},
        'off': {'model': 'm-c', 'family': 'C', 'available': False},
        'asks': {'model': 'm-d', 'family': 'D', 'ask': True},
    },
    'tasks': {'merge_judge': {'judges': ['a', 'b', 'off', 'asks', 'w2']}},
}


def ok(model, answer=mj.APPROVE, sha=SHA):
    return {'model': model, 'sha': sha, 'answer': answer}


def edit(change):
    cfg = copy.deepcopy(MODELS)
    change(cfg)
    return cfg


class MergeJudges(unittest.TestCase):
    def held(self, cfg=MODELS, writer=WRITER, verdicts=None):
        r = mj.refusal(cfg, writer, SHA, [ok('m-a'), ok('m-b')] if verdicts is None else verdicts)
        return r and r[0]

    def test_two_other_families_approving_at_the_sha_land(self):
        self.assertIsNone(self.held(), 'the unavailable judge, the one that asks and the writer\'s own family sit out')

    def test_the_config_alone_can_hold_every_fix(self):
        self.assertEqual(self.held(cfg=edit(lambda c: c['tasks'].pop('merge_judge'))), 2, 'no task')
        self.assertEqual(self.held(cfg=edit(lambda c: c['tasks']['merge_judge'].update(judges='ab'))), 2, 'judges not a list')
        self.assertEqual(self.held(cfg=[]), 2, 'not an object')
        self.assertEqual(self.held(cfg=edit(lambda c: c['profiles']['b'].update(family=' '))), 2, 'a blank family')
        self.assertEqual(self.held(cfg=edit(lambda c: c['profiles']['main'].update(family=' '))), 2, 'a blank writer family')
        self.assertEqual(self.held(cfg=edit(lambda c: c['profiles'].update(oc={'model': WRITER, 'family': 'O'}))), 2,
                         'the writer model under two families')
        self.assertEqual(self.held(cfg=edit(lambda c: c['tasks']['merge_judge'].update(judges=['a', ['b']]))), 2,
                         'a judge that is no profile name')
        def spelled(c):
            c['profiles']['main'].update(family='Big Model')
            c['profiles']['w2'].update(family='big-model')
            c['profiles']['b'].update(family='Big.​Model')
        self.assertEqual(self.held(cfg=edit(spelled)), 2, 'the writer\'s family spelled with a space, a dot or a hidden character')
        def third(c):
            c['profiles']['e'] = {'model': 'm-e', 'family': 'E'}
            c['tasks']['merge_judge']['judges'].append('e')
        for flag in ({'available': 'false'}, {'available': None}, {'ask': 'yes'}, {'availble': False}):
            cfg = edit(lambda c: (third(c), c['profiles']['e'].update(flag)))
            self.assertEqual(self.held(cfg=cfg, verdicts=[ok('m-a'), ok('m-b')]), 2, f'{flag} on a third judge')
        for broken in (lambda c: c.update(tasks=[1]), lambda c: c['tasks'].update(merge_judge=['a']),
                       lambda c: c['profiles']['a'].update(model=['m-a'])):
            self.assertEqual(self.held(cfg=edit(broken)), 2, 'a malformed shape')
        self.assertEqual(self.held(cfg=edit(lambda c: c['profiles']['a'].pop('family'))), 2, 'a judge with no family')
        self.assertEqual(self.held(cfg=edit(lambda c: c['profiles']['b'].update(family='a'))), 2, 'one family twice')
        self.assertEqual(self.held(cfg=edit(lambda c: c['profiles']['b'].update(family='w'))), 2,
                         'the writer\'s family never judges')
        self.assertEqual(self.held(writer='unknown'), 2, 'a writer no profile names')
        self.assertEqual(self.held(cfg=edit(lambda c: c['profiles']['b'].update(model='m-a', family='B'))), 2,
                         'one model listed twice')

    def test_any_verdict_short_of_approval_holds_the_fix(self):
        self.assertEqual(self.held(verdicts=[ok('m-a')]), 1, 'a judge missing')
        self.assertEqual(self.held(verdicts=[ok('m-a'), ok('m-b'), ok('m-b')]), 1, 'a judge twice')
        self.assertEqual(self.held(verdicts=[ok('m-a'), ok('m-b', sha='def5678')]), 1, 'another sha')
        for answer in ('DESIGN two shapes', 'BLOCK off by one', 'APPROVE', None):
            self.assertEqual(self.held(verdicts=[ok('m-a'), ok('m-b', answer=answer)]), 1, answer)


if __name__ == '__main__':
    unittest.main()
