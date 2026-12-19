#!/usr/bin/env bash
#
# Runs the review orchestrator on review/orchestrator.md as a separate process inside Agent OS,
# per Invariant 14 in skills/core.md.
# The session that launches it keeps every credential and every GitHub step.
#
#   ./scripts/review-orchestrator.sh <args.json> --model <model>
#     [--harness <name>] [--profile-file <file>] [--effort <effort>]
#     [--phase planning|drafting] [--metrics-file <file>] < <prompt file>
#
# The prompt comes on stdin; the orchestrator's report goes to stdout, then a `Cost:` line.
# Claude is the default harness. Codex and configured adapters use the restricted review worker
# view. A configured adapter requires the resolved round profile. The host checks private names.
#
# The `Cost:` line includes available usage. Codex reports tokens without a dollar figure.
# Exit codes: 0, the report printed; 1, the orchestrator failed; 2, a bad argument.
set -euo pipefail
case "${1:-}" in -h|--help) sed -n '3,/^set -euo pipefail$/p' "$0" | sed '$d; s/^# \?//'; exit 0;; esac
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd -P)
ROOT=$("$HERE/workspace-root" "$0") || { echo "review-orchestrator: no workspace found" >&2; exit 2; }
cd "$ROOT"
[ $# -ge 1 ] || { echo "usage: ./scripts/review-orchestrator.sh <args.json> --model <model> < <prompt file>" >&2; exit 2; }
ARGS=$1; shift
MODEL="" HARNESS=claude EFFORT="" PHASE=drafting METRICS="" PROFILE="" LEAD=""
while [ "$#" -gt 0 ]; do
  [ -n "${2:-}" ] && [[ $2 != --* ]] || { echo "review-orchestrator: $1 requires a value" >&2; exit 2; }
  case "$1" in
    --lead) LEAD=$2;;
    --model) MODEL=$2;;
    --harness) HARNESS=$2;;
    --effort) EFFORT=$2;;
    --phase) PHASE=$2;;
    --metrics-file) METRICS=$2;;
    --profile-file) PROFILE=$2;;
    *) echo "review-orchestrator: unknown argument $1" >&2; exit 2;;
  esac
  shift 2
done
[ -n "$MODEL" ] || { echo "review-orchestrator: --model <model> is required" >&2; exit 2; }
[ -f "$ARGS" ] || { echo "review-orchestrator: no args file at $ARGS" >&2; exit 2; }
case "$PHASE" in planning|drafting) ;; *) echo "review-orchestrator: unknown phase $PHASE" >&2; exit 2;; esac
PROMPT=$HERE/../review/orchestrator.md
if [ -n "$METRICS" ]; then
  metrics_parent=$(realpath -e -- "$(dirname -- "$METRICS")") || exit 2
  METRICS=$metrics_parent/$(basename -- "$METRICS")
fi
case "$HARNESS" in
  codex)
    CODEX=$(command -v codex) || { echo "review-orchestrator: no codex on PATH" >&2; exit 2; }
    exec node "$HERE/workflows/review-orchestrator.mjs" "$ARGS" "$MODEL" "$EFFORT" "$PHASE" "$(realpath "$CODEX")" "$METRICS";;
  claude) ;;
  *)
    [ -n "$PROFILE" ] || { echo "review-orchestrator: harness $HARNESS requires a pinned review profile" >&2; exit 2; }
    exec node "$HERE/workflows/review-orchestrator.mjs" "$ARGS" "$MODEL" "$EFFORT" "$PHASE" "" "$METRICS" "$HARNESS" "$PROFILE";;
esac
CLAUDE=$(command -v claude) || { echo "review-orchestrator: no claude on PATH" >&2; exit 2; }
CLAUDE=$(realpath "$CLAUDE")
effort=()
[ -z "$EFFORT" ] || effort=(--effort "$EFFORT")

# Each path resolved from the workspace root, as run-local.mjs resolves it. An empty one would leave the whole
# workspace writable.
SCRATCH=$(jq -r '.scratch // empty' "$ARGS") ROUND=$(jq -r '.round_dir // empty' "$ARGS")
[ -n "$SCRATCH" ] && [ -n "$ROUND" ] || { echo "review-orchestrator: $ARGS names no scratch or round_dir" >&2; exit 2; }
SCRATCH=$(realpath -m "$SCRATCH") ROUNDS=$(dirname "$(realpath -m "$ROUND")")
box=(--tmp "$ROOT" --rw "$SCRATCH" --rw "$ROUNDS" --ro "$CLAUDE" --ro "$PROMPT" --env ANTHROPIC_API_KEY) dirs=("$SCRATCH" "$ROUNDS")
pin_dir=$ROUND
if [ "$PHASE" = planning ]; then
  pin_dir=$ROUNDS
else
  parent=$(jq -r '.parent_round // empty' "$ARGS")
  if [ -n "$parent" ]; then pin_dir=$parent; fi
fi
pin=$(realpath -m "$pin_dir")/review-profile.json
if [ -L "$pin" ]; then
  echo "review-orchestrator: review-profile.json must be a regular file" >&2
  exit 2
