"""post-review.sh: the verdict's reason stands in for an empty Body as a sentence."""
import hashlib, os, pathlib, stat, subprocess, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
FAKE_GH = """#!/usr/bin/env bash
# Answers the reads a dry run makes; every write is printed by the script itself.
case "$*" in
  "api user --jq .login") echo me ;;
  "api repos/o/r/pulls/1 --jq "*) echo "open false author ${GH_PR_HEAD:-abc1234}" ;;
  "api --paginate repos/o/r/pulls/1/reviews --jq "*) [ -z "$GH_PENDING" ] || printf '7\\tR7\\tPENDING\\thttps://x/7\\n' ;;
  "api repos/o/r/pulls/1/reviews/7 --jq .body") ;;
  "api --paginate repos/o/r/pulls/1/reviews/7/comments --jq "*) printf '%s\\n' "$GH_PENDING" ;;
  "pr diff 1 -R o/r") printf 'diff --git a/a.go b/a.go\\n+++ b/a.go\\n@@ -0,0 +1,1 @@\\n+x\\n' ;;
  "api --paginate repos/o/r/pulls/1/comments?per_page=100 --jq "*) ;;
  "api repos/o/r/commits/abc1234 --jq .sha") echo abc1234ffffffffffffffffffffffffffffffff ;;
  "api repos/o/r --jq .private") echo "${GH_PRIVATE:-true}" ;;
  *) exit 9 ;;
esac
"""

def body_of(verdict):
    d = pathlib.Path(tempfile.mkdtemp())
    (d / 'bin').mkdir()
    gh = d / 'bin' / 'gh'
    gh.write_text(FAKE_GH); gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    rnd = d / '1-abc1234'; rnd.mkdir()
    draft = rnd / 'comment_m.md'
    draft.write_text(f"# PR [#1](https://github.com/o/r/pull/1): t\nEvent: REQUEST_CHANGES\nVerdict: {verdict}\n\n"
                     "## a.go:1 [gh](https://x) · Warning\nThe line is wrong.\n")
    env = dict(os.environ, PATH=f"{d / 'bin'}:{os.environ['PATH']}")
    out = subprocess.run([str(ROOT / 'scripts' / 'post-review.sh'), str(draft), '--dry-run'],
                         capture_output=True, text=True, env=env)
    lines = out.stdout.splitlines()
    assert out.returncode == 0, out.stderr
    return lines[lines.index('Body:') + 1]

def dry_run(sections):
    d = pathlib.Path(tempfile.mkdtemp())
    (d / 'bin').mkdir()
    gh = d / 'bin' / 'gh'
    gh.write_text(FAKE_GH); gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    rnd = d / '1-abc1234'; rnd.mkdir()
    draft = rnd / 'comment_m.md'
    draft.write_text("# PR [#1](https://github.com/o/r/pull/1): t\nEvent: COMMENT\nVerdict: COMMENT. one point\n\n"
                     "## a.go:1 [gh](https://x) · Warning\nThe line is wrong.\n\n" + sections)
    env = dict(os.environ, PATH=f"{d / 'bin'}:{os.environ['PATH']}")
    return subprocess.run([str(ROOT / 'scripts' / 'post-review.sh'), str(draft), '--dry-run'],
                          capture_output=True, text=True, env=env)

class VerdictReason(unittest.TestCase):
    def test_a_full_stop_after_the_band_is_stripped(self):
        self.assertEqual(body_of('REQUEST CHANGES. the guard is missing'), '  | The guard is missing')
    def test_a_colon_after_the_band_is_stripped(self):
        self.assertEqual(body_of('REQUEST CHANGES: the guard is missing'), '  | The guard is missing')

class SkippedOutsideTheDiff(unittest.TestCase):
    """A skipped finding off the diff takes its own SKIP section, the shape review-comment.md names."""
    def test_a_skip_section_off_the_diff_passes(self):
        out = dry_run("## SKIP b.go:40 [gh](https://x) · Suggestion\nThe caller repeats it.\n\nNot posted: no action.\n\n"
                      "## SKIP a.go:99 [gh](https://x) · Nit\nOff the hunk.\n\nNot posted: cosmetic.\n")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn('Skipped: 2 section(s)', out.stderr + out.stdout)
    def test_a_skip_bullet_in_the_body_is_refused(self):
        out = dry_run("## Body\n- SKIP Suggestion: b.go:40, the caller repeats it.\n")
        self.assertEqual(out.returncode, 1)
        self.assertIn("a Body bullet opens on SKIP", out.stderr)

def marker(models_json, *flags, ok=True, writer=None, header="claude-opus-5-5, standard review", runs=""):
    d = pathlib.Path(tempfile.mkdtemp())
    (d / 'bin').mkdir()
    gh = d / 'bin' / 'gh'
    gh.write_text(FAKE_GH); gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    rnd = d / '1-abc1234'; rnd.mkdir()
    draft = rnd / 'comment_m.md'
    draft.write_text("# PR [#1](https://github.com/o/r/pull/1): t\nEvent: COMMENT\nVerdict: COMMENT. one point\n"
                     f"Model: {header}\nCommit: abc1234\n\n{runs}"
                     "## a.go:1 [gh](https://x) · Warning\nThe line is wrong.\n")
    if models_json is not None: (rnd / 'models.json').write_text(models_json)
    if writer is not None: (rnd / 'draft.metrics.json').write_text(writer)
    # The marker links the skills repository the workspace's workspace.json names.
    (d / 'workspace.json').write_text('{"skills_repo": "o/skills"}')
    env = dict(os.environ, PATH=f"{d / 'bin'}:{os.environ['PATH']}", WORKSPACE_ROOT=str(d))
    out = subprocess.run([str(ROOT / 'scripts' / 'post-review.sh'), str(draft), '--as-ai', '--dry-run', *flags],
                         capture_output=True, text=True, env=env)
    if not ok: return out
    assert out.returncode == 0, out.stderr
    lines = out.stdout.splitlines()
    return lines[lines.index('Body:') + 1]

