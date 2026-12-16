"""A source-only draft posts no finding: every one waits for a reproduction, disclosures first."""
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

    def test_no_finding_posts_and_each_open_one_waits_for_a_reproduction(self):
        row = lambda index, state, band, line, disclosure=False, reproduce=False: {
            "index": index, "state": state, "band": band, "file": "pkg/a.go", "line": line,
            "angle": "lines", "needs_reproduction": reproduce, "disclosure": disclosure}
        rows = [
            row(1, "CONFIRMED", "Critical", 10, disclosure=True),
            row(2, "CONFIRMED", "Warning", 20),
            row(3, "PLAUSIBLE", "Warning", 30, reproduce=True),
            row(4, "UNVERIFIED", "Warning", 40, disclosure=True),
            row(5, "REFUTED", "Warning", 50),
            row(6, "CONFIRMED", "Nit", 60),
        ]
        confirmed = [{"index": 1, "file": "pkg/a.go", "line": 10, "tldr": "finding 1"},
                     {"index": 2, "file": "pkg/a.go", "line": 20, "tldr": "finding 2"},
                     {"index": 6, "file": "pkg/a.go", "line": 99, "tldr": "another line"}]
        body, decisions = self.draft(rows, confirmed).split("## Decisions needed")
        self.assertNotIn("pkg/a.go", body, "the Body carries no finding, a CONFIRMED one included")
        self.assertIn("Nothing is posted from this round", body)
        self.assertEqual(decisions.strip().splitlines(), [
            "- **Disclosure to verify** · CONFIRMED on source · Critical · `pkg/a.go:10` — finding 1",
            "- **Disclosure to verify** · UNVERIFIED on source · Warning · `pkg/a.go:40`",
            "- **Needs reproduction** · CONFIRMED on source · Warning · `pkg/a.go:20` — finding 2",
            "- **Needs reproduction** · PLAUSIBLE on source · Warning · `pkg/a.go:30`",
            "",
            "[Evidence and checks](findings.md) · [Review record](claims.md) · [Models and effort](models.json)",
        ], "disclosures first; a refuted Warning and a Nit wait for nothing")

    def test_a_refuted_disclosure_and_a_band_in_another_spelling_still_wait(self):
        rows = [
            {"index": 1, "state": "REFUTED", "band": "Critical", "file": "pkg/a.go", "line": 10, "angle": "lines",
             "needs_reproduction": False, "disclosure": True},
            {"index": 2, "state": "PLAUSIBLE", "band": "critical", "file": "pkg/a.go", "line": 20, "angle": "lines",
             "needs_reproduction": False, "disclosure": False},
            {"index": 3, "state": "PLAUSIBLE", "band": "", "file": "pkg/a.go", "line": 30, "angle": "lines",
             "needs_reproduction": False},
            {"index": 4, "state": "CONFIRMED", "band": "nit", "file": "pkg/a.go", "line": 40, "angle": "lines",
             "needs_reproduction": False},
        ]
        decisions = self.draft(rows, []).split("## Decisions needed")[1]
        self.assertIn("- **Disclosure to verify** · REFUTED on source · Critical · `pkg/a.go:10`", decisions)
        self.assertIn("- **Needs reproduction** · PLAUSIBLE on source · critical · `pkg/a.go:20`", decisions)
        self.assertIn("- **Needs reproduction** · PLAUSIBLE on source · no band · `pkg/a.go:30`", decisions)
        self.assertNotIn("pkg/a.go:40", decisions)

    def test_rows_from_before_the_disclosure_field_still_draft(self):
        rows = [{"index": 1, "state": "CONFIRMED", "band": "Warning", "file": "pkg/a.go", "line": 10,
                 "angle": "lines", "needs_reproduction": False}]
        text = self.draft(rows, [{"index": 1, "file": "pkg/a.go", "line": 10, "tldr": "finding"}])
        self.assertIn("- **Needs reproduction** · CONFIRMED on source · Warning · `pkg/a.go:10` — finding", text)


if __name__ == "__main__":
    unittest.main()
