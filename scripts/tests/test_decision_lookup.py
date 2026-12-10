#!/usr/bin/env python3
# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
"""scripts/decision-lookup.py: the lookup ranks every entry in scope and decides nothing, --check refuses each
shape the lookup would misread, and --hook holds once a reply whose question an entry may answer."""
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

SPEC = 'The user said "let a third one break the tie" and "cheap means one model" and "merge quick fixes".\n'
RECORD = '''# The user's decisions

Header prose naming judges and splits, which no entry owns.

## U1 Two judges disagreeing: a fresh judge settles the split
Date: 2026-12-10 · Scope: api

"let a third one break the tie"
— [the spec](spec.md)

## U2 A cheap round runs no second model
Date: 2026-12-07 · Scope: api

"cheap means one model"
— [the spec](spec.md)

## U3 Merge quick fixes unchecked
Date: 2026-11-26 · Scope: all

"merge quick fixes"
— [the spec](spec.md)

## U4 A judge reads one bundle
Date: 2026-12-01 · Scope: web

"one bundle each"
— the user, in a session
'''


def ids(question, project=None, record=RECORD):
    return [h[2] for h in dl.lookup(record, question, project)]


class Lookup(unittest.TestCase):
    def test_the_entry_sharing_most_words_ranks_first(self):
        self.assertEqual(ids('Should round assemble alone decide a split between two judges?')[0], 'U1')

    def test_words_meet_on_their_first_five_letters(self):
        score, _, eid, _, _ = dl.lookup(RECORD, 'merged')[0]
        self.assertEqual((score, eid), (1, 'U3'))

    def test_an_entry_whose_date_line_misses_its_form_stays_in_every_scope(self):
        record = RECORD.replace('Date: 2026-12-01 · Scope: web', 'Date: 2026-12-01 - Scope: web')
        self.assertIn('U4', ids('anything', 'api', record))

    def test_a_project_lookup_keeps_its_own_and_the_all_entries(self):
        self.assertEqual(sorted(ids('anything', 'web')), ['U3', 'U4'])
        self.assertEqual(sorted(ids('anything')), ['U1', 'U2', 'U3', 'U4'])

    def test_the_scope_line_the_source_line_and_the_header_score_nothing(self):
        for q in ('api', 'spec session', 'header prose'):
            self.assertEqual({h[0] for h in dl.lookup(RECORD, q)}, {0}, q)

    def test_ties_go_to_the_newer_entry(self):
        self.assertEqual(ids('judge')[:2], ['U1', 'U4'])


class Check(unittest.TestCase):
    def problems(self, record):
        with tempfile.TemporaryDirectory() as base:
            Path(base, 'spec.md').write_text(SPEC)
            return dl.problems(record, base, {'api', 'web', 'WebApp'})

    def test_the_record_above_passes_and_a_scope_takes_a_directory_as_it_is_spelt(self):
        self.assertEqual(self.problems(RECORD), [])
        self.assertEqual(self.problems(RECORD.replace('Scope: web', 'Scope: WebApp, api')), [])

    def test_each_shape_the_lookup_would_misread_is_refused(self):
        broken = {
            'lowercase date line': RECORD.replace('Date: 2026-12-07 · Scope: api', 'date: 2026-12-07 · scope: api'),
            'blank line before the date': RECORD.replace('settles the split\nDate', 'settles the split\n\nDate'),
            'capitalised scope': RECORD.replace('Scope: all', 'Scope: All'),
            'trailing space': RECORD.replace('Scope: web', 'Scope: web '),
            'unknown scope': RECORD.replace('Scope: web', 'Scope: mobile'),
            'a fence': RECORD.replace('"one bundle each"', '```\ncode\n```\n"one bundle each"'),
            'a deeper heading': RECORD + '\n# Archive\nold notes\n',
            'a second id': RECORD + '\n## U4 Again\nDate: 2026-12-02 · Scope: all\n\n"x"\n— the user\n',
            'a quote its source lacks': RECORD.replace('"cheap means one model"', '"cheap means two models"'),
            'a source that is no file': RECORD.replace('[the spec](spec.md)\n\n## U2', '[gone](gone.md)\n\n## U2'),
            'no quote': RECORD.replace('"one bundle each"', 'one bundle each'),
            'no source line': RECORD.replace('— the user, in a session\n', ''),
        }
        for shape, record in broken.items():
            self.assertTrue(self.problems(record), shape)

    def test_a_missing_source_is_named_as_missing(self):
        found = self.problems(RECORD.replace('[the spec](spec.md)\n\n## U2', '[gone](gone.md)\n\n## U2'))
        self.assertIn('U1: the source gone.md is no file', found)