class MarkerModels(unittest.TestCase):
    def test_a_legacy_preset_does_not_imply_effort(self):
        self.assertIn('> AI review, claude-opus-5-5, reviewed at ', marker(None))

    def test_the_draft_writer_record_wins_over_workers_and_header(self):
        line = marker('{"finder":{"model":"mistral-large-4-0","harness":"vibe"}}',
                      writer='{"model":"gpt-6.2-sol","harness":"codex","effort":"medium",'
                             '"effective_effort":"high","phase":"drafting"}')
        self.assertIn('> AI review, GPT-6.2 Sol · high effort, reviewed at ', line)

    def test_a_manual_draft_uses_its_recorded_model_and_effort(self):
        line = marker('{"finder":{"model":"mistral-large-4-0","harness":"vibe"}}',
                      header='GPT-6.2 Sol · high effort')
        self.assertIn('> AI review, GPT-6.2 Sol · high effort, reviewed at ', line)

    def test_an_unrecorded_effort_keeps_the_full_model_name(self):
        self.assertIn('> AI review, GPT-6.2 Sol, reviewed at ', marker(None, header='GPT-6.2 Sol'))

    def test_the_finders_and_judges_fold_under_the_marker_with_local_links_dropped(self):
        runs = ("### Finders and judges\n\n**Round 1, at abc1234**\n\n| # | Judge | Result |\n| --- | --- | --- |\n"
                "| 1 | Opus 5.5 | [1 confirmed](verdicts/j.json) |\n\n")
        out = marker(None, runs=runs, ok=False).stdout
        self.assertIn('> <details><summary>AI review, claude-opus-5-5, reviewed at <a href="https://github.com/o/r/pull/1/commits/', out)
        self.assertIn('<a href="https://github.com/o/skills">skills</a>', out)
        self.assertIn('</summary>\n  | >\n  | > **Round 1, at abc1234**\n', out)
        self.assertIn('  | > | 1 | Opus 5.5 | 1 confirmed |\n  | >\n  | > </details>\n', out)
        self.assertNotIn('verdicts/j.json', out)
        self.assertNotIn('linked repo o/skills"', out)

    def test_the_fold_leaves_fences_code_spans_images_parenthesised_urls_and_header_comments_out(self):
        fold = ROOT / 'scripts' / 'marker-fold.py'
        d = pathlib.Path(tempfile.mkdtemp()) / 'comment_m.md'
        d.write_text("# t\n```\n### Finders\n```\n### Finders and judges\n\n"
                     "| 1 | `[c](d)` ![i](p.png) [x](g(1).json) [w](https://w/Foo_(bar)) |\n\n"
                     "<!-- disclosure-heard: a.go:3 -->\n## a.go:1\n")
        out = subprocess.run(['python3', '-I', str(fold), str(d), '9', '> AI review, [wiki](https://w/A_(b)) · Status: X'],
                             capture_output=True, text=True, check=True).stdout
        self.assertEqual(out, '> <details><summary>AI review, <a href="https://w/A_(b)">wiki</a> · Status: X</summary>\n>\n'
                              '> | 1 | `[c](d)` ![i](p.png) x [w](https://w/Foo_(bar)) |\n>\n> </details>\n')

    def test_missing_attribution_holds_the_marker(self):
        out = marker(None, header='Codex, heavy review', ok=False)
        self.assertEqual(out.returncode, 1)
        self.assertIn('no recorded model for the review byline', out.stderr)

    def test_legacy_worker_records_keep_actual_effort_without_the_harness(self):
        line = marker('{"find:1":{"model":"mistral-large-4-0","harness":"vibe","variant":"low"},'
                      '"find:2":{"model":"mistral-large-4-0","harness":"vibe","variant":"low"},'
                      '"judge:1":{"model":"gpt-6.2-sol","harness":"codex","effective_effort":"high"},'
                      '"judge:2":{"model":"discard","status":"failed"}}')
        self.assertIn('> AI review, mistral-large-4-0 · low effort + GPT-6.2 Sol · high effort, reviewed at ', line)

    def test_a_models_json_of_another_shape_holds_the_post(self):
        out = marker('[]', ok=False)
        self.assertEqual(out.returncode, 1)
        self.assertIn('models.json is not a JSON object', out.stderr)

    def test_no_model_skips_telemetry_and_hides_the_byline(self):
        self.assertIn('> AI review, reviewed at ', marker('{bad', '--no-model', writer='{bad'))


FAKE_GH_POST = """#!/usr/bin/env bash
# A real post: the review comes back as id 5, and its comments list three on a.go:1, the first an
# older one the user had left in the review before the draft's two.
case "$*" in
  "api user --jq .login") echo me ;;
  "api repos/o/r/pulls/1 --jq "*) echo "open false author abc1234" ;;
  "api --paginate repos/o/r/pulls/1/reviews --jq "*) ;;
  "pr diff 1 -R o/r") printf 'diff --git a/a.go b/a.go\\n+++ b/a.go\\n@@ -0,0 +1,1 @@\\n+x\\n' ;;
  *"pull_request_review_id==5"*) printf 'a.go\\t0\\t1\\thttps://x/old\\na.go\\t0\\t1\\thttps://x/r1\\na.go\\t0\\t1\\thttps://x/r2\\n' ;;
  "api --paginate repos/o/r/pulls/1/comments?per_page=100 --jq "*) ;;
  "api -X POST repos/o/r/pulls/1/reviews --input "*) echo '{"id": 5, "html_url": "https://x/review-5"}' ;;
  "api -X PUT repos/o/r/pulls/1/reviews/5 -f body=") ;;
  "api repos/o/r --jq .private") echo true ;;
  *) exit 9 ;;
esac
"""

