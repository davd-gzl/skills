# tools

One Rust crate, `skills-tools`, holding the deterministic steps of this corpus
as two binaries, so no agent turn runs them: `round`, a review round's fixed
steps, and `rules`, the corpus lint. Prose in a skill names the step; the
binary runs it.

## Binaries

| Binary | Subcommand | Does | Exit |
| --- | --- | --- | --- |
| `round` | `links <round dir> [--repo <git dir>] [--out <file>]` | resolves every blob link of the round's `comment_*.md` and the `overview.md` beside it at the pinned sha, `git show` when `--repo` holds the commit and `gh api` otherwise, a link into another repository included, and checks the `#L` range against the file; one row per link into `<round dir>/links.md`, and a file the forge could not serve says why rather than reading as missing | 1 when any link misses |
| `round` | `prior <slug dir> --repo <git dir> --sha <head sha> [--json <file>]` | the Check cell of every candidate row in the slug's earlier `claims.md` files, keyed `file:line` at the head, each line mapped from its round's sha through `git diff -U0`; an anchor in backticks or with a line range is read, a row whose line the head removed is dropped, a row with no `file:line` anchor is counted in the summary and left out, and the State and Observed cells never leave the file | 2 on a bad call |
| `round` | `risk <repo> <base> <head> [--prior <slug dir>] [--keywords <file>] [--out <file>] [--json <file>]` | every changed file ranked hot, warm or cold from what git and the diff carry: a guard removed, a catalog keyword added, no test touched, fix commits in its history, its size, a finding an earlier round confirmed in it; docs, tests and generated files are cold; the weights sit in one table in `src/round/risk.rs`, tuned by the retro's hit rate per tier | 2 on a bad call |
| `round` | `sections --catalog <file> --diff <repo> <base> <head>` | the catalog sections the diff's code touches, each with its files and its lines, as JSON; exit 1 where changed code maps to no section |
| `round` | `assemble <round dir> [--repo <head worktree>] [--sha <sha>] [--base <merge base>] [--risk <risk.json>] [--url <blob url base>] [--title <text>] [--shape <text>] [--own-pr yes]` | `claims.md` and `findings.md` from the round's verdicts as data, every cell with the `--repo` worktree and any scratch worktree prefix cut: `candidates/*.json`, what each finder returned, and `verdicts/*.json`, what each verifier returned; `claims.md` opens on the Findings table, each row's line linked at the reviewed sha, whether the merge base behaves the same and what `comment_*.md` does with it, `[posted]`, `SKIP`, `with row <n>` or `not in the draft`, then a block per row with its claim, check, output and test, the rows a finder cleared, and the Record, folded, one row per verdict joined to its candidate by the index the verdict echoes, else exact line first and the nearest within five lines after, a verdict's row carrying the check its judge says it ran, else its candidate's, and in its last column, Mechanism, the `mechanism` slug its judge named, a numbered candidate keeping its own row and Check on a line it shares, one row per candidate no verifier reached, the rows a finder settled, the hit rate per tier and an empty Completeness section; `findings.md` one block per anchor in posting order, band then file then line, two findings on one `file:line` sharing its block row after row, a block whose line no hunk of `git diff <base> <sha>` covers, where that diff yields a hunk, else one on a file the `--risk` table does not list, so outside the diff, written as a bullet under `## Body` with no anchor unless it ships `SKIP`, which keeps its `## SKIP` section, `SKIP` in front of a block whose every row is a PLAUSIBLE Nit, Suggestion or Missing test or an UNVERIFIED row, which no judge ran and the header's to-post count leaves out, so the writer composes the text and never retypes a row | 1 when a row's `file:line` is not at the head, or under `--own-pr yes` while a row is PLAUSIBLE or UNVERIFIED, 2 on a bad call |
| `round` | `check <round dir> [--overview <file>] [--private <file>] [--out <file>]` | the mechanical checks over the round's `comment_*.md` and the `overview.md` beside the directory: an em-dash outside a fence, a visible sentence ending in a question mark, a finding header without its `[gh]` link, a phrase that points at the page, a `Full review:` line, a bullet above the draft's first section, and on a review draft, `Event:` APPROVE, REQUEST_CHANGES or COMMENT, a line 1 that is not its `# ` title, an `Event:` heavier than the `Verdict:`'s default, and a Body naming an anchored finding's `path:line` outside a link target; over those and `claims.md`, `findings.md`, `candidates/` and `verdicts/`, an absolute path outside the reviewed repo, and each name of the `--private` list as a whole word; a round with no draft, an Own PR round, gets those record checks alone; one row per hit into `<round dir>/check.md`, so the text pass keeps only the judgement | 1 on any hit, 2 on a bad call or a directory with neither a draft nor a record |
| `round` | `stop <claims.md or list> --repo <git dir> --prev <sha> --head <sha> [--prior <slug dir>]` | whether a fix loop stops, per *Fix* step 8 in `change.md`: every Critical and Warning row of `claims.md` no judge refuted, or every `<Band> <file:line>` line of a pass's own list, placed against `git diff -U0 -M <prev> <head>`, a renamed file carrying only the lines it changed; a row is on the fix inside a hunk's added lines or beside a pure deletion, and, with `--prior`, a Warning whose Mechanism cell names an unrefuted Critical or Warning row's in an earlier round of the slug, a held row included, per `review/own-pr.md`; one line per row, its mechanism and the round it repeats after it | 0 to stop, 1 when a row sits outside the fix or has no `file:line`, 2 on a bad call, a sha that is not a commit, or a list line that is neither `<Band> <file:line>` nor `none` |
| `round` | `status <round dir>` | where a round stands between the run and `assemble`, from the rows `assemble --evidence yes` would write, writing nothing: the rows a judge reached and those none did, each `verdicts/*.json` file's count by state, each row still PLAUSIBLE with why, each rejected verdict, and the stop reason, the `stopped` of the run's `result.json`, else, with none and a row no judge reached, that the run has not returned | 0 when nothing stops the round, 1 on a stop reason, 2 on a bad call, 3 on a disclosure |
| `rules` | `lint [--quiet] <files>` | the corpus lint, the contract in `authoring.md`: a frozen clause, a date or a sha inside a rule, an em-dash or a parenthetical in prose, a dangling clause, a capability asserted with no command, a pointer at a file or a section that does not exist, a rule stated in two files, two project files recording one fact and a README aside, and each file's cost; `--quiet` drops the health table | 0 always: nothing blocks |

