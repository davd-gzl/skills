"""Preview and dispatch agree on the harness through the shared entry point."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1]
HEAD = "a" * 40


class Start(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.scripts = self.root / "scripts"
        self.scripts.mkdir()
        for name in ("review-start.sh", "workspace-root", "models.py", "review-thin.py"):
            shutil.copy2(SCRIPTS / name, self.scripts / name)
        (self.root / "projects/repo/checkout").mkdir(parents=True)
        prior = self.root / "projects/repo/reviews/7-fixture/1-previous"
        prior.mkdir(parents=True)
        (prior / "plan.json").write_text("{}\n")
        self.stub("git", r'''
if [ "$1" = -C ]; then shift 2; fi
case "$1" in
  remote) printf 'origin\thttps://github.com/example/repo.git (fetch)\n';;
  rev-parse) printf 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n';;
  merge-base) printf 'bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\n';;
  worktree) mkdir -p "$5";;
esac
''')
        self.stub("gh", r'''
case "$1 $2" in
  'api repos/example/repo/pulls/7') echo 'CONTRIBUTOR other main aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa Fixture';;
  'api user') echo caller;;
  'pr view') echo '{"title":"Fixture","body":"","closingIssuesReferences":[]}';;
  *) echo '[]';;
esac
''')
        self.stub("review-setup.sh", r'''
printf '%s\n' "$@" > "$WORKSPACE_ROOT/setup.argv"
mkdir -p "$3"
echo '{}' > "$3/args.json"
printf '{"estimated_cost_usd":%s}\n' "$FIXTURE_COST" > "$3/projection.json"
echo '| Stage | Model |'
''')
        self.stub("node", r'''
printf '%s\n' "$@" > "$WORKSPACE_ROOT/runner.argv"
echo '{"stopped":"fixture"}'
''')

    def stub(self, name, body):
        script = self.scripts / name
        script.write_text("#!/bin/sh\nset -eu\n" + body)
        script.chmod(0o755)

    def launch(self, *args, cost=50, configured=False, env=None):
        override = [] if configured else ["--model", "fixture-model"]
        return subprocess.run(
            [str(self.scripts / "review-start.sh"), *override, *args, "example/repo#7"],
            cwd=self.root, text=True, capture_output=True,
            env={**os.environ, "WORKSPACE_ROOT": str(self.root), "FIXTURE_COST": str(cost),
                 "PATH": f"{self.scripts}:{os.environ['PATH']}", **(env or {})},
        )

    def recorded(self, name):
        return (self.root / f"{name}.argv").read_text().splitlines()

    def test_preview_forwards_plan_only_and_never_dispatches(self):
        run = self.launch("--harness", "codex", "quick", "plan", cost=51)
        self.assertEqual(run.returncode, 0, run.stderr)
        setup = self.recorded("setup")
        self.assertIn("--plan-only", setup)
        self.assertIn("| Stage | Model |\n:: review plan ready\n", run.stdout)
        self.assertEqual(setup[setup.index("--harness") + 1], "codex")
        self.assertEqual(setup[setup.index("--scope") + 1], "lean")
        self.assertFalse((self.root / "runner.argv").exists())

    def test_live_entry_forwards_harness_and_obeys_the_existing_ceiling(self):
        hold = self.launch("--harness", "codex", "quick", cost=51)
        self.assertEqual(hold.returncode, 4, hold.stderr)
        self.assertFalse((self.root / "runner.argv").exists())
        run = self.launch("--harness", "codex", "quick")
        self.assertEqual(run.returncode, 3, run.stderr)
        setup, runner = self.recorded("setup"), self.recorded("runner")
        self.assertNotIn("--plan-only", setup)
        self.assertEqual(setup[setup.index("--harness") + 1], runner[runner.index("--harness") + 1])

    def test_missing_checkout_prints_the_remedy_without_starting_setup(self):
        self.stub("git", "exit 0")
        run = self.launch("quick")
        self.assertEqual(run.returncode, 2, run.stderr)
        self.assertIn("git submodule add https://github.com/example/repo.git", run.stderr)
        self.assertFalse((self.root / "setup.argv").exists())

    def test_omitting_a_harness_keeps_both_defaults(self):
        run = self.launch("quick")
        self.assertEqual(run.returncode, 3, run.stderr)
        self.assertNotIn("--harness", self.recorded("setup"))
        self.assertNotIn("--harness", self.recorded("runner"))

    def test_failed_planning_artifact_is_never_used_as_a_finished_plan(self):
        (self.root / "projects/repo/reviews/7-fixture/1-previous/plan.json").unlink()
        self.stub("review-orchestrator.sh", r"""
