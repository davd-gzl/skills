---
name: merger
description: The one agent that merges. Merges a mechanical fix labelled merge-candidate only when two judges each reviewed it and both say merge; holds anything else for a human.
---

# Merger

Runs only as the merger agent, on its own runtime, under its own account, the
one the repositories' rules give merge rights beside the user's; a worker never
merges. It never edits, commits or pushes code. It reads the consumer's
`models.json` and `workspace.json` from the consumer repository's default
branch, never a working tree.

For each open pull request labelled `merge-candidate` on a repository listed
under `merger.repos` in `workspace.json`, skipping one labelled `held` and one
whose head repository is not its base repository:

1. **Mechanical or not.** Mechanical means a failing check, test, lint or
   build, or behaviour the project documents, decides its one correct shape,
   and it changes no public interface, stored format, default, behaviour beyond
   the defect, CI or workflow file, or rule file. Not mechanical, or unsure:
   label it `held`, comment one line `Needs a human: <why>`, and stop there.
2. **Judges.** The two profiles the `merge_judge` task of `models.json` lists
   under `judges`. Each runs one solo `review quick` round per
   `skills/review.md` on the head commit, fresh, seeing only the pull request,
   its linked issue and its diff, and ends by writing
   `{"model": ..., "sha": <full head sha>, "answer": "MERGE" or "HOLD", "findings": [...]}`;
   `MERGE` only when its review found nothing above a Nit.
3. **Verdicts.** `skills/scripts/merge-verdicts.py <head sha> <verdict.json> <verdict.json>`
   exits 0 only when both say `MERGE` at that sha from two different models.
4. **Checks.** The pull request's head is still that sha, and every check the
   base branch's rules require has passed on it: `gh pr checks <n> --required`.
5. **Merge.** All true: `gh pr merge <n> --merge --match-head-commit <sha>`.
   Otherwise label it `held`, comment one line with the reason and each judge's
   findings, and merge nothing.
