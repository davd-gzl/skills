#!/usr/bin/env bash
#
# Runs a review round on a pull request until the orchestrator's report, so the session that typed /ws:review loads
# no review rule while this script runs:
# the worktrees, the GitHub reads the round needs, the orchestrator's planning run, review-setup.sh, the runner and
# the orchestrator's drafting run, per *The orchestrator agent* in skills/review.md. Run it with the user's login;
# every model it starts runs in a sandbox.
#
#   ./scripts/review-start.sh [--resume | --redraft] [--assign role=profile] [--profile <name> | --model <model>] [--harness <harness>] [--guarantees <json>] [--ceiling 1..50] [--past-ceiling] [--design-heard] [words...] <owner/repo#n | pull request URL>
#   ./scripts/review-start.sh --status <round-directory>
#
# New reviews read review.json when present, otherwise models.json. --assign overrides one role.
# Repeat the selection with --resume to finish interrupted work or --redraft for drafting alone.
# --profile selects a named review_profiles entry for this invocation. Previews use the same assignments without
# writing the live round. Explicit --model keeps the legacy invocation. --harness overrides the runner fallback
# when no profile is named.
# source-only runs the finder, reflector and judge stages with source excerpts and tools disabled. It writes
# comment.md and an evidence handover. Use --expect-head to pin the head and --base to pin an ancestor for the diff.
# --output-root keeps source-only round records in a durable directory when using a temporary workspace.
#
# Words, per skills/commands/ws/review.md: quick (lean wide), lean, normal, full, tight, standard, wide, medium, high, xhigh,
# mistral, prefill (planning and projection), plan (projection only), ai (the session's, ignored here). Any other word, the user's own pull request
# (its loop applies fixes) and a head that moved past an earlier round exit 2: the session runs that round per
# skills/review.md. On a change's first round the planning run answers Design first before setup, after the danger
# pass and a reproduction where the author is from outside the project, and writes plan.json; a doubtful design
# exits 5, every run again too, until --design-heard, the user's word once the talk ends, is given. A projection
# past $50 exits 4 unless --past-ceiling, the user's word, is given.
#
# The checkout is the projects/*/checkout whose remote is the target's repository. The round directory is reused
# where the selected profile has one at the head, and the runner keeps each finished call under its cache/, so running the same
# command again after a stop replays what finished and runs the rest. A source-only run resumes its newest round at the
# head where that round wrote no comment.md yet, cut short or stopped, and opens a new one past it. Each live run writes
# launch.json in the round: the command, the workspace root and the run's args.json, a --guarantees file copied beside
# it. Setup's tables and the runner's log go to files beside the round. The plan tables end at :: review plan ready,
# before the run and its report. Setup gets no --prebuilt,
# --delta, --analyzers or --suite-min: each judge builds the project's tool from its own tree, no tool is pinned in
# toolchain_env, and the projection's high end counts no suite time.
#
# -h or --help prints this text and exits 0. Exit codes: 0, the report printed; 1, a step failed; 2, a round this
# script does not run; 3, the sandbox preflight failed or the run stopped before a draft; 4, past the spend ceiling;
# 5, a doubtful design, held for a talk with the user.
set -euo pipefail
case "${1:-}" in -h|--help) sed -n '3,/^set -euo pipefail$/p' "$0" | sed '$d; s/^# \?//'; exit 0;; esac
# A child's own exit code, a setup refusal's 2 or run-local.mjs's among them, never passes as one of this script's:
# each failed step exits 1, naming its line and where its output went.
trap 'rc=$?; echo "review-start: the step at line $LINENO exited $rc${S:+; its output, where it wrote one: $S/setup.txt, $S/runner.log}" >&2; exit 1' ERR
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd -P)
if [ "${1:-}" = --status ]; then
  [ "$#" = 2 ] || { echo 'usage: --status <round directory>' >&2; exit 2; }
  jq -er 'select(.phase) | [.target,.head,.phase] | join(" ")' "$2/launch.json"
  exit 0