## Build and reach

- `./scripts/tools-cargo build --release`, which builds every worktree of the clone into one target directory under the clone's common git directory and copies the two binaries into this tree's `tools/target/release/`, so a worktree never grows a target directory of its own. `regex` and `serde_json` are the dependencies; a clean build takes about ten seconds and each binary is 3MB. `tools/target/` is ignored.
- A consumer workspace's sync installs both onto `~/bin` and reaches them through its `scripts/round` and `scripts/rules` shims, since `~/bin` is not on `PATH`. A machine without `cargo` has shims that run nothing: install the toolchain first.

## Tests

`./scripts/tools-cargo test` runs the unit tests beside
the code in each module, the line map among them against a git repository
built in a temporary directory, and one golden test in
`tests/lint_golden.rs`.

The golden test runs the lint over `tests/lint/corpus/`, a fixture exercising
every check, with the arguments in `tests/lint/args.txt`, and compares the
whole output to `tests/lint/expected.txt` and `tests/lint/expected-quiet.txt`,
written by the Python lint this crate replaced: a difference is a lost
capability. When a check changes on purpose, regenerate both from the corpus
directory and read the diff before committing it:

```bash
cd tools/tests/lint/corpus && ../../../target/release/rules lint $(cat ../args.txt) > ../expected.txt; ../../../target/release/rules lint --quiet $(cat ../args.txt) > ../expected-quiet.txt
```

## Shape

- `src/lint/`, in reading order: `patterns.rs`, every regex with one line on what it catches; `text.rs`, a file cut into prose lines, rule units and sentences, with fences, code spans, a code span wrapped onto the next line included, link targets, link definitions and tags blanked first so a rule's own example never trips a check; `checks.rs`, one function per check, each returning its finding or nothing; `file.rs`, one file through every check; `report.rs`, a run over many files, the duplicates and the health table. The `regex` crate has no lookaround, so the sha and section-reference checks read the characters around a match by hand, and the tests pin that.
- `src/round/`: `links.rs`, `prior.rs`, `risk.rs`, `catalog.rs` (`round sections`), `assemble.rs`, `check.rs`, `stop.rs` and `status.rs`, one subcommand each, `status` reading the rows `assemble.rs` builds; `LineMap` in `prior.rs` maps a line from one sha to another through the hunks of `git diff -U0`; the risk weights sit in one table at the top of `risk.rs`; `mod.rs` holds the usage, the dispatch and the option parsing.
- Every struct has named fields, every function one job under a doc comment saying what it catches or returns, one statement per line, `cargo fmt` over all of it and `cargo clippy` clean.
- `src/bin/`: two `main` functions of a few lines each. Everything else is in the library, so a test calls what the binary calls.