class SameLinePosted(unittest.TestCase):
    """Two sections on one line each get the link of their own posted comment."""
    def test_each_section_takes_its_own_comment(self):
        d = pathlib.Path(tempfile.mkdtemp())
        (d / 'bin').mkdir()
        gh = d / 'bin' / 'gh'
        gh.write_text(FAKE_GH_POST); gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
        rnd = d / '1-abc1234'; rnd.mkdir()
        draft = rnd / 'comment_m.md'
        draft.write_text("# PR [#1](https://github.com/o/r/pull/1): t\nEvent: COMMENT\nVerdict: COMMENT. two points\n\n"
                         "## a.go:1 [gh](https://x) · Nit\nThe first problem.\n\n"
                         "## a.go:1 [gh](https://x) · Suggestion\nThe second problem.\n")
        env = dict(os.environ, PATH=f"{d / 'bin'}:{os.environ['PATH']}")
        out = subprocess.run([str(ROOT / 'scripts' / 'post-review.sh'), str(draft)], capture_output=True, text=True, env=env)
        self.assertEqual(out.returncode, 0, out.stderr)
        text = draft.read_text()
        self.assertIn('· Nit [posted](https://x/r1)', text)
        self.assertIn('· Suggestion [posted](https://x/r2)', text)

def bare(sections, claims=None, args=(), crit=None, **env_extra):
    """A dry run of a draft holding only `sections`, a claims.md beside it when given, a critical pass's when `crit`."""
    d = pathlib.Path(tempfile.mkdtemp())
    (d / 'bin').mkdir()
    gh = d / 'bin' / 'gh'
    gh.write_text(FAKE_GH); gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    rnd = d / '1-abc1234'; rnd.mkdir()
    draft = rnd / 'comment_m.md'
    draft.write_text("# PR [#1](https://github.com/o/r/pull/1): t\nEvent: COMMENT\nVerdict: COMMENT. a point\n\n" + sections)
    if claims is not None: (rnd / 'claims.md').write_text(claims)
    if crit is not None: (rnd / 'critical-1').mkdir(); (rnd / 'critical-1' / 'claims.md').write_text(crit)
    env = dict(os.environ, PATH=f"{d / 'bin'}:{os.environ['PATH']}", **env_extra)
    return subprocess.run([str(ROOT / 'scripts' / 'post-review.sh'), str(draft), '--dry-run', *args],
                          capture_output=True, text=True, env=env)

class CarryForward(unittest.TestCase):
    """A Body carrying earlier rounds forward names what it carries, inline or as a Related: bullet."""
    def test_a_carry_forward_over_nothing_is_refused(self):
        out = bare("## Body\n\nEarlier review rounds confirmed these.\n")
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn('no inline section and no Related: bullet', out.stderr)
        self.assertNotIn('DRY RUN', out.stderr)
    def test_a_carry_forward_with_a_related_bullet_posts(self):
        out = bare("## Body\n\nEarlier review rounds confirmed these.\n\n- Related: `b.go:4` drops the error.\n")
        self.assertEqual(out.returncode, 0, out.stderr)
        out = bare("## Body\n\nEarlier review rounds confirmed these.\n\n- Related (follow-up) critical: `b.go:4` drops the error.\n")
        self.assertEqual(out.returncode, 0, out.stderr)
    def test_a_carry_forward_beside_an_inline_section_posts(self):
        out = bare("## Body\n\nEarlier review rounds confirmed these.\n\n## a.go:1 [gh](https://x) · Warning\nThe line is wrong.\n")
        self.assertEqual(out.returncode, 0, out.stderr)

class WhatGoesOut(unittest.TestCase):
    """Before submitting, a dry run included, the run names what goes out beyond the draft's own comments."""
    def test_a_pending_review_s_comments_are_named(self):
        pending = '{"path": "b.go", "line": null, "diff_hunk": "@@ -10,3 +12,4 @@\\n ctx\\n-old\\n+new\\n+more", "body": "An older note."}'
        out = bare("## a.go:1 [gh](https://x) · Warning\nThe line is wrong.\n", GH_PENDING=pending)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn('Pending comment 1: b.go:14\n  | An older note.\n', out.stdout)
        self.assertNotIn('No inline comment goes out', out.stdout)
    def test_a_removed_line_and_a_no_newline_marker_count_right(self):
        removed = '{"path": "c.go", "line": null, "diff_hunk": "@@ -10,3 +12,2 @@\\n ctx\\n-old", "body": "Gone."}'
        marker = '{"path": "d.go", "line": null, "diff_hunk": "@@ -1,2 +1,3 @@\\n x\\n-y\\n\\\\ No newline at end of file\\n+y\\n+z", "body": "Last."}'
        out = bare("## a.go:1 [gh](https://x) · Warning\nThe line is wrong.\n", GH_PENDING=removed + "\n" + marker)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn('Pending comment 1: c.go:11 (base)\n', out.stdout)
        self.assertIn('Pending comment 2: d.go:3\n', out.stdout)
    def test_a_draft_whose_every_section_is_skip_says_no_comment_goes_out(self):
        out = bare("## Body\n\nOne point.\n\n## SKIP a.go:1 [gh](https://x) · Nit\nCosmetic.\n\nNot posted: cosmetic.\n")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn('No inline comment goes out from the draft', out.stdout)

