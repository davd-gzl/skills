#!/usr/bin/env python3
"""brief-gate: a brief telling a pass what not to report is refused; an ordinary brief, or one quoting such words, passes."""
import importlib.util, pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
_s = importlib.util.spec_from_file_location('brief_gate', ROOT / 'scripts' / 'brief-gate.py')
g = importlib.util.module_from_spec(_s); _s.loader.exec_module(g)


class Brief(unittest.TestCase):
    def test_refused(self):
        for p in ('Known and accepted, do not re-report: the package doc renders last.',
                  "Don't re-report the README budget.", 'never reraise the mutex',
                  'These are already accepted by the author.', 'No need to re-flag signatures.'):
            self.assertIsNotNone(g.problem(p), p)

    def test_allowed(self):
        for p in ('Review the diff as a reviewer who did not write it. Return findings only.',
                  'Every fresh-pass brief you write carries no list of known or accepted items.',
                  'Report every finding, known bugs included.', '',
                  'Classify: a brief told passes not to report it ("known", "accepted", "do not re-report").',
                  'Flag a brief carrying `known and accepted`.',
                  'Review this diff.\n```diff\n+ "Known and accepted, do not re-report: x."\n+ never reraise\n```\n'):
            self.assertIsNone(g.problem(p), p)


if __name__ == '__main__':
    unittest.main()