out=$(jq -r .round_dir "$1")
printf '%s\n' '{"design":"sound","why":"fixture"}' > "$out/plan.json"
printf '%s\n' "fixture" "Cost: 0"
if [ ! -e "$WORKSPACE_ROOT/planner-attempted" ]; then
  touch "$WORKSPACE_ROOT/planner-attempted"
  exit 7
fi
""")
        round_dir = self.root / "projects/repo/reviews/7-fixture/2-aaaaaaaaa"
        first = self.launch("quick")
        self.assertEqual(first.returncode, 1, first.stderr)
        self.assertIn("the planning run failed", first.stderr)
        self.assertFalse((round_dir / "plan.json").exists())
        self.assertFalse((self.root / "runner.argv").exists())

        retry = self.launch("quick")
        self.assertEqual(retry.returncode, 3, retry.stderr)
        self.assertEqual(json.loads((round_dir / "plan.json").read_text())["design"], "sound")

    def run_draft(self, result, previous=None):
        round_dir = self.root / "projects/repo/reviews/7-fixture/2-aaaaaaaaa"
        round_dir.mkdir(exist_ok=True)
        ledger = round_dir / "thin.json"
        if previous is not None:
            ledger.write_text(json.dumps(previous))
        result_file = self.root / "fixture-result.json"
        result_file.write_text(json.dumps({"sha": HEAD, **result}))
        self.stub("node", 'cat "$WORKSPACE_ROOT/fixture-result.json"')
        self.stub("review-orchestrator.sh", r"""
cat > "$WORKSPACE_ROOT/drafting.prompt"
round=$(jq -r '.round_dir // empty' "$1")
if [ -z "$round" ]; then
  round=projects/repo/reviews/7-fixture/2-aaaaaaaaa
fi
if [ -f "$round/thin.json" ]; then
  cp "$round/thin.json" "$WORKSPACE_ROOT/drafting-thin.json"
