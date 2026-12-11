#!/usr/bin/env bash
#
# Runs one review round on a pull request end to end, so the session that typed /ws:review loads no review rule:
# the worktrees, the GitHub reads the round needs, review-setup.sh, the runner and the orchestrator, per *The
# orchestrator agent* in skills/review.md. Run it with the user's login; every model it starts runs in a sandbox.
#
#   ./scripts/review-start.sh --model <model> [--past-ceiling] [words...] <owner/repo#n | pull request URL>
#
# Words, per skills/commands/ws/review.md: quick (lean light), lean, normal, full, light, heavy, medium, high, xhigh,
# mistral, plan (stop after setup), ai (the session's, ignored here). Any other word, a target from outside the
# project (its danger pass comes first), the user's own pull request (its loop applies fixes) and a head that moved
# past an earlier round exit 2: the session runs that round per skills/review.md. A projection past $50 exits 4
# unless --past-ceiling, the user's word, is given.
#
# The checkout is the projects/*/checkout whose remote is the target's repository. The round directory is reused
# where one exists at the head, and the runner keeps each finished call under its cache/, so running the same
# command again after a stop replays what finished and runs the rest. Setup's tables and the runner's log go to
# files beside the round; what prints is the plan's tables, then the orchestrator's report.
#
# -h or --help prints this text and exits 0. Exit codes: 0, the report printed; 1, a step failed; 2, a round this
# script does not run; 3, the run stopped before a draft, its result.json naming why; 4, past the spend ceiling.
set -euo pipefail
case "${1:-}" in -h|--help) sed -n '3,/^set -euo pipefail$/p' "$0" | sed '$d; s/^# \?//'; exit 0;; esac
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd -P)
ROOT=$("$HERE/workspace-root" "$0") || { echo "review-start: no workspace found" >&2; exit 2; }
cd "$ROOT"
[ "${1:-}" = --model ] && [ -n "${2:-}" ] || { echo "usage: ./scripts/review-start.sh --model <model> [--past-ceiling] [words...] <target>" >&2; exit 2; }
MODEL=$2; shift 2
PAST=""; [ "${1:-}" = --past-ceiling ] && { PAST=1; shift; }
[ $# -ge 1 ] || { echo "review-start: no target" >&2; exit 2; }
TARGET=${!#}; WORDS="$*"; SCOPE=normal; PRESET=standard; EFFORT=""; PLAN=""; X=()
for w in "${@:1:$#-1}"; do
  case "$w" in
    quick) SCOPE=lean; PRESET=light;; lean|normal|full) SCOPE=$w;; light|heavy) PRESET=$w;;
    medium|high|xhigh) EFFORT=$w;; mistral) X+=(--second-judge);; plan) PLAN=1;; ai) ;;
    *) echo "review-start: '$w' runs per skills/review.md, not through this script" >&2; exit 2;;
  esac
