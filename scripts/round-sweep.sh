#!/usr/bin/env bash
#
# Removes every worktree a round left under its scratch directory, whatever each stage did with
# its own. A finder or a judge that stops early, runs out of budget or errors never reaches its
# own `worktree remove --force`, and the trees are about 150MB each: on one round a verifier died
# with "No space left on device" because earlier rounds' trees were still there.
#
# The round runner cannot do this. A workflow script has no filesystem access, so the sweep is
# the parent's, run at the close of every round whatever the round returned.
#
#   ./scripts/round-sweep.sh <head worktree> <scratch dir> [--dry-run]
#
# Only paths under <scratch dir> are touched, never the head worktree and never a tree with a
# change, so a round running beside this one keeps its trees
# and the persistent .worktrees/ at the workspace root is out of reach: that set is the
# workspace's own to prune.
set -euo pipefail

repo=${1:-}
scratch=${2:-}
dry=${3:-}
[ -n "$repo" ] && [ -n "$scratch" ] || { sed -n '2,13p' "$0" | sed 's/^# \?//'; exit 2; }
[ -d "$repo" ] || { echo "round-sweep: no worktree at $repo" >&2; exit 2; }

# An absolute prefix with one trailing slash, so /tmp/x never matches /tmp/xy.
scratch=$(cd "$scratch" 2>/dev/null && pwd) || { echo "round-sweep: no scratch at $2, nothing to sweep"; exit 0; }
prefix="$scratch/"
head=$(cd "$repo" && pwd)

removed=0
freed=0
while IFS= read -r line; do
  case "$line" in worktree\ *) path=${line#worktree } ;; *) continue ;; esac
  case "$path" in "$prefix"*) ;; *) continue ;; esac
  # The head worktree and any tree with a change are the user's work, never scratch.
  [ "$path" != "$head" ] || continue
  if [ -n "$(git -C "$path" status --porcelain 2>/dev/null)" ]; then echo "kept $path: it has changes"; continue; fi
  size=$(du -sm "$path" 2>/dev/null | cut -f1) || size=0
  if [ "$dry" = "--dry-run" ]; then
    echo "would remove $path (${size:-0}MB)"
  else
    git -C "$repo" worktree remove --force "$path" 2>/dev/null || rm -rf "$path"
    echo "removed $path (${size:-0}MB)"
  fi
  removed=$((removed + 1))
  freed=$((freed + ${size:-0}))
done < <(git -C "$repo" worktree list --porcelain)

[ "$dry" = "--dry-run" ] || git -C "$repo" worktree prune
echo "round-sweep: $removed worktrees under $scratch, ${freed}MB, $(df -h / | awk 'NR==2 {print $4}') free on /"
