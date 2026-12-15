#!/usr/bin/env bash
#
# Runs the review orchestrator on review/orchestrator.md, as a `claude -p` process of its own inside
# agent-sandbox.sh, per Invariant 14 in skills/core.md: nothing it runs can push, post or merge, whatever its tools.
# The session that launches it keeps every credential and every GitHub step.
#
#   ./scripts/review-orchestrator.sh <args.json> --model <model> < <prompt file>
#
# The prompt comes on stdin; the orchestrator's report goes to stdout, then a `Cost:` line in dollars. The workspace,
# the args file's directory and the round's trees, their repositories included, take writes that vanish when it ends;
# the scratch and the directory holding the round directory keep them. claude's login file goes in read-write, so a
# refreshed login reaches the caller's copy; its config, which holds the MCP servers and tool grants every later
# session obeys, goes in as a copy. Runs from the workspace root, found as review-setup.sh finds it.
#
# The `Cost:` line also names the tokens the orchestrator wrote to the 1-hour and 5-minute prompt cache and read from
# it: its transcript dies with the sandbox's home, so that line is their only record.
#
# -h or --help prints this text and exits 0. Exit codes: 0, the report printed; 1, claude failed; 2, a bad argument.
set -euo pipefail
case "${1:-}" in -h|--help) sed -n '3,/^set -euo pipefail$/p' "$0" | sed '$d; s/^# \?//'; exit 0;; esac
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd -P)
ROOT=$("$HERE/workspace-root" "$0") || { echo "review-orchestrator: no workspace found" >&2; exit 2; }
cd "$ROOT"
[ $# -ge 1 ] || { echo "usage: ./scripts/review-orchestrator.sh <args.json> --model <model> < <prompt file>" >&2; exit 2; }
ARGS=$1; shift
[ "${1:-}" = --model ] && [ -n "${2:-}" ] || { echo "review-orchestrator: --model <model> is required" >&2; exit 2; }
MODEL=$2
[ -f "$ARGS" ] || { echo "review-orchestrator: no args file at $ARGS" >&2; exit 2; }
CLAUDE=$(readlink -f "$(command -v claude)") || { echo "review-orchestrator: no claude on PATH" >&2; exit 2; }
PROMPT=$HERE/../review/orchestrator.md

# Each path resolved from the workspace root, as run-local.mjs resolves it. An empty one would leave the whole
# workspace writable.
SCRATCH=$(jq -r '.scratch // empty' "$ARGS") ROUND=$(jq -r '.round_dir // empty' "$ARGS")
[ -n "$SCRATCH" ] && [ -n "$ROUND" ] || { echo "review-orchestrator: $ARGS names no scratch or round_dir" >&2; exit 2; }
SCRATCH=$(realpath -m "$SCRATCH") ROUNDS=$(dirname "$(realpath -m "$ROUND")")
box=(--tmp "$ROOT" --rw "$SCRATCH" --rw "$ROUNDS" --ro "$CLAUDE" --ro "$PROMPT" --env ANTHROPIC_API_KEY) dirs=("$SCRATCH" "$ROUNDS")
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

# No setting source, so none of the session's hooks, its sync and its worktree prune among them, runs in here.
if ! out=$("$HERE/agent-sandbox.sh" "${box[@]}" -- "$CLAUDE" -p --model "$MODEL" --append-system-prompt-file "$PROMPT" \
  --tools Read,Write,Edit,Bash --allowedTools Read,Write,Edit,Bash --setting-sources '' --strict-mcp-config \
  --disable-slash-commands --output-format json --add-dir "${dirs[@]}"); then
  echo "review-orchestrator: sandboxed claude exited unsuccessfully" >&2
  exit 1
fi
jq -ers '
  if length != 1 then error("expected one claude result") else .[0] end
  | if .is_error != false or (.result | type != "string") then error("invalid claude result") else . end
  | select(.result | test("\\S"))
  | ("Cost: \(.total_cost_usd), cache write 1h \(.usage.cache_creation.ephemeral_1h_input_tokens // 0)"
    + ", 5m \(.usage.cache_creation.ephemeral_5m_input_tokens // 0), read \(.usage.cache_read_input_tokens // 0)") as $cost
  | .result, $cost' <<< "$out" \
  || { echo "review-orchestrator: claude returned no valid report" >&2; exit 1; }
