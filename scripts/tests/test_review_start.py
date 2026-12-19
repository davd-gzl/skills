"""Preview and dispatch agree on the harness through the shared entry point."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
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
        for name in ("review-start.sh", "sandbox-run.sh", "agent-os-bridge", "workspace-root",
                     "models.py", "review_profile.py", "review-thin.py", "review-byline.py", "review-source-draft.py"):
            shutil.copy2(SCRIPTS / name, self.scripts / name)
        (self.scripts / "workflows").mkdir()
        shutil.copy2(SCRIPTS / "workflows/review-pipeline.json", self.scripts / "workflows")
        (self.root / "projects/repo/checkout").mkdir(parents=True)
        prior = self.root / "projects/repo/reviews/7-fixture/1-bbbbbbbbb"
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
printf '%s\n' "$*" >> "$WORKSPACE_ROOT/forge.argv"
case "$1 $2" in
  'api repos/example/repo/pulls/7') echo 'CONTRIBUTOR other main aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa Fixture';;
  'api user') echo caller;;
  'pr view') echo '{"title":"Fixture","body":"","closingIssuesReferences":[]}';;
  *) echo '[]';;
esac
''')
        self.stub("agent-os-fixture", rf'''
if [ "$1 $2" = "exec --backend" ]; then
  printf '%s\n' backend >> "$WORKSPACE_ROOT/sandbox.argv"
  [ "${{FIXTURE_NO_BACKEND:-0}}" = 0 ] || exit 2
  printf '%s\n' bwrap
  exit 0
fi
test "$#" = 11
test "$1 $2 $4 $5 $6" = "model --tmp --env WORKSPACE_ROOT --"
test "$3" = "$WORKSPACE_ROOT"
test "$PWD" = "$WORKSPACE_ROOT"
test "$7 $8" = "/opt/agent-os/bin/agent-os exec"
test "$9" = "$WORKSPACE_ROOT/tree"
test "${{10}} ${{11}}" = "-- /usr/bin/true"
test -d "$9"
printf '%s\n' "$3" "${{11}}" >> "{self.root}/sandbox.argv"
if [ "${{FIXTURE_BROKEN_SANDBOX:-0}}" != 0 ]; then
  echo 'fixture: author sandbox startup failed' >&2
  exit 1
fi
''')
        self.stub("review-setup.sh", r'''
printf '%s\n' "$@" > "$WORKSPACE_ROOT/setup.argv"
mkdir -p "$3"
if [ -n "${FIXTURE_ARGS:-}" ]; then printf '%s\n' "$FIXTURE_ARGS"; else echo '{}'; fi > "$3/args.json"
if [ -n "${FIXTURE_PROJECTION:-}" ]; then
  printf '%s\n' "$FIXTURE_PROJECTION" > "$3/projection.json"
else
  printf '{"estimated_cost_usd":%s}\n' "$FIXTURE_COST" > "$3/projection.json"
fi
echo '| Stage | Model |'
''')
        self.stub("node", r'''
printf '%s\n' "$@" > "$WORKSPACE_ROOT/runner.argv"
echo '{"stopped":"fixture"}'
''')

    def test_resume_drafting_with_pinned_roles(self):
        config = self.root / "review.json"
        config.write_text(json.dumps({
            "profiles": {"main": {"model": "claude-main"}, "other": {"model": "other", "harness": "codex"}},
            "tasks": {"orchestrator": {"try": ["main"]},
                      "review_cross_family": {"try": ["other"], "roles": ["finder"]}},
        }))
        args = ["--assign", "drafter=other", "--assign", "second-judge=main"]
        self.stub("node", f"""echo '{{"sha":"{HEAD}"}}'""")
        self.stub("review-orchestrator.sh", """
