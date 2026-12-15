"""Keep the documented review setup command in step with its CLI."""

import re
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OPTIONS = re.compile(r"--[a-z][a-z-]*\b")
SETUP_ROW = "| `./scripts/review-setup.sh "


class ReviewSetupDocs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.help_text = subprocess.check_output([ROOT / "scripts/review-setup.sh", "--help"], text=True)
        review = (ROOT / "review.md").read_text()
        launch = review.partition("\n## Launch\n")[2].partition("\n## ")[0]
        setup = SETUP_ROW + launch.partition(SETUP_ROW)[2]
        cls.setup_rows = setup.partition("\n| `")[0].splitlines()

    def test_launch_flags_are_in_setup_help(self):
        documented = set(OPTIONS.findall(self.setup_rows[0]))
        self.assertTrue(documented, "the Launch table needs a review-setup.sh command row")
        self.assertEqual(documented - set(OPTIONS.findall(self.help_text)), set())

    def test_launch_table_accounts_for_each_setup_exit_code(self):
        status_column = re.compile(r"^\|[^|]*\|\s*([0-9]+)\s*\|")
        documented = {m[1] for row in self.setup_rows if (m := status_column.match(row))}
        help_statuses = self.help_text.partition("Exit codes: ")[2]
        supported = set(re.findall(r"(?:^|;\s*)([0-9]+),", help_statuses))
        self.assertTrue(supported, "review-setup.sh --help needs to list its exit codes")
        self.assertEqual(documented, supported)
