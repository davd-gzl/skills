# Checking a candidate

What a finder's check must show before a candidate goes back. Read before the
first check of a round.

## Per framing

A finder that runs no check writes each check below under `verify_by`, a
`git log -S` trace and a render included, and a judge runs it.

- A and B: feed a path the diff makes reachable for the first time its
  extremes, and its own read-back. When a setter, a decoder or a write path
  starts working, send the type's maximum, zero, empty and a foreign unit
  through it and follow each to the reader that consumes it; then read the
  record out and write it back whole: a field that reads as one value and
  stores another is rewritten by the next full save. For any bound or fixture
  the diff adds, run its sibling shapes too: slice for array, aliased for
  fresh, a discarded binding for a named one.
- A guard the diff adds that reads a setting runs at each value a deployment
  sets for it, never only the code default: a guard tuned to the default can do
  nothing where a network overrides it.
- A silent fallback where a person has to decide is a candidate. Where code
  cannot satisfy a rule and quietly returns the old value, the state that needs
  a person belongs in the return, a flag beside it or an error. A lookup into a
  fixed list, `list.index(value)` and friends, raises on a value the list lost
  and takes every read of that record down with it.
- A, on removed code: sweep again, by shape, any class the diff removes or rewrites one
  member of. Grep the package for the return type, the signature, the sentence
  or the pattern that member had, never its name. In a doc the stale sibling
  repeats the name: grep every doc for each symbol the diff rewrites.
- A, on removed code: for every item a visitor saw that the diff removes, a
  listed entry, a card, a link, name under `verify_by` a `git log -S` trace of
  its line at the merge base, for the judge to read the change that added it:
  one added at someone's request is a candidate naming that change.
- tests: `scripts/test-check` checks the tests a Go change adds. On any other
  change, a test the diff adds is checked only where a candidate names it,
  its `verify_by` the mutation that should turn it red: revert the fix, swap
  the configuration the test claims to pin, plant a sentinel panic in a body a
  comment says runs. A test still green after that pins nothing, and neither
  does a test body a runner never executes, or an assertion a helper makes
  true by construction.
- page: render every page the diff changes at the merge base and the head, at
  1280 and 1440 wide; a row of buttons or cards that wraps or misaligns at
  either width is a candidate. Measure the wrap from the DOM, each item's box,
  never by reading a screenshot back: save each one under the round's `tests/`
  and open only the one a candidate cites. Check every statement the copy
  makes about a third party against that party's own release notes or site
  today.
- claims: check every claim the diff writes about itself. Grep each symbol,
  count each number, run each test the prose says catches something, run each
  shape the prose calls bounded or harmless. A claim that fails anchors a
  candidate on the code, or on the comment where the code is right.
- Code that cannot run is a candidate, never a reason to drop one: an
  impossible guard, an unreachable branch, a default the type forbids. Its fix
  is the removal, naming every site the removal touches.

## Running a check

- Run the read-shaped half of `verify_by` for every candidate yourself: the
  grep, the count, the read.
- A finder on a framing runs no test and builds no repro: it names that check
  under `verify_by`, and a judge runs it. A bound finder runs the check of
  each bound it carries in its own scratch worktree, `git -C <head worktree> worktree add --detach
  <scratch>/find-<job> <sha>`, removed at the end, through `review-sandbox`
  where the master put it on your path. Write the artifact per *An artifact*
  below, whole in one Write, editing it only after a run fails, and return the
  candidate with `run` true, the key output quoted in `evidence`, and
  `repro_path`.
- A check the run refutes goes under `dropped` with its `settled_by`, the
  output that settled it. One the budget did not reach returns with `run`
  false and its check named, never dropped.
- Print each candidate's anchored line, `sed -n '<line>p' <file>` in the head
  worktree. A line past the file's end, or one not showing the code the
  summary names, is re-anchored, or the candidate dropped with that output as
  its `settled_by`.

## Every check

What a finder that runs checks, a bound finder, does on each.

- **Save the tree before the first mutation, `git diff > <scratch>/fixes.patch`,
  and restore with `git checkout -- <dir> && git apply <scratch>/fixes.patch`.**
  A bare `git checkout -- <dir>` reverts the whole branch.
- Enumerate the case space before writing the candidate. Two sets that must
  agree give four cells: both, first only, second only, neither. The neither
  cell is usually the live one.
- A reachability claim is proved by construction, never by survey. Build the
  smallest artifact that would fail if the claim were false and run it from
  outside the boundary the claim is about: never a test that builds its own
  victim, never a grep for existing instances.
- Treat every bound or leak claim as quantitative: name the quantity, vary what
  claims to bound it, confirm they track.
- Sweep for callers and consumers over the whole tree, never the diff's own
  directory.
- Two files carrying the same line are not the same file. A claim that released
  code shares a defect names the revision it was read at.
- Vary the conditions before naming them. A candidate that holds under one
  shape and not another says which, having tried both; a second condition that
  changes no verdict once tried is dropped from the rest.
- When a baseline run kills a candidate, drop it. Never keep the conclusion and
  attach a new rationale.
- Browser behaviour needs a browser, and headless is not one: run it headful on
  a virtual display, `xvfb-run -a`. A synthetic event is a probe for which
  listener fired, never a run of what a user drives.
- Confirm a symbol exists with the project's own compiler or linter, sanity
  checked first with a bogus symbol.
- Reproduce a red check on the merge commit with the base, never on the head
  alone: the check ran on the merge its job log names.
- Show a cost by its growth with its input, never by exhausting a machine.
- Report what the user loses, never the artifact that causes it: name the
  action that stops working, for whom, and where.

## An artifact

`review-sandbox` shows the round directory read-only, so copy the artifact
into `tests/` yourself, outside the sandbox, as a regular file.

Write it under `<round dir>/tests/find-<job>-<slug>.<ext>`, its header the
commands that run it from a plain clone, verbatim. It asserts the state
after the fix, never the bug's current output, and pairs the defect with the
baseline it breaks in one assertion, the current expectation active and the
fixed one commented, each labelled. A test waiting on async work polls its
condition under a timeout, never a fixed sleep.