cat >/dev/null
echo "$*" >> "$WORKSPACE_ROOT/drafts"
test -z "${STOP:-}"
echo report
""")
        failed = self.launch(*args, configured=True, env={"STOP": "1"})
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn(":: drafting", failed.stdout, failed.stderr)
        rd = self.root / failed.stdout.split(":: drafting ")[1].splitlines()[0]
        status = subprocess.check_output([self.scripts / "review-start.sh", "--status", rd], cwd=self.root, text=True)
        self.assertIn(f"example/repo#7 {HEAD} drafting", status)
        stages = json.loads((rd / "review-profile.json").read_text())["stages"]
        self.assertEqual(stages["cross_family"]["roles"], ["finder"])
        self.assertEqual(stages["second_judge"]["model"], "claude-main")
        config.unlink()
        self.stub("node", "exit 77")
        self.stub("review-setup.sh", "exit 78")
        for mode in ("--resume", "--resume", "--redraft"):
            run = self.launch(mode, *args, configured=True)
            self.assertEqual(run.returncode, 0, run.stderr)
        drafts = (self.root / "drafts").read_text().splitlines()
        self.assertEqual(len(drafts), 3)
        self.assertTrue(all("--model other --harness codex" in line for line in drafts))
        plan = rd / "plan.json"
        plan.write_text(json.dumps({"design": "doubtful", "why": "fixture"}))
        self.assertEqual(self.launch("--resume", *args, configured=True).returncode, 5)
        plan.unlink()
        gh = self.scripts / "gh"
        gh.write_text(gh.read_text().replace(HEAD, "c" * 40))
        self.assertNotEqual(self.launch("--redraft", *args, configured=True).returncode, 0)
        self.assertEqual((self.root / "drafts").read_text().splitlines(), drafts)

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
                 "AGENT_OS_BIN": str(self.scripts / "agent-os-fixture"),
                 "PATH": f"{self.scripts}:{os.environ['PATH']}", **(env or {})},
        )

    def recorded(self, name):
        return (self.root / f"{name}.argv").read_text().splitlines()

    def test_source_only_launches_the_runner_and_writes_a_local_comment(self):
        (self.root / "models.json").write_text(json.dumps({
            "profiles": {"sol": {"model": "fixture-model", "harness": "codex"}},
            "tasks": {"orchestrator": {"try": ["sol"]}},
            "review_profiles": {"codex": {}},
        }))
        self.stub("node", f'echo \'{{"source_only":true,"sha":"{HEAD}","stopped":null}}\'')
        self.stub("round", "printf '[]\\n' > \"$2/rows.json\"")
        result = self.launch("--profile", "codex", "--expect-head", HEAD, "source-only", "critical-path", configured=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("--source-only", self.recorded("setup"))
        self.assertIn("--critical-path", self.recorded("setup"))
        out = result.stdout.splitlines()
        banner = "Review mode: source-only. Nothing is built or run, and no finding is reproduced: every finding stays open until reproduced."
        self.assertEqual(out[0], banner, "the output opens on the mode")
        self.assertLess(out.index(banner), out.index("| Stage | Model |"))
        self.assertFalse(any("closingIssuesReferences" in call for call in self.recorded("forge")))
        draft = Path(result.stdout.splitlines()[-1])
        self.assertIn(f"Commit: {HEAD}", draft.read_text())
        self.assertIn("source evidence", draft.read_text())

    def test_source_only_assembles_a_disclosure_where_setup_records_disclosure_in_review(self):
        (self.root / "models.json").write_text(json.dumps({
            "profiles": {"sol": {"model": "fixture-model", "harness": "codex"}},
            "tasks": {"orchestrator": {"try": ["sol"]}},
            "review_profiles": {"codex": {}},
        }))
        self.stub("node", f'echo \'{{"source_only":true,"sha":"{HEAD}","stopped":null}}\'')
        self.stub("round", "printf '%s\\n' \"$@\" > \"$WORKSPACE_ROOT/round.argv\"; printf '[]\\n' > \"$2/rows.json\"")
        for args, flag in (('{"disclosure_in_review": true}', True), ("{}", False)):
            with self.subTest(args=args):
                result = self.launch("--profile", "codex", "--expect-head", HEAD, "source-only", configured=True,
                                     env={"FIXTURE_ARGS": args})
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                assemble = self.recorded("round")
                self.assertEqual(assemble[0], "assemble")
                self.assertEqual("--disclosure-in-review" in assemble, flag, assemble)
                if flag:
                    self.assertEqual(assemble[assemble.index("--disclosure-in-review") + 1], "yes")

    def test_a_source_only_round_cut_short_or_stopped_resumes_from_its_saved_launch(self):
        (self.root / "models.json").write_text(json.dumps({
            "profiles": {"sol": {"model": "fixture-model", "harness": "codex"}},
            "tasks": {"orchestrator": {"try": ["sol"]}},
            "review_profiles": {"codex": {}},
        }))
        self.stub("round", "printf '[]\\n' > \"$2/rows.json\"")
        guarantees = self.root / "guarantees.json"
        guarantees.write_text('[{"id": "g1"}]\n')
        words = ("--profile", "codex", "--expect-head", HEAD, "--guarantees", str(guarantees), "source-only")
        env = {"FIXTURE_ARGS": '{"guarantees": [{"id": "g1"}]}'}
        slug = self.root / "projects/repo/reviews/7-fixture-source-only"
        rounds = lambda: sorted(p.name for p in slug.iterdir() if p.is_dir())

        self.stub("node", "exit 1")
        cut = self.launch(*words, configured=True, env=env)
        self.assertEqual(cut.returncode, 1, cut.stdout + cut.stderr)
        self.assertEqual(rounds(), ["1-aaaaaaaaa"])
        launch = json.loads((slug / "1-aaaaaaaaa/launch.json").read_text())
        saved = slug.resolve() / "1-aaaaaaaaa/guarantees.json"
        self.assertEqual(launch["argv"], [str(self.scripts.resolve() / "review-start.sh"),
                                          *words[:5], str(saved), *words[6:], "example/repo#7"])
        self.assertEqual(saved.read_text(), guarantees.read_text())
        self.assertEqual(launch["root"], str(self.root))
        self.assertEqual(launch["args"]["guarantees"], [{"id": "g1"}])

        self.stub("node", "echo '{\"stopped\":\"disk: 12 MB free\"}'")
        stopped = self.launch(*words, configured=True, env=env)
        self.assertEqual(stopped.returncode, 3, stopped.stdout + stopped.stderr)
        self.assertEqual(rounds(), ["1-aaaaaaaaa"], "a stopped run is resumed, never started again")

        self.stub("node", f'printf \'%s\\n\' "$@" > "$WORKSPACE_ROOT/runner.argv"\n'
                          f'echo \'{{"source_only":true,"sha":"{HEAD}","stopped":null}}\'')
        resumed = self.launch(*words, configured=True, env=env)
        self.assertEqual(resumed.returncode, 0, resumed.stdout + resumed.stderr)
        self.assertEqual(rounds(), ["1-aaaaaaaaa"])
        self.assertIn("--cache", self.recorded("runner"))

        after = self.launch(*words, configured=True, env=env)
        self.assertEqual(after.returncode, 0, after.stdout + after.stderr)
        self.assertEqual(rounds(), ["1-aaaaaaaaa", "2-aaaaaaaaa"], "a finished round keeps its output")

    def test_custom_ceiling_can_only_lower_the_threshold(self):
        denied = self.launch('--ceiling', '51')
        self.assertEqual(denied.returncode, 2)
        hold = self.launch('--ceiling', '10', cost=11)
        self.assertEqual(hold.returncode, 4, hold.stderr)
        self.assertIn('$10 ceiling', hold.stderr)
        self.assertFalse((self.root / 'runner.argv').exists())

    def test_prefill_stops_before_workers_and_allows_edits_on_same_head(self):
        (self.root / 'review.json').write_text(json.dumps({
            'profiles': {'main': {'model': 'claude-main'}},
            'tasks': {'orchestrator': {'try': ['main']}},
            'review_defaults': {'width': 'wide', 'effort': {'judge_hot': 2}},
        }))
        self.stub('review-orchestrator.sh', r"""