class WeakClaims(unittest.TestCase):
    """A finding claims.md leaves REFUTED posts nowhere, and one it leaves PLAUSIBLE posts inline only under a fold naming PLAUSIBLE."""
    CLAIMS = "### 1 · Warning · CONFIRMED · `a.go:1`\n\n### 2 · Nit · PLAUSIBLE · `a.go:40`\n\n### 3 · Warning · PLAUSIBLE · `b.go:10`\n"
    INLINE = "## a.go:1 [gh](https://x) · Warning\nThe line is wrong.\n"
    @staticmethod
    def folded(summary):
        return f"## a.go:1 [gh](https://x) · Warning\n> <details><summary>{summary}</summary>\n>\n> - Opus 5.5: read it; not run.\n>\n> </details>\n\nThe line is wrong.\n"
    def test_an_inline_anchor_a_line_off_its_plausible_row_with_no_fold_is_refused(self):
        out = bare(self.INLINE, "### 2 · Warning · PLAUSIBLE · `a.go:2`\n")
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn('## a.go:1 is PLAUSIBLE at a.go:2, and its header fold carries no PLAUSIBLE:', out.stderr)
    def test_an_inline_plausible_finding_posts_only_under_a_fold_carrying_plausible(self):
        claims = "### 2 · Warning · PLAUSIBLE · `a.go:1`\n"
        for summary, code in (('Warning · PLAUSIBLE: Opus 5.5', 0), ('Warning · CONFIRMED: Opus 5.5', 1),
                              ('Warning · CONFIRMED: Opus 5.5 · PLAUSIBLE: Mistral Large 4', 0),
                              ('Warning · IMPLAUSIBLE: Opus 5.5', 1)):
            out = bare(self.folded(summary), claims)
            self.assertEqual(out.returncode, code, summary + out.stderr)
    def test_a_plausible_fold_counts_only_as_the_sections_first_line_outside_a_fence(self):
        claims = "### 2 · Warning · PLAUSIBLE · `a.go:1`\n"
        summary = "> <details><summary>Warning · PLAUSIBLE: Opus 5.5</summary>\n>\n> </details>\n"
        for section in (f"## a.go:1 [gh](https://x) · Warning\nThe line is wrong.\n\n{summary}",
                        f"## a.go:1 [gh](https://x) · Warning\n```\n{summary}```\nThe line is wrong.\n"):
            out = bare(section, claims)
            self.assertEqual(out.returncode, 1, section + out.stdout)
    def test_a_plausible_row_never_clears_an_equally_near_refuted_or_unverified_one(self):
        for state in ('REFUTED', 'UNVERIFIED'):
            claims = f"### 2 · Warning · PLAUSIBLE · `a.go:1`\n\n### 3 · Warning · {state} · `a.go:1`\n"
            out = bare(self.folded('Warning · PLAUSIBLE: Opus 5.5'), claims)
            self.assertEqual(out.returncode, 1, state + out.stdout)
            body = bare("## Body\n\nOne point.\n\n- `a.go:40` re-reads the slice.\n\n" + self.INLINE,
                        self.CLAIMS + f"### 4 · Nit · {state} · `a.go:40`\n")
            self.assertEqual(body.returncode, 1, state + body.stdout)
    def test_an_unverified_finding_posts_nowhere(self):
        out = bare(self.folded('Warning · PLAUSIBLE: Opus 5.5'), "### 2 · Warning · UNVERIFIED · `a.go:1`\n")
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn('## a.go:1 is UNVERIFIED at a.go:1', out.stderr)
    def test_a_refuted_finding_under_a_plausible_fold_is_refused(self):
        out = bare(self.folded('Warning · PLAUSIBLE: Opus 5.5'), "### 2 · Warning · REFUTED · `a.go:1`\n")
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn('## a.go:1 is REFUTED at a.go:1', out.stderr)
    def test_a_plausible_section_band_selects_posts_under_its_fold(self):
        sections = self.folded('Warning · PLAUSIBLE: Opus 5.5') + "\n## a.go:40 [gh](https://x) · Nit\nMaybe.\n"
        out = bare(sections, "### 2 · Warning · PLAUSIBLE · `a.go:1`\n\n### 3 · Nit · PLAUSIBLE · `a.go:40`\n", ('--band', 'Warning'))
        self.assertEqual(out.returncode, 0, out.stderr)
    def test_a_band_leaving_nit_out_holds_back_the_nits_fold(self):
        body = "## Body\n\nOne point.\n\n<details><summary>Nits (1)</summary>\n\n- `a.go:9` names it oddly.\n\n</details>\n\n"
        sections = body + "## a.go:1 [gh](https://x) · Warning\nThe line is wrong.\n"
        held, kept = bare(sections, args=('--band', 'Warning')), bare(sections, args=('--band', 'Warning,Nit'))
        self.assertEqual((held.returncode, kept.returncode), (0, 0), held.stderr + kept.stderr)
        self.assertNotIn('Nits (1)', held.stdout + held.stderr)
        self.assertIn('Nits (1)', kept.stdout + kept.stderr)
    def test_a_plausible_finding_named_in_the_body_posts(self):
        out = bare("## Body\n\nOne point.\n\n- `a.go:40` re-reads the slice; a run with an empty slice would settle it.\n\n" + self.INLINE, self.CLAIMS)
        self.assertEqual(out.returncode, 0, out.stderr)
    def test_a_body_blob_link_a_line_off_its_refuted_row_is_refused(self):
        out = bare("## Body\n\nOne point.\n\n- [the copy](https://github.com/o/r/blob/abc1234/sub/b.go#L11) leaks.\n\n" + self.INLINE,
                   self.CLAIMS.replace('PLAUSIBLE · `b.go:10`', 'REFUTED · `sub/b.go:10`'))
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn('REFUTED at sub/b.go:10', out.stderr)
    def test_a_confirmed_row_nearer_than_a_plausible_one_posts(self):
        out = bare("## Body\n\nOne point.\n\n- `a.go:2` is the caller.\n\n" + self.INLINE, self.CLAIMS + "### 4 · Nit · PLAUSIBLE · `a.go:4`\n")
        self.assertEqual(out.returncode, 0, out.stderr)
    def test_a_plausible_finding_under_skip_posts(self):
        out = bare(self.INLINE + "\n## SKIP a.go:40 [gh](https://x) · Nit\nUnverified.\n\nNot posted: plausible only.\n", self.CLAIMS)
        self.assertEqual(out.returncode, 0, out.stderr)
    def test_a_plausible_critical_is_listed_as_skip_and_never_selected(self):
        skipped = "## SKIP a.go:40 [gh](https://x) · Critical\nPending check.\n\nNot posted: plausible only.\n"
        sections = self.INLINE.replace("· Warning", "· Critical") + "\n" + skipped
        claims = self.CLAIMS.replace("· Nit · PLAUSIBLE", "· Critical · PLAUSIBLE")

        listed = bare(sections, claims, ("--list",))
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertRegex(listed.stdout, r"SKIP\s+a\.go:40")
        self.assertIn("skipped Critical or Warning:", listed.stderr)
        self.assertNotIn("finding that blocks", listed.stderr)

        selected = bare(sections, claims, ("--band", "Critical"))
        self.assertEqual(selected.returncode, 0, selected.stderr)
        self.assertIn("The line is wrong.", selected.stdout)
        self.assertNotIn("Pending check.", selected.stdout)

    def test_a_refactor_is_listed_by_its_band_and_its_first_sentence_under_the_fold(self):
        fold = "> <details><summary>Refactor · CONFIRMED: Opus 5.5</summary>\n>\n> - Opus 5.5: same output.\n>\n> </details>\n\n"
        sections = self.INLINE + f"\n## a.go:40 [gh](https://x) · Refactor\n{fold}The loop fits in one call.\n"
        sections += f"\n## SKIP a.go:50 [gh](https://x) · Nit\n{fold}Already raised: https://github.com/o/r/pull/1#discussion_r99\n"
        listed = bare(sections, self.CLAIMS, ("--list",))
        self.assertRegex(listed.stdout, r"Refactor\s+a\.go:40\s+The loop fits in one call\.")
        self.assertRegex(listed.stdout, r"SKIP\s+a\.go:50\s+Already raised: https://github\.com/o/r/pull/1#discussion_r99")

    def test_a_section_only_or_band_holds_back_is_not_checked(self):
        sections = self.INLINE + "\n## a.go:40 [gh](https://x) · Nit\nMaybe.\n"
        for args in (('--only', 'a.go:1'), ('--band', 'Warning')):
            self.assertEqual(bare(sections, self.CLAIMS, args).returncode, 0, args)
        self.assertEqual(bare(sections, self.CLAIMS).returncode, 1)
    def test_a_critical_pass_row_counts_as_the_rounds_own(self):
        crit = "### 1 · Warning · CONFIRMED · `a.go:1`\n"
        out = bare(self.INLINE, "### 2 · Warning · REFUTED · `a.go:2`\n", crit=crit)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(bare(self.INLINE, "### 2 · Warning · REFUTED · `a.go:2`\n").returncode, 1)
    def test_a_bare_file_name_two_paths_share_is_left_alone(self):
        claims = self.CLAIMS + "### 5 · Warning · CONFIRMED · `x/a.go:100`\n\n### 6 · Nit · PLAUSIBLE · `y/a.go:101`\n"
        out = bare("## Body\n\nOne point.\n\n- In `a.go:101` the walk skips tags.\n\n" + self.INLINE, claims)
        self.assertEqual(out.returncode, 0, out.stderr)
    def test_a_row_with_no_band_still_gates(self):
        out = bare(self.INLINE, "### 2 ·  · PLAUSIBLE · `a.go:1`\n")
        self.assertEqual(out.returncode, 1, out.stdout)
    def test_a_related_bullet_posts_only_where_disclosure_in_review_lists_the_repository(self):
        claims = self.CLAIMS.replace('PLAUSIBLE · `a.go:40`', 'REFUTED · `a.go:40`')
        draft = "## Body\n\nOne point.\n\n- Related: at the merge base `a.go:40` signs twice.\n\n" + self.INLINE
        for ws, code in (('{"disclosure_in_review": ["o/r"]}', 0), ('{"disclosure_in_review": ["o/other"]}', 1)):
            d = pathlib.Path(tempfile.mkdtemp()); (d / 'workspace.json').write_text(ws)
            out = bare(draft, claims, WORKSPACE_ROOT=str(d))
            self.assertEqual(out.returncode, code, ws + out.stderr)

