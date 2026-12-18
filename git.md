---
name: git
description: Use when a turn will commit, push, sync a checkout, check out a branch or clone a repository again, resolve a stale branch, or touch a submodule or worktree in this workspace. Covers the identity every commit takes, where a push goes, and what git does silently and reports as success.
---

# Git in this workspace

A push goes through the layer above, per Invariants 1 and 3 of
`skills/core.md`: from the sandbox through `ws-push`, which pushes to
`origin`, and outside it through the commands below.

## Commit identity

Commit with `./scripts/commit -m <message> <path>...`, `-C <repo>` for another
tree: it reads the destination's visibility and sets the author and committer
to the user's own handle for a public destination, or to a machine handle tied
to no account for a private one, overridden in `identities.overrides` of the
consumer's config.

Pin the identity in every checkout with `./scripts/identity --write`, since
`git rebase`, `git commit --amend` and a bare `git commit` take whatever the
machine holds. Rebase an unpushed commit onto a moved remote with
`./scripts/commit -C <repo> --rebase-onto <remote>/<branch>`, which keeps the
destination's handle.

A commit applying a fix a reviewer proposed takes their fix as written and
credits them with a `Co-authored-by: <name> <<id>+<login>@users.noreply.github.com>`
trailer, `gh api users/<login> --jq '.id,.name'` printing both. Invariant 7
bars a trailer naming a model.

The machine's global identity is the private handle, so a machine identity in
either field of a public commit is co-authorship in another shape. Check with
`git log -1 --format='%an <%ae> / %cn <%ce>'` before pushing, and
`./scripts/identity --audit <n>` names every commit made under neither
handle; leave past commits as they are.

## Sync a checkout

Before the first task in a checkout and before reading any state out of its
tree. `./scripts/sync.sh` does not reach inside a submodule.

1. Enter the checkout. `git remote -v` there, and fetch every remote it lists.
2. `git rev-list --left-right --count HEAD...<remote>/<branch>` per remote: the
   commits only on HEAD, then the commits only on the remote.
3. Decide which remote is canonical, where the project actually develops,
   often `upstream`, not `origin`.

Take the distant version: where both numbers are nonzero, reset the local
branch onto the remote rather than merging or rebasing. This is the one reset
allowed. Report after it every commit and file it dropped, and whether the same
content survives on the remote under another sha.

When the tree you tested carries another session's uncommitted edits, run the
suites again on the commits alone before the push, in a worktree at the new
HEAD, `git -C <checkout> worktree add --detach <path> <sha>`, removed after.

Stage the paths the turn touched, never the whole tree, and read
`git show --stat` before pushing. Run the CI locally first, per *Fix* in
`skills/change.md`. Where a file you commit also holds another session's
uncommitted hunk, commit your hunks alone and leave theirs in the tree.

## One branch, one worktree

Before checking out a branch other than a default one, by `git worktree add`,
`git checkout`, `git switch`, `gh pr checkout` or a new clone, run
`./scripts/branch-holders <branch> --repo <a checkout of the repository>`. It
lists each worktree in any clone that holds the branch. On exit 1, check out
nothing: ask the user which copy to work in, or, in a subagent, return the
list. When `here` is the only line besides `pinned` ones, work there. Never
stash, clean or revert the edits in a listed copy. On exit 2, fix the call it
names and run it again.

## Where a push goes

**A pull request's branch lives in its head repository, a fork whenever
`isCrossRepository` is true.** Read
`gh pr view <n> -R <upstream> --json headRepositoryOwner,isCrossRepository`
before the push. A 403 there is the wrong destination before it is a missing
permission.

1. The token can write it and the repo is the user's: straight to the default
   branch, no pull request; `skills/`, below, and any change the consumer's
   `AGENTS.md` sends to a pull request excepted.
2. Refused, or not the user's repo: push a branch, and open the pull request
   through `ws-pr <change dir>`.
