#!/usr/bin/env bash
#
# Runs a review round on a pull request until the orchestrator's report, so the session that typed /ws:review loads
# no review rule while this script runs:
# the worktrees, the GitHub reads the round needs, the orchestrator's planning run, review-setup.sh, the runner and
# the orchestrator's drafting run, per *The orchestrator agent* in skills/review.md. Run it with the user's login;
# every model it starts runs in a sandbox.
#
#   ./scripts/review-start.sh --model <model> [--past-ceiling] [--design-heard] [words...] <owner/repo#n | pull request URL>
#
# Words, per skills/commands/ws/review.md: quick (lean light), lean, normal, full, light, heavy, medium, high, xhigh,
# mistral, plan (stop after setup), ai (the session's, ignored here). Any other word, the user's own pull request
# (its loop applies fixes) and a head that moved past an earlier round exit 2: the session runs that round per
# skills/review.md. On a change's first round the planning run answers Design first before setup, after the danger
# pass and a reproduction where the author is from outside the project, and writes plan.json; a doubtful design
# exits 5, every run again too, until --design-heard, the user's word once the talk ends, is given. A projection
# past $50 exits 4 unless --past-ceiling, the user's word, is given.
#
# The checkout is the projects/*/checkout whose remote is the target's repository. The round directory is reused
# where one exists at the head, and the runner keeps each finished call under its cache/, so running the same
# command again after a stop replays what finished and runs the rest. Setup's tables and the runner's log go to
# files beside the round; what prints is the plan's tables, then the orchestrator's report. Setup gets no --prebuilt,
# --delta, --analyzers or --suite-min: each judge builds the project's tool from its own tree, no tool is pinned in
# toolchain_env, and the projection's high end counts no suite time.
#
# -h or --help prints this text and exits 0. Exit codes: 0, the report printed; 1, a step failed; 2, a round this
# script does not run; 3, the run stopped before a draft, its result.json naming why; 4, past the spend ceiling;
# 5, a doubtful design, held for a talk with the user.
set -euo pipefail
case "${1:-}" in -h|--help) sed -n '3,/^set -euo pipefail$/p' "$0" | sed '$d; s/^# \?//'; exit 0;; esac
# A child's own exit code, a setup refusal's 2 or run-local.mjs's among them, never passes as one of this script's:
# each failed step exits 1, naming its line and where its output went.
trap 'rc=$?; echo "review-start: the step at line $LINENO exited $rc${S:+; its output, where it wrote one: $S/setup.txt, $S/runner.log}" >&2; exit 1' ERR
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd -P)
ROOT=$("$HERE/workspace-root" "$0") || { echo "review-start: no workspace found" >&2; exit 2; }
cd "$ROOT"
[ "${1:-}" = --model ] && [ -n "${2:-}" ] || { echo "usage: ./scripts/review-start.sh --model <model> [--past-ceiling] [--design-heard] [words...] <target>" >&2; exit 2; }
MODEL=$2; shift 2
PAST="" HEARD=""
while :; do case "${1:-}" in --past-ceiling) PAST=1; shift;; --design-heard) HEARD=1; shift;; *) break;; esac; done
[ $# -ge 1 ] || { echo "review-start: no target" >&2; exit 2; }
TARGET=${!#}; WORDS="$*"; SCOPE=""; PRESET=""; EFFORT=""; PLAN=""; X=()
for w in "${@:1:$#-1}"; do
  case "$w" in
    quick) SCOPE=lean; PRESET=light;; lean|normal|full) SCOPE=$w;; light|heavy) PRESET=$w;;
    medium|high|xhigh) EFFORT=$w;; mistral) X+=(--second-judge);; plan) PLAN=1;; ai) ;;
    all) echo "review-start: 'all' resolves its targets before this script, which runs one, per skills/commands/ws/review.md" >&2; exit 2;;
    *) echo "review-start: '$w' runs per skills/review.md, not through this script" >&2; exit 2;;
  esac