class PublicScrub(unittest.TestCase):
    """Text bound for a public repository carrying a private name sends nothing and names the word."""
    def names(self):
        f = pathlib.Path(tempfile.mkdtemp()) / 'workspace.json'
        f.write_text('{"private_names": ["hushproject"]}')
        return str(f)
    def test_a_private_name_to_a_public_repo_is_refused(self):
        out = bare("## a.go:1 [gh](https://x) · Warning\nAs HushProject does it.\n", GH_PRIVATE='false', SCRUB_NAMES=self.names())
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn('private name HushProject', out.stderr)
        self.assertNotIn('DRY RUN', out.stderr)
    def test_the_same_text_to_a_private_repo_goes(self):
        out = bare("## a.go:1 [gh](https://x) · Warning\nAs HushProject does it.\n", GH_PRIVATE='true', SCRUB_NAMES=self.names())
        self.assertEqual(out.returncode, 0, out.stderr)

def locked(sections, header='', rnd='1-abc1234', files=None, args=(), links=None, workspace=None, pr_head='abc1234'):
    """A dry run of a draft in round directory `rnd`, `header` above its first section, `files` beside it, and
    `links`, each path a symlink to its target; `workspace`, a workspace.json's text, sets WORKSPACE_ROOT."""
    d = pathlib.Path(tempfile.mkdtemp())
    (d / 'bin').mkdir()
    gh = d / 'bin' / 'gh'
    gh.write_text(FAKE_GH); gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    rd = d / rnd; rd.mkdir()
    for rel, text in (files or {}).items():
        (rd / rel).parent.mkdir(parents=True, exist_ok=True); (rd / rel).write_text(text)
    for rel, target in (links or {}).items():
        (rd / rel).parent.mkdir(parents=True, exist_ok=True); (rd / rel).symlink_to(target)
    draft = rd / 'comment_m.md'
    draft.write_text("# PR [#1](https://github.com/o/r/pull/1): t\nEvent: COMMENT\nVerdict: COMMENT. a point\n"
                     + header + "\n" + sections)
    env = dict(os.environ, PATH=f"{d / 'bin'}:{os.environ['PATH']}")
    if workspace is not None:
        (d / 'ws').mkdir(); (d / 'ws' / 'workspace.json').write_text(workspace); env['WORKSPACE_ROOT'] = str(d / 'ws')
    env["GH_PR_HEAD"] = pr_head
    return subprocess.run([str(ROOT / 'scripts' / 'post-review.sh'), str(draft), '--dry-run',
                           *[str(rd / a) if a.endswith('.json') else a for a in args]],
                          capture_output=True, text=True, env=env)

INLINE = "## a.go:1 [gh](https://x) · Warning\nThe line is wrong.\n"

