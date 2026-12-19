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
        for name in (
            "review-orchestrator.sh", "workspace-root", "round", "prose-check.py",
            "workflows/review-orchestrator.mjs", "workflows/review-trees.sh",
            "workflows/cli/codex.mjs", "workflows/cli/view.mjs", "workflows/cli/adapter.mjs",
        ):
            dst = self.scripts / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(SCRIPTS / name, dst)
        (self.root / "review").mkdir()
        (self.root / "review" / "orchestrator.md").write_text("Fixture review rules\n")
        stub = self.scripts / "agent-sandbox.sh"
        stub.write_text("""#!/usr/bin/env python3
import json, os, pathlib, subprocess, sys
flags = sys.argv[1:]
prompt = sys.stdin.read()
snapshots = {}
for i, flag in enumerate(flags[:-1]):
    if flag != "--tmp":
        continue
    tree = pathlib.Path(flags[i + 1])
    marker = tree / "value.txt"
    if not marker.is_file():
        continue
    objects = subprocess.check_output(
        ["git", "-C", str(tree), "cat-file", "--batch-all-objects", "--batch-check=%(objectname)"],
        text=True,
    ).splitlines()
    snapshots[str(tree)] = dict(text=marker.read_text(), objects=objects)
pathlib.Path(os.environ["STUB_CALL"]).write_text(json.dumps(dict(flags=flags, prompt=prompt, snapshots=snapshots)))
print(os.environ["STUB_REPORT"])
sys.exit(int(os.environ["STUB_STATUS"]))
""")
        stub.chmod(0o755)
        for command in ("claude", "codex"):
            cli = self.scripts / command
            cli.write_text("#!/bin/sh\nexit 99\n")
            cli.chmod(0o755)
        self.scratch, self.round = self.root / "scratch", self.root / "reviews" / "round"
        self.scratch.mkdir()
        self.round.mkdir(parents=True)
        self.args = self.scratch / "args.json"
        self.call = self.root / "call.json"
        self.metrics = self.round / "metrics.json"
        self.config = {"scratch": str(self.scratch), "round_dir": str(self.round)}

    def launch(self, report, status=0, flags=(), prompt="Fixture prompt\n", extra_env=None):
        self.args.write_text(json.dumps(self.config))
        return subprocess.run(
            [str(self.scripts / "review-orchestrator.sh"), str(self.args), "--model", "fixture-model", *flags],
            cwd=self.root, input=prompt, text=True, capture_output=True, timeout=15,
            env={**os.environ, "WORKSPACE_ROOT": str(self.root), "HOME": str(self.root),
                 "STUB_REPORT": report, "STUB_STATUS": str(status), "STUB_CALL": str(self.call),
                 "CODEX_HOME": str(self.root / "codex-home"),
                 "PATH": f"{self.scripts}:{os.environ['PATH']}", **(extra_env or {})},
        )

    def git(self, tree, *cmd):
        return subprocess.check_output(["git", "-C", str(tree), *cmd], text=True, stderr=subprocess.PIPE).strip()

    def trees(self, pinned=False):
        source = self.root / "source"
        source.mkdir()
        self.git(source, "init", "-q")
        self.git(source, "config", "user.email", "fixtures@example.invalid")
        self.git(source, "config", "user.name", "Fixtures")
        value = source / "value.txt"
        value.write_text("base\n")
        self.git(source, "add", "value.txt")
        self.git(source, "commit", "-qm", "base")
        base = self.git(source, "rev-parse", "HEAD")
        value.write_text("head\n")
        self.git(source, "commit", "-qam", "head")
        head = self.git(source, "rev-parse", "HEAD")
        self.git(source, "checkout", "-qb", "unrelated")
        value.write_text("unrelated\n")
        self.git(source, "commit", "-qam", "unrelated")
        unrelated = self.git(source, "rev-parse", "HEAD")
        self.git(source, "checkout", "-q", "--detach", head)
        self.git(source, "remote", "add", "origin", "https://example.invalid/fixture")
        if pinned:
            trees = self.root / "trees"
            trees.mkdir()
            subprocess.run(
                ["bash", str(self.scripts / "workflows" / "review-trees.sh"), str(source), head, base, str(trees)],
                check=True, capture_output=True,
            )
            head_tree, base_tree = trees / "head", trees / "base"
        else:
            head_tree, base_tree = source, self.root / "base"
            self.git(source, "worktree", "add", "-q", "--detach", str(base_tree), base)
        self.config.update(sha=head, base_sha=base, head_worktree=str(head_tree), base_worktree=str(base_tree))
        return unrelated

    def forge(self):
        forge = self.root / "forge"
        forge.mkdir()
        for name in ("pr", "threads", "checks", "handover", "excluded"):
            (forge / f"{name}.json").write_text("{}")
        self.config["forge_dir"] = str(forge)
        return forge

    def events(self, *, complete=True):
        events = [{"type": "item.completed", "item": {"type": "agent_message", "text": "complete"}}]
        if complete:
            events.append({"type": "turn.completed", "usage": {"input_tokens": 15, "cached_input_tokens": 4, "output_tokens": 2}})
        return "\n".join(map(json.dumps, events))

    def draft(self):
        (self.round / "result.json").write_text("{}")
        (self.round / "claims.md").write_text("# Claims\n")
        checker = self.root / "bin" / "round"
        checker.parent.mkdir()
        checker.write_text("""#!/bin/sh
printf '%s\\n' "$@" > "$CHECK_LOG"
printf 'Host checked.\\n' > "$4"
exit "${CHECK_STATUS:-0}"
""")
        checker.chmod(0o755)

    def adapter_pin(self):
        adapter = self.root / "fixture-adapter"
        adapter.write_text("#!/bin/sh\nexit 99\n")
        adapter.chmod(0o755)
        spec = {"argv": [str(adapter), "--configured", "two words"], "env": ["FIXTURE_API_KEY"]}
        assignment = {"model": "fixture-model", "harness": "fixture", "effort": "high"}
        pin = self.round / "review-profile.json"
        pin.write_text(json.dumps({"version": 1, "head": self.config["sha"], "planning": assignment,
                                   "drafting": assignment, "adapters": {"fixture": spec}}))
        return pin, spec

    def test_lead_only_resumes_an_existing_planning_transcript(self):
        key = 'b' * 64
        def run(phase):
            result = self.launch('{"result":"complete","is_error":false}', flags=['--lead', key, '--phase', phase])
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(self.call.read_text())['flags']
        flags = run('planning')
        sid = flags[flags.index('--session-id') + 1]
        self.assertNotIn('--resume', run('drafting'))
        path = self.root / '.worktrees/scratch' / ('lead-' + key) / 'workspace'
        path.mkdir()
        (path / (sid + '.jsonl')).write_text('{}')
        flags = run('drafting')
        self.assertEqual(flags[flags.index('--resume') + 1], sid)

    def test_success_preserves_report_and_cost(self):
        result = self.launch('{"result":"complete","is_error":false,"total_cost_usd":0.25}')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "complete\nCost: 0.25, cache write 1h 0, 5m 0, read 0\n")

    def test_failed_worker_cannot_hand_over_partial_result(self):
        result = self.launch('{"result":"partial"}', status=7)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("exited unsuccessfully", result.stderr)

    def test_claude_effort_and_metrics(self):
        result = self.launch(
            '{"result":"complete","is_error":false,"total_cost_usd":0.25,"usage":{"input_tokens":12},'
            '"modelUsage":{"claude-served":{}},"reasoning_effort":"medium"}',
            flags=("--effort", "low", "--metrics-file", str(self.metrics)),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        flags = json.loads(self.call.read_text())["flags"]
        self.assertEqual(flags[flags.index("--effort") + 1], "low")
        metrics = json.loads(self.metrics.read_text())
        self.assertEqual((metrics["model"], metrics["harness"], metrics["effort"], metrics["cost"]),
                         ("claude-served", "claude", "medium", 0.25))
        self.assertEqual(metrics["usage"], {"input_tokens": 12})
        self.assertGreaterEqual(metrics["elapsed_ms"], 0)

    def test_codex_planning_packs_pinned_git_and_mounts_only_named_inputs(self):
        unrelated = self.trees()
        forge = self.forge()
        project = self.root / "projects" / "fixture"
        project.mkdir(parents=True)
        (project / "AGENTS.md").write_text("Fixture instructions")
        (project / "CONTEXT.md").write_text("Fixture project context")
        self.config["project_agents"] = str(project / "AGENTS.md")
        private = self.root / "private-names.txt"
        private.write_text("a-private-fixture-name\n")
        self.config["private_names"] = str(private)
        result = self.launch(
            self.events(), flags=("--harness", "codex", "--phase", "planning", "--effort", "medium",
                                  "--metrics-file", str(self.metrics)),
            prompt=f"Planning run at {self.config['head_worktree']} and {self.config['base_worktree']}\n",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "complete\nCost: unavailable, input 15, cached input 4, output 2\n")
        call = json.loads(self.call.read_text())
        flags = call["flags"]
        self.assertEqual(flags[:2], ["--empty", str(self.root)])
        self.assertIn('model_reasoning_effort="medium"', flags)
        self.assertIn(str(forge / "threads.json"), flags)
        self.assertIn(str(project / "AGENTS.md"), flags)
        self.assertIn(str(project / "CONTEXT.md"), flags)
        for excluded in (private, forge, project, forge / "checks.json", forge / "excluded.json",
                         self.config["head_worktree"], self.config["base_worktree"]):
            self.assertNotIn(str(excluded), flags)
        for absent in ("SSH_AUTH_SOCK", "GH_TOKEN", "GITHUB_TOKEN", "a-private-fixture-name"):
            self.assertNotIn(absent, flags)
            self.assertNotIn(absent, call["prompt"])
        self.assertEqual(sorted(s["text"] for s in call["snapshots"].values()), ["base\n", "head\n"])
        for tree, snapshot in call["snapshots"].items():
            self.assertIn(tree, call["prompt"])
            self.assertNotIn(unrelated, snapshot["objects"])
            self.assertFalse(Path(tree).exists())
        self.assertNotIn(self.config["head_worktree"], call["prompt"])
        metrics = json.loads(self.metrics.read_text())
        self.assertEqual((metrics["harness"], metrics["phase"], metrics["effort"]), ("codex", "planning", "medium"))
        self.assertEqual(metrics["usage"]["cached_input_tokens"], 4)
        self.assertNotIn("cost", metrics)

    def test_codex_planning_refuses_private_file_alias_and_incomplete_turn(self):
        self.trees()
        forge = self.forge()
        private = self.root / "private-names.txt"
        private.write_text("a-private-fixture-name\n")
        self.config["private_names"] = str(private)
        alias = forge / "threads.json"
        alias.unlink()
        alias.symlink_to(private)
        flags = ("--harness", "codex", "--phase", "planning")
        result = self.launch(self.events(), flags=flags)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.call.exists())
        alias.unlink()
        alias.write_text("{}")
        result = self.launch(self.events(complete=False), flags=flags)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("did not complete a turn", result.stderr)

    def test_codex_draft_keeps_private_check_on_host(self):
        self.trees(pinned=True)
        self.draft()
        forge = self.forge()
        private = self.scratch / "private-names.txt"
        private.write_text("a-private-fixture-name\n")
        self.config["private_names"] = str(private)
        log = self.root / "check.command"
        result = self.launch(self.events(), flags=("--harness", "codex"), extra_env={"CHECK_LOG": str(log)})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.round / "check.md").read_text(), "Host checked.\n")
        command = log.read_text().splitlines()
        self.assertEqual(command[-2:], ["--private", str(private)])
        flags = json.loads(self.call.read_text())["flags"]
        self.assertNotIn(str(private), flags)
        self.assertNotIn(str(self.round.parent), flags)
        self.assertIn(str(forge / "checks.json"), flags)
        self.metrics.write_text('{"model":"prior-writer"}')
        result = self.launch(self.events(), flags=("--harness", "codex", "--metrics-file", str(self.metrics)),
                             extra_env={"CHECK_LOG": str(log), "CHECK_STATUS": "1"})
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("host round check failed", result.stderr)
        self.assertEqual(json.loads(self.metrics.read_text()), {"model": "prior-writer"})

    def test_codex_critical_draft_reads_the_parent_result_and_mounts_the_pin_read_only(self):
        self.trees(pinned=True)
        self.draft()
        path = self.round / "review-profile.json"
        path.write_text("{}")
        critical = self.round / "critical-1"
        critical.mkdir()
        self.config.update(parent_round=str(self.round), round_dir=str(critical),
                           result_file=str(self.round / "result.json"))
        response = "\n".join(json.dumps(row) for row in (
            {"type": "item.completed", "item": {"type": "agent_message", "text": "draft ready"}},
            {"type": "turn.completed"},
        ))
        result = self.launch(response, flags=("--harness", "codex", "--phase", "drafting"))
        self.assertEqual(result.returncode, 0, result.stderr)
        flags = json.loads(self.call.read_text())["flags"]
        self.assertIn(str(path), [flags[i + 1] for i, flag in enumerate(flags) if flag == "--ro"])

    def test_codex_draft_refuses_original_git_repository(self):
        self.trees()
        self.draft()
        result = self.launch(self.events(), flags=("--harness", "codex"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("carries remotes", result.stderr)
        self.assertFalse(self.call.exists())

    def test_configured_adapter_plans_and_drafts_with_the_recorded_model(self):
        self.trees(pinned=True)
        self.draft()
        pin, spec = self.adapter_pin()
        split = self.round / ".planning.fixture"
        split.mkdir()
        check_log = self.root / "checked-adapter"
        env = {"CHECK_LOG": str(check_log), "FIXTURE_API_KEY": "fixture-credential"}
        response = json.dumps({"text": "complete", "model": "fixture-served", "effort": "medium",
                               "cost": 0.125, "usage": {"input_tokens": 2}})
        for phase, directory in (("planning", split), ("drafting", self.round)):
            with self.subTest(phase=phase):
                self.config["round_dir"] = str(directory)
                result = self.launch(response, flags=("--harness", "fixture", "--profile-file", str(pin),
                                     "--phase", phase, "--effort", "high", "--metrics-file", str(self.metrics)),
                                     extra_env=env)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("complete\nCost: 0.125, input 2", result.stdout)
                call = json.loads(self.call.read_text())
                flags = call["flags"]
                self.assertEqual(flags[flags.index("--") + 1:], spec["argv"])
                self.assertIn(spec["argv"][0], [flags[i + 1] for i, arg in enumerate(flags) if arg == "--ro"])
                self.assertEqual([flags[i + 1] for i, arg in enumerate(flags) if arg == "--env"], spec["env"])
                request = json.loads(call["prompt"])
                self.assertEqual((request["model"], request["effort"], request["phase"]), ("fixture-model", "high", phase))
                self.assertIn("Fixture prompt", request["prompt"])
                metrics = json.loads(self.metrics.read_text())
                self.assertEqual((metrics["model"], metrics["effort"], metrics["harness"], metrics["phase"]),
                                 ("fixture-served", "medium", "fixture", phase))
        self.assertEqual((self.round / "check.md").read_text(), "Host checked.\n")

    def test_configured_adapter_refuses_a_symlink_and_a_different_phase_model(self):
        self.trees(pinned=True)
        pin, _ = self.adapter_pin()
        split = self.round / ".planning.fixture"
        split.mkdir()
        self.config["round_dir"] = str(split)
        flags = ("--harness", "fixture", "--profile-file", str(pin), "--phase", "planning", "--effort", "high")
        saved = pin.with_suffix(".original")
        pin.rename(saved)
        pin.symlink_to(saved)
        result = self.launch("", flags=flags)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("expected a regular review file", result.stderr)
        pin.unlink()
        saved.rename(pin)
        result = self.launch("", flags=(*flags, "--model", "different-model"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("pinned review profile disagrees", result.stderr)
        self.assertFalse(self.call.exists())

    def test_planning_refuses_an_adapter_from_the_original_review_tree(self):
        self.trees()
        pin, spec = self.adapter_pin()
        executable = Path(self.config["head_worktree"]) / "adapter"
        shutil.copy2(spec["argv"][0], executable)
        profile = json.loads(pin.read_text())
        profile["adapters"]["fixture"]["argv"][0] = str(executable)
        pin.write_text(json.dumps(profile))
        split = self.round / ".planning.fixture"
        split.mkdir()
        self.config["round_dir"] = str(split)
        result = self.launch("", flags=("--harness", "fixture", "--profile-file", str(pin),
                                        "--phase", "planning", "--effort", "high"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("outside review worktrees", result.stderr)
        self.assertFalse(self.call.exists())

    def test_empty_and_error_reports_are_refused(self):
        for report in ('{}', '{"result":null,"is_error":false}', '{"result":"  ","is_error":false}',
                       '{"result":"partial","is_error":true}', '{"result":"partial","total_cost_usd":0.25}',
                       '{"result":"partial"}\n{"result":"another"}', '{"result":"partial","is_error":false,"usage":42}'):
            with self.subTest(report=report):
                result = self.launch(report)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
