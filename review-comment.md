---
name: review-comment
description: Use when drafting, regenerating, or posting comment_<model>.md, the GitHub artifact a review ships. Extends skills/review.md with the body rules, the inline-comment shape, the final check, and posting.
---

# The review comment

`comment_<model>.md` is the deliverable and `claims.md` the record: the
evidence, the arithmetic and the rejected candidates. A finding that lives only
in `claims.md` has not been reported; where the two disagree, the comment wins.

Draft in the round directory beside `claims.md`. `round assemble` writes the mechanical lines, the `Status:` line, *Finder and judge summary*, each finding's fold and a security fix's Nits fold, on every run, keeping every other line; the drafter writes the sentences, per *Posted comments* in `skills/writing-style.md`. A `## SKIP <path>:<line>` header marks a finding that never goes out; never delete it, since the marker survives regeneration.

A target with no PR gets a GitHub issue draft in the same filename: `Target:` and `Event: ISSUE` in place of the PR header, then `## Title`, `## Body`, and the `## <path>:<line>` sections as plain headers inside the body, each closing with fixed-on-branch or left-out and why. It goes up through `ws-issue` as Invariant 1 of `skills/core.md` lets it.

A finding another reviewer, or the posting account, already raised ships `SKIP`, attributed in `claims.md`, with `Already raised: <comment-url>` as its first line under the fold.

The master of `skills/review.md` reads this file whole before drafting.

Format:

```markdown
# Review: [#<number>](https://github.com/<repo>/pull/<number>)
Status: <state>, no review from <login> at <short-sha>
Event: APPROVE | REQUEST_CHANGES | COMMENT
Verdict: APPROVE | REQUEST CHANGES | COMMENT | CLOSE, then one sentence naming the open concerns
Model: <model> · <effort> effort
Commit: <short-sha> (latest, or stale — +N commits since)
Overview: [overview](../overview.md)
Open the code: <github.dev and vscode.dev links at the head repository and the reviewed sha>
Round: <n>. <the round note, re-review rounds only>

<### Finders and judges, per *Finder and judge summary*, for a round that used them.>

## Body
<The summary, per *Body rules*, then one-sentence bullets for unanchored findings only, and on a security fix the Nits fold last.>

## <path>:<line> · <Band>
> <details><summary><Band>[ - <origin>] · CONFIRMED: <judge model> (<how>), <judge model> (<how>)</summary>
>
> - <judge model> (<how>): <what its run showed, with its number where the run gave one>
>
> </details>

<1-3 sentences: the problem and why it matters>

**Proposed fix:** <the change, one sentence, only where a run proved it>

<details><summary>repro</summary>

<fenced bash repro block + fenced observed-output block>
</details>
```

### Finder and judge summary

A round that ran finders and judges carries `### Finders and judges` between
the header and `## Body`, which `round assemble` writes under
`**Round <n>, at <sha>**`: a finder table, a row per finder and the reflector
with its candidate count linked to its report, and a judge table, a row per
judge run with its result linked to its verdicts. Each stage is named by its
model; one that died says so, `none: it exited 1`. `post ai` folds this
section under the marker.

### Body rules

