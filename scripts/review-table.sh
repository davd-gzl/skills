#!/usr/bin/env bash
#
# Runs the agents a review's table names, and nothing else: no planner, size table or bundles.
#
#   [WORKSPACE_ROOT=<workspace>] ./scripts/review-table.sh <table.json>
#
# table.json:
#   {"dir": "<the directory the agents read, e.g. a scratch holding head/ and base/>",
#    "bound": "<the question and what it covers, the brief every row shares>",
#    "rows": [{"agent": "<a models.json profile>", "step": 1, "effort": "high", "brief": "<added to the bound>"}, ...]}
#
# Rows of one step run at once; a later step starts when the earlier one ends and reads its answers. Each answer is
# <dir>/out/<step>-<n>-<agent>.md. Every agent reads only: a Claude row runs in ./scripts/agent-sandbox.sh with the
# Read, Grep and Glob tools; a Codex row in its read-only sandbox; a vibe row under the ask approval policy, which
# approves no edit or command headless.
# Exit codes: 0, every row answered; 1, a row failed, its log beside its answer; 2, a bad table.
set -euo pipefail
HERE=$(dirname "$(readlink -f "$0")")
ROOT=${WORKSPACE_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}
TABLE=${1:?usage: review-table.sh <table.json>}
jq -e '(.dir|type=="string") and (.bound|type=="string") and (.rows|type=="array" and length>0)
  and all(.rows[]; (.agent|type=="string") and ((.step // 1)|type=="number"))' "$TABLE" > /dev/null \
  || { echo "review-table: $TABLE needs dir, bound and rows, each row an agent" >&2; exit 2; }
DIR=$(realpath "$(jq -r .dir "$TABLE")") OUT=$DIR/out
mkdir -p "$OUT"
CLAUDE=$(realpath "$(command -v claude)")

run_row() { # <index> <step>
  local i=$1 step=$2 agent model harness effort brief prompt ans
  agent=$(jq -r ".rows[$i].agent" "$TABLE")
  model=$(jq -r --arg a "$agent" '.profiles[$a].model // empty' "$ROOT/models.json")
  harness=$(jq -r --arg a "$agent" '.profiles[$a].harness // "claude"' "$ROOT/models.json")
  [ -n "$model" ] || { echo "review-table: no profile $agent in models.json" >&2; return 2; }
  effort=$(jq -r ".rows[$i].effort // \"high\"" "$TABLE")
  brief=$(jq -r ".rows[$i].brief // empty" "$TABLE")
  ans=$OUT/$step-$i-$agent.md prompt=$OUT/$step-$i-$agent.prompt
  {
    jq -r .bound "$TABLE"
    [ -z "$brief" ] || printf '\n%s\n' "$brief"
    printf '\nYou work in %s and read only: change no file there.\n' "$DIR"
    if [ "$step" -gt 1 ]; then printf 'The earlier answers to read first:\n'; ls "$OUT"/*.md 2>/dev/null | awk -F/ -v s="$step" '{split($NF,p,"-"); if (p[1] < s) print "- " $0}'; fi
  } > "$prompt"
  case $harness in
    codex) codex exec --skip-git-repo-check -m "$model" -c "model_reasoning_effort=$effort" -s read-only -C "$DIR" \
             -o "$ans" "$(cat "$prompt")" < /dev/null > "$ans.log" 2>&1 ;;
    vibe)  (cd "$DIR" && vibe --model "$model" --thinking "$effort" --approval-policy ask --workdir "$DIR" \
             --prompt-file "$prompt" --output text) > "$ans" 2> "$ans.log" ;;
    claude) local creds=()
           [ ! -f "$HOME/.claude/.credentials.json" ] || creds=(--file "$HOME/.claude/.credentials.json:.claude/.credentials.json")
           "$HERE/agent-sandbox.sh" --tmp "$ROOT" --ro "$DIR" --rw "$OUT" --ro "$CLAUDE" --ro "$prompt" \
             --env ANTHROPIC_API_KEY "${creds[@]}" -- "$CLAUDE" -p --model "$model" --effort "$effort" --tools Read,Grep,Glob --allowedTools Read,Grep,Glob \
             --setting-sources '' --strict-mcp-config --disable-slash-commands --add-dir "$DIR" < "$prompt" > "$ans" 2> "$ans.log" ;;
    *) echo "review-table: $agent runs on $harness, which this script does not start" >&2; return 2 ;;
  esac
  [ -s "$ans" ] || { echo "review-table: $agent gave no answer: $ans.log" >&2; return 1; }
  echo "review-table: $agent answered: $ans"
}

status=0
for step in $(jq -r '[.rows[].step // 1] | unique | .[]' "$TABLE"); do
  pids=()
  for i in $(jq -r --argjson s "$step" '.rows | to_entries[] | select((.value.step // 1) == $s) | .key' "$TABLE"); do
    run_row "$i" "$step" & pids+=($!)
  done
  for p in "${pids[@]}"; do wait "$p" || status=1; done
  [ "$status" = 0 ] || { echo "review-table: step $step had a failed row; later steps not run" >&2; exit 1; }
done