3. Creation refused: give the `compare/...?expand=1` URL.
4. The canonical remote refuses: push to the fork, open across forks.

Push a pull request's branch with `-u`, `git push -u <head remote> HEAD:<branch>`,
so the editor's pull request view links it. New commits go on top of a pushed
branch; a squash folds only the commits the remote lacks, and one reaching
below the pushed tip is a force push, named as one first.

**A change to `skills/` goes on a branch of its own in its own worktree,
`git -C skills worktree add <scratch>/skills-<branch> -b <branch> origin/main`,
pushed with `-u` and opened as a pull request, never straight to its `main`.**
A session's `skills/` changes share that one branch and pull request. The
workspace's `skills/` stays on `main`, and its pin moves in the workspace
commit after that pull request merges, `skills at <sha>: <what it carries>`.

## The parent races other sessions

Another machine pushes to this workspace mid-turn, so a push refused as
non-fast-forward is the normal case. `./scripts/sync-push.sh '<subject>'
<path>...` commits the named paths, rebases over what landed, retries, and
carries the other session's uncommitted files across the rebase. Stop on a
conflict and report the files.

## Submodules

A submodule sits on a detached HEAD; `skills/` takes its own branch instead,
per *Where a push goes*.

- **Push a submodule commit in the command that makes it.** A detached-HEAD
  commit is referenced by nothing, and the parent's next `submodule update`
  drops it from `git log`; it survives in the submodule's `git reflog`. Where
  the push is denied, commit on a branch there instead.
- **Push it as `git push origin HEAD:main`**, then
  `git branch -f main origin/main`: the submodule's own `main` is usually stale.
- Restore a checkout to its default branch after working in it.

## Commands that lie

- Brace every `<sha>:` argument. Under zsh `git show $c:review.md` expands as
  `${c:r}` plus `eview.md`; write `"${c}:review.md"` and
  `"${sha}:refs/heads/${b}"`.
- Loop over a literal list or an array: zsh does not split an unquoted `$VAR`,
  so `for n in $N` runs once on the whole string.
- Read a push's own exit status: piped into `sed` or `tee`, a refused push
  still lets the script report success. Push every refspec of one remote in a
  single `git push --atomic`.
- `gh pr edit` exits 0 on a token scope failure and sends nothing. A body goes
  up through `./scripts/pr-body-apply`, any other field through
  `gh api -X PATCH repos/<owner>/<repo>/pulls/<n>`, read back after.

## Merging

**Merge with `git merge --no-commit --no-ff`**, so the editor lists the
conflicted files and a conflict that needs the user waits there. Run the check
of *A stale branch* first.

A conflict is mechanical unless one side's behaviour cannot survive the other:
the base removed what the branch is built on, or two edits set one value
differently. Resolve a mechanical one keeping what each side meant, run the
checks the branches ran, and commit once they pass, unless
`skills/consent.md` holds project code uncommitted until its push. A defect
the merged result shows reaches the user as that defect, and so does code
rewritten beyond the conflict hunks to fit the base. On `/ws:merge` of the
user's own pull request whose head repository is theirs, do this in a worktree
at its head, push the merge commit, and merge through `ws-merge` once checks
pass on it. Where a check still fails, nothing is pushed: the merge commit
stays in the worktree and the reply names the failing check.

For a conflict that needs a design decision, stop and report the files: what
each side wants, why they differ, and what each resolution costs. No
`git checkout --ours` or `--theirs`. Apply and commit the user's pick; nothing
is pushed or merged on `/ws:merge` until the user types `/ws:merge` again.

## A stale branch

Before resolving conflicts, check whether the canonical branch already shipped
the feature: read the merge-base-to-canonical log for the files the branch
touches, and grep for the API it adds under every plausible spelling. A
superseded branch is reported as such; closing it is the user's call.

## After a final action

Bring `pr-body.md`, `issue.md`, the change `README.md` with its `Status:` and
`Head:` lines, and the `checkout/` gitlink up to match what landed.
