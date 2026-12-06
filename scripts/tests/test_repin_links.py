"""repin-links: an anchor moves with its lines, and a range the change touched is named."""
import hashlib, importlib.util, pathlib, subprocess, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
_s = importlib.util.spec_from_file_location('repin_links', ROOT / 'scripts' / 'repin-links.py')
rl = importlib.util.module_from_spec(_s); _s.loader.exec_module(rl)


def git(repo, *args):
    return subprocess.run(['git', '-C', repo, *args], capture_output=True, text=True, check=True).stdout.strip()


class Repin(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp()
        git(self.repo, 'init', '-q')
        git(self.repo, 'config', 'user.email', 't@t'); git(self.repo, 'config', 'user.name', 't')
        p = pathlib.Path(self.repo, 'a.py')
        p.write_text(''.join(f'line {n}\n' for n in range(1, 11)))
        git(self.repo, 'add', '.'); git(self.repo, 'commit', '-qm', 'one')
        self.old = git(self.repo, 'rev-parse', 'HEAD')
        lines = p.read_text().splitlines(keepends=True)
        p.write_text(''.join(['new 0\n', 'new 0b\n'] + lines[:6] + ['changed 7\n'] + lines[7:]))
        git(self.repo, 'commit', '-qam', 'two')
        self.new = git(self.repo, 'rev-parse', 'HEAD')

    def link(self, sha, anchor):
        return f'https://github.com/o/r/blob/{sha}/a.py{anchor}'

    def test_an_untouched_range_moves_with_its_lines(self):
        text, touched = rl.repin(f'[x]({self.link(self.old, "#L3-L5")})', self.repo, self.old, self.new)
        self.assertEqual(text, f'[x]({self.link(self.new, "#L5-L7")})')
        self.assertEqual(touched, [])

    def test_a_range_holding_a_changed_line_is_named(self):
        _text, touched = rl.repin(f'[x]({self.link(self.old, "#L6-L8")})', self.repo, self.old, self.new)
        self.assertEqual(touched, [('a.py', 6, 8)])

    def test_a_range_ending_on_a_line_edited_in_place_keeps_its_end(self):
        # Line 7 was rewritten in place: the anchor ending on it stays on it, two lines down.
        text, touched = rl.repin(f'[x]({self.link(self.old, "#L5-L7")})', self.repo, self.old, self.new)
        self.assertEqual(text, f'[x]({self.link(self.new, "#L7-L9")})')
        self.assertEqual(touched, [('a.py', 5, 7)])

    def test_a_link_without_anchor_moves_its_sha(self):
        text, _ = rl.repin(f'[x]({self.link(self.old, "")})', self.repo, self.old, self.new)
        self.assertEqual(text, f'[x]({self.link(self.new, "")})')

    def test_a_pull_request_diff_link_moves_with_its_lines_and_its_file(self):
        git(self.repo, 'mv', 'a.py', 'b.py')
        git(self.repo, 'commit', '-qm', 'three')
        newest = git(self.repo, 'rev-parse', 'HEAD')
        digest = lambda p: hashlib.sha256(p.encode()).hexdigest()
        base = 'https://github.com/o/r/pull/7/files#diff-'
        text, touched = rl.repin(f'[x]({base}{digest("a.py")}R3-R5)', self.repo, self.old, newest)
        self.assertEqual(text, f'[x]({base}{digest("b.py")}R5-R7)')
        self.assertEqual(touched, [])
        _text, touched = rl.repin(f'[x]({base}{digest("a.py")}R6-R8)', self.repo, self.old, newest)
        self.assertEqual(touched, [('a.py', 6, 8)])

    def test_a_renamed_file_takes_its_new_path(self):
        git(self.repo, 'mv', 'a.py', 'b.py')
        git(self.repo, 'commit', '-qm', 'three')
        newest = git(self.repo, 'rev-parse', 'HEAD')
        moved = f'https://github.com/o/r/blob/{newest}/b.py#L5-L7'
        for path in ('a.py', 'b.py'):
            link = f'[x](https://github.com/o/r/blob/{self.old}/{path}#L3-L5)'
            text, touched = rl.repin(link, self.repo, self.old, newest)
            self.assertEqual(text, f'[x]({moved})')
            self.assertEqual(touched, [])


if __name__ == '__main__': unittest.main()