class Disclosure(unittest.TestCase):
    """A round whose record flags a disclosure posts nothing, a critical pass's record included."""
    def test_a_candidate_flagged_as_a_disclosure_is_refused(self):
        out = locked(INLINE, files={'candidates/finder-1.json': '{"candidates": [{"file": "a.go", "disclosure": true}]}'})
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertRegex(out.stderr, r"^refused, .*candidates/finder-1.json carries \"disclosure\": true")
        self.assertNotIn('DRY RUN', out.stderr)
    def test_a_verdict_in_a_critical_pass_is_refused(self):
        out = locked(INLINE, files={'critical-1/verdicts/judge.json': '[{"index": 1, "disclosure": true}]'})
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn('critical-1/verdicts/judge.json carries "disclosure": true', out.stderr)
    def test_a_record_that_does_not_parse_is_refused(self):
        out = locked(INLINE, files={'verdicts/judge.json': '[{"index": 1,'})
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn('does not parse', out.stderr)
    def test_a_record_with_no_disclosure_posts(self):
        out = locked(INLINE, files={'verdicts/judge.json': '[{"index": 1, "disclosure": false}]',
                                    'candidates/f.json': '{"candidates": [{"summary": "disclosure: true in prose"}]}'})
        self.assertEqual(out.returncode, 0, out.stderr)
    def test_a_repository_listed_under_disclosure_in_review_posts_it(self):
        files = {'candidates/f.json': '{"candidates": [{"file": "a.go", "disclosure": true}]}',
                 'disclosure.json': '{"disclosures": [{"file": "a.go", "line": 1, "by": "judge"}]}'}
        out = locked(INLINE, files=files, workspace='{"disclosure_in_review": ["o/r"]}')
        self.assertEqual(out.returncode, 0, out.stderr)
        for ws in ('{"disclosure_in_review": ["o/other"]}', '{"disclosure_in_review": "o/r"}', '{'):
            self.assertEqual(locked(INLINE, files=files, workspace=ws).returncode, 1, ws)
        out = locked(INLINE, files={'verdicts/judge.json': '[{"index": 1,'}, workspace='{"disclosure_in_review": ["o/r"]}')
        self.assertIn('does not parse', out.stderr)

class DisclosureHeard(unittest.TestCase):
    """--disclosure-heard posts a round whose flagged findings went to the user, unless what it sends names one."""
    FLAG = {'candidates/f.json': '{"candidates": [{"file": "b/c.go", "line": 9, "disclosure": true}]}',
            'disclosure.json': '{"disclosures": [{"file": "b/c.go", "line": 9, "by": "judge"}]}'}
    def heard(self, body=None, draft=None, files=None, args=(), **kw):
        """A dry run with the flag: `body` as the Body's text above the one inline comment, or `draft` whole."""
        draft = draft if draft is not None else ("## Body\n\n" + body + "\n\n" if body else "") + INLINE
        return locked(draft, files=self.FLAG if files is None else files, args=('--disclosure-heard', *args), **kw)
    def test_a_draft_naming_none_of_them_posts(self):
        out = self.heard()
        self.assertEqual(out.returncode, 0, out.stderr)
    def test_without_the_flag_it_is_still_refused_and_not_told_the_flag(self):
        out = locked(INLINE, files=self.FLAG)
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn("the round's record holds a disclosure", out.stderr)
        self.assertNotIn('--disclosure-heard', out.stderr)
    def test_the_flag_changes_nothing_where_nothing_is_flagged_or_the_repository_takes_disclosures(self):
        self.assertEqual(self.heard(files={'candidates/f.json': '{"candidates": []}'}).returncode, 0)
        out = self.heard(draft=INLINE + "The same check is missing at b/c.go:9.\n",
                         workspace='{"disclosure_in_review": ["o/r"]}')
        self.assertEqual(out.returncode, 0, out.stderr)
    def test_a_record_that_does_not_parse_or_a_flag_with_no_file_and_line_is_refused(self):
        for files, why in (({'verdicts/judge.json': '[{"index": 1,'}, 'does not parse'),
                           ({'verdicts/judge.json': '[{"index": 1, "disclosure": true}]'}, 'no file and line')):
            out = self.heard(files=files)
            self.assertEqual(out.returncode, 1, out.stdout)
            self.assertIn(why, out.stderr)
    def test_each_way_of_sending_the_line_is_refused(self):
        digest = hashlib.sha256(b'b/c.go').hexdigest()
        cases = ("- [here](https://github.com/o/r/blob/abc1234/b/c.go?plain=1#L9)",
                 f"- [here](https://github.com/o/r/pull/1/files#diff-{digest}R11)",
                 "- the check at `c.go:9` is missing",
                 "- see [here](https://github.com/o/r/blob/main/b/c.go#L12)",
                 "- see https://github.com/o/r/blob/abc1234/b/c.go#L5C1-L20C3",
                 "```\n## SKIP x\n```\n- see https://github.com/o/r/blob/abc1234/b/c.go#L9")
        for body in cases:
            out = self.heard(body)
            self.assertEqual(out.returncode, 1, body)
            self.assertIn('this run sends b/c.go:9', out.stderr)
            self.assertNotIn('--disclosure-heard', out.stderr)
        out = self.heard(draft=INLINE + "The same check is missing at b/c.go:9.\n")
        self.assertEqual(out.returncode, 1, out.stdout)
        files = {'candidates/f.json': '{"candidates": [{"file": "Makefile", "line": 9, "disclosure": true}]}'}
        self.assertEqual(self.heard("- the rule at `Makefile:9` is wrong", files=files).returncode, 1)
    def test_an_inline_anchor_near_or_at_the_flagged_line_is_refused(self):
        for f, n in (('a.go', 1), ('a.go', 3), ('./a.go', 1)):
            files = {'candidates/f.json': f'{{"candidates": [{{"file": "{f}", "line": {n}, "disclosure": true}}]}}'}
            out = self.heard(files=files)
            self.assertEqual(out.returncode, 1, f)
            self.assertIn(f'this run sends {f}:{n}', out.stderr)
    def test_a_line_four_off_another_file_or_a_skip_section_posts(self):
        for body in ("- see https://github.com/o/r/blob/abc1234/b/c.go#L13", "- the check at `ab/c.go:9`"):
            out = self.heard(body)
            self.assertEqual(out.returncode, 0, body + out.stderr)
        out = self.heard(draft=INLINE + "\n## SKIP b/c.go:9 [gh](https://x) · Warning\nHeld.\n")
        self.assertEqual(out.returncode, 0, out.stderr)
    def test_an_acknowledged_line_clears_a_near_finding_never_the_line_itself(self):
        ack, near = "<!-- disclosure-heard: b/c.go:9 -->\n", "- see https://github.com/o/r/blob/abc1234/b/c.go#L11"
        self.assertEqual(self.heard(near).returncode, 1)
        out = self.heard(near, header=ack)
        self.assertEqual(out.returncode, 0, out.stderr)
        for body, header in (("- see https://github.com/o/r/blob/abc1234/b/c.go#L8C1-L10C3", ack),
                             (near, "<!-- disclosure-heard: b/c.go:30 -->\n"),
                             (near, "<!-- disclosure-heard: c.go:9 -->\n"),
                             ("<!-- disclosure-heard: b/c.go:9 -->\n" + near, '')):
            self.assertEqual(self.heard(body, header=header).returncode, 1, body + header)
    def test_only_what_the_run_sends_is_checked(self):
        held = INLINE + "\n## b/c.go:9 [gh](https://x) · Warning\nHeld back, at b/c.go:9.\n"
        out = self.heard(draft=held, args=('--only', 'a.go:1'))
        self.assertEqual(out.returncode, 0, out.stderr)
        link = ('--link', 'x=https://github.com/o/r/blob/abc1234/b/c.go#L9')
        out = self.heard(args=link)
        self.assertEqual(out.returncode, 0, out.stderr)
        for extra in (link, ('--words', 'see b/c.go:9')):
            out = self.heard(args=('--as-ai', *extra), header="Model: m high\nCommit: abc1234\n",
                             workspace='{"skills_repo": "o/skills"}')
            self.assertIn('this run sends b/c.go:9', out.stderr, extra)

