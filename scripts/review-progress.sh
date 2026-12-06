#!/usr/bin/env bash
# One progress line for a running review workflow, from its journal and the round's own directory.
#   ./scripts/review-progress.sh <workflow-dir> [plan-minutes] [round-dir]
#
# Reports the stage the round is in and what it has written, ahead of any count of agents: a
# resume replays its cached prefix in seconds, so an agent count reads near done while the one
# stage the resume exists to run has produced nothing, and the artifacts on disk cannot lie that
# way. Pass <round-dir> to get the stage; without it only the counts and the clock are printed.
set -euo pipefail
dir=$1; plan=${2:-33}; round=${3:-}
j=$dir/journal.jsonl
[ -f "$j" ] || { echo "no journal at $j"; exit 1; }
started=$(grep -c '"type":"started"' "$j" || true)
done_=$(grep -c '"type":"result"' "$j" || true)
first=$(stat -c %W "$dir" 2>/dev/null || stat -c %Y "$j"); [ "$first" = 0 ] && first=$(stat -c %Y "$j")
elapsed=$(( ( $(date +%s) - first ) / 60 ))
remaining=$(( plan - elapsed )); [ "$remaining" -lt 2 ] && remaining=2

# The stage, from what the runner has written, latest state first.
stage_of() {
  local r=$1
  # Past the judges the runner has returned: round assemble writes claims.md, then the master drafts.
  compgen -G "$r/comment_*.md" > /dev/null && { echo "the master's draft"; return; }
  [ -f "$r/claims.md" ] && { echo "assembled"; return; }
  [ -n "$(ls -A "$r/verdicts" 2>/dev/null)" ] && { echo "verify"; return; }
  [ -n "$(ls -A "$r/candidates" 2>/dev/null)" ] && { echo "find"; return; }
  echo "before the first candidate"
}
count_in() { ls -A "$1" 2>/dev/null | grep -c . || true; }

if [ "$started" -eq 0 ]; then
  echo "review: not started, ${elapsed} min since launch"
  exit 0
fi

if [ -n "$round" ] && [ -d "$round" ]; then
  echo "review: in $(stage_of "$round"), $(count_in "$round/candidates") candidate files and $(count_in "$round/verdicts") verdict files written; $done_ of $started agents returned, ${elapsed} min elapsed, ~${remaining} min left of a ${plan} min plan"
else
  echo "review: $done_ of $started agents returned, ${elapsed} min elapsed, ~${remaining} min left of a ${plan} min plan; pass the round directory as the third argument for the stage"
fi
