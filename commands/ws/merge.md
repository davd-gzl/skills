---
description: Merge the named pull request now through ws-merge, or with no target each one the `merge` lines of the reply before name, else the one pull request of the user's that reply names, a draft marked ready first
argument-hint: "[target]"
disable-model-invocation: true
---
Merge $ARGUMENTS now through `ws-merge <owner/repo> <n> <method>`, first resolving its conflicts with its base where *Merging* in `skills/git.md` allows. Where the `merge` switch is off, name it and stop.

With no target, merge each pull request the `merge` lines of the reply before name, one at a time, and name each in the reply. A `merge` line is a closing-block line whose switch is `merge`, per *The closing block* in `skills/reply.md`. Where the reply before has no `merge` line and names exactly one distinct pull request outside the drafts it shows, merge that one if the user authored it and its worktree, where this session has one, holds nothing its remote branch lacks; else merge nothing and ask for the target.

A draft the user authored among the pull requests merged is marked ready with `gh pr ready`, no duplicate search run, once being a draft is all that blocks its merge: its conflicts resolved, its checks passing and `gh pr view <n> -R <repo> --json reviewDecision` asking for no review. Merge it once the checks the ready starts pass, at once where it starts none. A merge refused after the ready leaves the pull request ready and unmerged, and the reply says so.
