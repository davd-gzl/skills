#!/usr/bin/env python3
# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
"""scripts/decision-check.py: a record in its format passes, each shape off it is refused, and --staged reads
git's index rather than the working copy."""
import json
import os
import subprocess
import tempfile
import unittest
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / 'decision-check.py'
_l = SourceFileLoader('decision_check', str(SCRIPT))
dc = module_from_spec(spec_from_loader('decision_check', _l)); _l.exec_module(dc)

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


class Check(unittest.TestCase):
    def problems(self, record):
        with tempfile.TemporaryDirectory() as base:
            Path(base, 'spec.md').write_text(SPEC)
            return dc.problems(record, base, {'api', 'web', 'WebApp'})

    def test_the_record_above_passes_and_a_scope_takes_a_directory_as_it_is_spelt(self):
        self.assertEqual(self.problems(RECORD), [])
        self.assertEqual(self.problems(RECORD.replace('Scope: web', 'Scope: WebApp, api')), [])

    def test_each_shape_off_the_format_is_refused(self):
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
            'no quote': RECORD.replace('"one bundle each"', 'one bundle each'),
            'no source line': RECORD.replace('— the user, in a session\n', ''),
        }
        for shape, record in broken.items():
            self.assertTrue(self.problems(record), shape)

    def test_a_missing_source_is_named_as_missing(self):
        found = self.problems(RECORD.replace('[the spec](spec.md)\n\n## U2', '[gone](gone.md)\n\n## U2'))
        self.assertIn('U1: the source gone.md is no file', found)


class Cli(unittest.TestCase):
    def run_in(self, record, *args, staged=None, spec_staged=SPEC):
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
                if spec_staged is not None:
                    Path(root, 'spec.md').write_text(spec_staged)
                    subprocess.run(['git', '-C', root, 'add', 'spec.md'], check=True)
                    Path(root, 'spec.md').write_text(SPEC)
            return subprocess.run([str(SCRIPT), *args], capture_output=True, text=True,
                                  env={**os.environ, 'WORKSPACE_ROOT': root})

    def test_the_exit_says_what_it_found(self):
        self.assertEqual(self.run_in(RECORD).returncode, 0)
        self.assertEqual(self.run_in(RECORD.replace('Scope: web', 'Scope: Web')).returncode, 1)
        self.assertEqual(self.run_in(None).returncode, 2)

    def test_staged_reads_the_index_and_not_the_working_copy(self):
        broken = RECORD.replace('"one bundle each"', '```\ncode\n```\n"one bundle each"')
        self.assertEqual(self.run_in(RECORD, '--staged', staged=broken).returncode, 1)
        self.assertEqual(self.run_in(broken, '--staged', staged=RECORD).returncode, 0)

    def test_staged_reads_each_source_from_the_index_too(self):
        untracked = self.run_in(RECORD, '--staged', staged=RECORD, spec_staged=None)
        self.assertIn('the source spec.md is no file', untracked.stdout)
        unstaged = self.run_in(RECORD, '--staged', staged=RECORD, spec_staged='Nothing said yet.\n')
        self.assertIn('"cheap means one model" is in none of its linked sources', unstaged.stdout)

    def test_the_index_reader_takes_a_stray_byte_and_a_link(self):
        with tempfile.TemporaryDirectory() as root:
            subprocess.run(['git', 'init', '-q', root], check=True)
            Path(root, 'a.md').write_bytes(b'"cheap means one model" \xff\n')
            Path(root, 'b.md').write_text('"one bundle each"\n')
            os.symlink('b.md', Path(root, 'link.md'))
            subprocess.run(['git', '-C', root, 'add', '.'], check=True)
            read = dc.in_index(root)
            self.assertIn('cheap means one model', read(os.path.join(root, 'a.md')))
            self.assertIn('one bundle each', read(os.path.join(root, 'link.md')))


if __name__ == '__main__':
    unittest.main()