- The Body opens on a summary of one or two sentences, a plain paragraph: whether the change can go in and why, then which comments block it and which are optional, named by subject, never `path:line`: `This keeps a revoked token valid until logout, so it can't go in yet. The expiry comment is the blocker; the naming one is optional.`
- Where a check whose result would change the conclusion could not run, the summary names it and what it would settle, within its two sentences.
- Under it, a list per *Posted comments* in `skills/writing-style.md`: cross-cutting synthesis and every finding no single line owns. Past the summary, never mention an anchored finding, re-describe the change or restate thread state.
- A finding with several cases is one line for the claim, then a nested bullet per case naming its condition and outcome.
- **Never pin a line the finding does not want changed.** Anchor on the line that gets edited; where it sits outside the diff, the finding is a Body bullet with its own links.
- On a security fix, an advisory or an embargoed repository, post inline only what changes behaviour, the fix's coverage or the verdict. **Every other CONFIRMED or PLAUSIBLE Nit posts as one bullet in a single `<details><summary>Nits (<n>)</summary>` fold, last in the Body**, opening on `Related:` where the merge base shows it, then its `path:line` link; its section stays `## SKIP` with `Not posted: in the Nits fold.` Any other finding that changes none of the three ships `SKIP`.
- Post every finding the author should act on, the one that changes their next step first. Severity never gates a post. Shorten a finding rather than drop it.
- **Every finding gets a section; the ones that will not go out get `SKIP`**, with the text a posted one would carry, closed by its own paragraph, `Not posted: <reason>`. `SKIP` covers what needs no action, a check CI already reports, a cosmetic nit no enabled linter enforces, a code comment's own wording, and the changelog.
- A Critical or Warning outside the diff is posted beside its twin inside it, as a Body bullet. Where one edit closes every site of a defect, it is one section on that edit's line, the other sites `SKIP` naming it.
- A measured defect on a line the diff touches is posted, even if it never fires or predates the branch.
- **The draft's `Event:` is what goes out.** `Verdict:` is the reviewer's judgement and does not move; a stale event default is raised as a question. `post ai` posts as `COMMENT`.
- **Stateless: state the code's current property, never its history**: no round, prior draft, sibling pull request or sha. Search for `this change`, `this fix`, `now`, `still` and `no longer` and rewrite on what the line does.
- Nothing about CI reaches the comment, and never tell the author to rebase, except that the summary names a stale base when it is why the review is not an APPROVE.
- A Body check a committed test could assert becomes the test.

### General rules

- PLAUSIBLE is a judge's reading; a finding no judge reached is UNVERIFIED. A judge's own PLAUSIBLE finding posts, its fold carrying `PLAUSIBLE: <model>` and a line saying what the read showed and the check that would settle it: `- Opus 5.5 (read): the guard skips the owner check on this path; not run, since it needs Docker as root`. One two judges split on stays `SKIP`. `scripts/post-review.sh` refuses a PLAUSIBLE row whose fold carries no `PLAUSIBLE:`.
- Minimal bold. GitHub-flavored markdown: blank line after `<summary>`, continuation indented 2 spaces under list items, `<details>` nested at most one level.
- `Event:` defaults from the verdict: APPROVE → APPROVE, REQUEST CHANGES → REQUEST_CHANGES, COMMENT and CLOSE → COMMENT. The user may post a lighter event; `Event:` records what went out. Name the event beside the draft, never after it, so one `/ws:post` settles both; the event moves to a lighter one only when the user names it in the turn, never carried from a past turn, `post ai`'s `COMMENT` aside.
- Never review your own pull request. The author posts one inline comment per part a reviewer should open, saying why it matters; the body's `## Review`, per `skills/pr-body.md`, names the one to three that cost most.
- Two defects where fixing one leaves the other are two sections.
- Order findings: the one that makes the others legible leads, then Critical, Warning, Missing test, Nit, Suggestion, Refactor; file order within a band.
- **A mistake in the pull request's own title or description never reaches the draft.** Anchor the claim on the code carrying it, or ship it `SKIP`.

### Building each inline comment

1. Anchor. One `## <path>:<line>` section per finding, every severity; ranges `## <path>:<start>-<end>`, head commit, side RIGHT. Anchor on the shortest run showing the code the claim is about.
2. Opener. **An inline comment opens on one folded header, and its first sentence on the defect with no prefix**: `> <details><summary>Warning - Related · CONFIRMED: Opus 5.5 (e2e), Mistral Large 4 (unit test)</summary>`, then one blockquoted line per judge, `> - <model> (<how>): <what its run showed>`, then `> </details>`. `<how>` is the check the verdict names, end-to-end written `e2e`.
   - The band comes first: `Critical`, `Warning`, `Suggestion`, `Nit`, `Refactor`, `Missing test`, or `Test` for an edit to test code.
   - **The origin follows after ` - `: `Related` for a finding whose symptom the merge base already shows**, and nothing, the ` - ` dropped, for one the branch introduced. A symptom the merge base lacks is the branch's own, and the first clause says what the branch now does.
   - The verdicts follow after ` · `: `CONFIRMED: <models>` where the judges agree, each verdict with its models where they differ, then `Settled by <model> (<how>): <verdict>` where a model settled it. Name the model, never the harness: `GPT-6.2 Sol`, never `Codex`.
   - A Body bullet carries no fold and opens on its band and origin as words: `Critical:`, `Nit:`, `Suggestion:`, `Refactor:`, `Missing test:` or `Test:`, a Warning with none, `Related:` in front for a finding the merge base shows.
   - **The first clause names what the highlighted line does.** A missing-test finding's first clause names the uncovered scenario.
