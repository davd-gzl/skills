#!/usr/bin/env python3
# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
"""What a consumer workspace must provide is all written down: every `./scripts/<name>` a skill calls is in this
repository's scripts/ or in the README's table of workspace scripts, every workspace.json key a script here reads or
a skill names is in workspace.example.json, and every task a skill names is in models.example.json."""
import json
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
# Tracked files only, so a build under tools/target/ is never walked; the archive and the built site cite nothing live.
SKILLS = '\n'.join((ROOT / f).read_text(encoding='utf-8') for f in subprocess.run(
    ['git', '-C', str(ROOT), 'ls-files', '*.md'], capture_output=True, text=True, check=True).stdout.split()
    if not f.startswith(('archive/', 'docs/', 'tools/')) and f != 'README.md')


def cited(pattern):
    return set(re.findall(pattern, SKILLS, re.I))


class Contract(unittest.TestCase):
    def test_every_script_a_skill_calls_is_here_or_in_the_readme(self):
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        start = readme.index('## What the workspace provides')
        table = readme[start:readme.index('\n## ', start + 1)]
        listed = set(re.findall(r'`([\w./-]+)`', table))
        # `./scripts/x` and a bare `scripts/x` both name the workspace's; `skills/scripts/x` is this repository's.
        calls = cited(r'(?<![\w/.-])(?:\./)?scripts/([\w./-]*[\w-])')
        # A directory named alone, `scripts/workflows/`, is covered by a listed file under it.
        missing = sorted(s for s in calls if not (ROOT / 'scripts' / s).exists() and s not in listed
                         and not any(x.startswith(s + '/') for x in listed))
        self.assertEqual(missing, [], 'add each to the workspace scripts table in README.md')

    def test_every_workspace_json_key_a_skill_names_is_in_the_example(self):
        example = json.loads((ROOT / 'workspace.example.json').read_text(encoding='utf-8'))
        named = {k.split('.')[0] for k in cited(r"`([\w.]+)` (?:in|of) (?:the consumer's )?`workspace\.json`")}
        self.assertTrue(named)
        self.assertEqual(sorted(named - set(example)), [])

    def test_every_workspace_json_key_a_script_reads_is_in_the_example(self):
        read = set()
        for p in (ROOT / 'scripts').iterdir():
            if p.is_file():
                text = p.read_text(encoding='utf-8', errors='replace')
                read |= set(re.findall(r"workspace\.json'\)\.read_text\(\)\)(?:\.get\('|\[')(\w+)'", text))
                read |= set(re.findall(r"\.(\w+) // \[\]", text)) if 'SCRUB_NAMES' in text else set()
        example = json.loads((ROOT / 'workspace.example.json').read_text(encoding='utf-8'))
        self.assertTrue(read, 'the pattern found no read, so it no longer matches the scripts')
        self.assertEqual(sorted(read - set(example)), [])

    def test_every_task_a_skill_names_is_in_the_models_example(self):
        example = json.loads((ROOT / 'models.example.json').read_text(encoding='utf-8'))
        named = cited(r'the `(\w+)` task')
        self.assertTrue(named)
        self.assertEqual(sorted(named - set(example['tasks'])), [])
        for name, t in example['tasks'].items():
            with self.subTest(task=name):
                self.assertLessEqual(set(t.get('try', [])) | set(t.get('also', [])), set(example['profiles']))


if __name__ == '__main__':
    unittest.main()