fi
if [ -f "$pin" ]; then box+=(--ro "$pin"); fi
# The args file's directory, a tree, and the repository a tree's .git names, outside the workspace and the two kept
# directories, go in too.
for d in "$(dirname "$(realpath "$ARGS")")" $(jq -r '.head_worktree, .base_worktree, .head_nocomments | values' "$ARGS"); do
  d=$(realpath -m "$d")
  for p in "$d" $(git -C "$d" rev-parse --path-format=absolute --git-common-dir 2>/dev/null); do
    case "$p/" in "$ROOT"/*|"$SCRATCH"/*|"$ROUNDS"/*) continue;; esac
    [[ " ${box[*]} " == *" $p "* ]] || box+=(--tmp "$p")
  done
  case "$d/" in "$SCRATCH"/*|"$ROUNDS"/*) ;; *) dirs+=("$d");; esac
done
copy=$(mktemp)
trap 'rm -f "$copy"' EXIT
if [ -f "$HOME/.claude/.credentials.json" ]; then box+=(--file "$HOME/.claude/.credentials.json:.claude/.credentials.json"); fi
if [ -f "$HOME/.claude.json" ]; then cp "$HOME/.claude.json" "$copy"; box+=(--file "$copy:.claude.json"); fi

# Persist just this lead's project transcript in scratch, never its sandbox home.
# A missing transcript (including disabled history) leaves a fresh drafting call.
command=("$CLAUDE")
session=()
if [ -n "$LEAD" ]; then
  [[ $LEAD =~ ^[a-f0-9]{64}$ ]] || { echo "invalid lead key" >&2; exit 2; }
  state="$ROOT/.worktrees/scratch/lead-$LEAD"
  [ ! -L "$state" ] || exit 2
  if [ "$PHASE" = planning ]; then
    mkdir -p -m 700 "$state"
    id=$(cat /proc/sys/kernel/random/uuid)
    session=(--session-id "$id")
  elif [ -f "$state/current" ] && [ ! -L "$state/current" ]; then
    read -r id < "$state/current"
    if [[ $id =~ ^[0-9a-f-]{36}$ ]] && [ -n "$(find "$state" -mindepth 2 -maxdepth 2 -type f -name "$id.jsonl" -size +0c -print -quit)" ]; then
      session=(--resume "$id")
    fi
  fi
  if [ "${#session[@]}" -gt 0 ]; then
    box+=(--rw "$state")
    command=(/bin/bash -ec 'mkdir -p "$HOME/.claude"; ln -sT "$1" "$HOME/.claude/projects"; shift; exec "$@"' lead "$state" "$CLAUDE")
  fi
fi
# No setting source, so none of the session's hooks, its sync and its worktree prune among them, runs in here.
started=$(date +%s%3N)
if ! out=$("$HERE/agent-sandbox.sh" "${box[@]}" -- "${command[@]}" -p "${session[@]}" --model "$MODEL" --append-system-prompt-file "$PROMPT" \
  --tools Read,Write,Edit,Bash --allowedTools Read,Write,Edit,Bash --setting-sources '' --strict-mcp-config \
  --disable-slash-commands --output-format json "${effort[@]}" --add-dir "${dirs[@]}"); then
  echo "review-orchestrator: sandboxed claude exited unsuccessfully" >&2
  exit 1
fi
elapsed=$(( $(date +%s%3N) - started ))
report=$(jq -ers '
  if length != 1 then error("expected one claude result") else .[0] end
  | if .is_error != false or (.result | type != "string") then error("invalid claude result") else . end
  | select(.result | test("\\S"))
  | ("Cost: \(.total_cost_usd // "unavailable"), cache write 1h \(.usage.cache_creation.ephemeral_1h_input_tokens // 0)"
    + ", 5m \(.usage.cache_creation.ephemeral_5m_input_tokens // 0), read \(.usage.cache_read_input_tokens // 0)") as $cost
  | .result, $cost' <<< "$out") || { echo "review-orchestrator: claude returned no valid report" >&2; exit 1; }
if [ -n "$LEAD" ] && [ "$PHASE" = planning ]; then
  marker=$(mktemp "$state/.current.XXXXXXXX")
  printf '%s\n' "$id" > "$marker"
  mv -T "$marker" "$state/current"
fi
if [ -n "$METRICS" ]; then
  parent=$(dirname -- "$METRICS")
  [ "$(realpath -e -- "$parent")" = "$parent" ] || { echo "review-orchestrator: metrics directory changed" >&2; exit 1; }
  telemetry=$(mktemp "$parent/.review-metrics.XXXXXXXX")
  trap 'rm -f "$copy" "$telemetry"' EXIT
  jq --arg model "$MODEL" --arg phase "$PHASE" --arg effort "$EFFORT" --argjson ms "$elapsed" '
    (.modelUsage | if type == "object" and length == 1 then keys[0] else null end) as $served
    | (.reasoning_effort // $effort) as $reported_effort
    | {model: (.model // $served // $model), harness: "claude", phase: $phase, elapsed_ms: ([$ms, 0] | max), attempts: 1}
    + (if $reported_effort != "" then {effort: $reported_effort} else {} end)
    + (if (.usage | type) == "object" then {usage} else {} end)
    + (if (.total_cost_usd | type) == "number" then {cost: .total_cost_usd} else {} end)
  ' <<< "$out" > "$telemetry"
  mv -fT -- "$telemetry" "$METRICS"
fi
printf '%s\n' "$report"