3. Sentences. One visible sentence, two only when the second carries a fact the first does not; code blocks, `<details>` and the `Proposed fix:` line do not count. Order: gap and stake, evidence, then the fix line. Over one: cut evidence, never the gap.
4. Fix line. **A section carries a fix only where its judge applied it and the rerun ended on `fix: fixed`**: its own paragraph closing the visible text, `**Proposed fix:** check the token's expiry on each request.`, above any `<details>` and any `Not posted:` line. Every other section states the problem and stops. A refactor's `suggestion` block, banded once its rewrite passed the tests, is its own proof. A fix to a script that runs in a container is run in the image the deployment runs first.

### Visible-text style

*Posted comments* in `skills/writing-style.md` governs; the review-specific additions:

- The problem and why it matters. No stacked clauses, no symbol-chain walkthroughs, no scenario-painting.
- **Every term is one a maintainer who has not seen the code can expand.** Name the expression, the guard or the call, never its position: `the line below` has no referent under a range anchor.
- A layer named is a symbol named: `BaseModel.save()` running `full_clean()`, never "on the model".
- A latent-risk finding states the current safety in one clause and stops.

### Answering a finding on your own pull request

Reply in the inline thread, the shortest thing that settles it. A finding that
holds is fixed in the same turn, and the reply is `Fixed: <sha>`. One that does
not gets the sentence that refutes it and a collapsed run. Every reply names
the pushed sha and stops.

### Repros

- A repro is a fenced `bash` block opening on `# from a local clone of <repo>:`, followed by its observed output in a second fenced block, trimmed to the 5 to 20 lines carrying the signal. A grep or a read of the source is no repro. Run the block from the draft verbatim and take every number in the prose from that run.
- Attempt a repro for every Critical and Warning. Without one, word the finding as an observation, never "I ran X".
- A repro whose check also fails at the merge base shows the base's output beside the head's.
- A repro lives in one file: the draft for findings anchored there, `claims.md` linking it.
- A missing-test finding carries ready-to-add cases in a collapsed `<details><summary>test cases</summary>` block, in the file's own test style.
- Move a table or repro that no remaining sentence cites to `claims.md`.

### Rounds & regeneration

- Before offering a draft, measure its target: merged, closed, or already carrying a review from this reviewer makes it a record. `round assemble --pr <owner/repo>#<n>` writes the answer into the `Status:` line.
- Open every re-review round with a `Round:` line: `Round <n>.`, how the head moved, which prior findings and `SKIP` sections were resolved or carried.
- **A second pass over a head whose review is already posted writes `comment_<model>-take2.md`**; the posted file stays byte-for-byte what went out.
- Port carried findings verbatim; change only shas, repro URLs and stale anchors.
- A carried finding whose thread is still open is not posted again. The Body names it unresolved in one clause, linked to its thread. List the open threads with `gh api --paginate repos/<repo>/pulls/<n>/comments --jq '.[]|select(.user.login=="<login>" and .in_reply_to_id==null)|"\(.id) \(.path):\(.line)"'` and drop every section anchored on one.
- A `SKIP` stays when ported. Before regenerating, read the existing file and preserve every surviving `SKIP` marker.

### Links and citations