fi
ROOT=$("$HERE/workspace-root" "$0") || { echo "review-start: no workspace found" >&2; exit 2; }
cd "$ROOT"
# The command, its script by absolute path, kept in the round's launch.json so a later session reruns it from the record alone.
LAUNCH_ARGV=("$HERE/review-start.sh" "$@")
CEILING=50 PAST="" HEARD="" PROFILE="" MODEL="" HARNESS=() GUARANTEES="" EXPECT_HEAD="" PIN_BASE="" OUTPUT_ROOT=""
RECOVER="" ASSIGN=()
CONFIG=$ROOT/models.json
if [ -e "$ROOT/review.json" ]; then CONFIG=$ROOT/review.json; fi
while :; do
  case "${1:-}" in
    --resume|--redraft)
      [ -z "$RECOVER" ] || { echo "choose one recovery mode" >&2; exit 1; }
      RECOVER=$1; shift;;
    --assign)
      [[ ${2:-} =~ ^[a-z-]+=[a-zA-Z0-9._-]+$ ]] || { echo "expected --assign role=profile" >&2; exit 1; }
      ASSIGN+=(--assign "$2"); shift 2;;
    --ceiling)
      [[ ${2:-} =~ ^([1-9]|[1-4][0-9]|50)$ ]] || { echo 'review-start: ceiling takes 1 to 50 USD' >&2; exit 2; }
      CEILING=$2; shift 2;;
    --past-ceiling) PAST=1; shift;;
    --design-heard) HEARD=1; shift;;
    --profile|--model|--harness|--guarantees|--expect-head|--base|--output-root)
      [[ -n "${2:-}" && $2 != -* ]] || { echo "review-start: $1 requires a value" >&2; exit 2; }
      case "$1" in
        --profile) PROFILE=$2;;
        --model) MODEL=$2;;
        --harness) HARNESS=(--harness "$2");;
        --guarantees) GUARANTEES=$2;;
        --expect-head) EXPECT_HEAD=$2;;
        --base) PIN_BASE=$2;;
        --output-root) OUTPUT_ROOT=$2;;
      esac
      shift 2;;
    *) break;;
  esac
done
if [ -n "$PROFILE" ]; then
  [[ $PROFILE =~ ^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$ ]] || { echo "review-start: invalid profile name '$PROFILE'" >&2; exit 2; }
  [ -z "$MODEL" ] && [ ${#HARNESS[@]} -eq 0 ] || { echo "review-start: --profile takes its model and harness from the review configuration" >&2; exit 2; }
fi
[ $# -ge 1 ] || { echo "review-start: no target" >&2; exit 2; }
PREFILL=""
TARGET=${!#}; WORDS="$*"; SCOPE=""; PRESET=""; EFFORT=""; PLAN=""; SOURCE_ONLY=""; CRITICAL_PATH=""; X=()
for w in "${@:1:$#-1}"; do
  case "$w" in
    quick) SCOPE=lean; PRESET=wide;; lean|normal|full) SCOPE=$w;; tight|standard|wide|light|heavy) PRESET=$w;;
    prefill) PREFILL=1;;
    low|medium|high|xhigh) EFFORT=$w;; mistral) X+=(--second-judge);; plan) PLAN=1;; ai) ;;
    source-only) SOURCE_ONLY=1;; critical-path) CRITICAL_PATH=1;;
    *) echo "review-start: '$w' runs per skills/review.md, not through this script" >&2; exit 2;;
  esac
done
if [ -n "$PREFILL" ] && [ -n "$PLAN$SOURCE_ONLY$RECOVER" ]; then
  echo "review-start: prefill requires a single standard review without plan or recovery" >&2
  exit 2
fi
if [ -n "$RECOVER" ] && [ -n "$PLAN$MODEL$SCOPE$PRESET$EFFORT$GUARANTEES$CRITICAL_PATH${X[*]-}${HARNESS[*]-}" ]; then
  echo 'review-start: recovery uses saved settings, specify only the original profile and assignments' >&2
  exit 1
fi
if [ -n "$MODEL" ] && [ "${#ASSIGN[@]}" -gt 0 ]; then echo '--assign needs a configured review' >&2; exit 1; fi
if [ -n "$SOURCE_ONLY" ] && { [ "$SCOPE" = full ] || [ -z "$PROFILE" ]; }; then
  echo "review-start: source-only requires a named profile and lean or normal scope" >&2
  exit 2
