#!/usr/bin/env bash
#
# Runs an agent the session launches, outside the review runner, as a `claude -p` process of its own inside
# agent-sandbox.sh, per Invariant 14 in skills/core.md: it holds no GitHub token, SSH agent or key, git credential or
# keyring, so nothing it runs can push, post or merge, whatever its tools. The session waits on its exit, as on
# review-orchestrator.sh, and keeps every credential and every GitHub step.
#
#   ./scripts/agent-run.sh <agent> --model <model> [--effort <level>] [--rw <dir>]... < <prompt file>
#
# <agent> names the consumer's .claude/agents/<agent>.md, whose `tools:` the agent gets in auto mode: the classifier
# that judged a subagent's calls in the session judges them here, a block reaching the agent as a denial, never a
# dialog, and each Bash rule the consumer's opencode.json denies is barred, as the review runner bars it. The prompt
# comes on stdin, refused with exit 2 where brief-gate.py finds it listing what not to report; the agent's report goes
# to stdout, then a `Cost:` line in dollars and cache tokens. Run from a session, the agent's transcript, built from
# what claude streams on its stdout and never from a file the agent can write, goes beside that session's
# subagents', where its token count reads them, and the consumer's scripts/agent-metrics.py, where it has one, adds
# its row.
#
# Each --rw directory, a worktree the agent edits, keeps its writes, and the agent runs in the first one, else the
# workspace root; the workspace and each worktree's repository take writes that vanish when it ends. What the session
# runs on its own, with its credentials, stays read-only: each --rw tree's .git and git hooks directory, and the
# workspace's .claude, scripts and skills/scripts, which hold its hooks. A --rw directory outside the home, the home
# itself, one under a dot directory of the home but .cache, where sockets and credentials live, and one above the
# workspace are refused. claude's login file goes in read-write and its config as a copy, as in review-orchestrator.sh.
#
# -h or --help prints this text and exits 0. Exit codes: 0, the report printed; 1, claude failed; 2, a bad argument.
set -euo pipefail
case "${1:-}" in -h|--help) sed -n '3,/^set -euo pipefail$/p' "$0" | sed '$d; s/^# \?//'; exit 0;; esac
usage() { echo "usage: ./scripts/agent-run.sh <agent> --model <model> [--effort <level>] [--rw <dir>]... < <prompt file>" >&2; exit 2; }
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd -P)
ROOT=$("$HERE/workspace-root" "$0") || { echo "agent-run: no workspace found" >&2; exit 2; }
[ $# -ge 3 ] || usage
AGENT=$1; shift
[[ $AGENT =~ ^[a-z0-9-]+$ ]] && [ -f "$ROOT/.claude/agents/$AGENT.md" ] \
  || { echo "agent-run: no agent at .claude/agents/$AGENT.md" >&2; exit 2; }
[ "$1" = --model ] && [ -n "$2" ] || { echo "agent-run: --model <model> is required" >&2; exit 2; }
claude_args=(--model "$2"); shift 2
if [ "${1:-}" = --effort ]; then [ -n "${2:-}" ] || usage; claude_args+=(--effort "$2"); shift 2; fi
CLAUDE=$(readlink -f "$(command -v claude)") || { echo "agent-run: no claude on PATH" >&2; exit 2; }
FILE=$ROOT/.claude/agents/$AGENT.md
TOOLS=$(sed -n '2,/^---$/s/^tools: *//p' "$FILE" | tr -d ' ')
[ -n "$TOOLS" ] || { echo "agent-run: .claude/agents/$AGENT.md names no tools" >&2; exit 2; }
HOMEDIR=$(realpath "$HOME")

hooks=()
for p in .claude scripts skills/scripts; do
  if [ -d "$ROOT/$p" ]; then hooks+=("$ROOT/$p"); fi
done
# The workspace's hook directories read-only first, so a --rw tree under one, a worktree under .claude, stays writable.
box=(--tmp "$ROOT" --ro "$CLAUDE" --env ANTHROPIC_API_KEY) dirs=() kept=()
for p in "${hooks[@]}"; do box+=(--ro "$p"); done
while [ $# -gt 0 ]; do
  [ "$1" = --rw ] && [ -d "${2:-}" ] || usage
  d=$(realpath "$2"); shift 2
  case "$d/" in "$HOMEDIR"/.cache/*) ;; "$HOMEDIR"/.*|"$HOMEDIR"/) echo "agent-run: --rw $d is the home or under a dot directory of it" >&2; exit 2;;
    "$HOMEDIR"/*) ;; *) echo "agent-run: --rw $d is outside the home" >&2; exit 2;; esac
  case "$ROOT/" in "$d"/?*) echo "agent-run: --rw $d holds the workspace" >&2; exit 2;; esac
  box+=(--rw "$d") dirs+=("$d")
  # What git runs on its own in the tree, its .git and its hooks directory, and each workspace hook directory the
  # tree holds, read-only over it.
  for p in "$d/.git" "$(cd "$d" && realpath -m "$(git config core.hooksPath 2>/dev/null || echo .git/hooks)")" "${hooks[@]}"; do
    case "$p/" in "$d"/*) if [ -e "$p" ]; then kept+=(--ro "$p"); fi;; esac
  done
  # The repository a worktree's .git names, outside the workspace, takes writes that vanish.
  p=$(git -C "$d" rev-parse --path-format=absolute --git-common-dir 2>/dev/null) || continue
  case "$p/" in "$ROOT"/*|"$d"/*) ;; *) [[ " ${box[*]} " == *" $p "* ]] || box+=(--tmp "$p");; esac
done
cd "${dirs[0]:-$ROOT}"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
copy=$tmp/claude.json def=$tmp/agents.json prompt=$tmp/prompt
cat > "$prompt"
"$HERE/brief-gate.py" < "$prompt" || exit 2
if [ -f "$HOME/.claude/.credentials.json" ]; then box+=(--file "$HOME/.claude/.credentials.json:.claude/.credentials.json"); fi
if [ -f "$HOME/.claude.json" ]; then cp "$HOME/.claude.json" "$copy"; box+=(--file "$copy:.claude.json"); fi
# The agent goes in through --agents, since no setting source means no project agent either: its description, its
# tools and its body as the prompt.
jq -n --arg name "$AGENT" --arg desc "$(sed -n '2,/^---$/s/^description: *//p' "$FILE")" --arg tools "$TOOLS" \
  --arg prompt "$(awk 'n >= 2; /^---$/ {n++}' "$FILE")" \
  '{($name): {description: $desc, tools: ($tools | split(",")), prompt: $prompt}}' > "$def"
box+=(--ro "$def")
if [ -f "$ROOT/opencode.json" ]; then
  mapfile -t denied < <(jq -r '.permission.bash // {} | to_entries[] | select(.value == "deny") | "Bash(\(.key))"' "$ROOT/opencode.json")
  if [ ${#denied[@]} -gt 0 ]; then claude_args+=(--disallowedTools "${denied[@]}"); fi
fi

# No setting source, so none of the session's hooks runs in here.
start=$(date -u +%Y-%m-%dT%H:%M:%S.%3NZ)
"$HERE/agent-sandbox.sh" "${box[@]}" "${kept[@]}" -- "$CLAUDE" -p --agents "$def" --agent "$AGENT" \
  "${claude_args[@]}" --tools "$TOOLS" --permission-mode auto --setting-sources '' --strict-mcp-config \
  --output-format stream-json --verbose ${dirs[@]:+--add-dir "${dirs[@]}"} < "$prompt" > "$tmp/stream" || true
end=$(date -u +%Y-%m-%dT%H:%M:%S.%3NZ)
out=$(jq -cR 'fromjson? | select(type == "object" and .type == "result")' "$tmp/stream" | tail -1)
# The messages claude streamed on its stdout, which the agent's tools never write, are its transcript: saved beside
# the calling session's subagents', after the prompt, for the label, and between the start and end times.
session=
for s in "$HOME"/.claude/projects/*/"${CLAUDE_CODE_SESSION_ID:-}".jsonl; do if [ -f "$s" ]; then session=$s; fi; done
if [ -n "$session" ]; then
  id=$(jq -r '.session_id // empty' <<< "$out"); saved=${session%.jsonl}/subagents/agent-run-${id:-${tmp##*.}}.jsonl
  mkdir -p "${session%.jsonl}/subagents"
  { jq -cn --arg ts "$start" --rawfile p "$prompt" '{type: "user", timestamp: $ts, message: {role: "user", content: $p}}'
    jq -cR 'fromjson? | select(type == "object" and (.type == "assistant" or .type == "user"))' "$tmp/stream"
    jq -cn --arg ts "$end" '{type: "system", timestamp: $ts}'; } > "$saved"
  if [ -x "$ROOT/scripts/agent-metrics.py" ]; then "$ROOT/scripts/agent-metrics.py" add "$saved" > /dev/null || true; fi
fi
jq -er '.result, "Cost: \(.total_cost_usd), cache write 1h \(.usage.cache_creation.ephemeral_1h_input_tokens // 0)"
  + ", 5m \(.usage.cache_creation.ephemeral_5m_input_tokens // 0), read \(.usage.cache_read_input_tokens // 0)",
  if .is_error then error("claude failed") else empty end' <<< "$out" \
  || { echo "agent-run: claude failed: $(tail -c 300 "$tmp/stream")" >&2; exit 1; }