- Every `file:line` reference is a link to a blob at the reviewed sha: `` [`file:line`](https://github.com/<head-owner>/<repo>/blob/<sha>/<path>#L<line>) ``, ranges `#L<a>-L<b>`, the owner from `gh pr view <n> --json headRepositoryOwner`. A rendered file such as `.md` needs `?plain=1` before the anchor. Never a bare backticked `file:line`.
- A link proves the exact clause it anchors: read the cited lines and confirm the number, symbol or behaviour is there. One claim per anchor.
- Attribute a behaviour to what guarantees it: a toolchain detail cites the toolchain, never a spec that does not require it. Where the spec guarantees less than what was observed, say so.
- Prose in `comment_<model>.md` writes the reviewed repo's shas bare. Never strip links from it, a private reviewed repo included.

### Posting

- A review goes up through `./scripts/post-review.sh <draft>`, a comment through `ws-comment`. The script posts one pull request review, validates every anchor against the current diff, folds into the user's pending review, reacts to each `Already raised:` duplicate, and writes `Posted: <review-url>` under the title and `[posted](<comment-url>)` on each anchor. `--dry-run` shows it first. Before any post, check whether the target already carries a review from this author and reconcile the draft first; the script names each earlier review in a `note:` line and continues.
- **Before rewriting anything already posted, read the live text back and merge the draft over it**: `gh api repos/<repo>/pulls/<n> --jq .body`, `pulls/comments/<id>` or `pulls/<n>/reviews/<id>`, after `git fetch` leaves `git rev-list --count HEAD..origin/main` at 0.
- **One posted review per head.** A later pass goes as replies in the threads it touches, or one reply on the review's own thread.
- **`post ai` sends the draft with `> AI review, <model> · <effort> effort, reviewed at [<sha>](<pull request>/commits/<sha>), [skills](https://github.com/<skills_repo>) · [overview](<url>) · [claims](<url>) · Status: <verdict>` as the Body's first line and `COMMENT` as the event**, whatever the verdict. `--as-ai` builds it: the skills link from the consumer config's `skills_repo`, the commit from the `Commit:` line, refusing a draft with no sha there; the overview and claims links at their repository's default branch when it is public, omitted when private. It folds *Finder and judge summary* under the marker. **Nothing is composed beside the marker**: words the user typed for it go behind a second `·`, verbatim, and the summary follows in its own paragraph. Only `post ai` puts an AI marker in a posted string, the `> AI issue` line of `skills/consent.md` aside.
- A reply under `fix ai` opens on `> AI reply, <model>`, then the reply per *Answering a finding on your own pull request*. Nothing in it speaks for the user.
- Thread replies go one `<comment-id>.md` per thread under `<scratch>/replies-<pr>/`, `@SHA@` and `@SHORT@` for the pushed commit, sent after the push: `./scripts/post-replies <owner/repo> <pr> <scratch>/replies-<pr> --head <sha>`. On the user's own pull request it re-requests each reviewer still requesting changes, unless `--no-rerequest`.
- **Post a subset by flag, never by editing the draft**: `--band 'Warning,Critical'`, `--only <path>:<line>,<path>:<line>`, or `--list` to print every section with its band and first sentence.
- A draft already carrying `Posted:` is re-posted in place by hand, since the script refuses it: the Body through `gh api graphql -f query='mutation($id:ID!,$b:String!){updatePullRequestReview(input:{pullRequestReviewId:$id,body:$b}){pullRequestReview{state}}}' -f id=<node-id> -F b=@<body-file>`, and `gh api -X PATCH repos/<repo>/pulls/comments/<comment-id> -f body=<body>` per anchor, ids from the `Posted:` and `[posted]` URLs. The event cannot change; an anchor with no `[posted]` link aborts.
- A 403 `Resource not accessible by personal access token` is a missing scope: never retry or work around it. End the reply with `post <github url of the artifact>` on its own line.

### Final check

Verify each line before handing over:

1. The header carries `Verdict:`, `Model:`, `Commit:` and `Overview:`, and the overview link resolves. `Model:` names the writer and its recorded effort, from `draft.metrics.json` where present.
2. The Body names at most three checks, each runtime-only and none CI-visible.
3. No repro block has a passing run as its only output.
4. Every inline comment opens per *Building each inline comment*, with a `**Proposed fix:**` line only where its judge's rerun ended on `fix: fixed`.
5. `./scripts/prose-check.py <draft>` prints no row: a hit is rewritten in plain words. A row kept on purpose is acknowledged above the first section, `<!-- prose-check: <the row's last line> -->`; `scripts/post-review.sh` refuses a row neither fixed nor acknowledged.
6. No verdict outside the opening summary, no bold but the `Proposed fix:` label, every `skills/writing-style.md` rule holds.
7. Every `Suggestion` was applied in a worktree and run both ways, the path with no user action included, results in `claims.md`.
8. Every finding names the affected set; its band matches `skills/review-judge/calibration.md`.
9. Every link lands on lines containing what it claims; `./scripts/round links` proves each resolves at the pinned ref.
10. Every claim, carried ones included, was re-run against the tree before the draft is shown.

An edit after this check re-reads the edited section's cited lines, and re-runs only a claim it adds or changes.