fi
if [ -n "$OUTPUT_ROOT" ]; then
  OUTPUT_ROOT=$(realpath -e -- "$OUTPUT_ROOT")
  if [ -z "$SOURCE_ONLY" ] || [ ! -d "$OUTPUT_ROOT" ] || [[ "$OUTPUT_ROOT" == /tmp/* || "$OUTPUT_ROOT" == /tmp ]]; then
    echo "review-start: --output-root requires a durable directory for a source-only round" >&2
    exit 2
  fi
fi
[[ $TARGET =~ github\.com/([^/]+)/([^/]+)/pull/([0-9]+) || $TARGET =~ ^([^/#]+)/([^/#]+)#([0-9]+)$ ]] \
  || { echo "review-start: '$TARGET' is no owner/repo#n or pull request URL" >&2; exit 2; }
OWNER=${BASH_REMATCH[1]} REPO=${BASH_REMATCH[2]} N=${BASH_REMATCH[3]}
# A source-only round says first that it reproduces nothing, so no reader takes its findings for checked ones.
[ -z "$SOURCE_ONLY" ] || echo 'Review mode: source-only. Nothing is built or run, and no finding is reproduced: every finding stays open until reproduced.'

# A preview needs no sandbox. A live round checks the exact launcher before forge reads, worktrees or models.
if [ -z "$PLAN" ] && ! WORKSPACE_ROOT="$ROOT" "$HERE/sandbox-run.sh" --preflight; then
  echo "review-start: sandbox preflight failed before dispatch" >&2
  exit 3
fi

read -r ASSOC AUTHOR BASE HEAD_OID TITLE < <(gh api "repos/$OWNER/$REPO/pulls/$N" \
  --jq '[.author_association, .user.login, .base.ref, .head.sha, .title] | join(" ")')
[ "$AUTHOR" != "$(gh api user --jq .login)" ] || { echo "review-start: the user's own pull request takes the loop of skills/review/own-pr.md" >&2; exit 2; }

# The checkout and its remote for the target's repository.
CO="" REMOTE=""
for c in projects/*/checkout; do
  REMOTE=$(git -C "$c" remote -v 2>/dev/null | awk -v r="github[.]com[:/]$OWNER/$REPO([.]git)?$" 'tolower($2) ~ tolower(r) {print $1; exit}') || true
  [ -n "$REMOTE" ] && { CO=$c; break; }
done
[ -n "$CO" ] || {
  printf 'review-start: no projects/*/checkout has a remote on %s/%s\n' "$OWNER" "$REPO" >&2
  printf 'review-start: check .gitmodules before adding a checkout. See Layout in skills/workspace.md.\n' >&2
  printf 'review-start: git submodule add https://github.com/%s/%s.git projects/<project>/checkout\n' "$OWNER" "$REPO" >&2
  exit 2
}
git -C "$CO" fetch -q "$REMOTE" "$BASE" "pull/$N/head:refs/remotes/$REMOTE/pr-$N"
HEAD_SHA=$(git -C "$CO" rev-parse "$REMOTE/pr-$N")
[ -z "$EXPECT_HEAD" ] || { [ "$HEAD_SHA" = "$EXPECT_HEAD" ] && [ "$HEAD_OID" = "$EXPECT_HEAD" ]; } ||
  { echo "review-start: expected $EXPECT_HEAD; fetched $HEAD_SHA and API reported $HEAD_OID" >&2; exit 2; }
[ "$HEAD_SHA" = "$HEAD_OID" ] || echo ":: the fetched head $HEAD_SHA is not the pull request's $HEAD_OID; reviewing the fetched one"
MB=$(git -C "$CO" merge-base "$REMOTE/$BASE" "$HEAD_SHA")
if [ -n "$PIN_BASE" ]; then
  if ! [[ $PIN_BASE =~ ^[0-9a-f]{7,40}$ ]] || ! git -C "$CO" merge-base --is-ancestor "$PIN_BASE" "$HEAD_SHA"; then
    echo "review-start: --base must identify an ancestor of the pinned head" >&2
    exit 2
  fi
  MB=$(git -C "$CO" rev-parse "${PIN_BASE}^{commit}")
fi

# Separate scratch and locks for different selections and for non-dispatching previews.
TARGET_S=$ROOT/.worktrees/scratch/$OWNER-$REPO-$N
[ -z "$SOURCE_ONLY" ] || TARGET_S+=/source-only
LOCKS=$ROOT/.worktrees/scratch/.review-locks
S=$TARGET_S
if [ -n "$PREFILL" ]; then
  S=$TARGET_S/prefill/$HEAD_SHA
elif [ -n "$PLAN" ]; then
  S=$TARGET_S/preview/${PROFILE:+named-}${PROFILE:-default}
elif [ -n "$PROFILE" ]; then
  S=$TARGET_S/profiles/$PROFILE/$HEAD_SHA
fi
if [ "${#ASSIGN[@]}" -gt 0 ]; then
  key=$(printf '%s\n' "${ASSIGN[@]}" | LC_ALL=C sort | sha256sum)
  S=$S/assign-${key%% *}
fi
mkdir -p "$S" "$LOCKS"
exec {scratch_lock}>"$S/.review.lock"
if [ -n "$RECOVER" ]; then
  flock -n "$scratch_lock" || { echo 'review-start: this review is running' >&2; exit 1; }
else
  flock "$scratch_lock"
fi
exec {selection_lock}>"$LOCKS/${OWNER,,}-${REPO,,}-$N.lock"
flock "$selection_lock"

# The round directory: the pull request's slug where one exists, else one from its title; the round at this head
# where one exists, else the highest round's number plus one, as setup numbers it.
P=$(dirname "$CO")
SLUG=""
for slug_path in "$P/reviews/$N-"*; do
  if [ -d "$slug_path" ] && [[ $slug_path != *-source-only ]]; then SLUG=$slug_path; break; fi
done
# A slug made before the pull request had a number: the one whose round's comment_*.md opens on a link to it.
[ -n "$SLUG" ] || SLUG=$(awk -v s="github.com/$OWNER/$REPO/pull/$N)" 'FNR == 1 && FILENAME !~ /-source-only\// && index($0, s) {print FILENAME; exit}' \
  "$P"/reviews/*/[0-9]*-*/comment_*.md 2>/dev/null) || true
SLUG=${SLUG%/[0-9]*-*/comment_*.md}
if [ -z "$SLUG" ]; then
  words=$(sed -E 's/^[a-z]+(\([^)]*\))?!?: //' <<< "$TITLE" | tr 'A-Z' 'a-z' | tr -cs 'a-z0-9' ' ' | awk '{print $1"-"$2"-"$3"-"$4}' | sed 's/-*$//')
  SLUG=$P/reviews/$N-$words
fi
[ -z "$SOURCE_ONLY" ] || SLUG+=-source-only
[ -z "$OUTPUT_ROOT" ] || SLUG="$OUTPUT_ROOT/${OWNER}-${REPO}-${N}-source-only"
PROFILE_ARGS=("${ASSIGN[@]}")
if [ -n "$PROFILE" ]; then PROFILE_ARGS+=(--name "$PROFILE"); fi
if [ -n "$PLAN$PREFILL" ]; then PROFILE_ARGS+=(--preview); fi
if [ -n "$MODEL" ]; then PROFILE_ARGS+=(--legacy); fi
if [ -n "$RECOVER" ]; then
  PROFILE_ARGS+=(--existing)
elif [ -n "$SOURCE_ONLY" ]; then PROFILE_ARGS+=(--new-round); fi
selected=$(python3 "$HERE/review_profile.py" "$CONFIG" "$HERE/workflows/review-pipeline.json" "$SLUG" "$HEAD_SHA" "$S" \
  "${PROFILE_ARGS[@]}" "${HARNESS[@]}" ${EFFORT:+--effort "$EFFORT"})
RD=$(jq -r .round_dir <<< "$selected")
if [ -n "$PREFILL" ]; then mkdir -p "$RD"; fi
exec {selection_lock}>&-
RD_ABS=$(realpath -m -- "$RD")
PROFILE_FILE=$(jq -r '.file // empty' <<< "$selected")
if [ -n "$PROFILE_FILE" ]; then
  MODEL=$(jq -r .orchestrator.model <<< "$selected")
  runner_harness=$(jq -r '.runner_harness // empty' <<< "$selected")
  HARNESS=()
  if [ -n "$runner_harness" ]; then HARNESS=(--harness "$runner_harness"); fi
  printf ':: review orchestrator %s via %s%s\n' "$MODEL" "$(jq -r .orchestrator.harness <<< "$selected")" "${PROFILE:+ (profile $PROFILE)}"
fi
SCOPE=${SCOPE:-$(jq -r '.defaults.scope // empty' <<< "$selected")}
PRESET=${PRESET:-$(jq -r '.defaults.width // empty' <<< "$selected")}
planning_args=(--model "$MODEL" --phase planning)
drafting_args=(--model "$MODEL")
if [ -n "$PROFILE_FILE" ]; then
  for phase in planning drafting; do
    phase_model=$(jq -r ".$phase.model" <<< "$selected")
    phase_harness=$(jq -r ".$phase.harness" <<< "$selected")
    phase_effort=$(jq -r ".$phase.effort // empty" <<< "$selected")
    phase_args=(--model "$phase_model" --harness "$phase_harness" --phase "$phase")
    if [ -n "$phase_effort" ]; then phase_args+=(--effort "$phase_effort"); fi
    if jq -e --arg harness "$phase_harness" '.adapters[$harness] != null' <<< "$selected" > /dev/null; then
      phase_args+=(--profile-file "$PROFILE_FILE")
    fi
    if [ "$phase" = planning ]; then planning_args=("${phase_args[@]}"); else drafting_args=("${phase_args[@]}"); fi
    printf ':: review %s %s via %s%s\n' "$phase" "$phase_model" "$phase_harness" "${phase_effort:+ at $phase_effort effort}"
  done
fi
# Only the two lead phases may share context, and only within this round.
if [ -z "$PLAN$SOURCE_ONLY$RECOVER" ] && jq -e '
    .defaults.reuse_lead != false and .planning.harness == "claude" and
    .drafting.harness == "claude" and .planning.model == .drafting.model' <<< "$selected" >/dev/null; then
  lead=$(printf '%s\0' "$ROOT" "$RD" "$HEAD_SHA" "$MB" "$(jq -r .planning.model <<< "$selected")" | sha256sum)
  planning_args+=(--lead "${lead%% *}")
  drafting_args+=(--lead "${lead%% *}")
fi
if [ -z "$PLAN$SOURCE_ONLY$PREFILL" ] && [ ! -f "$P/reviews/README.md" ]; then
  printf '# Reviews\n\nReview rounds on [%s](https://github.com/%s).\n' "$OWNER/$REPO" "$OWNER/$REPO" > "$P/reviews/README.md"
fi

launch=$RD/launch.json
phase() {
  jq --arg phase "$1" '.phase = $phase' "$launch" > "$launch.new"
  mv "$launch.new" "$launch"
  printf ':: %s %s\n' "$1" "$RD"
}
prior_phase=""
if [ -n "$RECOVER" ]; then
  [ "$HEAD_OID" = "$HEAD_SHA" ] && [ -f "$launch" ] && [ ! -L "$launch" ] &&
    jq -e --arg target "$OWNER/$REPO#$N" --arg head "$HEAD_SHA" --arg base "$MB" --arg root "$ROOT" \
      --arg result "$RD_ABS/result.json" --slurpfile pin "$PROFILE_FILE" --slurpfile args "$S/round/args.json" '
        .root == $root and .target == $target and .head == $head and .base == $base
        and .profile == $pin[0] and .args == $args[0] and .args.result_file == $result
      ' "$launch" >/dev/null || { echo 'review-start: saved inputs missing or changed' >&2; exit 1; }
  WORDS=$(jq -r .args.user_words "$launch")
  prior_phase=$(jq -r .phase "$launch")
  if [ -s "$RD/disclosure.json" ] || [ "$prior_phase" = held ]; then echo 'review-start: review held' >&2; exit 1; fi
  if [ "$prior_phase" = workers ]; then
    [ "$RECOVER" = --resume ] || { echo 'review-start: workers have not completed' >&2; exit 1; }
  else
    [[ $prior_phase = drafting || $prior_phase = ready ]] &&
      jq -e --arg head "$HEAD_SHA" '.sha == $head and (.stopped | not)' "$RD/result.json" >/dev/null ||
      { echo 'review-start: no completed result' >&2; exit 1; }
  fi
fi

# The worktrees, reused where they exist.
for pair in "head $HEAD_SHA" "base $MB"; do
  set -- $pair
  if [ -e "$S/$1" ]; then
    # A checkout keeps a reused worktree's uncommitted edits, which Prepare in skills/review.md reports and works around.
    dirty=$(git -C "$S/$1" status --porcelain --untracked-files=no)
    [ -z "$dirty" ] || { printf 'review-start: the reused worktree %s carries uncommitted edits, a round this script does not run:\n%s\n' "$S/$1" "$dirty" >&2; exit 2; }
    git -C "$S/$1" checkout -q --detach "$2"
  else git -C "$CO" worktree add -q --detach "$S/$1" "$2"; fi
done

# The GitHub reads the orchestrator needs, which its sandbox cannot make, trimmed to what a round reads; the plan word,
# which runs no orchestrator, makes none.
F=$S/forge; mkdir -p "$F"
PROJECT_AGENTS=""; [ ! -f "$P/AGENTS.md" ] || PROJECT_AGENTS=$ROOT/$P/AGENTS.md
if [ -z "$PLAN$SOURCE_ONLY$RECOVER" ]; then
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
valid_plan() {
  [ -f "$1" ] && [ ! -L "$1" ] && jq -es '
    length == 1 and (.[0] | (.design == "sound" or .design == "doubtful")
      and (.why | type == "string" and test("\\S")))
  ' "$1" > /dev/null 2>&1
}
# A doubtful design on this head holds every profile until the user has heard it. Serialize just the
# first planning decision so a second profile cannot start setup while that decision is being written.
same_head() {
  local round=${1%/*}
  local name=${round##*/}
  local sha=${name#*-}
  [[ $sha =~ ^[0-9a-f]{7,40}$ && $HEAD_SHA = "$sha"* ]]
}
# Each valid plan.json of a round on this head, oldest round first.
head_plans() {
  local plan
  for plan in "$SLUG"/[0-9]*-*/plan.json; do
    if same_head "$plan" && valid_plan "$plan"; then printf '%s\n' "$plan"; fi
  done
}
PRIOR_REVIEW=""
if [ -z "$PLAN$SOURCE_ONLY" ]; then
  exec {design_lock}>"$LOCKS/${OWNER,,}-${REPO,,}-$N-$HEAD_SHA.design.lock"
  flock "$design_lock"
  for prior in "$SLUG"/[0-9]*-*/plan.json "$SLUG"/[0-9]*-*/claims.md; do
    [ -f "$prior" ] && [ "${prior%/*}" != "$RD" ] || continue
    if [[ $prior = */plan.json ]] && same_head "$prior" && ! valid_plan "$prior"; then continue; fi
    if [ -n "$PREFILL" ] && { [[ $prior != */plan.json ]] || ! same_head "$prior"; }; then continue; fi
    PRIOR_REVIEW=1
    break
  done
fi
if [ -z "$PLAN$SOURCE_ONLY" ] && [ -z "$PRIOR_REVIEW$RECOVER" ]; then
  OUTSIDE=""; case "$ASSOC" in NONE|FIRST_TIME_CONTRIBUTOR) OUTSIDE=1;; esac
  if ! valid_plan "$RD/plan.json" || ! grep -q '^Cost: ' "$RD/plan.md" 2>/dev/null; then
    mkdir -p "$S/round"
    planning=$(mktemp -d "$RD/.planning.XXXXXXXX")
    jq -n --arg s "$S/round" --arg r "$ROOT/$planning" --arg h "$S/head" --arg b "$S/base" \
      --arg sha "$HEAD_SHA" --arg base_sha "$MB" --arg repo "$OWNER/$REPO" --arg desc "$S/description.md" --arg forge "$F" --arg agents "$PROJECT_AGENTS" \
      '{scratch: $s, round_dir: $r, head_worktree: $h, base_worktree: $b, sha: $sha, base_sha: $base_sha, repo: $repo, description_file: $desc, forge_dir: $forge, project_agents: $agents}' > "$S/plan-args.json"
    if ! "$HERE/review-orchestrator.sh" "$S/plan-args.json" "${planning_args[@]}" --metrics-file "$ROOT/$planning/metrics.json" {scratch_lock}>&- {design_lock}>&- > "$planning/plan.md" <<EOF
Planning run. ${PREFILL:+Planning only. Inspect the diff without executing target code or running tests. }The user's words: $WORDS
Target: $OWNER/$REPO#$N, head $HEAD_SHA at $S/head, merge base $MB at $S/base, by $AUTHOR, $ASSOC${OUTSIDE:+, from outside the project}.
Round directory: $planning; the GitHub reads made for you: $F, the description at $S/description.md. Run the planning run per
review/orchestrator.md.
EOF
    then failed="the planning run failed"
    elif ! valid_plan "$planning/plan.json" || [ ! -f "$planning/plan.md" ] || [ -L "$planning/plan.md" ]; then
      failed="invalid or missing planning output"
    else
      failed=""
    fi
    if [ -n "$failed" ]; then
      saved=$S/${planning##*/}
      mv -- "$planning" "$saved"
      echo "review-start: $failed: $saved/plan.md" >&2
      exit 1
    fi
    mv -- "$planning/plan.md" "$RD/plan.md"
    mv -- "$planning/plan.json" "$RD/plan.json"
    if [ -f "$planning/metrics.json" ]; then mv -- "$planning/metrics.json" "$RD/plan.metrics.json"; fi
    rmdir -- "$planning" 2>/dev/null || mv -- "$planning" "$S/${planning##*/}"
  fi
fi
if [ -z "$PLAN$SOURCE_ONLY" ]; then
  design=""
  while IFS= read -r plan; do
    design=${design:-$plan}
    if [ -z "$HEARD" ] && jq -e '.design == "doubtful"' "$plan" > /dev/null; then design=$plan; break; fi
  done < <(head_plans {design_lock}>&-)
  if [ -n "$design" ]; then echo "Design: $(jq -r '.design + ", " + .why' "$design")"; fi
  if [ -n "$design" ] && [ -z "$HEARD" ] && jq -e '.design == "doubtful"' "$design" > /dev/null; then
    printf ':: decision %s\n' "$(jq -c --arg head "$HEAD_SHA" --arg round "${design%/*}" '. + {head:$head, round:$round}' "$design")"
    echo "review-start: a doubtful design, held for a talk with the user per Design first in skills/review.md: ${design%.json}.md" >&2
    exit 5
  fi
  exec {design_lock}>&-
fi

if [ "$RECOVER" = --resume ] && [ "$prior_phase" = ready ]; then
  output=$RD/report.md
  if [ -n "$SOURCE_ONLY" ]; then output=$RD/comment.md; fi
  [ -s "$output" ] || { echo 'review-start: missing draft output, use --redraft' >&2; exit 1; }
  echo ":: ready $RD"
  exit 0
fi

# The planning run's sizing, per Sizing and Cost in skills/review.md, read from the change's first round: critical_path,
# and the preset and scope where the user's words name none.
PJ=""
while IFS= read -r plan; do PJ=$plan; break; done < <(head_plans)
if [ -n "$PREFILL" ]; then
  [ -n "$PJ" ] || { echo "review-start: no plan for this revision" >&2; exit 1; }
  PLAN=1
fi
CRIT=$CRITICAL_PATH
if [ -n "$PJ" ]; then
  if jq -e '.critical_path == true' "$PJ" > /dev/null; then CRIT=1; fi
  PRESET=${PRESET:-$(jq -r '.preset // empty' "$PJ" | grep -xE 'tight|standard|wide|light|heavy' || true)}
  SCOPE=${SCOPE:-$(jq -r '.scope // empty' "$PJ" | grep -xE 'lean|normal|full' || true)}
fi
PRESET=${PRESET:-standard} SCOPE=${SCOPE:-normal}
if [ -n "$PLAN" ] && [ -z "$GUARANTEES" ]; then
  while IFS= read -r plan; do design=$plan; break; done < <(head_plans)
fi
if [ -z "$GUARANTEES" ] && [ -n "${design:-}" ] && jq -e 'has("guarantees")' "$design" >/dev/null; then
  GUARANTEES=$design
fi
if [ -n "$GUARANTEES" ]; then X+=(--guarantees "$GUARANTEES"); fi
if [ -n "$SOURCE_ONLY" ]; then X+=(--source-only); fi
CAT=""; [ -f "$P/catalog.md" ] && CAT=$P/catalog.md
if [ -z "$RECOVER" ]; then
  "$HERE/review-setup.sh" "$S/head" "$S/base" "$S/round" --repo "$OWNER/$REPO" --target "$OWNER/$REPO#$N" --round-dir "$RD" \
    --model "$MODEL" "${HARNESS[@]}" ${PROFILE_FILE:+--review-profile-file "$PROFILE_FILE"} ${PLAN:+--plan-only} --scope "$SCOPE" --preset "$PRESET" --own-pr no ${EFFORT:+--effort "$EFFORT"} ${CAT:+--catalog "$CAT"} ${CRIT:+--critical-path} "${X[@]}" \
    --notes "The user's words: $WORDS" {scratch_lock}>&- > "$S/setup.txt" 2>&1
  grep -E '^\||^Focus width:|^Review mode:|^Projected' "$S/setup.txt"
  ! grep -q '^:: head moved past round' "$S/setup.txt" || { echo "review-start: the head moved past an earlier round: a re-review runs per skills/review.md" >&2; exit 2; }
  if [ -n "$PREFILL" ]; then
    summary=$(jq -cn --arg head "$HEAD_SHA" --arg target "$OWNER/$REPO#$N" --arg scope "$SCOPE" \
      --arg width "$PRESET" --arg round "${PJ%/*}" --slurpfile plan "$PJ" --slurpfile cost "$S/round/projection.json" \
      '{target:$target,head:$head,round:$round,scope:$scope,width:$width,design:$plan[0].design,
        why:$plan[0].why,sizing_reason:$plan[0].sizing_reason,cost:$cost[0].estimated_cost_usd}')
    if [ ! -f "$RD/review-profile.json" ] && [ "$PJ" = "$RD/plan.json" ]; then
      tmp=$(mktemp "$RD/.prefill.XXXXXXXX")
      printf '%s\n' "$summary" > "$tmp"
      mv "$tmp" "$RD/prefill.json"
    fi
    printf ':: prefill %s\n' "$summary"
  fi
  printf ':: review plan ready\n'
  [ -z "$PLAN" ] || exit 0
fi
if [ -z "$RECOVER" ] || [ "$prior_phase" = workers ]; then
  # Use the planner's whole-dollar estimate. An unreadable or unpriced projection still waits for the user's word.
  projection=$S/round/projection.json
  cost=$(jq -r '.estimated_cost_usd | numbers | select(. >= 0 and . == floor)' "$projection" 2>/dev/null) || cost=""
  why="about \$$cost, past the \$$CEILING ceiling"
  if [ -z "$cost" ]; then
    why="no dollar figure, so the \$$CEILING ceiling cannot hold it"
    unpriced=$(jq -r '.unpriced_models | arrays | map(strings | select(length > 0 and (test("[[:cntrl:]]") | not))) | join(", ")' "$projection" 2>/dev/null) || unpriced=""
    if [ -n "$unpriced" ]; then why="no dollar figure because rates are missing or invalid for $unpriced"; fi
  fi
  [ -n "$PAST" ] || { [ -n "$cost" ] && [ "$cost" -le "$CEILING" ]; } || { echo "review-start: $why: run again with --past-ceiling on the user's word" >&2; exit 4; }

  # A run again after a stop on the disk floor raises args.disk_retry by one, per The run's return in skills/review.md:
  # under --cache an unchanged prompt replays the judge's cached disk answer.
  DRF=$S/disk-retry-${HEAD_SHA:0:9}; DR=$(cat "$DRF" 2>/dev/null || echo 0)
  if [ -s "$RD/result.json" ] && jq -e '.stopped | strings | startswith("disk")' "$RD/result.json" > /dev/null; then DR=$((DR + 1)); echo "$DR" > "$DRF"; fi
  jq --arg w "$WORDS" --arg d "$S/description.md" --arg f "$F" --arg a "$PROJECT_AGENTS" --arg result "$RD_ABS/result.json" --argjson r "$DR" \
    '.user_words = $w | .description_file = $d | .forge_dir = $f | .project_agents = $a | .result_file = $result | if $r > 0 then .disk_retry = $r else . end' "$S/round/args.json" > "$S/round/args.json.new"
  mv "$S/round/args.json.new" "$S/round/args.json"
  if [ -z "$RECOVER" ]; then
    # Everything the run reads beside the pinned review-profile.json, as data in the round, so a run cut short resumes from
    # the round alone once its scratch is gone: the same paths give the same prompts, so --cache replays. A --guarantees file
    # is copied in, and the saved command names the copy.
    for i in "${!LAUNCH_ARGV[@]}"; do
      if [ "${LAUNCH_ARGV[$i]}" = --guarantees ] && [ -n "$GUARANTEES" ]; then
        [ "$(realpath -- "$GUARANTEES")" = "$RD_ABS/guarantees.json" ] || cp -- "$GUARANTEES" "$RD/guarantees.json"
        LAUNCH_ARGV[$((i + 1))]=$RD_ABS/guarantees.json
        break
      fi
    done
    jq -n --arg root "$ROOT" --arg head "$HEAD_SHA" --arg base "$MB" --arg target "$OWNER/$REPO#$N" \
      --slurpfile args "$S/round/args.json" --slurpfile profile "${PROFILE_FILE:-/dev/null}" \
      '{argv: $ARGS.positional, root: $root, args: $args[0], profile: $profile[0],
        target: $target, head: $head, base: $base, phase: "workers"}' \
      --args -- "${LAUNCH_ARGV[@]}" > "$launch.new"
  else
    jq --slurpfile args "$S/round/args.json" '.args = $args[0]' "$launch" > "$launch.new"
  fi
  mv "$launch.new" "$launch"
  echo ":: workers $RD"
  PRIOR=$(grep -oE 'pass [^ ]+=[^ ]+( [^ ]+=[^ ]+)* to run-local' "$S/setup.txt" | sed -E 's/^pass //; s/ to run-local$//') || true
  if [ -n "$SOURCE_ONLY" ]; then PRIOR=""; fi
  WORKSPACE_ROOT=$ROOT node "$HERE/workflows/run-local.mjs" "$S/round/args.json" $PRIOR --cache --model "$MODEL" "${HARNESS[@]}" {scratch_lock}>&- > "$RD/result.json.new" 2> "$S/runner.log"
  mv "$RD/result.json.new" "$RD/result.json"
  # A disclosure stop is the orchestrator's, which writes disclosure.json and puts the finding alone atop its report.
  if jq -e '.stopped and .stopped != "disclosure"' "$RD/result.json" > /dev/null; then echo "review-start: the run stopped: $(jq -c .stopped "$RD/result.json"); free what it names and run again" >&2; exit 3; fi
fi
if jq -e '.stopped == "disclosure"' "$RD/result.json" >/dev/null; then
  phase held
else
  jq -e --arg head "$HEAD_SHA" '.sha == $head' "$RD/result.json" >/dev/null ||
    { echo "review-start: result is not a completed result for $HEAD_SHA" >&2; exit 1; }
  phase drafting
fi

THIN=""
if ! jq -e '.stopped == "disclosure"' "$RD/result.json" > /dev/null; then
  python3 -I "$HERE/review-thin.py" "$RD/result.json" --write "$HEAD_SHA"
  if [ -f "$RD/thin.json" ]; then
    THIN="For each open cell in $RD/thin.json, record the check that answered it as settled. List remaining open cells in Decisions needed."
  fi
fi
if [ -n "$SOURCE_ONLY" ]; then
  if jq -e '.stopped == "disclosure"' "$RD/result.json" > /dev/null; then
    echo "review-start: the source review has a disclosure hold; see $RD/result.json" >&2
    exit 3
  fi
  # Setup records disclosure_in_review in args.json for a repository workspace.json lists there; assemble then keeps
  # a disclosure in the draft rather than refusing the round.
  IN_REVIEW=()
  if jq -e '.disclosure_in_review == true' "$S/round/args.json" > /dev/null; then IN_REVIEW=(--disclosure-in-review yes); fi
  "$HERE/round" assemble "$RD" --repo "$S/head" --sha "$HEAD_SHA" --base "$MB" --evidence yes "${IN_REVIEW[@]}" > "$RD/assemble.log" 2>&1 || {
    rc=$?
    [ "$rc" = 1 ] && [ -s "$RD/rows.json" ] || exit "$rc"
  }
  python3 -I "$HERE/review-source-draft.py" "$RD" "$OWNER/$REPO" "$N" "$HEAD_SHA"
  phase ready
  printf '%s\n' "$RD_ABS/comment.md"
  exit 0
fi

# The reads the handover needs at the end, then the orchestrator.
gh api --paginate "repos/$OWNER/$REPO/commits/$HEAD_SHA/check-runs" --jq '.check_runs[] | {name, conclusion}' > "$F/checks.json"
{ gh pr view "$N" -R "$OWNER/$REPO" --json state,isDraft,headRefOid,mergeable,mergeStateStatus,headRepositoryOwner
  gh pr checks "$N" -R "$OWNER/$REPO" --required --json name,bucket 2>/dev/null || echo '[]'; } > "$F/handover.json"
"$HERE/review-orchestrator.sh" "$S/round/args.json" "${drafting_args[@]}" --metrics-file "$ROOT/$RD/draft.metrics.json" {scratch_lock}>&- > "$RD/report.md.new" <<EOF
The user's words: $WORDS
Target: $OWNER/$REPO#$N, head $HEAD_SHA. Round directory: $RD; the run's return: $RD/result.json; the GitHub reads made
for you: $F, the description at $S/description.md. Run your round per review/orchestrator.md.
$THIN
EOF
[ -s "$RD/report.md.new" ] || { echo 'review-start: empty report' >&2; exit 1; }
mv "$RD/report.md.new" "$RD/report.md"
[ -z "$CAT" ] || "$HERE/catalog-sources.py" record "$CAT" "$RD/result.json" "$RD" > /dev/null
if [ -s "$RD/disclosure.json" ]; then phase held
elif ! jq -e '.stopped == "disclosure"' "$RD/result.json" >/dev/null; then phase ready; fi
cat "$RD/report.md"
if [ -s "$RD/draft.metrics.json" ]; then
  byline=$(python3 -I "$HERE/review-byline.py" "$RD")
  [ -z "$byline" ] || printf 'Model: %s\n' "$byline"
fi
