---
description: Merge the named pull request, a draft marked ready first
argument-hint: "[target]"
disable-model-invocation: true
---
Merge $ARGUMENTS, first resolving its conflicts with its base where *Merging* in `skills/git.md` allows.

A draft the user authored and the arguments name is marked ready with `gh pr ready`, no duplicate search run, once being a draft is all that blocks its merge: its conflicts resolved, its checks passing and `gh pr view <n> -R <repo> --json reviewDecision` asking for no review. Merge it once the checks the ready starts pass, at once where it starts none. A merge refused after the ready leaves the pull request ready and unmerged, and the reply says so.