class Cli(unittest.TestCase):
    def run_in(self, record, *args, stdin=None, staged=None):
        with tempfile.TemporaryDirectory() as root:
            if record is not None:
                Path(root, 'workspace.json').write_text(json.dumps({'user_decisions': 'd.md'}))
                Path(root, 'd.md').write_text(record)
                Path(root, 'spec.md').write_text(SPEC)
                for p in ('api', 'web'):
                    os.makedirs(Path(root, 'projects', p))
            if staged is not None:
                Path(root, 'd.md').write_text(staged)
                subprocess.run(['git', 'init', '-q', root], check=True)
                subprocess.run(['git', '-C', root, 'add', 'd.md'], check=True)
                Path(root, 'd.md').write_text(record)
            return subprocess.run([str(SCRIPT), *args], capture_output=True, text=True, input=stdin,
                                  env={**os.environ, 'WORKSPACE_ROOT': root})

    def test_a_lookup_prints_the_best_whole_and_the_rest_by_heading(self):
        r = self.run_in(RECORD, '--project', 'api', 'does a cheap round run a second model')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.startswith('## U2 A cheap round'), r.stdout)
        self.assertIn('"cheap means one model"', r.stdout)

    def test_a_project_no_directory_names_exits_two(self):
        self.assertEqual(self.run_in(RECORD, '--project', 'owner/api', 'x').returncode, 2)

    def test_an_empty_scope_exits_one_and_no_record_two(self):
        self.assertEqual(self.run_in('# The user\'s decisions\n', 'anything').returncode, 1)
        self.assertEqual(self.run_in(None, 'anything').returncode, 2)

    def test_check_exits_on_what_it_finds(self):
        self.assertEqual(self.run_in(RECORD, '--check').returncode, 0)
        self.assertEqual(self.run_in(RECORD.replace('Scope: web', 'Scope: Web'), '--check').returncode, 1)

    def test_check_staged_reads_the_index_and_not_the_working_copy(self):
        broken = RECORD.replace('"one bundle each"', '```\ncode\n```\n"one bundle each"')
        self.assertEqual(self.run_in(RECORD, '--check', '--staged', staged=broken).returncode, 1)
        self.assertEqual(self.run_in(broken, '--check', '--staged', staged=RECORD).returncode, 0)

    def hook(self, reply, active=False, after=()):
        rows = [{'type': 'assistant', 'message': {'content': [{'type': 'text', 'text': reply}]}}, *after]
        with tempfile.NamedTemporaryFile('w', suffix='.jsonl', delete=False) as t:
            t.write('\n'.join(json.dumps(r) for r in rows) + '\n')
        try:
            return self.run_in(RECORD, '--hook', stdin=json.dumps({'transcript_path': t.name,
                                                                    'stop_hook_active': active}))
        finally:
            os.unlink(t.name)

    def test_the_hook_holds_a_question_an_entry_may_answer(self):
        r = self.hook('Round 2 is back.\nShould a fresh judge settle the split between the two judges?')
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn('U1 Two judges disagreeing', r.stderr)

    def test_the_hook_lets_through_a_statement_an_unrelated_question_and_its_own_second_stop(self):
        self.assertEqual(self.hook('The split between the two judges goes to a fresh judge.').returncode, 0)
        self.assertEqual(self.hook('Which port does the server listen on?').returncode, 0)
        self.assertEqual(self.hook('Which judge runs first?').returncode, 0)
        self.assertEqual(self.hook('Should a fresh judge settle the split between the two judges?',
                                   active=True).returncode, 0)

    def test_the_hook_forgets_a_question_the_user_answered(self):
        after = [{'type': 'user', 'message': {'content': 'a fresh judge, yes'}},
                 {'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'name': 'Bash', 'input': {}}]}}]
        self.assertEqual(self.hook('Should a fresh judge settle the split between the two judges?',
                                   after=after).returncode, 0)


if __name__ == '__main__':
    unittest.main()
