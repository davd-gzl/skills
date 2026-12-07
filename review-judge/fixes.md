# Fixes

Read once your batch has its verdicts.

## The fix check

For each CONFIRMED Critical or Warning, apply the fix its `Fix:` sentence in
`details` names, in your scratch worktree, rerun the artifact that failed,
restore the tree, and set `fix` to `fixed`, `still fails` or `inconclusive`
with the rerun's key line. A fix you could not apply, an artifact that already
passes without the fix, or a check the budget left unrun is `inconclusive`. On `still fails`, rewrite the `Fix:` sentence to one the
rerun passes, or say none was found.

## The patches, on the author's own round

Only where the master names the round as the author's own, and only in a
scratch worktree, never in a batch you judged by reading: write the fix of
each CONFIRMED finding of your batch as `<round dir>/fixes/<index>.patch` with
`git diff`, each made over your batch's patches before it in index order.
Other judges run beside you, so the Own PR loop applies every patch in index
order and fixes by hand one that no longer applies, and a finding with no
patch from its `Fix:` sentence:

- a mechanical fix, whatever its band, a comment, a doc, a test, a name, dead
  code, as `<index>.patch`;
- a fix that changes what the code does, only once your fix check sets `fix`
  to `fixed`, as `<index>.behaviour.patch`, which the loop of
  `skills/review/own-pr.md` applies unasked.
