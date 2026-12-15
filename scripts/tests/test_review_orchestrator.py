"""The launcher hands over a report only when its sandboxed worker completes."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1]


class Report(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.scripts = self.root / "scripts"
        self.scripts.mkdir()
        for name in ("review-orchestrator.sh", "workspace-root"):
            shutil.copy2(SCRIPTS / name, self.scripts / name)
        stub = self.scripts / "agent-sandbox.sh"
        stub.write_text('#!/bin/sh\nprintf "%s\\n" "$STUB_REPORT"\nexit "$STUB_STATUS"\n')
        stub.chmod(0o755)
        cli = self.scripts / "claude"
        cli.write_text("#!/bin/sh\nexit 99\n")
        cli.chmod(0o755)
        scratch, round_dir = self.root / "scratch", self.root / "reviews" / "round"
        scratch.mkdir()
        round_dir.mkdir(parents=True)
        self.args = scratch / "args.json"
        self.args.write_text(json.dumps({"scratch": str(scratch), "round_dir": str(round_dir)}))

    def launch(self, report, status=0):
        return subprocess.run(
            [str(self.scripts / "review-orchestrator.sh"), str(self.args), "--model", "claude-fixture"],
            cwd=self.root, input="Fixture prompt\n", text=True, capture_output=True,
            env={**os.environ, "WORKSPACE_ROOT": str(self.root), "HOME": str(self.root),
                 "STUB_REPORT": report, "STUB_STATUS": str(status),
                 "PATH": f"{self.scripts}:{os.environ['PATH']}"},
        )

    def test_success_preserves_report_and_cost(self):
        result = self.launch('{"result":"complete","is_error":false,"total_cost_usd":0.25}')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "complete\nCost: 0.25, cache write 1h 0, 5m 0, read 0\n")

    def test_failed_worker_cannot_hand_over_partial_result(self):
        result = self.launch('{"result":"partial"}', status=7)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("exited unsuccessfully", result.stderr)

    def test_empty_and_error_reports_are_refused(self):
        for report in ('{}', '{"result":null,"is_error":false}', '{"result":"  ","is_error":false}',
                       '{"result":"partial","is_error":true}', '{"result":"partial","total_cost_usd":0.25}',
                       '{"result":"partial"}\n{"result":"another"}', '{"result":"partial","is_error":false,"usage":42}'):
            with self.subTest(report=report):
                result = self.launch(report)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