class HeadCheck(unittest.TestCase):
    """A pull request whose head moved since the round read it posts nothing; the forge's head here is abc1234."""
    CANDS = {'candidates/f.json': '{"candidates": []}'}
    def test_a_head_past_the_round_directory_s_commit_is_refused(self):
        out = locked(INLINE, rnd='1-def5678')
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn('not the commit the round directory names, def5678', out.stderr)
        self.assertNotIn('DRY RUN', out.stderr)
    def test_a_head_past_args_pr_head_is_refused(self):
        out = locked(INLINE, files={'args.json': '{"pr_head": "abc1234' + '0' * 33 + '"}', **self.CANDS}, args=('--args', 'args.json'))
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn('not args.pr_head abc123400', out.stderr)
    def test_the_review_is_pinned_to_the_head_the_check_compared(self):
        out = locked(INLINE)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn('"commit_id": "abc1234"', out.stderr)
    def test_a_head_matching_args_pr_head_posts(self):
        out = locked(INLINE, files={'args.json': '{"pr_head": "abc1234"}', **self.CANDS}, args=('--args', 'args.json'))
        self.assertEqual(out.returncode, 0, out.stderr)

class ProseCheck(unittest.TestCase):
    """On a round named by --args, every row prose-check.py prints is fixed or acknowledged above the first section; a
    draft posted without one keeps the other locks alone."""
    DASH = "## a.go:1 [gh](https://x) · Warning\nThe line is wrong — badly.\n"
    ROUND = {'args.json': '{"pr_head": "abc1234"}', 'candidates/f.json': '{"candidates": []}'}
    def round(self, sections, header=''):
        return locked(sections, header=header, files=self.ROUND, args=('--args', 'args.json'))
    def test_an_unacknowledged_row_is_refused(self):
        out = self.round(self.DASH)
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn('em-dash / The line is wrong — badly.', out.stderr)
        self.assertNotIn('DRY RUN', out.stderr)
    def test_an_acknowledged_row_posts(self):
        out = self.round(self.DASH, header='<!-- prose-check: The line is wrong — badly. -->\n')
        self.assertEqual(out.returncode, 0, out.stderr)
    def test_an_acknowledgement_inside_a_section_does_not_count(self):
        out = self.round(self.DASH + '<!-- prose-check: The line is wrong — badly. -->\n')
        self.assertEqual(out.returncode, 1, out.stdout)
    def test_a_draft_posted_without_args_is_not_prose_locked(self):
        out = locked(self.DASH)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertNotIn('prose-check', out.stderr)
    def test_a_draft_posted_without_args_still_refuses_a_moved_head(self):
        out = locked(self.DASH, rnd='1-def5678')
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn('not the commit the round directory names', out.stderr)

class RoundRecord(unittest.TestCase):
    """The master's disclosure.json, a round's candidates/ record and the tests/ directory each hold a post."""
    ARGS = '{"pr_head": "abc1234"}'
    def test_a_disclosure_json_listing_one_is_refused(self):
        out = locked(INLINE, files={'disclosure.json': '{"disclosures": [{"file": "a.go", "line": 1, "by": "judge"}]}'})
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn('disclosure.json lists 1 disclosure(s)', out.stderr)
        self.assertNotIn('DRY RUN', out.stderr)
    def test_a_disclosure_json_of_another_shape_is_refused(self):
        out = locked(INLINE, files={'disclosure.json': '[]'})
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn('holds no "disclosures" list', out.stderr)
    def test_an_empty_disclosure_json_posts(self):
        out = locked(INLINE, files={'disclosure.json': '{"disclosures": []}'})
        self.assertEqual(out.returncode, 0, out.stderr)
    def test_a_round_with_no_candidates_record_is_refused(self):
        out = locked(INLINE, files={'args.json': self.ARGS}, args=('--args', 'args.json'))
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn('names a round, whose runner writes candidates/ records', out.stderr)
    def test_a_round_with_a_candidates_record_posts(self):
        out = locked(INLINE, files={'args.json': self.ARGS, 'candidates/finder-1.json': '{"candidates": []}'},
                     args=('--args', 'args.json'))
        self.assertEqual(out.returncode, 0, out.stderr)
    def test_a_symlink_under_tests_is_refused(self):
        out = locked(INLINE, files={'tests/repro.sh': 'true\n'}, links={'tests/deep/key': '/etc/hostname'})
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn('tests/ holds a symlink', out.stderr)
        self.assertIn('tests/deep/key', out.stderr)
    def test_plain_files_under_tests_post(self):
        out = locked(INLINE, files={'tests/repro.sh': 'true\n'})
        self.assertEqual(out.returncode, 0, out.stderr)

