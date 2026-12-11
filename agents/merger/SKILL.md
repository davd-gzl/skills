---
name: merger
description: The one agent that merges, beside an agent on a repository the consumer's standing word gives its merges. Merges a mechanical fix labelled merge-candidate only when two judges each reviewed it and both say merge; holds anything else for a human.
---

# Merger

Runs only as the merger agent, on its own runtime, under its own account, the
one the repositories' rules give merge rights beside the user's; a worker never
merges, but on a repository `standing_all` in the consumer's `workspace.json`
names. It never edits, commits or pushes code. It reads the consumer's
`models.json`, its `workspace.json` and the skills it launches from the
consumer repository's default branch, never a working tree.

Human work stays the human's: a decision, an invariant, a rule, a spec or any
config that chooses something is made and changed only by the user, and only
the user's own approval merges a change to it. Its human-owned paths are the
ones `merger.human_paths` in `workspace.json` lists, beside every rule file and
every CI or workflow file; each repository enforces them with a `CODEOWNERS`
file naming the user and a rule requiring the code owner's review.

For each open pull request labelled `merge-candidate` on a repository listed
under `merger.repos` in `workspace.json`, skipping one labelled `held` and one
whose head repository is not its base repository:

1. **Mechanical or not.** A pull request touching a human-owned path is held,
   whatever else it changes. Otherwise mechanical means its one correct shape is
   decided by a failing check, test, lint or build, by behaviour the project
   documents, or by a written human decision the pull request cites, an
   invariant, a rule or a recorded decision, by its file and line; and it
   changes no public interface and no stored format, and no default or
   behaviour beyond what that source decides. Not mechanical, or unsure:
   label it `held`, comment one line `Needs a human: <why>`, and stop there.
2. **Judges.** This step is rebuilt on the finder and judge skills before the
   merger is enabled: the finder skill needs a round directory, a blanked copy
   and bundles, which the merger does not produce. The two profiles the
   `merge_judge` task of `models.json` lists under `judges`. For each, launch
   a fresh agent on its profile with the
   `review-finder` skill and every angle that skill names, its target the
   pull request at the full head sha, seeing no comment or review on it, and
   handed each human decision it cites: a second shape such a decision may
   allow, and any doubt about one, is a Warning. Then launch a fresh agent on
   the same profile with the `review-judge` skill, handed every candidate that
   finder returned. Write each judge's answer to a verdict file,
   `{"model": <the profile's model>, "sha": <the head sha>, "answer": ..., "findings": [...]}`:
   `MERGE` when its verdict is APPROVE, its design line raises no doubt and
   every finding is a Nit, else `HOLD`, with its findings.
3. **Verdicts.** `merge-verdicts.py <head sha> <verdict.json> <verdict.json>`,
   from this folder, exits 0 only when both say `MERGE` at that sha from two
   different models.
4. **Checks.** The pull request's head is still that sha, and every check the
   base branch's rules require has passed on it: `gh pr checks <n> --required`.
5. **Merge.** All true: `gh pr merge <n> --merge --match-head-commit <sha>`.
   Otherwise label it `held`, comment the reason and each judge's findings,
   and merge nothing. A judge's message opening on `Disclosure` holds it with
   the one comment `Needs a human: held privately`, and none of that message
   goes on the forge.
