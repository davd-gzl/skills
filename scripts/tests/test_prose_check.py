"""prose-check: a SKIP section is read as it would post, without its Not posted: line."""
import importlib.util, io, pathlib, contextlib, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
_s = importlib.util.spec_from_file_location('prose_check', ROOT / 'scripts' / 'prose-check.py')
pc = importlib.util.module_from_spec(_s); _s.loader.exec_module(pc)
SECTION = "The loop reads the index twice. The second read races the writer.\n\nNot posted: {why}.\n"

def draft(header):
    return f"# Review\n\n## Body\n\n## {header} [gh](https://x) · Nit\n" + SECTION.format(why='a nit CI enforces')

class Skip(unittest.TestCase):
    def hits(self, text):
        with tempfile.NamedTemporaryFile('w', suffix='.md', prefix='comment_', delete=False) as f:
            f.write(text)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            pc.check_one(f.name)
        return out.getvalue()
    def test_a_finding_opening_on_an_edit_is_flagged_with_or_without_a_band_in_front(self):
        for sentence in ('Rename the loop variable to match the index.', 'Nit: rename the loop variable to match it.',
                         'Nit: rename ctx to c.', 'Suggestion: move validation into the handler.'):
            text = f"# Review\n\n## Body\n\n## a.go:1 [gh](https://x) · Nit\n{sentence}\n"
            self.assertIn('an edit named in prose', self.hits(text), sentence)
        for sentence in ('The loop variable renames the index.', 'Return values from `Get` drop the error.',
                         'Use of `ttl` shadows the package import.', 'Keep-alive pings stop after the first reconnect.',
                         'Export of the counter races with the reset.'):
            text = f"# Review\n\n## Body\n\n## a.go:1 [gh](https://x) · Nit\n{sentence}\n"
            self.assertNotIn('an edit named in prose', self.hits(text), sentence)
    def test_a_number_in_the_header_fold_needs_no_command_and_one_below_it_does(self):
        fold = "> <details><summary>Nit · CONFIRMED: Opus 5.5</summary>\n>\n> - Opus 5.5: 4096 bytes held.\n>\n> </details>\n\n"
        text = f"# Review\n\n## Body\n\n## a.go:1 [gh](https://x) · Nit\n{fold}The cap is never read.\n"
        self.assertNotIn('a number in a posted finding', self.hits(text))
        self.assertIn('a number in a posted finding', self.hits(text.replace('never read.', 'read 4096 times.')))
    def test_not_posted_is_not_a_sentence_of_a_skip_section(self):
        self.assertNotIn('visible sentences in one section', self.hits(draft('SKIP a.go:1')))
    def test_a_row_the_draft_acknowledges_is_counted_apart_and_the_draft_reads_clean(self):
        live = draft('a.go:1')
        row = [l for l in self.hits(live).split('\n\n') if l.startswith('  ')][0]
        last = row.strip().split('\n')[-1].strip()
        out = self.hits(live.replace('# Review\n', f'# Review\n<!-- prose-check: {last} -->\n', 1))
        self.assertNotIn(last, out)
        self.assertIn('1 acknowledged in the draft', out)
    def test_a_live_section_still_counts_every_line(self):
        self.assertIn('3 visible sentences in one section', self.hits(draft('a.go:1')))
class Body(unittest.TestCase):
    def test_sentence_length_alone_does_not_fail_a_body_or_finding(self):
        sentence = ('The last request in the queue can wait until the next worker starts '
                    'because the first worker releases the lock before it checks for '
                    'requests that arrived during the previous write.')
        text = f"# Review\n\n## Body\n\n{sentence}\n\n## a.go:1 [gh](https://x) · Nit\n{sentence}\n"
        self.assertIn('clean', Skip.hits(self, text))

    def test_a_nits_fold_is_read_as_body_and_a_repro_fold_is_not(self):
        for summary, read in (('Nits (1)', True), ('repro', False)):
            out = Skip.hits(self, f"# Review\n\n## Body\n\nOne point.\n\n<details><summary>{summary}</summary>\n\n- I ran the test.\n\n</details>\n\n"
                                  "## a.go:1 [gh](https://x) · Nit\nFine.\n")
            self.assertEqual('process words in visible text' in out, read, summary)
class LocalLink(unittest.TestCase):
    """A relative link is dead only in a draft that posts to another repo."""
    def hits(self, name, text):
        d = tempfile.mkdtemp()
        p = pathlib.Path(d) / name
        p.write_text(text)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            pc.check_one(str(p))
        return out.getvalue()
    TEXT = "# Audit\n\n## Findings\n\nThe fix is in [the change](../../changes/x/README.md).\n"
    def test_a_workspace_file_links_relatively(self):
        self.assertNotIn('local path', self.hits('README.md', self.TEXT))
    def test_a_posted_draft_with_a_relative_link_is_flagged(self):
        for name in ('pr-body.md', 'issue.md', 'comment_m.md'):
            self.assertIn('local path', self.hits(name, self.TEXT), name)
