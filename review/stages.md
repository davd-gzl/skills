---
name: review/stages
description: The contract of each stage of a review round, the triage, the finders, the reflector, the judges, the writer and the text pass, read by the agent running that stage. Read once skills/review.md has launched the round.
---

# Review stages

Each stage reads its own section: *Triage*, *Finders*, *Reflector*,
*Verifiers*, *Writer*, *Text pass*. The round that runs them is
`skills/review.md`.

## Triage

The change's class sizes a pipeline, which only `/ws:review deep` runs, per *The round* in `skills/review.md`. The parent names the class in
`args.shape` when it has read the diff whole, callers included; otherwise one
short agent reads the diff, the risk table and the material and names it
before any stage is sized. Size is one factor, never the trigger. Name what a
second reading buys before naming a class, nothing to name being normal; a
reason from the file list or the subject is not one.

| Class | The change | The round |
| --- | --- | --- |
| trivial | no behaviour changes and no prose asserting one: a comment, a rename, a version bump, a test-only edit that adds no case; a doc stating what the code does at runtime carries the round's risk in its claims and is normal | one solo agent finds, runs what it bands Warning, judges and writes; `solo.agents` 2 puts a fresh judge and writer behind a finder |
| simple | one local behaviour change whose blast radius is one function and its direct callers | one finder per bundle carrying every angle, one judge batch, the writer, no reflector, no text pass |
| normal | a behaviour change with more than one reach, a new invariant, a guard removed, a test that must turn red | the word's shape as configured |
| complex | **a changed line one finder's reading cannot settle**: the mechanism is new here, or two of them interact, or the reader cannot say from the diff alone what the code now does | finders at 60 calls, the word's judge batches, the text pass |

- **The class measures one reading by the finder's model, never the change's subject.** Read the Inference section of `args.model_notes`, what that model holds in one pass, before naming a class, so the same diff takes a lower class on a stronger model; where no note exists, the triage's own reading stands in. What the code is about and what is at stake set the bands, never the class.
- `quick` caps the class at simple; `args.shape` names a class outright and no triage runs; `deep` takes complex for a pipeline, its triage planning the reading alone, while a solo round under `deep` names its own class for the round note; a round with topics, the critical pass, is never triaged.

## Finders

A finder returns candidates as data, never prose. One, filled:

```json
{"file": "pkg/store/cache.go", "line": 88, "angle": "reach",
 "summary": "a zero TTL never expires an entry",
 "failure_scenario": "Set(key, v, 0) stores with expiry 0; Get compares now > expiry, which is false forever, so the entry outlives every restart of the config",
 "verify_by": "go test ./pkg/store -run TestTTL with a 0 TTL case: expect eviction, observe none",
 "band": "Warning", "fix_kind": "code", "checked": true}
```

