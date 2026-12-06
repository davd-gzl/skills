---
name: review/output
description: A review round's artifacts: links and citations, repro blocks, the round directory and claims.md, and the calibration every stage bands by. Read by the judges and the writer, and by every stage for Calibration.
---

# Review output

Sections, and the moment each is read: *Links & citations*, the writer;
*Repro rules*, the verifiers and the writer; *Output*, the writer, with its
*Calibration*, every stage, and *Rules*, the parent at the close.

## Links & citations

Shared by the draft, `claims.md` and `overview.md`.

- Strip links from `claims.md` and `overview.md` when a delta file says so, never from `comment_<model>.md`, a private reviewed repo included: the no-blob-link rule covers artifacts living outside the reviewed repo.
- Every `file:line` reference is a link to a blob at the reviewed sha: `` [`file:line`](https://github.com/<head-owner>/<repo>/blob/<sha>/<path>#L<line>) ``, ranges `#L<a>-L<b>`. Take the owner from `gh pr view <n> --json headRepositoryOwner`: a fork's commits live in the fork, so the upstream form can 404 on a cross-fork pull request. This covers every reference, including files and tests cited by name. Never a bare backticked `file:line`.
- A blob link into a rendered file such as `.md` needs `?plain=1` before the `#L` anchor.
- A link must prove the exact clause it anchors. Read the cited lines and confirm the number, symbol, or behavior appears in the range. One claim per anchor: two numbers, two links. For a pinned tag, fetch the file at that tag.
- Attribute a behavior to what guarantees it: a toolchain detail cites the toolchain, never a spec that does not require it. When the spec guarantees less than observed, say so.
- A bare sha autolinks only in the repository holding that commit. Prose in `comment_<model>.md` writes the reviewed repo's shas bare; `claims.md` keeps its own shas as they are, since the reviewed repo's sha resolves to nothing in the workspace repo.

## Repro rules

Shared by the repro blocks of the draft and `claims.md`. A repro is the runnable sequence demonstrating a claimed behavior.

Settle where the repro goes before writing one. A finding on a surface the reader reaches in a browser ships no harness in the comment, whatever the rules below say. Post the clip, or the steps in the sentence, and keep the harness in `claims.md`, the claim that is a number included, which goes in the sentence with what it was counted over.

- Every empirical claim ships a copy-pasteable repro: fenced `bash`, self-contained, one clear pass/fail signal, restoring modified files at the end. Pin env vars only when depended on.
- Where no integration fixture covers the surface, write another program's output, a query answer or a file another tool writes, into a posted repro as text, and run the anchored code on it; that text is the repro's input, the prose quotes only what the anchored code prints, and the run that produced the text stays in `tests/` with its row in `claims.md`. The tell is a block the reader scrolls past to reach the output.
- Start with `# from a local clone of <repo>:`, then the checkout command. Zero local paths, no trailing `git checkout <hash>` pin. Inline needed files with heredocs; never `curl`, never reference into the reviews tree. Clean up at the end.
- Follow the block with the observed output in a second fenced block, trimmed to the signal-bearing 5-20 lines, `# …` marking omissions.
- A repro demonstrates behavior. Source inspection and greps are not repros.
- A fixture's header comment is three or four lines: what it asserts, the measurement, and that it fails at the reviewed head. The mechanism belongs in the finding. Keep a measured table; cut the prose around it.
- Write the repro in the harness the repo already uses for that surface, found by reading the test the diff itself adds. A defect on a surface the project covers with an integration fixture belongs in that fixture format, not a unit test poking an internal function. Copy the neighbouring fixture's structure, naming and assertions.
- Size the fixture against the threshold it asserts: a repro claiming a bound is exceeded must exceed it, the input checked against the real constant.
- **A finding that a process runs out of memory, time or disk proves the growth, never the exhaustion.** Run the input at three small sizes, print the source size beside what grows, and state in one sentence where the curve crosses the limit; never build the input that kills the process.
- A measured number is committed with the artifact that produced it, in the round directory, before the number is written down anywhere.
- Run the repro from the draft, verbatim: extract the block from the file and execute it. Every number in the prose comes from that run's output, pasted, never from an earlier run, a rounder figure, or memory.
- Heredoc behavioral tests, asserting the post-fix state, fail now and pass fixed, for Critical and Warning only. Nits and Suggestions cite the anchor; a one-line "confirmed behaviorally: X" note is enough.
- **Film every finding whose symptom shows on screen, in the round that finds it, unasked.** Ship the clip beside the finding in both artifacts, captured per the picture rule in `skills/writing-style.md`. Where the browser cannot reach the screen, name what stood in for it.

## Output

A round directory, `projects/<repo>/reviews/<slug>/<n>-<short-commit-hash>/`,
and the overview beside it at the slug root:

```text
projects/<repo>/reviews/<slug>/
  overview.md            the change for a reader who knows the project, no review state
  <n>-<sha>/
    comment_<model>.md   the draft: Verdict, Event, Model, Commit, Overview, Open the code, Round;
                         the Body; one section per finding, posted or SKIP, its repro collapsed
    claims.md            the Findings table, a block per finding, the Record; then Completeness, Outcomes
    findings.md          the draft's skeleton, one block per anchored line in posting order, from `round assemble`
    links.md             one row per link of the draft and the overview
    tests/               every artifact a verifier ran
    candidates/          what each finder and the reflector returned, as JSON
    verdicts/            what each verifier returned, as JSON
```

A row of the Findings table in `claims.md`, and the round note above it in the draft:

```markdown
| [`cache.go:88`](https://github.com/acme/app/blob/0123abcd9/pkg/store/cache.go#L88) | 7 | Warning | CONFIRMED | differs | [posted](https://github.com/acme/app/pull/42#discussion_r1) |

Round: 1. 7 finders, one reflector, 58 candidates, 23 of them Nits on the finder's own read and the rest run from scratch by an agent that was not its finder.
```

- `claims.md`, the record, written by `./scripts/round assemble <round dir>` from `candidates/` and `verdicts/`, one row per candidate the verifiers ran and one at state `UNVERIFIED` per Nit the round's ceiling left unrun. The Findings table opens it: the line linked at the reviewed sha, the number, band and state, whether the merge base behaves the same, and what the draft does with the row, read from `comment_<model>.md` once it exists: `[posted]`, `SKIP`, `with row <n>` where another row's section carries it, or `not in the draft`, which is a finding the draft dropped. A rebuild after the post, the same `round assemble` command, fills the Draft column with the posted links.
- `links.md`, the text pass's row per link, which is the pass's own coverage proof and not a finding.

When a posted round's target merges or closes, `./scripts/review-outcomes.py <draft> --write` adds an Outcomes table to `claims.md`: per posted finding, whether its thread was resolved and whether its lines changed since, `resolved, changed`, `resolved`, `changed` or `open`, and whether the author replied. No state says fixed: whether a finding was fixed takes its own check rerun at the merge. That table is what a change to a tier, a cap or a batch is measured against.

### Calibration

- No target finding count. Stop when the diff is read in full and the blast radius is mapped: callers, dependents, siblings.
- A defect a CI job catches is never a comment, at any severity. Name the job that fails on it and drop the finding. What survives names the reason no job reaches it.
- Severity is binary, and it measures whether the defect is real rather than how big. Warning = a maintainer could plausibly block: correctness, security, decay, missing invariant, a small genuine correctness bug included, its magnitude in the details. Nit = style, polish, optional. Suggestion is for non-bugs: latent-only risks, design tradeoffs. In doubt: Nit.
- **Where the mechanism is read off the code and only its magnitude is unmeasured, band it Warning until a run settles it.** `In doubt: Nit` is doubt over whether the defect is real, never over how far it reaches. The Warning sends it to the run-shaped batch per *Verifiers* in `skills/review/stages.md`, where the finder's run, then the judge's, confirms or refutes it, its magnitude in the details, and the judge settles a cost in seconds with the growth curve of *Repro rules*. The tell is a Nit whose details say the cost is not measured here.
- A thin Warning is a Nit or a `SKIP`, never a Warning posted on the chance it holds: the author stops reading after two wrong findings. The outcome table, `resolved, changed` against `resolved` and `open` per posted finding, measures that cost.
- The verdict answers to the severities, and a surviving Warning rules out APPROVE. Reconcile before shipping: either the finding is a Nit and the band was wrong, or the verdict is COMMENT. COMMENT when the change improves strictly on its base and the Warning is a defect it did not introduce; REQUEST CHANGES when the branch causes the Warning or ships it to users. Either way the verdict line names the Warning and says why it does or does not block.
- When every finding above Nit sits in test code, a missing case, a test that stays green with the line it guards reverted, a fixture that never reaches the path, the verdict is APPROVE. A test finding is banded Missing test, never Warning, whatever the code it fails to pin: it is posted for the author and never blocks.
- **Weigh the recovery before the band, and read the finding's own limits paragraph as the reader will.** Where the write-up already says the state is recoverable, the attack unrepeatable, or the loss one more ordinary transaction, that paragraph has set the band and it is low: a defect whose worst case is doing the same thing again is a Nit, however cleanly it reproduces. The tell is a finding arguing its own severity down in its second half while its first half claims the opposite.
- **A published vector decodes itself, scored from what the attack requires, and no base metric moves once a band is named.** The severity line goes in the `<summary>` and expands to one row per metric: the code beside the metric's name, its rating, then what that metric means for this finding, never boilerplate, and the score stated once, never also in a metadata row. No link: a reader cannot get this from `AV:N`. Editing `UI`, `PR` or `AV` in the turn someone asks for a different severity is scoring backwards, whatever reason the edit carries; deployment context raises `IR`, `CR` or `AR` instead, and the environmental score is published beside the base one.
- **A finding about an ADR's own text is a Nit, whatever it concerns.** An ADR ships no behaviour, so an omission in one costs a paragraph and never a defect: the permanence it fails to state, the alternative it skips, the filename it keeps. Its claims about the code are run like a comment's, per *Review the diff* in `skills/review/target.md`, and one that fails is a finding on the code with the ADR as the evidence.
- What ships `SKIP` by default, whatever band it lands in, is the list in `skills/review-comment.md`, which is right where the two disagree. A cosmetic convention carries the config link and is checked against that config before it is flagged, and the measurement that shows a skipped finding right stays in `claims.md`. An ADR finding is a posted Nit, and a removal request for unreachable code is posted too.
- A pre-existing defect is in scope in three cases: the diff sweeps that defect's class and missed it, the change makes the code permanent, or the change makes the defect reachable for the first time. Name the sweep or the freeze and say it predates the diff; a defect the new path reaches is the branch's own symptom, opened per the Opener step of *Building each inline comment* in `skills/review-comment.md`. Read the diff, never recall: promoting something to a security boundary, or adding a test asserting the behaviour, is the first case, and the verdict moves with it.
- A pre-existing defect found while reviewing, in scope or not, goes the same turn to an issue draft per `skills/issue.md`, or to the project's audit tracking where its delta names one, under the disclosure invariant when the code is deployed. A row in `claims.md` is where such a finding dies.
- Before raising a pre-existing defect as a disclosure or an issue, search the open pull requests for its fix, the user's own first: `gh pr list -R <repo> --author @me --state open`, then a full-text search on its symbol. A fix already open turns the finding into a link to that pull request.
- Code that cannot run is a finding, never a reason to drop one: an impossible guard, an unreachable branch, a default the type forbids. **Ask for its removal, and name every site the removal touches**, the symbol it declares included. A rename, a reworded message or a tidied comment keeps the code and ships as polish on protection that is not there, so a wording finding inside proven-dead code is that same finding, one band down.
- Clearing something needs the same evidence as flagging it, and so does calling anything dead, redundant or unused: map the full call graph, every branch stacked on the target's head included. To clear "X is safe because guard G covers it", find G's construction site, list its callers, and confirm X is one; never infer that a guard reaches a member from a grouping made by the diff, its docs, or its author. A cleared item whose mechanism was not traced is unverified, and the round says so. A suspected defect leaves the review only through a run showing it guarded, with the proving line quoted, and without that run it is a Warning, never an Open question.
- When the finding is a missed member of a class, measure the whole class in one harness and publish the table. A class whose members each take seconds to time runs under the stage's own clock: the members likeliest to fail first, stopping once the class is shown, the rest listed in the table as unmeasured, never one long timeout over them all.
- Never flag contribution-policy compliance as a code finding; mention it in the narrative only when it is why CI is red.
- Never critique the project's own governing document, meaning its wording, the symbols it names or the claims it makes, and never reference it to editorialize. Where the code is wrong the finding is about the code, and where a code or test comment repeats a claim the document has outrun, the finding anchors on that comment.
- Post a deferred-scope or extension question only when there is a concrete risk or a decision the author must make now; otherwise a `SKIP` section in the draft closing with the question.

### Rules

- One directory per round, per *Output*. `<slug>`: for a PR, `<number>-<3-4 words from the title>`, lowercase, hyphenated; otherwise a name for the subject. `<model>` in the draft's name: lowercase, hyphenated. Hash = reviewed head.
- On the first review for a repo, create `projects/<repo>/reviews/README.md` with the repo's GitHub link and one line.
- Minimal bold. Every file renders in GitHub-flavored markdown: blank line after `<summary>`, continuation indented 2 spaces under list items, `<details>` nested at most one level.
- Priority order: correctness > security > determinism > state safety > tests > docs > style.
- A diff spanning several packages or directories is summarized by area first, then its critical paths in depth.
