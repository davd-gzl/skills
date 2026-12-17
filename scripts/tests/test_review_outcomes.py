"""review-outcomes: each state names what the forge holds, resolved and outdated, and none claims the defect left."""
import contextlib, importlib.util, io, pathlib, sys, tempfile, unittest
from unittest import mock
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
_s = importlib.util.spec_from_file_location('review_outcomes', ROOT / 'scripts' / 'review-outcomes.py')
ro = importlib.util.module_from_spec(_s); _s.loader.exec_module(ro)

DRAFT = '''# Review: PR [#1](https://github.com/o/r/pull/1)

## a.go:1 [posted](https://github.com/o/r/pull/1#discussion_r11)
A zero TTL never expires.

## a.go:2 [posted](https://github.com/o/r/pull/1#discussion_r12)
Nit: the message names the wrong rule.

## a.go:3 [posted](https://github.com/o/r/pull/1#discussion_r13)
> <details><summary>Suggestion - Related · CONFIRMED: Opus 5.5</summary>
>
> - Opus 5.5: the last entry never prints.
>
> </details>

The loop skips the last entry.

## a.go:4 [posted](https://github.com/o/r/pull/1#discussion_r14)
The lock is taken twice.

## a.go:5 [posted](https://github.com/o/r/pull/1#discussion_r15)
The thread was deleted.
'''


def thread(cid, resolved, outdated, *replies):
    cs = [{'databaseId': cid, 'author': {'login': 'reviewer'}}] + [{'databaseId': cid + 100 + i, 'author': {'login': who}}
                                                                    for i, who in enumerate(replies)]
    return {'isResolved': resolved, 'isOutdated': outdated, 'comments': {'nodes': cs}}


THREADS = ('author', [thread(11, True, True, 'author'), thread(12, True, False), thread(13, False, True),
                      thread(14, False, False, 'someone')])


class Outcomes(unittest.TestCase):
    def table(self):
        draft = pathlib.Path(tempfile.mkdtemp(), 'comment_m.md')
        draft.write_text(DRAFT)
        out = io.StringIO()
        with mock.patch.object(ro, 'threads', return_value=THREADS), mock.patch.object(sys, 'argv', ['x', str(draft)]), \
                contextlib.redirect_stdout(out):
            ro.main()
        return out.getvalue().splitlines()

    def test_a_resolved_thread_whose_lines_moved_is_resolved_changed_never_fixed(self):
        self.assertEqual(self.table(), [
            '| Section | Band | Outcome | Replies | Author replied |',
            '| --- | --- | --- | --- | --- |',
            '| a.go:1 | Warning | resolved, changed | 1 | yes |',
            '| a.go:2 | Nit | resolved | 0 | no |',
            '| a.go:3 | Suggestion | changed | 0 | no |',
            '| a.go:4 | Warning | open | 1 | no |',
            '| a.go:5 | Warning | gone | | |',
        ])

    def test_no_row_says_fixed(self):
        self.assertNotIn('fixed', '\n'.join(self.table()))


if __name__ == '__main__':
    unittest.main()