done
[[ $TARGET =~ github\.com/([^/]+)/([^/]+)/pull/([0-9]+) || $TARGET =~ ^([^/#]+)/([^/#]+)#([0-9]+)$ ]] \
  || { echo "review-start: '$TARGET' is no owner/repo#n or pull request URL" >&2; exit 2; }
OWNER=${BASH_REMATCH[1]} REPO=${BASH_REMATCH[2]} N=${BASH_REMATCH[3]}

read -r ASSOC AUTHOR < <(gh api "repos/$OWNER/$REPO/pulls/$N" --jq '.author_association + " " + .user.login')
case "$ASSOC" in NONE|FIRST_TIME_CONTRIBUTOR) echo "review-start: $AUTHOR is from outside the project: the danger pass comes first, per skills/review.md" >&2; exit 2;; esac
[ "$AUTHOR" != "$(gh api user --jq .login)" ] || { echo "review-start: the user's own pull request takes the loop of skills/review/own-pr.md" >&2; exit 2; }

# The checkout and its remote for the target's repository.
CO="" REMOTE=""
for c in projects/*/checkout; do
  REMOTE=$(git -C "$c" remote -v 2>/dev/null | awk -v r="github.com[:/]$OWNER/$REPO(\\.git)?$" '$2 ~ r {print $1; exit}') || true
  [ -n "$REMOTE" ] && { CO=$c; break; }
done
[ -n "$CO" ] || { echo "review-start: no projects/*/checkout has a remote on $OWNER/$REPO" >&2; exit 2; }
read -r BASE HEAD_OID TITLE < <(gh pr view "$N" -R "$OWNER/$REPO" --json baseRefName,headRefOid,title --jq '.baseRefName + " " + .headRefOid + " " + .title')
git -C "$CO" fetch -q "$REMOTE" "$BASE" "pull/$N/head:refs/remotes/$REMOTE/pr-$N"
HEAD_SHA=$(git -C "$CO" rev-parse "$REMOTE/pr-$N")
[ "$HEAD_SHA" = "$HEAD_OID" ] || echo ":: the fetched head $HEAD_SHA is not the pull request's $HEAD_OID; reviewing the fetched one"
MB=$(git -C "$CO" merge-base "$REMOTE/$BASE" "$HEAD_SHA")

# The worktrees, reused where they exist.
S=$ROOT/.worktrees/scratch/$REPO-$N
for pair in "head $HEAD_SHA" "base $MB"; do
  set -- $pair
  if [ -e "$S/$1" ]; then git -C "$S/$1" checkout -q --detach "$2"; else git -C "$CO" worktree add -q --detach "$S/$1" "$2"; fi
done

# The round directory: the pull request's slug where one exists, else one from its title; the round at this head
# where one exists, else the next.
P=$(dirname "$CO")
SLUG=$(ls -d "$P/reviews/$N-"* 2>/dev/null | head -1) || true
if [ -z "$SLUG" ]; then
  words=$(sed -E 's/^[a-z]+(\([^)]*\))?!?: //' <<< "$TITLE" | tr 'A-Z' 'a-z' | tr -cs 'a-z0-9' ' ' | awk '{print $1"-"$2"-"$3"-"$4}' | sed 's/-*$//')
  SLUG=$P/reviews/$N-$words
fi
RD=$(ls -d "$SLUG"/*-"${HEAD_SHA:0:9}" 2>/dev/null | head -1) || true
[ -n "$RD" ] || RD=$SLUG/$(( $(ls -d "$SLUG"/[0-9]*-* 2>/dev/null | wc -l) + 1 ))-${HEAD_SHA:0:9}
mkdir -p "$RD"
[ -f "$P/reviews/README.md" ] || printf '# Reviews\n\nReview rounds on [%s](https://github.com/%s).\n' "$OWNER/$REPO" "$OWNER/$REPO" > "$P/reviews/README.md"

# The GitHub reads the orchestrator needs, which its sandbox cannot make, trimmed to what a round reads.
F=$S/forge; mkdir -p "$F"
gh pr view "$N" -R "$OWNER/$REPO" --json title,body,labels,closingIssuesReferences > "$F/pr.json"
{ jq -r '"# " + .title + "\n\n" + .body' "$F/pr.json"
  for i in $(jq -r '.closingIssuesReferences[].number' "$F/pr.json"); do
    gh issue view "$i" -R "$OWNER/$REPO" --json number,title,body --jq '"\n# Linked issue #\(.number): \(.title)\n\n\(.body)"'
  done; } > "$S/description.md"
for kind in issues/$N/comments pulls/$N/comments pulls/$N/reviews; do
  gh api --paginate "repos/$OWNER/$REPO/$kind" --jq '.[] | {user: .user.login, state, path, line, body, at: (.submitted_at // .created_at)}'
done > "$F/threads.json"
gh api --paginate "repos/$OWNER/$REPO/commits/$HEAD_SHA/check-runs" --jq '.check_runs[] | {name, conclusion}' > "$F/checks.json"

CAT=""; [ -f "$P/catalog.md" ] && CAT=$P/catalog.md
"$HERE/review-setup.sh" "$S/head" "$S/base" "$S/round" --repo "$OWNER/$REPO" --target "$OWNER/$REPO#$N" --round-dir "$RD" \
  --model "$MODEL" --scope "$SCOPE" --preset "$PRESET" ${EFFORT:+--effort "$EFFORT"} ${CAT:+--catalog "$CAT"} "${X[@]}" \
  --notes "The user's words: $WORDS" > "$S/setup.txt" 2>&1
grep -E '^\||^Projected' "$S/setup.txt"
! grep -q '^:: head moved past round' "$S/setup.txt" || { echo "review-start: the head moved past an earlier round: a re-review runs per skills/review.md" >&2; exit 2; }
[ -z "$PLAN" ] || exit 0
cost=$(grep -oE '^Projected cost: about \$[0-9]+' "$S/setup.txt" | grep -oE '[0-9]+$') || true
[ -n "$PAST" ] || [ "${cost:-0}" -le 50 ] || { echo "review-start: about \$$cost, past the \$50 ceiling: run again with --past-ceiling on the user's word" >&2; exit 4; }

jq --arg w "$WORDS" --arg d "$S/description.md" '.user_words = $w | .description_file = $d' "$S/round/args.json" > "$S/round/args.json.new"
mv "$S/round/args.json.new" "$S/round/args.json"
PRIOR=$(grep -oE 'pass [^ ]+=[^ ]+( [^ ]+=[^ ]+)* to run-local' "$S/setup.txt" | sed -E 's/^pass //; s/ to run-local$//') || true
WORKSPACE_ROOT=$ROOT node "$HERE/workflows/run-local.mjs" "$S/round/args.json" $PRIOR --sandbox --cache --model "$MODEL" > "$RD/result.json" 2> "$S/runner.log"
if jq -e '.stopped' "$RD/result.json" > /dev/null; then echo "review-start: the run stopped: $(jq -c .stopped "$RD/result.json"); free what it names and run again" >&2; exit 3; fi

# The reads the handover needs at the end, then the orchestrator.
{ gh pr view "$N" -R "$OWNER/$REPO" --json state,isDraft,headRefOid,mergeable,mergeStateStatus,headRepositoryOwner
  gh pr checks "$N" -R "$OWNER/$REPO" --required --json name,bucket 2>/dev/null || echo '[]'; } > "$F/handover.json"
"$HERE/review-orchestrator.sh" "$S/round/args.json" --model "$MODEL" > "$RD/report.md" <<EOF
The user's words: $WORDS
Target: $OWNER/$REPO#$N, head $HEAD_SHA. Round directory: $RD; the run's return: $RD/result.json; the GitHub reads made
for you: $F, the description at $S/description.md. Run your round per review/orchestrator.md.
EOF
[ -z "$CAT" ] || "$HERE/catalog-sources.py" record "$CAT" "$RD/result.json" "$RD" > /dev/null
cat "$RD/report.md"