- Read the diff written out at `args.diff_file`, the head worktree and the catalog; run nothing that writes.
- Read the code before the description. Five angles read the copy of head with comment lines blanked and the blanked twin of the diff; the claims angle reads the description and the comments first, its subject; the refactor and rollout angles read head, a comment being where a boot-time guarantee is stated, and the page angle reads head, since a blanked `#` line is a markdown heading.
- Run the read-shaped half of your own `verify_by` before returning a candidate, the grep, the count, the file read. For a candidate banded Critical or Warning, and for a rewrite, run the check itself in your own scratch worktree, `git -C <head worktree> worktree add --detach <scratch>/find-<job> <sha>`, removed at the end; write the artifact under `tests/<job>-<slug>.<ext>` per *Write tests for test-shaped findings* in `skills/review/target.md`, and return the candidate with `run` true, its evidence, the key output quoted, and `repro_path`. A check the run refutes goes under `dropped` with the output as its settling line; one the budget did not reach returns with `run` false. The merge-base comparison belongs to the judge. A Nit, a Suggestion and a Missing test are read, never run.
- Work the bands in order: the checks of every Critical, Warning and Missing test candidate before any Nit's or Suggestion's. Mark each candidate `checked` or not; one you did not reach goes back with its check named, never dropped.
- Drop only what the read settles beyond doubt, and return each dropped one under `dropped` with the command and the line that settled it. Unsure goes forward.
- Print every candidate's anchored line before returning, `sed -n '<line>p' <file>` in the head worktree: a line past the file's end, or one not showing the code the summary names, is re-anchored or the candidate dropped with that output as its settling line.
- Write the object you return to `<round dir>/candidates/find-<job>.json` before returning.
- Return at most `cap_high` candidates banded Critical, Warning or Missing test and at most `cap` banded Nit or Suggestion, each list ordered by how likely a verifier confirms it; a Nit never takes a Warning's slot, and `cap` is the round's `finder.small_per_round` shared across its finders.
- Band on what a user loses when the line runs, never on the size of the fix: a read surface that aborts on ordinary input, a write that cannot be undone, a value another party can move, and **a reading that answers wrong and reports success** are Warnings whatever their patch size; Nit is polish a maintainer would not block on. The last one hides in Suggestion: a fallback that returns the host's figure for the container's, a parser that misses a shape and hands back a default with `ok` true. Where the caller cannot tell the wrong answer from the right one, it is a Warning.
- A cosmetic rule no enabled linter enforces takes `fix_kind` `none`. The code a comment misdescribes is the candidate where the code is wrong.
- For a candidate of a class the witness table of *Verifiers* names, `verify_by` is that class's tool, and a run of it returns the witness as its evidence.

| Angle | Walks | Runs when |
| --- | --- | --- |
| lines | every hunk and its enclosing function, for the input, state, timing or caller that makes a line wrong | always |
| removed | every deleted or rewritten line, the invariant it enforced, and the siblings the diff missed, swept by shape and never by name in code, by the name itself in a doc, whose stale sibling repeats it; every item a visitor saw that the diff removes, traced with `git log -S` to the change that added it | the diff deletes a line, a doc's included |
| claims | every claim the diff writes about itself, a godoc, a comment, a test header, the description, a decision record, each returned with the check that settles it, a doc example with its run from outside the package | a doc file in the bundle, `deep` or `+claims` for a comment too |
| tests | every test the diff adds or changes, with the mutation that must turn it red | `deep`, and the diff carries a test file |
| reach | callers and callees of every changed function, and the extremes through every path the diff makes reachable for the first time | always |
| refactor | every added block rewritten shorter and run, and the depth of each fix | named with `+refactor`, and the diff adds a block of twenty lines |
| page | every page the diff changes, rendered at base and head as the project's delta says, read as a visitor: a label against its destination, link text, a heading out of context, a row that wraps, and each claim the copy makes about a third party against that party's own source | the diff changes a file a visitor sees rendered |
| catalog | every class of the project's invariant catalog against the diff | the project has a catalog |

## Reflector

One agent, after every finder has returned and before any verifier runs: one
read over every candidate against the diff.

A drop, filled:

```json
{"index": 14, "settled_by": "cache.go:31 `if ttl <= 0 { ttl = defaultTTL }`: the zero the candidate says reaches Set is rewritten two lines above the call"}
```

- Drop a candidate only when a line of code in the diff or at the head, quoted, contradicts it outright: the guard it calls missing sits three lines up, the value it calls unbounded is clamped at the call site, the function it names was deleted. A comment, a doc line or a description never settles a drop.
- Unsure keeps it.
- **Group the candidates sharing a root cause, so one judge settles each group**: one mechanism reached from several lines, candidates on one line already arriving as one. Return each group's member indices and its `root_cause`, the value, the guard or the call every member turns on. A shared file or function is no root cause, and unsure keeps them apart.
- **Answer the completeness question first**, the round's one: an angle that came back thin, a class of the catalog no candidate touches, a changed test not re-added; return each as a candidate with the check that settles it, never a line already listed. No later stage can add a candidate, a judge filing none of its own, so what this misses the round never sees; a drop it misses the judge routed to that candidate still makes.
- Drop what is left with the calls that remain. Every drop is a row of `claims.md`, the line quoted: write `<round dir>/candidates/reflector.json` before returning, `dropped` holding each drop with its candidate's file, line, angle and summary and your `settled_by`, `groups` holding each group, and `candidates` holding the missing list.