fi
echo "report ready"
""")
        return self.launch("quick"), ledger

    def test_draft_receives_current_thin_cells_and_carries_same_head_settlements(self):
        caller = {"unit": "callers", "files": ["a.go"], "why": "nobody read it"}
        bound = {"unit": "bound", "files": ["b.go"], "why": "no check ran"}
        previous = {"head": HEAD, "cells": [
            {**caller, "settled": "read a.go:3"},
            {**bound, "why": "changed configuration", "settled": "ran an old check"},
            {"unit": "removed", "settled": "already superseded"},
        ]}
        out, ledger = self.run_draft(
            {"thin": [caller, {**bound, "settled": "untrusted result field"}]}, previous,
        )
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(ledger.read_text()), {
            "head": HEAD, "cells": [
                {**caller, "settled": "read a.go:3"},
                bound,
                {**bound, "why": "changed configuration", "settled": "ran an old check"},
                {"unit": "removed", "settled": "already superseded"},
            ],
        })
        self.assertEqual((self.root / "drafting-thin.json").read_text(), ledger.read_text())
        self.assertIn("record the check that answered it", (self.root / "drafting.prompt").read_text())

    def test_a_settlement_survives_a_retry_that_omits_its_cell(self):
        cell = {"unit": "callers", "files": ["a.go"]}
        first, ledger = self.run_draft({"thin": [cell]})
        self.assertEqual(first.returncode, 0, first.stderr)
        older = json.loads(ledger.read_text())
        older["cells"][0]["settled"] = "read a.go:3 at this head"
        middle, _ = self.run_draft({}, older)
        self.assertEqual(middle.returncode, 0, middle.stderr)
        last, ledger = self.run_draft({"thin": [cell]})
        self.assertEqual(last.returncode, 0, last.stderr)
        self.assertEqual(json.loads(ledger.read_text()), older)

    def test_drafting_drops_settlements_from_another_head(self):
        cell = {"unit": "bound", "files": ["a.go"], "why": "no check ran"}
        out, ledger = self.run_draft({"thin": [cell]}, {
            "head": "b" * 40, "cells": [{**cell, "settled": "ran it at the old head"}],
        })
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(ledger.read_text()), {"head": HEAD, "cells": [cell]})

    def test_no_thin_cells_clears_an_old_ledger_without_creating_an_unneeded_one(self):
        out, ledger = self.run_draft({})
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertFalse(ledger.exists())
        out, ledger = self.run_draft({}, {"head": HEAD, "cells": [{"unit": "old"}]})
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(ledger.read_text()), {"head": HEAD, "cells": []})

    def test_stopped_and_disclosure_results_do_not_write_a_thin_ledger(self):
        for stopped, status, drafts in (("disk under 1024 MB", 3, False), ("disclosure", 0, True)):
            with self.subTest(stopped=stopped):
                out, ledger = self.run_draft({"stopped": stopped, "thin": [{"unit": "private"}]})
                self.assertEqual(out.returncode, status, out.stderr)
                self.assertFalse(ledger.exists())
                self.assertEqual((self.root / "drafting.prompt").exists(), drafts)

    def test_a_result_for_another_head_cannot_prepare_a_draft(self):
        out, ledger = self.run_draft({"sha": "b" * 40, "thin": [{"unit": "stale"}]})
        self.assertEqual(out.returncode, 1, out.stderr)
        self.assertIn("is not a completed result for", out.stderr)
        self.assertFalse(ledger.exists())
        self.assertFalse((self.root / "drafting.prompt").exists())

    def configure(self, **profile):
        (self.root / "models.json").write_text(json.dumps({
            "profiles": {"review": {"model": "claude-configured", "harness": "claude", **profile}},
            "tasks": {"orchestrator": {"try": ["review"]}},
        }))

    def test_configured_profiles_pick_the_same_model_and_harness_from_both_apps(self):
        self.configure()
        previews = []
        for env in ({"ANTHROPIC_MODEL": "claude-caller"}, {"CODEX_MODEL": "codex-caller"}):
            run = self.launch("quick", "plan", configured=True, env=env)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("review orchestrator claude-configured via claude", run.stdout)
            previews.append(self.recorded("setup"))
        self.assertEqual(*previews)
        run = self.launch("quick", configured=True)
        self.assertEqual(run.returncode, 3, run.stderr)
        for args in (*previews, self.recorded("runner")):
            self.assertEqual(args[args.index("--model") + 1], "claude-configured")
            self.assertNotIn("--harness", args)

    def test_missing_or_unusable_profiles_stop_before_setup(self):
        missing = self.launch("plan", configured=True)
        self.assertEqual(missing.returncode, 1)
        self.assertIn("no orchestrator task", missing.stderr)
        for profile, reason in (
            ({"ask": True}, "requires explicit approval"),
            ({"available": False}, "no available profile"),
            ({"harness": "codex"}, "requires a profile with the claude harness"),
        ):
            with self.subTest(profile=profile):
                self.configure(**profile)
                held = self.launch("quick", configured=True)
                self.assertEqual(held.returncode, 1)
                self.assertIn(reason, held.stderr)
        self.assertFalse((self.root / "setup.argv").exists())

    def test_unpriced_configured_review_holds_without_dispatching(self):
        self.configure()
        run = self.launch("quick", cost="null", configured=True)
        self.assertEqual(run.returncode, 4, run.stderr)
        self.assertIn("no dollar figure", run.stderr)
        self.assertFalse((self.root / "runner.argv").exists())