class Tldr(unittest.TestCase):
    """An explanatory report opens on a TLDR heading."""
    PROVENANCE = "# Core: design pass\n\n" + "Read at abc in the worktree, nothing edited.\n" * 9 + "\n## Verdict\n\nChange it.\n"
    def test_a_design_pass_opening_on_provenance_is_flagged(self):
        self.assertIn('no TLDR heading', LocalLink.hits(self, 'design-core-abc.md', self.PROVENANCE))
    def test_an_overview_opening_on_its_tldr_is_clean(self):
        self.assertNotIn('no TLDR heading', LocalLink.hits(self, 'overview.md', "# X\nWritten by m.\n\n## TLDR\n\nIt works.\n"))
    def test_another_file_is_not_read_for_one(self):
        self.assertNotIn('no TLDR heading', LocalLink.hits(self, 'README.md', self.PROVENANCE))
class Clarity(unittest.TestCase):
    def test_grammar_alone_does_not_reject_a_finding(self):
        for sentence in ('The second lookup into the index under the old lock fails.',
                         'The cache entry the worker reads is stale, so the request fails.',
                         'The worker waits until the lock clears because another request holds it.'):
            text = f"# Review\n\n## Body\n\n## a.go:1 [gh](https://x) · Nit\n{sentence}\n"
            self.assertIn('clean', Skip.hits(self, text), sentence)
class FixLine(unittest.TestCase):
    """The `**Proposed fix:**` line is imperative: only the mechanical checks read it."""
    def out(self, fix):
        return Skip.hits(self, f"# Review\n\n## Body\n\n## a.go:1 [gh](https://x) · Nit\nThe loop reads the index twice.\n\n**Proposed fix:** {fix}\n")
    def test_an_imperative_fix_line_passes(self):
        self.assertIn('clean', self.out("check the token's expiry on each request, or drop it from the cache on revocation."))
    def test_a_fix_line_still_takes_the_dash_ban(self):
        self.assertIn('em-dash', self.out('drop the second read — it races the writer.'))
    def test_a_fix_line_is_not_a_sentence_of_its_section(self):
        out = Skip.hits(self, "# Review\n\n## Body\n\n## a.go:1 [gh](https://x) · Nit\nThe loop reads the index twice. The second read races the writer.\n\n**Proposed fix:** read it once.\n")
        self.assertNotIn('visible sentences in one section', out)
    def test_a_summary_written_as_a_list_item_is_named(self):
        out = Skip.hits(self, "# Review\n\n## Body\n\n- This keeps a revoked token valid, so it can't go in yet.\n\n- Related: the cache never expires.\n\n## a.go:1 [gh](https://x) · Nit\nThe loop reads the index twice.\n")
        self.assertIn("opening summary is a list item", out)
    def test_a_summary_written_as_a_numbered_item_is_named(self):
        out = Skip.hits(self, "# Review\n\n## Body\n\n1. This keeps a revoked token valid, so it can't go in yet.\n\n## a.go:1 [gh](https://x) · Nit\nThe loop reads the index twice.\n")
        self.assertIn("opening summary is a list item", out)
    def test_a_summary_paragraph_above_bullets_passes(self):
        out = Skip.hits(self, "# Review\n\n## Body\n\nThis keeps a revoked token valid, so it can't go in yet.\n\n- Related: the cache never expires.\n\n## a.go:1 [gh](https://x) · Nit\nThe loop reads the index twice.\n")
        self.assertNotIn("opening summary is a list item", out)
    def test_an_older_fix_label_is_still_read_as_the_fix_line(self):
        out = Skip.hits(self, "# Review\n\n## Body\n\n## a.go:1 [gh](https://x) · Nit\nThe loop reads the index twice. The second read races the writer.\n\n**Fix:** read it once.\n")
        self.assertNotIn('visible sentences in one section', out)


class Help(unittest.TestCase):
    def test_help_prints_the_usage_and_every_exit_code_and_exits_0(self):
        import subprocess
        r = subprocess.run([str(ROOT / 'scripts' / 'prose-check.py'), '--help'], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('./scripts/prose-check.py', r.stdout)
        self.assertIn('Exit codes: 0, no hit in any draft; 1,', r.stdout)
        self.assertEqual(r.stderr, '')


if __name__ == '__main__': unittest.main()
