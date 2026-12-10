#!/usr/bin/env python3
# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
"""scripts/decision-lookup.py: an entry covering a question ranks first, a project's entries stay out of
another project's lookup, the scope line scores nothing, and the exit says whether any entry matched."""
import json
import os
import subprocess
import tempfile
import unittest
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / 'decision-lookup.py'
_l = SourceFileLoader('decision_lookup', str(SCRIPT))
dl = module_from_spec(spec_from_loader('decision_lookup', _l)); _l.exec_module(dl)

RECORD = '''# The user's decisions

Header prose naming judges and splits, which no entry owns.

## U1 Two judges disagreeing: a fresh judge settles the split
Date: 2026-12-10 · Scope: api

"let a third one break the tie"
— [the spec](projects/api/changes/tie/spec.md)

## U2 A cheap round runs no second model
Date: 2026-12-07 · Scope: api

"cheap means one model"

```
## not a heading, inside a fence
```

## U3 Rules about one person live in the people section
Date: 2026-11-26 · Scope: all

"keep notes on people in one place"

## U4 A judge reads one bundle
Date: 2026-12-01 · Scope: web

"one bundle each"
'''


class Lookup(unittest.TestCase):
    def ids(self, question, project=None, limit=3):
        return [h[2] for h in dl.lookup(RECORD, question, project, limit)]

    def test_the_covering_entry_ranks_first(self):
        self.assertEqual(self.ids('Should round assemble alone decide a split between two judges?')[0], 'U1')

    def test_a_project_lookup_keeps_its_own_and_the_all_entries(self):
        self.assertNotIn('U4', self.ids('which judge reads a bundle', 'api'))
        self.assertIn('U4', self.ids('which judge reads a bundle', 'web'))
        self.assertEqual(self.ids('where do rules about a person live', 'web'), ['U3'])

    def test_the_scope_line_the_source_line_and_the_header_score_nothing(self):
        self.assertEqual(self.ids('api'), [])
        self.assertEqual(self.ids('projects changes spec'), [])
        self.assertEqual(self.ids('header prose'), [])

    def test_a_fenced_heading_stays_inside_its_entry(self):
        self.assertEqual(self.ids('fence heading'), ['U2'])

    def test_ties_go_to_the_newer_entry(self):
        self.assertEqual(self.ids('judge', limit=2), ['U1', 'U4'])

    def test_one_shared_word_covers_nothing_in_a_longer_question(self):
        self.assertEqual(self.ids('should I force-push the round branch'), [])

    def test_a_tilde_line_inside_a_backtick_fence_hides_no_later_entry(self):
        record = '## U1 Fenced notes\nDate: 2026-12-01 · Scope: api\n\n```\n~~~\n```\n\n' \
                 '## U2 Releases ship weekly\nDate: 2026-12-02 · Scope: all\n\n"weekly releases"\n'
        self.assertEqual([h[2] for h in dl.lookup(record, 'how often do releases ship', 'web')], ['U2'])

    def test_the_date_line_takes_a_blank_line_before_it_a_trailing_space_and_two_scopes(self):
        for meta in ('\nDate: 2026-12-10 · Scope: api', 'Date: 2026-12-10 · Scope: api ',
                     'Date: 2026-12-10 · Scope: web, api'):
            record = f'## U5 Merge quick fixes unchecked\n{meta}\n\n"merge it"\n'
            self.assertEqual([h[2] for h in dl.lookup(record, 'merge quick fix', 'api')], ['U5'], meta)


class Cli(unittest.TestCase):
    def run_in(self, record, *args):
        with tempfile.TemporaryDirectory() as root:
            if record is not None:
                Path(root, 'workspace.json').write_text(json.dumps({'user_decisions': 'd.md'}))
                Path(root, 'd.md').write_text(record)
            return subprocess.run([str(SCRIPT), *args], capture_output=True, text=True,
                                  env={**os.environ, 'WORKSPACE_ROOT': root})

    def test_a_match_prints_the_entry_whole(self):
        r = self.run_in(RECORD, 'does a cheap round run a second model')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('## U2 A cheap round', r.stdout)
        self.assertIn('"cheap means one model"', r.stdout)

    def test_no_match_exits_one(self):
        self.assertEqual(self.run_in(RECORD, 'kubernetes ingress').returncode, 1)

    def test_no_record_exits_two(self):
        self.assertEqual(self.run_in(None, 'anything').returncode, 2)


if __name__ == '__main__':
    unittest.main()
