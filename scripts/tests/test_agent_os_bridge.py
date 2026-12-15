import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[1]


class AgentOSBridge(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix='agent-os-bridge-')
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.launcher = self.root / 'fake launcher'
        self.launcher.write_text(
            '#!/bin/sh\n'
            'printf "workspace=%s\\n" "${WORKSPACE_ROOT-}"\n'
            'printf "<%s>\\n" "$@"\n'
            'exit 42\n'
        )
        self.launcher.chmod(0o755)
        self.env = {**os.environ, 'AGENT_OS_BIN': str(self.launcher)}
        self.env.pop('WORKSPACE_ROOT', None)

    def invoke(self, script, *args):
        return subprocess.run(
            [str(SCRIPTS / script), *args], cwd=self.root, env=self.env,
            capture_output=True, text=True, check=False,
        )

    def test_model_forwards_arguments_and_status(self):
        result = self.invoke('agent-sandbox.sh', '--tmp', '/tree name', '--', 'one command')
        self.assertEqual(result.returncode, 42, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [
            'workspace=', '<model>', '<--tmp>', '</tree name>', '<-->', '<one command>',
        ])

    def test_author_run_resolves_workspace_through_legacy_workspace_symlink(self):
        scripts = self.root / 'scripts'
        scripts.mkdir()
        entry = scripts / 'sandbox-run.sh'
        entry.symlink_to(SCRIPTS / 'sandbox-run.sh')
        result = subprocess.run(
            [str(entry), '/target', '--', 'tool'], cwd=self.root, env=self.env,
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 42, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [
            f'workspace={self.root}', '<exec>', '</target>', '<-->', '<tool>',
        ])

    def test_capability_query_does_not_require_a_workspace(self):
        result = self.invoke('sandbox-run.sh', '--supports-warm-cache')
        self.assertEqual(result.returncode, 42, result.stderr)
        self.assertEqual(result.stdout.splitlines(), ['workspace=', '<exec>', '<--supports-warm-cache>'])

    def test_invalid_launcher_stops_without_running_the_command(self):
        self.env['AGENT_OS_BIN'] = str(self.root / 'uninstalled')
        marker = self.root / 'did-run'
        result = self.invoke('agent-sandbox.sh', '--', 'touch', str(marker))
        self.assertEqual(result.returncode, 2)
        self.assertIn('install the host launcher', result.stderr)
        self.assertFalse(marker.exists())
