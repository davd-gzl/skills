#!/usr/bin/env bash
# Copy only the objects reachable from the two reviewed commits into a new view.
set -euo pipefail
source_tree=$1 head=$2 base=$3 out=$4
oid='^([0-9a-f]{40}|[0-9a-f]{64})$'
[[ $head =~ $oid && $base =~ $oid && -d $out && -z $(ls -A -- "$out") ]] || {
  echo "review-trees: expected two full commit IDs and an empty output directory" >&2
  exit 2
}
export GIT_NO_REPLACE_OBJECTS=1 GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
bare=$out/repo.git
format=$(git -C "$source_tree" rev-parse --show-object-format)
git init -q --bare --template= --object-format="$format" "$bare"
git -C "$source_tree" rev-list --objects --no-object-names "$head" "$base" |
  git -C "$source_tree" pack-objects -q --stdout |
  git --git-dir="$bare" index-pack --stdin >/dev/null
shallow=$(git -C "$source_tree" rev-parse --path-format=absolute --git-path shallow)
if [ -f "$shallow" ]; then
  git -C "$source_tree" rev-list "$head" "$base" > "$out/commits"
  awk 'NR == FNR { commits[$0]; next } $0 in commits' "$out/commits" "$shallow" > "$bare/shallow"
  rm -- "$out/commits"
  [ -s "$bare/shallow" ] || rm -- "$bare/shallow"
fi
git --git-dir="$bare" update-ref refs/heads/head "$head"
git --git-dir="$bare" update-ref refs/heads/base "$base"
git --git-dir="$bare" worktree add -q --detach "$out/head" "$head"
git --git-dir="$bare" worktree add -q --detach "$out/base" "$base"