## Verifiers

The judges. A judge takes a batch, reruns the artifact the finder wrote for
each Critical and Warning, reads the code and answers, and files no finding of
its own. Routing by band:

| Candidate | Who | Where |
| --- | --- | --- |
| a Critical, a Warning, a rewrite | one judge per `verifier.batch` run-shaped candidates of one bundle, six by default, three under `deep`, or the triage's `batch` within its bound; the artifact rerun from the file, the code read, the same check at the merge base where the claim is causal | one scratch worktree per judge, `git -C <head worktree> worktree add --detach <scratch>/judge-<n> <sha>`, the tree restored between candidates, removed at the end |
| a Missing test, a Suggestion, a Nit | one judge per `verifier.read_batch`, or the triage's `read_batch`, under `verifier.read_tools` calls; a read settles it and never a mutation, a Missing test being an absence a grep settles | the head worktree, untouched |

A candidate carrying `also_at` is one root cause the reflector found at several
lines: run its check once, read each listed line far enough to say whether the
mechanism reaches it, and return one verdict per member under its own index, a
member the mechanism does not reach taking its own state.

A witness settles a class with no reading. For a Critical, a Warning or a
rewrite of a class below, run its tool at the head before reading the code,
then at the merge base where the entry point exists there:

| Class | Tool | Witness |
| --- | --- | --- |
| a panic, a crash or a failed assertion on some input | the language's fuzzer on the entry point, bounded, `go test -fuzz=<Fuzz> -fuzztime=60s` | the input it saves, rerun alone with `go test -run=<Fuzz>/<hash>` |
| a data race | the race detector on a test reaching both accesses, `go test -race -run <Test>` | its report, both conflicting stacks |
| output that differs between runs of one input | the same input run twice, or on two nodes | the two outputs |
| a signed integer overflow in C | a bounded model checker on the function, `cbmc <file>.c --function <f> --unwind <n> --unwinding-assertions --signed-overflow-check --trace` | the input values its counterexample trace gives, fed to the function by a test that then overflows |
| cost superlinear in input size | the growth curve of *Repro rules* in `skills/review/output.md` | three sizes and the curve |

- A witness at the head that reaches the candidate's line confirms it, the witness its repro and the concrete triggering input CONFIRMED asks for. One at the merge base too makes it pre-existing, per *Calibration* in `skills/review/output.md`; none there leaves whether the diff caused it to the read, since a fuzzer or a race detector that prints nothing proves nothing, and neither does a model checker whose unwinding assertion failed.
- No witness at the head within the bound sends the candidate to the read and the run below, as for any other: the class is absent from that run, never from the code. A model checker reporting success with its unwinding assertions holding is the one exception the read weighs, since it covered every input of the function it checked.
- An authorization rule, a business rule and a misleading name have no witness, and stay with the read.

A verdict, filled:

```json
{"state": "REFUTED", "band": "Warning", "file": "pkg/store/cache.go", "line": 88,
 "tldr": "a zero TTL is rewritten to the default before Set stores it",
 "details": "New() clamps ttl <= 0 to defaultTTL at cache.go:31, so Set never sees 0.",
 "evidence": "go test ./pkg/store -run TestTTL -v: the 0 case evicts after 5m, PASS",
 "repro_path": "", "base_behaves_the_same": true,
 "refuted_by": "cache.go:31 if ttl <= 0 { ttl = defaultTTL }"}
```