out=$(jq -r .round_dir "$1")
echo "$*" >> "$WORKSPACE_ROOT/plans"
echo '{"design":"sound","why":"fixture","scope":"full","preset":"tight"}' > "$out/plan.json"
echo 'Cost: 1'
""")
        first = self.launch('prefill', configured=True)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertIn('--plan-only', self.recorded('setup'))
        self.assertFalse((self.root / 'runner.argv').exists())
        plan = json.loads(first.stdout.split(':: prefill ')[1].splitlines()[0])
        self.assertEqual((plan['scope'], plan['width'], plan['head']), ('full','wide',HEAD))
        self.assertFalse((self.root / plan['round'] / 'review-profile.json').exists())
        self.assertIn('--lead', (self.root / 'plans').read_text())
        bad = self.launch('--expect-head', 'd'*40, 'lean', configured=True)
        self.assertEqual(bad.returncode, 2, bad.stderr)
        live = self.launch('--expect-head', HEAD, 'lean', 'medium', configured=True, cost=51)
        self.assertEqual(live.returncode, 4, live.stderr)
        self.assertEqual(len((self.root / 'plans').read_text().splitlines()), 1)
        self.assertIn('lean', self.recorded('setup'))
        pin = json.loads((self.root / plan['round'] / 'review-profile.json').read_text())
        self.assertTrue(pin['stages']['finder']['fixed_effort'])
        self.assertEqual(pin['defaults']['effort']['judge_hot'], 2)

    def test_preview_forwards_plan_only_and_never_dispatches(self):
        run = self.launch("--harness", "codex", "quick", "plan", cost=51)
        self.assertEqual(run.returncode, 0, run.stderr)
        setup = self.recorded("setup")
        self.assertIn("--plan-only", setup)
        self.assertIn("| Stage | Model |\n:: review plan ready\n", run.stdout)
        self.assertNotIn("Review mode: source-only", run.stdout, "only a source-only round names the mode")
        self.assertEqual(setup[setup.index("--harness") + 1], "codex")
        self.assertEqual(setup[setup.index("--scope") + 1], "lean")
        self.assertFalse((self.root / "sandbox.argv").exists())
        self.assertFalse((self.root / "runner.argv").exists())

    def test_missing_sandbox_backend_stops_before_forge_or_setup(self):
        run = self.launch("quick", env={"FIXTURE_NO_BACKEND": "1"})
        self.assertEqual(run.returncode, 3, run.stderr)
        self.assertEqual(self.recorded("sandbox"), ["backend"])
        self.assertIn("no usable Agent OS backend in this session", run.stderr)
        self.assertIn("sandbox preflight failed before dispatch", run.stderr)
        for artifact in ("forge.argv", "setup.argv", "runner.argv", ".worktrees"):
            self.assertFalse((self.root / artifact).exists(), artifact)

    def test_a_backend_that_cannot_run_the_probe_stops_before_dispatch(self):
        run = self.launch("quick", env={"FIXTURE_BROKEN_SANDBOX": "1"})
        self.assertEqual(run.returncode, 3, run.stderr)
        backend, probe, command = self.recorded("sandbox")
        self.assertEqual((backend, command), ("backend", "/usr/bin/true"))
        self.assertFalse(Path(probe).exists())
        self.assertIn("fixture: author sandbox startup failed", run.stderr)
        self.assertIn("through both model and author sandboxes", run.stderr)
        self.assertFalse((self.root / "forge.argv").exists())
        self.assertFalse((self.root / "runner.argv").exists())

    def test_preview_forwards_guarantees(self):
        manifest = self.root / 'guarantees.json'
        manifest.write_text('[]')
        run = self.launch('--guarantees', str(manifest), 'plan')
        self.assertEqual(run.returncode, 0, run.stderr)
        setup = self.recorded('setup')
        self.assertEqual(setup[setup.index('--guarantees') + 1], str(manifest))

    def test_preview_uses_saved_guarantees_from_this_head(self):
        slug = self.root / 'projects/repo/reviews/7-fixture'
        same = slug / f'2-{HEAD[:9]}'
        same.mkdir()
        planned = same / 'plan.json'
        planned.write_text(json.dumps({'design': 'doubtful', 'why': 'fixture', 'guarantees': []}))
        result = self.launch('plan')
        self.assertEqual(result.returncode, 0, result.stderr)
        setup = self.recorded('setup')
        self.assertEqual((self.root / setup[setup.index('--guarantees') + 1]).resolve(), planned)
        self.assertFalse((self.root / 'runner.argv').exists())

    def test_preview_forwards_explicit_focus_width(self):
        for width in ('tight', 'standard', 'wide'):
            with self.subTest(width=width):
                run = self.launch(width, 'plan')
                self.assertEqual(run.returncode, 0, run.stderr)
                setup = self.recorded('setup')
                self.assertEqual(setup[setup.index('--preset') + 1], width)

    def test_live_entry_forwards_harness_and_obeys_the_existing_ceiling(self):
        hold = self.launch("--harness", "codex", "quick", cost=51)
        self.assertEqual(hold.returncode, 4, hold.stderr)
        self.assertFalse((self.root / "runner.argv").exists())
        run = self.launch("--harness", "codex", "quick")
        self.assertEqual(run.returncode, 3, run.stderr)
        self.assertIn(":: sandbox preflight passed (bwrap)", run.stdout)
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
        (self.root / "projects/repo/reviews/7-fixture/1-bbbbbbbbb/plan.json").unlink()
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
            ({"harness": "vibe"}, "takes a claude, codex or configured review harness"),
        ):
            with self.subTest(profile=profile):
                self.configure(**profile)
                held = self.launch("quick", configured=True)
                self.assertEqual(held.returncode, 1)
                self.assertIn(reason, held.stderr)
        self.assertFalse((self.root / "setup.argv").exists())

    def test_named_preview_and_retry_keep_their_own_assignments(self):
        self.configure()
        models_path = self.root / "models.json"
        models = json.loads(models_path.read_text())
        models["profiles"].update({
            "codex_light": {"model": "gpt-light", "harness": "codex", "effort": "low"},
            "codex_verifier": {"model": "gpt-verifier", "harness": "codex", "effort": "medium"},
        })
        models["review_profiles"] = {"codex-only": {
            "orchestrator": {"try": ["codex_light"]},
            "review_finder": {"try": ["codex_verifier"]},
            "review_verifier": {"try": ["codex_verifier"]},
        }}
        models_path.write_text(json.dumps(models))

        preview = self.launch("--profile", "codex-only", "quick", "plan", configured=True)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn("review planning gpt-light via codex at low effort", preview.stdout)
        preview_setup = self.recorded("setup")
        preview_path = Path(preview_setup[preview_setup.index("--review-profile-file") + 1])
        named_preview = json.loads(preview_path.read_text())
        rounds = self.root / "projects/repo/reviews/7-fixture"
        self.assertEqual(sorted(p.name for p in rounds.iterdir()), ["1-bbbbbbbbb"])

        default = self.launch("quick", configured=True)
        self.assertEqual(default.returncode, 3, default.stderr)
        default_setup = self.recorded("setup")
        default_file = self.root / default_setup[default_setup.index("--review-profile-file") + 1]
        self.assertEqual(json.loads(default_file.read_text())["orchestrator"]["model"], "claude-configured")
        self.assertIsNone(json.loads(default_file.read_text())["name"])

        named = self.launch("--profile", "codex-only", "quick", configured=True)
        self.assertEqual(named.returncode, 3, named.stderr)
        named_setup = self.recorded("setup")
        named_file = self.root / named_setup[named_setup.index("--review-profile-file") + 1]
        self.assertEqual(named_file.parent.name, "3-aaaaaaaaa")
        self.assertEqual(json.loads(named_file.read_text()), named_preview)
        self.assertEqual(named_preview["stages"]["finder"]["effort"], "medium")
        self.assertEqual(named_preview["stages"]["verifier"]["model"], "gpt-verifier")
        self.assertNotEqual(preview_setup[2], named_setup[2])
        self.assertNotEqual(default_setup[2], named_setup[2])
        self.assertNotEqual(default_file, named_file)

        models["profiles"]["codex_verifier"].update(model="different-model", effort="high")
        models["review_profiles"].pop("codex-only")
        models_path.write_text(json.dumps(models))
        retry = self.launch("--profile", "codex-only", "quick", configured=True)
        self.assertEqual(retry.returncode, 3, retry.stderr)
        self.assertEqual(json.loads(named_file.read_text()), named_preview)
        self.assertEqual(self.recorded("setup"), named_setup)
        retry_preview = self.launch("--profile", "codex-only", "quick", "plan", configured=True)
        self.assertEqual(retry_preview.returncode, 0, retry_preview.stderr)
        self.assertEqual(json.loads(preview_path.read_text()), named_preview)

    def test_a_newer_legacy_round_does_not_supersede_the_pinned_default(self):
        self.configure()
        configured = self.launch("quick", configured=True)
        self.assertEqual(configured.returncode, 3, configured.stderr)
        original = self.recorded("setup")
        self.assertIn("--review-profile-file", original)

        legacy = self.launch("quick")
        self.assertEqual(legacy.returncode, 3, legacy.stderr)
        self.assertIn("3-aaaaaaaaa", self.recorded("setup")[self.recorded("setup").index("--round-dir") + 1])

        self.configure(model="claude-reconfigured")
        retry = self.launch("quick", configured=True)
        self.assertEqual(retry.returncode, 3, retry.stderr)
        self.assertEqual(self.recorded("setup"), original)

    def test_a_doubtful_design_holds_two_concurrent_profiles(self):
        (self.root / "projects/repo/reviews/7-fixture/1-bbbbbbbbb/plan.json").unlink()
        models = {
            "profiles": {"default": {"model": "claude-configured"}},
            "tasks": {"orchestrator": {"try": ["default"]}},
            "review_profiles": {"first": {}, "second": {}},
        }
        (self.root / "models.json").write_text(json.dumps(models))
        self.stub("review-orchestrator.sh", r'''
echo call >> "$WORKSPACE_ROOT/planning.calls"
touch "$WORKSPACE_ROOT/planning.started"
while [ ! -e "$WORKSPACE_ROOT/planning.release" ]; do sleep 0.02; done
rd=$(jq -r .round_dir "$1")
echo '{"design":"doubtful","why":"fixture hold"}' > "$rd/plan.json"
printf '%s\n' 'Planning' 'Cost: 0'
''')
        second_forge = self.root / ".worktrees/scratch/example-repo-7/profiles/second" / HEAD / "forge/threads.json"
        def await_file(path):
            deadline = time.monotonic() + 5
            while not path.exists() and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertTrue(path.exists(), path)

        with ThreadPoolExecutor(max_workers=2) as workers:
            first = workers.submit(self.launch, "--profile", "first", "lean", configured=True)
            try:
                await_file(self.root / "planning.started")
                second = workers.submit(self.launch, "--profile", "second", "lean", configured=True)
                await_file(second_forge)
                self.assertFalse((self.root / "setup.argv").exists())
            finally:
                (self.root / "planning.release").touch()
            for pending in (first, second):
                result = pending.result(timeout=10)
                self.assertEqual(result.returncode, 5, result.stderr)
                self.assertIn("fixture hold", result.stdout)

        self.assertEqual((self.root / "planning.calls").read_text(), "call\n")
        self.assertFalse((self.root / "runner.argv").exists())
        heard = self.launch("--profile", "second", "--design-heard", "lean", configured=True)
        self.assertEqual(heard.returncode, 3, heard.stderr)
        self.assertTrue((self.root / "runner.argv").exists())

    def test_profile_dispatches_each_orchestration_phase_with_its_assignment(self):
        (self.root / "projects/repo/reviews/7-fixture/1-bbbbbbbbb/plan.json").unlink()
        models = {
            "profiles": {
                "default": {"model": "claude-configured"},
                "planning": {"model": "gpt-plan", "harness": "codex", "effort": "low"},
                "drafting": {"model": "gpt-draft", "harness": "codex"},
            },
            "tasks": {"orchestrator": {"try": ["default"]}},
            "review_profiles": {"phases": {
                "review_planner": {"try": ["planning"]},
                "review_drafter": {"try": ["drafting"], "effort": "medium"},
            }},
        }
        (self.root / "models.json").write_text(json.dumps(models))
        result_json = json.dumps({"sha": HEAD})
        self.stub("node", f"echo '{result_json}'")
        self.stub("review-orchestrator.sh", r'''
echo "$*" >> "$WORKSPACE_ROOT/phase.argv"
if [ "$7" = planning ]; then
  rd=$(jq -r .round_dir "$1")
  echo '{"design":"sound","why":"fixture"}' > "$rd/plan.json"
  printf '%s\n' 'Planning' 'Cost: 0'
else
  for arg do metric=$arg; done
  echo '{"phase":"drafting","model":"gpt-6.2-sol","effort":"high"}' > "$metric"
  echo 'draft ready'
fi
''')
        result = self.launch("--profile", "phases", "lean", configured=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        planning, drafting = self.recorded("phase")
        self.assertIn("--model gpt-plan --harness codex --phase planning --effort low", planning)
        self.assertIn("--model gpt-draft --harness codex --phase drafting --effort medium", drafting)
        self.assertIn("draft ready", result.stdout)
        self.assertIn("Model: GPT-6.2 Sol · high effort", result.stdout)

    def test_unpriced_configured_review_holds_without_dispatching(self):
        self.configure()
        run = self.launch("quick", cost="null", configured=True)
        self.assertEqual(run.returncode, 4, run.stderr)
        self.assertIn("no dollar figure", run.stderr)
        self.assertFalse((self.root / "runner.argv").exists())

    def test_custom_harness_uses_the_same_pin_for_preview_planning_workers_and_drafting(self):
        (self.root / "projects/repo/reviews/7-fixture/1-bbbbbbbbb/plan.json").unlink()
        self.stub("my-adapter", "exit 99")
        adapter = {"argv": [str(self.scripts / "my-adapter"), "--fixture"]}
        (self.root / "models.json").write_text(json.dumps({
            "profiles": {"main": {"model": "claude-fixture", "harness": "my-adapter"}},
            "tasks": {"orchestrator": {"try": ["main"]}},
            "review_profiles": {"local": {}},
            "review_harnesses": {"my-adapter": adapter},
        }))
        find_flag = lambda flags, flag: flags[flags.index(flag) + 1]
        preview = self.launch("--profile", "local", "quick", "plan", configured=True)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        preview_cfg = self.recorded("setup")
        preview_pin = json.loads((self.root / find_flag(preview_cfg, "--review-profile-file")).read_text())
        self.assertEqual(preview_pin["adapters"]["my-adapter"]["argv"], adapter["argv"])
        self.assertEqual(find_flag(preview_cfg, "--harness"), "my-adapter")
        self.assertFalse((self.root / "runner.argv").exists())

        self.stub("node", f"printf '%s\\n' \"$@\" > \"$WORKSPACE_ROOT/runner.argv\"\necho '{{\"sha\":\"{HEAD}\"}}'")
        self.stub("review-orchestrator.sh", r'''
printf '%s\n' "$*" >> "$WORKSPACE_ROOT/adapter-phases.argv"
if [ "$7" = planning ]; then
  rd=$(jq -r .round_dir "$1")
  echo '{"design":"sound","why":"fixture"}' > "$rd/plan.json"
  printf '%s\n' 'Planning' 'Cost: 0'
else
  echo 'draft complete'
fi
''')
        live = self.launch("--profile", "local", "quick", configured=True)
        self.assertEqual(live.returncode, 0, live.stderr)
        setup = self.recorded("setup")
        pin = find_flag(setup, "--review-profile-file")
        self.assertEqual(json.loads((self.root / pin).read_text()), preview_pin)
        self.assertEqual(find_flag(self.recorded("runner"), "--harness"), "my-adapter")
        phases = self.recorded("adapter-phases")
        self.assertEqual(len(phases), 2)
        for phase, output in zip(("planning", "drafting"), phases, strict=True):
            self.assertIn(f"--harness my-adapter --phase {phase}", output)
            self.assertIn(f"--profile-file {pin}", output)
        self.assertIn("draft complete", live.stdout)

    def test_missing_rates_name_the_models_and_keep_the_explicit_override(self):
        self.configure()
        env = {"FIXTURE_PROJECTION": json.dumps({
            "estimated_cost_usd": None,
            "unpriced_models": ["gpt-finder", "mistral-judge"],
        })}
        hold = self.launch("quick", configured=True, env=env)
        self.assertEqual(hold.returncode, 4, hold.stderr)
        self.assertIn("rates are missing or invalid for gpt-finder, mistral-judge", hold.stderr)
        self.assertFalse((self.root / "runner.argv").exists())
        override = self.launch("--past-ceiling", "quick", configured=True, env=env)
        self.assertEqual(override.returncode, 3, override.stderr)
        self.assertTrue((self.root / "runner.argv").exists())

    def test_malformed_projection_keeps_the_generic_hold(self):
        hold = self.launch("quick", env={"FIXTURE_PROJECTION": "{"})
        self.assertEqual(hold.returncode, 4, hold.stderr)
        self.assertIn("no dollar figure, so the $50 ceiling cannot hold it", hold.stderr)
        self.assertFalse((self.root / "runner.argv").exists())
