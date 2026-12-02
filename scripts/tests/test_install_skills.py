#!/usr/bin/env python3
# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
"""scripts/install-skills in scratch consumers: the dir adapter links each skill as <name>/SKILL.md, cleans
only what it listed, leaves a foreign entry alone and lets a later source override; --check and --dry-run
change nothing."""
import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest import mock
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / 'install-skills'
_l = SourceFileLoader('install_skills', str(SCRIPT))
inst = module_from_spec(spec_from_loader('install_skills', _l)); _l.exec_module(inst)

def skill(name, body='body', description='when it applies'):
    return f'---\nname: {name}\ndescription: {description}\n---\n\n{body}\n'


class Base(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / 'skills').mkdir()

    def put(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        return p

    def config(self, targets, **more):
        self.put('workspace.json', json.dumps({'skills_install': {'targets': targets, **more}}))

    def run_main(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = inst.main(list(argv), root=str(self.root))
        return code, out.getvalue(), err.getvalue()

    def tree(self):
        """Every path under the root with its link target or contents: what a no-change run must keep."""
        out = {}
        for p in sorted(self.root.rglob('*')):
            out[str(p)] = os.readlink(p) if p.is_symlink() else (p.read_text() if p.is_file() else None)
        return out


class DirAdapter(Base):
    def setUp(self):
        super().setUp()
        self.put('skills/review.md', skill('review'))
        self.put('skills/change.md', skill('change'))
        self.put('skills/README.md', skill('readme'))
        self.put('skills/TODO.md', skill('todo'))
        self.put('skills/notes.md', '# no frontmatter\n')
        self.put('skills/half.md', '---\nname: half\n---\n')
        self.config([{'tool': 'dir', 'path': '.agent/skills'}])
        self.base = self.root / '.agent/skills'

    def test_each_skill_is_a_relative_link_to_its_file(self):
        self.assertEqual(self.run_main()[0], 0)
        link = self.base / 'review' / 'SKILL.md'
        self.assertTrue(link.is_symlink())
        self.assertFalse(os.path.isabs(os.readlink(link)))
        self.assertEqual(link.resolve(), (self.root / 'skills/review.md').resolve())
        self.assertEqual(link.read_text(), skill('review'))
        self.assertEqual(sorted(p.name for p in self.base.iterdir()), ['.installed-by-skills', 'change', 'review'])
        self.assertEqual((self.base / '.installed-by-skills').read_text(), 'change\nreview\n')

    def test_a_skill_folder_is_linked_as_the_folder(self):
        self.put('skills/deep/SKILL.md', skill('deep'))
        self.put('skills/deep/extra.txt', 'beside it')
        self.run_main()
        self.assertTrue((self.base / 'deep').is_symlink())
        self.assertEqual((self.base / 'deep/extra.txt').read_text(), 'beside it')
        self.assertEqual((self.base / 'deep/SKILL.md').read_text(), skill('deep'))
        self.assertEqual(self.run_main('--check')[0], 0)

    def test_a_folder_without_frontmatter_is_no_skill(self):
        self.put('skills/plain/SKILL.md', '# nothing\n')
        self.put('skills/other/file.md', skill('other'))
        self.run_main()
        self.assertFalse((self.base / 'plain').exists())
        self.assertFalse((self.base / 'other').exists())

    def test_a_second_run_changes_nothing(self):
        self.run_main()
        before = self.tree()
        code, out, _ = self.run_main()
        self.assertEqual((code, out), (0, ''))
        self.assertEqual(self.tree(), before)

    def test_a_removed_skill_loses_its_link_and_its_listing(self):
        self.run_main()
        (self.root / 'skills/change.md').unlink()
        code, out, _ = self.run_main()
        self.assertEqual(code, 0)
        self.assertIn('remove change', out)
        self.assertFalse(os.path.lexists(self.base / 'change'))
        self.assertTrue((self.base / 'review/SKILL.md').is_symlink())
        self.assertEqual((self.base / '.installed-by-skills').read_text(), 'review\n')

    def test_a_removed_folder_skill_loses_its_link(self):
        self.put('skills/deep/SKILL.md', skill('deep'))
        self.run_main()
        (self.root / 'skills/deep/SKILL.md').unlink()
        self.run_main()
        self.assertFalse(os.path.lexists(self.base / 'deep'))

    def test_a_foreign_entry_is_left_alone(self):
        self.put('.agent/skills/mine/SKILL.md', 'the user wrote this')
        self.put('.agent/skills/review/SKILL.md', 'the user wrote this too')
        code, out, _ = self.run_main()
        self.assertEqual(code, 0)
        self.assertIn('conflict review', out)
        self.assertEqual((self.base / 'mine/SKILL.md').read_text(), 'the user wrote this')
        self.assertEqual((self.base / 'review/SKILL.md').read_text(), 'the user wrote this too')
        self.assertFalse((self.base / 'review/SKILL.md').is_symlink())
        self.assertEqual((self.base / '.installed-by-skills').read_text(), 'change\n')
        self.run_main()
        self.assertEqual((self.base / 'review/SKILL.md').read_text(), 'the user wrote this too')

    def test_a_link_with_no_listing_is_not_ours(self):
        self.base.mkdir(parents=True)
        os.symlink('/elsewhere', self.base / 'review')
        self.assertIn('conflict review', self.run_main()[1])
        self.assertEqual(os.readlink(self.base / 'review'), '/elsewhere')

    def test_a_listed_name_that_is_no_longer_a_link_is_kept(self):
        self.run_main()
        (self.root / 'skills/change.md').unlink()
        (self.base / 'change/SKILL.md').unlink()
        (self.base / 'change/SKILL.md').write_text('replaced by the user')
        self.assertNotIn('remove change', self.run_main('--check')[1])
        self.run_main()
        self.assertEqual((self.base / 'change/SKILL.md').read_text(), 'replaced by the user')
        self.assertEqual((self.base / '.installed-by-skills').read_text(), 'review\n')

    def test_a_listed_name_with_extra_files_is_kept(self):
        self.run_main()
        (self.root / 'skills/change.md').unlink()
        (self.base / 'change/notes.txt').write_text('the user added this')
        self.run_main()
        self.assertTrue((self.base / 'change/notes.txt').exists())

    def test_remove_itself_refuses_what_it_did_not_make(self):
        self.put('a/SKILL.md', 'a file, no link')
        self.put('b/SKILL.md', 'x')
        os.symlink('SKILL.md', self.root / 'b/other')
        self.put('c.txt', 'a plain file')
        for name in ('a', 'b', 'c.txt'):
            inst.remove(str(self.root / name))
        self.assertEqual(sorted(p.name for p in self.root.iterdir() if p.name not in ('skills', 'workspace.json')),
                         ['a', 'b', 'c.txt'])
        self.assertEqual((self.root / 'a/SKILL.md').read_text(), 'a file, no link')
        self.assertEqual((self.root / 'b/SKILL.md').read_text(), 'x')

    def test_a_listing_naming_a_path_outside_deletes_nothing(self):
        outside = self.put('victim/SKILL.md', 'keep')
        os.remove(outside)
        os.symlink('/etc/hostname', outside)
        self.base.mkdir(parents=True)
        (self.base / '.installed-by-skills').write_text('../../victim\n..\n')
        self.run_main()
        self.assertTrue(os.path.islink(outside))
        self.assertTrue((self.root / 'victim').is_dir())

    def test_a_link_the_user_repointed_elsewhere_is_a_conflict_and_survives(self):
        elsewhere = self.put('elsewhere.md', 'the user\'s own')
        self.run_main()
        for name in ('review', 'change'):
            os.unlink(self.base / name / 'SKILL.md')
            os.symlink(os.path.relpath(elsewhere, self.base / name), self.base / name / 'SKILL.md')
        code, out, _ = self.run_main()
        self.assertEqual(code, 0)
        self.assertIn('conflict review', out)
        self.assertIn('conflict change', out)
        self.assertEqual((self.base / 'review/SKILL.md').resolve(), elsewhere.resolve())
        self.assertEqual(self.run_main('--check')[0], 1)
        (self.root / 'skills/change.md').unlink()
        code, out, _ = self.run_main()
        self.assertEqual(code, 0)
        self.assertNotIn('remove', out)
        self.assertEqual((self.base / 'change/SKILL.md').resolve(), elsewhere.resolve())
        self.assertEqual((self.base / 'review/SKILL.md').resolve(), elsewhere.resolve())

    def test_a_folder_link_the_user_repointed_elsewhere_survives(self):
        self.put('skills/deep/SKILL.md', skill('deep'))
        self.run_main()
        other = self.root / 'other'
        other.mkdir()
        os.unlink(self.base / 'deep')
        os.symlink(os.path.relpath(other, self.base), self.base / 'deep')
        self.assertIn('conflict deep', self.run_main()[1])
        (self.root / 'skills/deep/SKILL.md').unlink()
        self.assertNotIn('remove', self.run_main()[1])
        self.assertEqual((self.base / 'deep').resolve(), other.resolve())

    def test_a_run_cut_short_still_owns_what_it_linked(self):
        real, calls = inst.make, []

        def cut(entry, skill):
            if calls:
                raise OSError('cut short')
            calls.append(entry)
            real(entry, skill)

        with mock.patch.object(inst, 'make', cut):
            with self.assertRaises(OSError):
                self.run_main()
        self.assertEqual(len(calls), 1)
        self.assertEqual((self.base / '.installed-by-skills').read_text(), 'change\nreview\n')
        (self.root / 'skills/change.md').unlink()
        code, out, _ = self.run_main()
        self.assertEqual(code, 0)
        self.assertIn('remove change', out)
        self.assertIn('link review', out)
        self.assertFalse(os.path.lexists(self.base / 'change'))
        self.assertTrue((self.base / 'review/SKILL.md').is_symlink())
        self.assertEqual((self.base / '.installed-by-skills').read_text(), 'review\n')

    def test_the_interim_listing_keeps_what_an_earlier_run_owned(self):
        self.run_main()
        (self.root / 'skills/change.md').unlink()
        self.put('skills/extra.md', skill('extra'))

        def cut(entry, skill):
            raise OSError('cut short')

        with mock.patch.object(inst, 'make', cut):
            with self.assertRaises(OSError):
                self.run_main()
        self.assertEqual((self.base / '.installed-by-skills').read_text(), 'change\nextra\nreview\n')
        self.assertTrue((self.base / 'change/SKILL.md').is_symlink())
        self.assertIn('remove change', self.run_main()[1])
        self.assertFalse(os.path.lexists(self.base / 'change'))

    def test_an_excluded_skill_is_not_linked_and_a_linked_one_is_removed(self):
        self.run_main()
        self.config([{'tool': 'dir', 'path': '.agent/skills'}], exclude=['change'])
        code, out, _ = self.run_main('--check')
        self.assertEqual(code, 1)
        self.assertIn('drift: remove change', out)
        self.assertEqual(self.run_main()[0], 0)
        self.assertFalse(os.path.lexists(self.base / 'change'))
        self.assertTrue((self.base / 'review/SKILL.md').is_symlink())
        self.assertEqual((self.base / '.installed-by-skills').read_text(), 'review\n')
        self.assertEqual(self.run_main('--check'), (0, '', ''))
        self.put('skills/other.md', skill('other'))
        self.config([{'tool': 'dir', 'path': 'fresh'}], exclude=['change', 'other', 'unknown'])
        self.run_main()
        self.assertEqual(sorted(p.name for p in (self.root / 'fresh').iterdir()), ['.installed-by-skills', 'review'])

    def test_exclude_is_a_list_of_names(self):
        self.config([{'tool': 'dir', 'path': 'x'}], exclude='change')
        code, _, err = self.run_main()
        self.assertEqual(code, 2)
        self.assertIn('exclude', err)

    def test_a_stale_link_we_made_is_repointed(self):
        self.run_main()
        link = self.base / 'review/SKILL.md'
        link.unlink()
        os.symlink('../../../skills/change.md', link)
        self.assertEqual(self.run_main()[0], 0)
        self.assertEqual(link.read_text(), skill('review'))

    def test_a_plain_name_only(self):
        self.put('skills/bad.md', skill('../escape'))
        code, _, err = self.run_main()
        self.assertEqual(code, 0)
        self.assertIn('not a plain name', err)
        self.assertFalse((self.root / '.agent/escape').exists())
        self.assertEqual(sorted(p.name for p in self.base.iterdir()), ['.installed-by-skills', 'change', 'review'])

    def test_a_later_source_overrides_an_earlier_one(self):
        self.put('mine/review.md', skill('review', body='the consumer wrote this'))
        self.put('mine/extra.md', skill('extra'))
        self.config([{'tool': 'dir', 'path': '.agent/skills'}], sources=['skills', 'mine'])
        self.run_main()
        self.assertEqual((self.base / 'review/SKILL.md').read_text(), skill('review', body='the consumer wrote this'))
        self.assertEqual((self.base / 'change/SKILL.md').read_text(), skill('change'))
        self.assertTrue((self.base / 'extra/SKILL.md').is_symlink())
        self.config([{'tool': 'dir', 'path': '.agent/skills'}], sources=['mine', 'skills'])
        self.run_main()
        self.assertEqual((self.base / 'review/SKILL.md').read_text(), skill('review'))
        self.assertTrue(os.path.lexists(self.base / 'extra'))

    def test_an_override_can_change_a_file_skill_to_a_folder_skill(self):
        self.run_main()
        self.put('mine/review/SKILL.md', skill('review', body='folder form'))
        self.config([{'tool': 'dir', 'path': '.agent/skills'}], sources=['skills', 'mine'])
        self.assertEqual(self.run_main()[0], 0)
        self.assertTrue((self.base / 'review').is_symlink())
        self.assertEqual((self.base / 'review/SKILL.md').read_text(), skill('review', body='folder form'))

    def test_the_default_source_is_skills(self):
        self.put('workspace.json', json.dumps({'skills_install': {'targets': [{'tool': 'dir', 'path': 'out'}]}}))
        self.run_main()
        self.assertTrue((self.root / 'out/review/SKILL.md').is_symlink())

    def test_no_config_does_nothing(self):
        (self.root / 'workspace.json').unlink()
        before = self.tree()
        self.assertEqual(self.run_main(), (0, '', ''))
        self.assertEqual(self.tree(), before)

    def test_check_reports_every_drift_and_changes_nothing(self):
        code, out, _ = self.run_main('--check')
        self.assertEqual(code, 1)
        self.assertIn('drift: link review', out)
        self.assertIn('drift: link change', out)
        self.assertFalse(self.base.exists())
        self.run_main()
        self.assertEqual(self.run_main('--check'), (0, '', ''))
        link = self.base / 'review/SKILL.md'
        link.unlink()
        os.symlink('../../../skills/change.md', link)
        (self.base / 'change/SKILL.md').unlink()
        (self.root / 'skills/extra.md').write_text(skill('extra'))
        before = self.tree()
        code, out, _ = self.run_main('--check')
        self.assertEqual(code, 1)
        self.assertIn('drift: relink review', out)
        self.assertIn('drift: conflict change', out)
        self.assertIn('drift: link extra', out)
        self.assertEqual(self.tree(), before)

    def test_check_reports_a_link_for_a_removed_skill_and_a_foreign_entry(self):
        self.run_main()
        (self.root / 'skills/change.md').unlink()
        self.put('.agent/skills/mine/SKILL.md', 'x')
        code, out, _ = self.run_main('--check')
        self.assertEqual(code, 1)
        self.assertIn('drift: remove change', out)
        self.assertNotIn('mine', out)

    def test_check_reports_a_conflict(self):
        self.put('.agent/skills/review/SKILL.md', 'x')
        code, out, _ = self.run_main('--check')
        self.assertEqual(code, 1)
        self.assertIn('drift: conflict review', out)

    def test_check_reports_a_stale_listing(self):
        self.run_main()
        (self.base / '.installed-by-skills').write_text('review\nghost\n')
        code, out, _ = self.run_main('--check')
        self.assertEqual(code, 1)
        self.assertIn('drift: manifest', out)
        self.assertIn('drift: conflict change', out)

    def test_dry_run_prints_the_plan_and_changes_nothing(self):
        before = self.tree()
        code, out, _ = self.run_main('--dry-run')
        self.assertEqual(code, 0)
        self.assertIn('would: link review', out)
        self.assertIn('would: link change', out)
        self.assertEqual(self.tree(), before)
        self.run_main()
        (self.root / 'skills/change.md').unlink()
        before = self.tree()
        self.assertIn('would: remove change', self.run_main('--dry-run')[1])
        self.assertEqual(self.tree(), before)

    def test_a_missing_source_and_an_unknown_tool_exit_two(self):
        self.config([{'tool': 'dir', 'path': 'x'}], sources=['absent'])
        self.assertEqual(self.run_main()[0], 2)
        self.config([{'tool': 'carrier-pigeon'}])
        code, _, err = self.run_main()
        self.assertEqual(code, 2)
        self.assertIn('carrier-pigeon', err)
        self.config([{'tool': 'dir'}])
        self.assertEqual(self.run_main()[0], 2)

    def test_an_unknown_flag_exits_two(self):
        self.assertEqual(self.run_main('--force')[0], 2)

    def test_the_script_runs_from_the_root(self):
        import subprocess
        out = subprocess.run([str(SCRIPT), '--check'], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(out.returncode, 1)
        self.assertTrue(os.access(SCRIPT, os.X_OK))
        self.assertTrue(SCRIPT.read_text().splitlines()[1].startswith('# NOT AUDITED'))
        subprocess.run([str(SCRIPT)], cwd=self.root, check=True, capture_output=True)
        self.assertTrue((self.base / 'review/SKILL.md').is_symlink())


class Frontmatter(unittest.TestCase):
    def test_the_forms_a_skill_file_uses(self):
        text = '---\nname: x\ndescription: "quoted one"\nargument-hint: <a> | <b>\n---\nbody: not a key\n'
        self.assertEqual(inst.frontmatter(text), {'name': 'x', 'description': 'quoted one', 'argument-hint': '<a> | <b>'})
        folded = '---\nname: y\ndescription: >\n  first\n  second\n---\n'
        self.assertEqual(inst.frontmatter(folded)['description'], 'first second')
        self.assertEqual(inst.frontmatter('no frontmatter\n'), {})
        self.assertEqual(inst.frontmatter('---\nname: unclosed\n'), {})


class OtherTool(Base):
    def test_a_target_of_another_tool_exits_two(self):
        self.config([{'tool': 'other', 'skills': ['review']}])
        code, _, err = self.run_main()
        self.assertEqual(code, 2)
        self.assertIn("unknown tool 'other'", err)


if __name__ == '__main__':
    unittest.main()
