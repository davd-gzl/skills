"""A source-only draft posts a disclosure only once verified, as a Related Body bullet."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "review-source-draft.py"
HEAD = "a" * 40


class SourceDraft(unittest.TestCase):
    def draft(self, rows, confirmed):
        with tempfile.TemporaryDirectory() as directory:
            round_dir = Path(directory)
            (round_dir / "result.json").write_text(json.dumps({"source_only": True, "sha": HEAD, "confirmed_by": confirmed}))
            (round_dir / "rows.json").write_text(json.dumps(rows))
            subprocess.run([sys.executable, "-I", str(SCRIPT), str(round_dir), "example/repo", "7", HEAD], check=True)
            return (round_dir / "comment.md").read_text()

    def test_only_a_confirmed_disclosure_posts_and_every_other_waits_for_a_judge(self):
        row = lambda index, state, band, line, disclosure, reproduce=False: {
            "index": index, "state": state, "band": band, "file": "pkg/a.go", "line": line,
            "angle": "lines", "needs_reproduction": reproduce, "disclosure": disclosure}
        rows = [
            row(1, "CONFIRMED", "Critical", 10, True),
            row(2, "CONFIRMED", "Warning", 20, True),
            row(3, "PLAUSIBLE", "Warning", 30, True, reproduce=True),
            row(4, "UNVERIFIED", "Warning", 40, True),
            row(5, "PLAUSIBLE", "Warning", 50, False, reproduce=True),
            row(6, "CONFIRMED", "Warning", 60, False),
            row(7, "CONFIRMED", "Warning", 70, True),
        ]
        confirmed = [{"index": i, "file": "pkg/a.go", "line": i * 10, "tldr": f"finding {i}"} for i in (1, 2, 6)]
        body, decisions = self.draft(rows, confirmed).split("## Decisions needed")
        self.assertIn("- Related critical: `pkg/a.go:10` — finding 1", body)
        self.assertIn("- Related: `pkg/a.go:20` — finding 2", body)
        self.assertIn("- `pkg/a.go:60` — finding 6", body)
        for line in (30, 40, 50, 70):
            self.assertNotIn(f"pkg/a.go:{line}", body)
        self.assertIn("- **Disclosure to verify** · PLAUSIBLE · `pkg/a.go:30`", decisions)
        self.assertIn("- **Disclosure to verify** · UNVERIFIED · `pkg/a.go:40`", decisions)
        self.assertIn("- **Disclosure to verify** · CONFIRMED · `pkg/a.go:70`", decisions,
                      "a CONFIRMED row with no confirmed_by entry has no verified summary to post")
        self.assertIn("- **Needs reproduction** · PLAUSIBLE · `pkg/a.go:50`", decisions)
        self.assertNotIn("Needs reproduction** · PLAUSIBLE · `pkg/a.go:30`", decisions)

    def test_rows_from_before_the_disclosure_field_draft_as_before(self):
        rows = [{"index": 1, "state": "CONFIRMED", "band": "Warning", "file": "pkg/a.go", "line": 10,
                 "angle": "lines", "needs_reproduction": False}]
        text = self.draft(rows, [{"index": 1, "file": "pkg/a.go", "line": 10, "tldr": "finding"}])
        self.assertIn("- `pkg/a.go:10` — finding", text)
        self.assertNotIn("Decisions needed", text)


if __name__ == "__main__":
    unittest.main()