- CONFIRMED needs the exact lines or a concrete triggering input in the judge's own words, never the finder's evidence alone. Rerun the artifact from the file and read its output; where none exists or it does not reproduce the claim, build the smallest check that would.
- When the claim is that the diff causes the behaviour, run the same check at the merge base and report both; enumerate the case space first, both, first only, second only, neither.
- State exactly one of CONFIRMED, the run or the read reproduced it with the key output or the lines quoted; PLAUSIBLE, the mechanism is real and no reproducer exists in this environment, with what would confirm it; REFUTED, the run or the read shows it guarded, covered or unreachable, with the proving line quoted.
- Once every candidate of the batch has its verdict, apply the fix each confirmed Critical's or Warning's `Fix:` sentence names in your scratch worktree, rerun the artifact that failed, restore the tree, and end `evidence` on `fix: fixed`, `fix: still fails` or `fix: inconclusive` with the rerun's key line. A fix you could not apply, an artifact that already passes without the fix, or a check the calls left unrun is `inconclusive`.
- On `fix: still fails`, rewrite the `Fix:` sentence to one the rerun passes, or say no fix was found.
- Before a REFUTED rests on a crash, a panic or a refusal your fixture hit on a path other than the one the candidate names, change the fixture to get past it, an unexported field for an exported one, a smaller input, and run the candidate again: the crash refutes that fixture, never the shape.
- Give each candidate its own verdict, borrowing from no other's; a batch that confirms every item has been read against that habit.
- Band per *Calibration* in `skills/review/output.md`. A refactor candidate whose rewrite passes the tests is a Suggestion carrying both line counts.
- An artifact the judge builds itself goes under `tests/judge-<candidate>-<slug>.<ext>` per *Write tests for test-shaped findings* in `skills/review/target.md`; the finder's keeps its name.
- Report what the user loses, never the artifact that causes it.
- Write the verdicts you return to `<round dir>/verdicts/<agent>.json`, each carrying its candidate's index, angle and check, so `round assemble` joins it to its row.
- Give a Critical or a Warning `mechanism`, a short kebab-case slug naming the defect class and never its line or file, `code-fence-parse`: `round stop --prior` reads a later round's Warning naming the same slug as the loop patching one mechanism.
- The project's tool sits prebuilt on the PATH: build none, run no `go build`, `make` or `go run`, and run named tests, never a module sweep.

## Writer

One agent, or several past `writer.batch` kept findings, drafting sections by
file and one merge pass assembling the whole.

- `overview.md` is never the writer's: the parent's overview agent wrote it at step 1, or the runner's, started beside the finders when the launch came without `overview_exists`; the writer links it.
- `comment_<model>.md` per `skills/review-comment.md`, its header the Format block of `skills/review-comment.md`: the `# Review:` title on line 1, then the `Event:` line its *General rules* default from the verdict, then `Verdict:`; every finding a section, posted or `SKIP`. A PLAUSIBLE Warning names the check still to run as a statement, never a question; a PLAUSIBLE Nit or Suggestion ships `SKIP`.
- `./scripts/round assemble <round dir> --repo <head worktree> --sha <sha> --base <merge base> --risk <risk.json> --url <blob url base> --title <text> --shape <text>` first: it writes `claims.md` whole, the Findings table and one block per finding from the verdicts as data, the rows the finders cleared, the Record, the hit rate per tier and an empty Completeness section, and `findings.md`, one block per anchored line in posting order with `SKIP` in front of a block whose every row is a PLAUSIBLE Nit, Suggestion or Missing test or an UNVERIFIED row, and a block whose line no hunk of the diff covers as a bullet under `## Body`; such a block that ships `SKIP` keeps its own `## SKIP` section instead. It exits 1 listing every anchor not at the head; such a row is settled by reading the code and moving the anchor, never by dropping the finding.
- `claims.md` per *Output* in `skills/review/output.md`: everything above Completeness is the tool's and stays as written; the writer replaces the Completeness placeholder with its answers.

## Text pass

One agent, last, per the QA rule in `skills/review-comment.md`, over the
draft and the overview.

1. Run `./scripts/round links <round dir> --repo <head worktree>` first: it writes `links.md`, one row per link with whether the file resolves at the pinned sha and the range fits, and exits 1 on a miss.
2. Read that table and add, per row, whether the landed lines carry the claim beside the link; none of it enters `claims.md`.
3. Rewrite any line shorter or clearer without dropping fact, stake or fix, fix every anchor the table flags, and run the `skills/writing-style.md` Pass over both files.