class ThinCells(unittest.TestCase):
    """A round posts only once each cell result.json leaves thin has a settled line in thin.json."""
    HEAD = "abc1234" + "f" * 33
    RESULT = '{"sha": "%s", "thin": [{"unit": "callers"}, {"unit": "tests"}]}' % HEAD

    def ledger(self, cells):
        return '{"head": "%s", "cells": %s}' % (self.HEAD, cells)

    def test_an_unsettled_cell_is_refused(self):
        out = locked(INLINE, pr_head=self.HEAD, files={'result.json': self.RESULT,
                                    'thin.json': self.ledger('[{"unit": "callers", "settled": "read a.go:3"}, {"unit": "tests"}]')})
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn('1 thin cell(s) with no settled line', out.stderr)
        self.assertNotIn('DRY RUN', out.stderr)
    def test_a_cell_settled_twice_does_not_cover_a_missing_one(self):
        out = locked(INLINE, pr_head=self.HEAD, files={'result.json': self.RESULT,
                                    'thin.json': self.ledger('[{"unit": "callers", "settled": "a.go:3"}, {"unit": "callers", "settled": "a.go:3"}]')})
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn('1 thin cell(s) with no settled line', out.stderr)
    def test_every_cell_settled_posts(self):
        out = locked(INLINE, pr_head=self.HEAD, files={'result.json': self.RESULT,
                                    'thin.json': self.ledger('[{"unit": "callers", "settled": "read a.go:3"}, {"unit": "tests", "settled": "ran it"}]')})
        self.assertEqual(out.returncode, 0, out.stderr)

    def test_a_settlement_at_another_head_cannot_clear_the_gate(self):
        head = self.HEAD
        result = '{"sha": "%s", "thin": [{"unit": "callers"}]}' % head
        for ledger_head, status in ((head, 0), ("b" * 40, 1), (None, 1)):
            with self.subTest(ledger_head=ledger_head):
                ledger = '{"cells": [{"unit": "callers", "settled": "read a.go:3"}]%s}' % (
                    ', "head": "%s"' % ledger_head if ledger_head else ""
                )
                out = locked(INLINE, pr_head=self.HEAD, files={'result.json': result, 'thin.json': ledger})
                self.assertEqual(out.returncode, status, out.stderr)
                if status:
                    self.assertIn('1 thin cell(s) with no settled line', out.stderr)
                    self.assertNotIn('DRY RUN', out.stderr)

    def test_missing_head_on_both_records_cannot_clear_the_gate(self):
        out = locked(INLINE, pr_head=self.HEAD, files={
            "result.json": '{"thin": [{"unit": "callers"}]}',
            "thin.json": '{"cells": [{"unit": "callers", "settled": "read a.go:3"}]}',
        })
        self.assertEqual(out.returncode, 1, out.stderr)
        self.assertIn("1 thin cell(s) with no settled line", out.stderr)

    def test_two_matching_stale_records_cannot_clear_the_live_head_gate(self):
        stale = "abc1234" + "e" * 33
        out = locked(INLINE, pr_head=self.HEAD, files={
            "result.json": '{"sha": "%s", "thin": [{"unit": "callers"}]}' % stale,
            "thin.json": '{"head": "%s", "cells": [{"unit": "callers", "settled": "ran it"}]}' % stale,
        })
        self.assertEqual(out.returncode, 1, out.stderr)
        self.assertIn("1 thin cell(s) with no settled line", out.stderr)

    def test_abbreviated_records_cannot_clear_the_gate(self):
        out = locked(INLINE, files={
            "result.json": '{"sha": "abc1234", "thin": [{"unit": "callers"}]}',
            "thin.json": '{"head": "abc1234", "cells": [{"unit": "callers", "settled": "ran it"}]}',
        })
        self.assertEqual(out.returncode, 1, out.stderr)
        self.assertIn("1 thin cell(s) with no settled line", out.stderr)

    def test_no_thin_cells_ignores_an_unused_ledger(self):
        out = locked(INLINE, files={"result.json": '{"thin": []}', "thin.json": "invalid"})
        self.assertEqual(out.returncode, 0, out.stderr)

class Help(unittest.TestCase):
    def test_help_prints_exit_codes_without_a_workspace(self):
        for flag in ('-h', '--help'):
            with self.subTest(flag=flag):
                with tempfile.TemporaryDirectory() as outside:
                    env = dict(os.environ, WORKSPACE_ROOT=str(pathlib.Path(outside) / 'missing'))
                    out = subprocess.run([str(ROOT / 'scripts' / 'post-review.sh'), flag],
                                         cwd=outside, env=env, capture_output=True, text=True)
                self.assertEqual(out.returncode, 0, out.stderr)
                self.assertEqual(out.stderr, '')
                self.assertTrue(out.stdout.startswith('Post a drafted pull-request review'))
                self.assertIn('Exit codes:', out.stdout)
                self.assertRegex(out.stdout, r'(?m)^\s+0\s+The review posted')
                self.assertRegex(out.stdout, r'(?m)^\s+1\s+The script refused')
                self.assertRegex(out.stdout, r'(?m)^\s+2\s+The invocation is invalid')
                self.assertIn("check the pull request's reviews before retrying", out.stdout)
                self.assertNotIn('set -euo pipefail', out.stdout)

if __name__ == '__main__': unittest.main()