done
[[ $TARGET =~ github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/pull/([0-9]+) || $TARGET =~ ^([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)#([0-9]+)$ ]] \
  || { echo "review-start: '$TARGET' is no owner/repo#n or pull request URL" >&2; exit 2; }
OWNER=${BASH_REMATCH[1]} REPO=${BASH_REMATCH[2]} N=${BASH_REMATCH[3]}

# A read that fails, or answers something other than a pull request, stops here under its own name.
PULL=$(gh api "repos/$OWNER/$REPO/pulls/$N" --jq '[.author_association, .user.login, .base.ref, .head.sha, .title] | join(" ")') \
  || { echo "review-start: the read of pull request $OWNER/$REPO#$N failed" >&2; exit 1; }
read -r ASSOC AUTHOR BASE HEAD_OID TITLE <<< "$PULL"
[ -n "$BASE" ] && [ -n "$HEAD_OID" ] || { echo "review-start: $OWNER/$REPO#$N answered no pull request" >&2; exit 1; }
[ "$AUTHOR" != "$(gh api user --jq .login)" ] || { echo "review-start: the user's own pull request takes the loop of skills/review/own-pr.md" >&2; exit 2; }

# The checkout and its remote for the target's repository, its dots matching a dot alone: a bracket, since awk -v
# reads \. as a plain dot.
CO="" REMOTE="" RX="$OWNER/$REPO"; RX=${RX//./[.]}
for c in projects/*/checkout; do
  REMOTE=$(git -C "$c" remote -v 2>/dev/null | awk -v r="github[.]com[:/]$RX([.]git)?$" 'tolower($2) ~ tolower(r) {print $1; exit}') || true
  [ -n "$REMOTE" ] && { CO=$c; break; }
done
[ -n "$CO" ] || { echo "review-start: no projects/*/checkout has a remote on $OWNER/$REPO" >&2; exit 2; }
git -C "$CO" fetch -q "$REMOTE" "$BASE" "pull/$N/head:refs/remotes/$REMOTE/pr-$N"
HEAD_SHA=$(git -C "$CO" rev-parse "$REMOTE/pr-$N")
[ "$HEAD_SHA" = "$HEAD_OID" ] || echo ":: the fetched head $HEAD_SHA is not the pull request's $HEAD_OID; reviewing the fetched one"
MB=$(git -C "$CO" merge-base "$REMOTE/$BASE" "$HEAD_SHA")

# The worktrees, reused where they exist.
S=$ROOT/.worktrees/scratch/$OWNER-$REPO-$N
for pair in "head $HEAD_SHA" "base $MB"; do
  set -- $pair
  if [ -e "$S/$1" ]; then
    # A checkout keeps a reused worktree's uncommitted edits, which Prepare in skills/review.md reports and works around.
    dirty=$(git -C "$S/$1" status --porcelain --untracked-files=no)
    [ -z "$dirty" ] || { printf 'review-start: the reused worktree %s carries uncommitted edits, a round this script does not run:\n%s\n' "$S/$1" "$dirty" >&2; exit 2; }
    git -C "$S/$1" checkout -q --detach "$2"
  else git -C "$CO" worktree add -q --detach "$S/$1" "$2"; fi
done

# The round directory: the pull request's slug where one exists, else one from its title; the round at this head
# where one exists, else the highest round's number plus one, as setup numbers it.
P=$(dirname "$CO")
# A checkout may serve several repositories: a slug naming only another repository's pull request of this number
# is that one's, as review-set.sh reads it.
SLUG="" R="$OWNER/$REPO"; R=${R//./\\.}
for d in "$P/reviews/$N-"*; do
  [ -d "$d" ] || continue
  if grep -rqiE -e "github\.com/$R/pull/$N([^0-9]|$)" -e "(^|[^A-Za-z0-9_.-])$R#$N([^0-9]|$)" "$d" \
    || ! grep -rqiE -e "github\.com/[^/]+/[^/]+/pull/$N([^0-9]|$)" -e "[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+#$N([^0-9]|$)" "$d"; then
    SLUG=$d; break
  fi
done
# A slug made before the pull request had a number: the one whose round's comment_*.md opens on a link to it.
[ -n "$SLUG" ] || SLUG=$(awk -v s="github.com/$OWNER/$REPO/pull/$N)" 'FNR == 1 && index($0, s) {print FILENAME; exit}' \
  "$P"/reviews/*/[0-9]*-*/comment_*.md 2>/dev/null) || true
SLUG=${SLUG%/[0-9]*-*/comment_*.md}
if [ -z "$SLUG" ]; then
  words=$(sed -E 's/^[a-z]+(\([^)]*\))?!?: //' <<< "$TITLE" | tr 'A-Z' 'a-z' | tr -cs 'a-z0-9' ' ' | awk '{print $1"-"$2"-"$3"-"$4}' | sed 's/-*$//')
  SLUG=$P/reviews/$N-$words
fi
RD=$(ls -d "$SLUG"/*-"${HEAD_SHA:0:9}" 2>/dev/null | head -1) || true
LAST=$(ls -d "$SLUG"/[0-9]*-* 2>/dev/null | sed -nE 's|.*/([0-9]+)-[^/]*$|\1|p' | sort -n | tail -1 || true)
[ -n "$RD" ] || RD=$SLUG/$(( ${LAST:-0} + 1 ))-${HEAD_SHA:0:9}
mkdir -p "$RD"
[ -f "$P/reviews/README.md" ] || printf '# Reviews\n\nReview rounds on [%s](https://github.com/%s).\n' "$OWNER/$REPO" "$OWNER/$REPO" > "$P/reviews/README.md"

# The GitHub reads the orchestrator needs, which its sandbox cannot make, trimmed to what a round reads; the plan word,
# which runs no orchestrator, makes none.
F=$S/forge; mkdir -p "$F"
if [ -z "$PLAN" ]; then
  gh pr view "$N" -R "$OWNER/$REPO" --json title,body,labels,closingIssuesReferences > "$F/pr.json"
  { jq -r '"# " + .title + "\n\n" + .body' "$F/pr.json"
    for i in $(jq -r '.closingIssuesReferences[].number' "$F/pr.json"); do
      gh issue view "$i" -R "$OWNER/$REPO" --json number,title,body --jq '"\n# Linked issue #\(.number): \(.title)\n\n\(.body)"'
    done; } > "$S/description.md"
  for kind in issues/$N/comments pulls/$N/comments pulls/$N/reviews; do
    gh api --paginate "repos/$OWNER/$REPO/$kind" --jq '.[] | {user: .user.login, state, path, line, body, at: (.submitted_at // .created_at)}'
  done > "$F/threads.json"
fi

# The planning run, on a change's first round only, kept in plan.json so a run again reuses it. The plan word skips
# it: a preview launches nothing and runs no test. An earlier round counts where it wrote a plan.json or a claims.md:
# a run stopped before those leaves a bare directory.
if [ -z "$PLAN" ] && ! { ls "$SLUG"/[0-9]*-*/plan.json "$SLUG"/[0-9]*-*/claims.md 2>/dev/null || true; } | grep -qvF -- "$RD/"; then
  OUTSIDE=""; case "$ASSOC" in NONE|FIRST_TIME_CONTRIBUTOR) OUTSIDE=1;; esac
  mkdir -p "$S/round"
  jq -n --arg s "$S/round" --arg r "$RD" --arg h "$S/head" --arg b "$S/base" '{scratch: $s, round_dir: $r, head_worktree: $h, base_worktree: $b}' > "$S/plan-args.json"
  [ -s "$RD/plan.json" ] || "$HERE/review-orchestrator.sh" "$S/plan-args.json" --model "$MODEL" > "$RD/plan.md" <<EOF
Planning run. The user's words: $WORDS
Target: $OWNER/$REPO#$N, head $HEAD_SHA at $S/head, merge base $MB at $S/base, by $AUTHOR, $ASSOC${OUTSIDE:+, from outside the project}.
Round directory: $RD; the GitHub reads made for you: $F, the description at $S/description.md. Run the planning run per
review/orchestrator.md.
EOF
  [ -s "$RD/plan.json" ] || { echo "review-start: the planning run wrote no plan.json: $RD/plan.md" >&2; exit 1; }
  echo "Design: $(jq -r '.design + ", " + .why' "$RD/plan.json")"
  [ -n "$HEARD" ] || jq -e '.design == "sound"' "$RD/plan.json" > /dev/null || { echo "review-start: a doubtful design, held for a talk with the user per Design first in skills/review.md: $RD/plan.md" >&2; exit 5; }
fi

# The planning run's sizing, per Sizing and Cost in skills/review.md, read from the change's first round: critical_path,
# and the preset and scope where the user's words name none.
PJ=$(ls "$SLUG"/[0-9]*-*/plan.json 2>/dev/null | head -1) || true
CRIT=""
if [ -n "$PJ" ]; then
  if jq -e '.critical_path == true' "$PJ" > /dev/null; then CRIT=1; fi
  PRESET=${PRESET:-$(jq -r '.preset // empty' "$PJ" | grep -xE 'light|standard|heavy' || true)}
  SCOPE=${SCOPE:-$(jq -r '.scope // empty' "$PJ" | grep -xE 'lean|normal|full' || true)}
fi
PRESET=${PRESET:-standard} SCOPE=${SCOPE:-normal}
CAT=""; [ -f "$P/catalog.md" ] && CAT=$P/catalog.md
"$HERE/review-setup.sh" "$S/head" "$S/base" "$S/round" --repo "$OWNER/$REPO" --target "$OWNER/$REPO#$N" --round-dir "$RD" \
  --model "$MODEL" --scope "$SCOPE" --preset "$PRESET" --own-pr no ${EFFORT:+--effort "$EFFORT"} ${CAT:+--catalog "$CAT"} ${CRIT:+--critical-path} "${X[@]}" \
  --notes "The user's words: $WORDS" > "$S/setup.txt" 2>&1
grep -E '^\||^Projected' "$S/setup.txt"
! grep -q '^:: head moved past round' "$S/setup.txt" || { echo "review-start: the head moved past an earlier round: a re-review runs per skills/review.md" >&2; exit 2; }
[ -z "$PLAN" ] || exit 0
# review-plan.py prints thousands with a comma, $1,240, and a round with no rates row with no figure: one the ceiling
# cannot price waits for the word like one past it.
cost=$(grep -oE '^Projected cost: about \$[0-9,]+' "$S/setup.txt" | grep -oE '[0-9,]+$' | tr -d ,) || true
why="about \$$cost, past the \$50 ceiling"; [ -n "$cost" ] || why="no dollar figure, so the \$50 ceiling cannot hold it"
[ -n "$PAST" ] || { [ -n "$cost" ] && [ "$cost" -le 50 ]; } || { echo "review-start: $why: run again with --past-ceiling on the user's word" >&2; exit 4; }

# A run again after a stop on the disk floor raises args.disk_retry by one, per The run's return in skills/review.md:
# under --cache an unchanged prompt replays the judge's cached disk answer.
DRF=$S/disk-retry-${HEAD_SHA:0:9}; DR=$(cat "$DRF" 2>/dev/null || echo 0)
if [ -s "$RD/result.json" ] && jq -e '.stopped | strings | startswith("disk")' "$RD/result.json" > /dev/null; then DR=$((DR + 1)); echo "$DR" > "$DRF"; fi
jq --arg w "$WORDS" --arg d "$S/description.md" --argjson r "$DR" '.user_words = $w | .description_file = $d | if $r > 0 then .disk_retry = $r else . end' "$S/round/args.json" > "$S/round/args.json.new"
mv "$S/round/args.json.new" "$S/round/args.json"
PRIOR=$(grep -oE 'pass [^ ]+=[^ ]+( [^ ]+=[^ ]+)* to run-local' "$S/setup.txt" | sed -E 's/^pass //; s/ to run-local$//') || true
WORKSPACE_ROOT=$ROOT node "$HERE/workflows/run-local.mjs" "$S/round/args.json" $PRIOR --sandbox --cache --model "$MODEL" > "$RD/result.json" 2> "$S/runner.log"
# A disclosure stop is the orchestrator's, which writes disclosure.json and puts the finding alone atop its report.
if jq -e '.stopped and .stopped != "disclosure"' "$RD/result.json" > /dev/null; then echo "review-start: the run stopped: $(jq -c .stopped "$RD/result.json"); free what it names and run again" >&2; exit 3; fi

# The reads the handover needs at the end, then the orchestrator.
gh api --paginate "repos/$OWNER/$REPO/commits/$HEAD_SHA/check-runs" --jq '.check_runs[] | {name, conclusion}' > "$F/checks.json"
{ gh pr view "$N" -R "$OWNER/$REPO" --json state,isDraft,headRefOid,mergeable,mergeStateStatus,headRepositoryOwner
  gh pr checks "$N" -R "$OWNER/$REPO" --required --json name,bucket 2>/dev/null || echo '[]'; } > "$F/handover.json"
"$HERE/review-orchestrator.sh" "$S/round/args.json" --model "$MODEL" > "$RD/report.md" <<EOF
The user's words: $WORDS
Target: $OWNER/$REPO#$N, head $HEAD_SHA. Round directory: $RD; the run's return: $RD/result.json; the GitHub reads made
for you: $F, the description at $S/description.md. Run your round per review/orchestrator.md.
EOF
[ -z "$CAT" ] || "$HERE/catalog-sources.py" record "$CAT" "$RD/result.json" "$RD" > /dev/null
cat "$RD/report.md"
