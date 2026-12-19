#!/usr/bin/env bash
#
# The fixed part of a review launch, per the Launch section of skills/review.md: the comment-blanked
# copy of the head, the risk table, each changed file's diff, the per-stage rule files, the diff
# and its material, and an args.json the parent completes and hands to the workflow.
#
#   [WORKSPACE_ROOT=<workspace>] ./scripts/review-setup.sh <head worktree> <base worktree> <scratch dir> [--preset <word>]
#       [--scope lean|normal|full] [--effort medium|high|xhigh] [--second-judge] [--repo <owner/name>] [--target <text>] [--round-dir <dir>] [--catalog <file>]
#       [--delta <path>] [--extra planner=<path>#<Heading> ...] [--prebuilt <name>] [--model <session model>]
#       [--topic <text> ...] [--group <text> --topic <text> ... ...] [--guarantees <json>] [--own-pr yes|no|auto]
#       [--own-commits <sha> ...] [--gradle-warm <task>|no] [--notes <text>] [--blind] [--analyzers <file>]
#       [--critical-path] [--coverage] [--loop] [--past-cap] [--harness <cli>] [--review-profile-file <path>] [--plan-only]
#
# WORKSPACE_ROOT names the consumer's workspace, whose models.json, workspace.json and projects/ setup reads. A copy of
# this script outside that workspace, a skills branch's worktree among them, finds neither fallback below and exits 2
# unless it is set. --critical-path sets args.critical_path, which makes every bundle holding code critical,
# and prices the plan the same way. The three launch words: --preset, the focus width, tight, standard or wide, scales the
# bundles; --scope, normal unless named, picks finder.angles from finder.scopes, the critical preset keeping its own,
# and names args.scope, whose scope_stages entry the runner lays over the stages;
# --effort sets finder.effort for every finder, the config's high where it is not named.
#
# args.stages is scripts/workflows/review-pipeline.json with the models.json review_<stage> tasks laid over it, the
# workspace.json review_bundle_lines as finder.bundle_lines and review_slots as slots where the consumer sets them, and
# the planner's rules are cut from it under args.rules_dir. --delta names a project's review.md: its own sections for
# the finders, the judges and the master's own draft go to <scratch>/project/<stage>.md, named in args.project_rules,
# and the `## Review tools` section of projects/<project>/AGENTS.md, the project holding the head's main checkout or
# else the round directory, joins the judges' file. --extra planner=<path>#<Heading> adds one section to the planner's
# rules and repeats; it feeds the planner stage only, since the finders and the judges read their folder skills, and
# review-plan.py refuses it for any other stage. Runs from the workspace root: WORKSPACE_ROOT, else the directory
# above the scripts/ link this was called through, else the nearest directory at or above the current one whose
# skills/scripts is this file's own directory, which toolchain_env exports as WORKSPACE_ROOT for the sandbox and whose
# models.json and workspace.json it reads; its sibling scripts and the runner's config are the ones beside this
# file, followed through the consumer's link to it. Prints the tables the launch reply
# pastes, the finder table among them, and the path of args.json. --model names the session's model, which every stage
# without a model key runs on. --harness supplies the runner's default CLI to the plan.
# --plan-only prepares the plan and its artifacts without starting target programs, builds or tests.
# --suite-min <minutes> includes measured test-suite time in the plan's upper estimate.
# --topic adds one args.topics entry, printed under the plan's table. --group <text> opens a
# topic group and every --topic after it, up to the next --group, is that group's: args.topic_groups lists them,
# [{group, topics}], and args.topics still every topic in the order given; each group runs one bound finder carrying
# its topics alone, and a topic before any --group runs a finder of its own. --own-pr auto, the default, sets
# args.own_pr where the pull request's author is the account gh is signed in as, per Own PR in skills/review.md.
# --loop names a round of the own-PR loop in review/own-pr.md: it needs --round-dir, writes a `loop` file in the round's
# directory, and counts the marked rounds of the change, every slug and each critical pass included, against the loop's
# cap of five: a sixth runs only with --past-cap, the user's word. The loop's first round refuses a head behind its
# base's tip, or a tip the clone lacks, but under --own-commits; a later one prints how far behind. Where the
# signed-in login wrote the pull request and its diff changes scripts/ or tools/ of a skills checkout, setup refuses to
# run any copy but the head's own. Run from a skills head's own scripts/, it builds that head's round binary, and its
# `:: args at` line names the run-local.mjs to launch.
# --own-commits names the pull request's own commits where no base isolates them, a stack on an open parent whose head
# moved: the plan and the risk table then measure those commits' diffs alone. --gradle-warm names the unit
# test task a head worktree carrying gradlew runs once in the background, testDebugUnitTest unless named, so the
# judges' first Gradle run finds a warm cache; no skips it. --analyzers names the candidates file the analyzers' run
# wrote, per Reproduce the failure in skills/review.md, its list landing in args.analyzer_candidates for the judges.
# --catalog names the project's catalog: round sections over it lists the sections this diff touches, each with its
# files and its lines, what breaks there, into args.sections, which the catalog angle checks; with no catalog, or no
# section touched, args.sections is empty, no catalog angle runs and setup says so.
# On a Go head, with --coverage alone, ./scripts/test-check runs the change's own tests under the sandbox, its
# candidates landing in args.test_candidates for the judges the same way; a run that ran nothing is named and the
# launch goes on. Without it setup runs no test, since a package's tests can take half an hour of CPU. On every Go
# head test-check --warm-only builds the judges' warm Go cache, one per Go module under .worktrees/gocache-warm/ kept
# across rounds, in the background while setup's other steps run.
# --notes and --blind fill args.notes and args.blind; args.threads says there are none when the forge shows no
# comment, review or inline comment; a slug holding earlier rounds gets round prior run over it, and the args.js the
# workflow loads is written last, so the launch is the Workflow call alone.
#
# -h or --help prints this text and exits 0.
#
# Exit codes: 0, setup done and args.json written; 1, a missing positional argument, or a step it runs failed,
# blank-comments.py, round risk, review-plan.py, the head's cargo build, an own commit that does not apply, a
# round directory numbered off the slug's rounds or a change whose rounds sit under another slug, each with its output on stderr; 2,
# a refusal before or while writing, with its reason on stderr: no workspace found, a scratch under /tmp, an unknown argument or preset,
# a --group with no --topic, --preset critical with no --topic, a stale round binary, a disk under the judges' floor,
# --loop with no --round-dir, a loop round past its cap, or behind its base or lacking its tip on the loop's first round,
# a change to the review scripts run from another copy of them,
# no DISK_MB in the runner, an own commit that resolves to nothing, a <scratch>/trees holding what setup did not put
# there, or a prebuilt gno whose GNOROOT is gone or outside the head.
set -euo pipefail
case "${1:-}" in -h|--help) sed -n '2,/^set -euo pipefail$/p' "$0" | sed '$d; s/^# \?//'; exit 0;; esac
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd -P)
# Never a directory merely holding skills/scripts/: a nested worktree or a tree under review can hold one.
ROOT=$("$HERE/workspace-root" "$0") || { echo "review-setup: no workspace: set WORKSPACE_ROOT, call this through the workspace's scripts/ link, or run inside the workspace mounting this skills checkout" >&2; exit 2; }
cd "$ROOT"
ALL_ARGS=("$@")
HEAD_WT=${1:?usage: ./scripts/review-setup.sh <head worktree> <base worktree> <scratch dir> [options]; --help for them}; BASE_WT=${2:?usage: ./scripts/review-setup.sh <head worktree> <base worktree> <scratch dir> [options]}; SCRATCH=${3:?usage: ./scripts/review-setup.sh <head worktree> <base worktree> <scratch dir> [options]}; shift 3
# A round's inputs outlive the session's scratch: /tmp is wiped mid-session, and a resumed round then
# runs without its rules, its risk table and its private-names list.
PRESET=standard; SCOPE=normal; EFFORT=""; REPO=""; TARGET=""; ROUND_DIR=""; CATALOG=""; DELTA=""; PREBUILT=""; MODEL=""; EXTRA=(); OWN_PR=auto; TOPICS=(); TGROUPS=(); OWNER=(); PLAN_X=(); OWN=(); WARM=testDebugUnitTest; NOTES=""; BLIND=""; ANALYZERS=""; CRITICAL_PATH=""; SECOND_JUDGE=""; COVERAGE=""; PAST_CAP=""; LOOP=""; HARNESS=""; PLAN_ONLY=""; PROFILE_FILE=""; GUARANTEES=""; GUARANTEE_SNAPSHOT=""
SOURCE_ONLY=""
CONFIG=$HERE/workflows/review-pipeline.json
RUNNER=$HERE/workflows/review-pipeline.js
while [ $# -gt 0 ]; do
  case "$1" in
    --preset) PRESET=$2; shift 2;;
    --scope) SCOPE=$2; shift 2;;
    --effort) EFFORT=$2; shift 2;;
    --repo) REPO=$2; shift 2;;
    --target) TARGET=$2; shift 2;;
    --round-dir) ROUND_DIR=$2; shift 2;;
    --catalog) CATALOG=$2; shift 2;;
    --delta) DELTA=$2; shift 2;;
    --extra) EXTRA+=(--extra "$2"); shift 2;;
    --prebuilt) PREBUILT=$2; shift 2;;
    --model) MODEL=$2; shift 2;;
    --harness) HARNESS=$2; shift 2;;
    --review-profile-file) PROFILE_FILE=$2; shift 2;;
    --plan-only) PLAN_ONLY=1; shift;;
    --source-only) SOURCE_ONLY=1; shift;;
    --own-pr) OWN_PR=$2; shift 2;;
    # A topic names the last --group before it, by index, or -1 before any.
    --topic) TOPICS+=("$2"); OWNER+=($(( ${#TGROUPS[@]} - 1 ))); PLAN_X+=(--topic "$2"); shift 2;;
    --group) TGROUPS+=("$2"); PLAN_X+=(--group "$2"); shift 2;;
    --guarantees) GUARANTEES=$(realpath -- "$2"); shift 2;;
    --suite-min) PLAN_X+=(--suite-min "$2"); shift 2;;
    --own-commits) shift; while [ $# -gt 0 ] && [ "${1#--}" = "$1" ]; do OWN+=("$1"); shift; done
      [ ${#OWN[@]} -gt 0 ] || { echo "review-setup: --own-commits takes at least one sha" >&2; exit 2; };;
    --gradle-warm) WARM=$2; shift 2;;
    --notes) NOTES=$2; shift 2;;
    --blind) BLIND=1; shift;;
    --coverage) COVERAGE=1; shift;;
    --past-cap) PAST_CAP=1; shift;;
    --loop) LOOP=1; shift;;
    --critical-path) CRITICAL_PATH=1; PLAN_X+=(--critical-path); shift;;
    --second-judge) SECOND_JUDGE=1; PLAN_X+=(--second-judge); shift;;
    --analyzers) ANALYZERS=$(realpath "$2"); shift 2;;
    *) echo "review-setup: unexpected argument $1" >&2; exit 2;;
  esac
done
if [[ $(realpath -m "$SCRATCH") == /tmp/* ]] && ! { [ -n "$SOURCE_ONLY" ] && [ -n "$ROUND_DIR" ] && [[ $(realpath -m "$ROUND_DIR") != /tmp/* ]]; }; then
  echo "review-setup: keep the round outside /tmp, which can be wiped mid-session" >&2
  exit 2
fi
if [ -n "$SOURCE_ONLY" ] && { [ "$PRESET" = critical ] || [ "$SCOPE" = full ] || [ -n "$COVERAGE$ANALYZERS$LOOP" ] || [ "${#TOPICS[@]}" -gt 0 ]; }; then
  echo "review-setup: source-only accepts normal or lean review without execution stages" >&2
  exit 2
fi
# Normalize focus words to the preset IDs stored in existing review records.
case "$PRESET" in review) PRESET=standard;; *" review") PRESET=${PRESET% review};; esac
case "$PRESET" in tight) PRESET=heavy;; wide) PRESET=light;; esac
known=$(python3 -c 'import json, sys; print(" ".join(k for k in json.load(open(sys.argv[1]))["presets"] if not k.startswith("_")))' "$CONFIG")
case " $known " in *" $PRESET "*) ;; *) echo "review-setup: no preset '$PRESET'; the config holds $known" >&2; exit 2;; esac
scopes=$(python3 -c 'import json, sys; print(" ".join(json.load(open(sys.argv[1]))["finder"].get("scopes", {})))' "$CONFIG")
case " $scopes " in *" $SCOPE "*) ;; *) echo "review-setup: no scope '$SCOPE'; the config holds $scopes" >&2; exit 2;; esac
case "$EFFORT" in ""|medium|high|xhigh) ;; *) echo "review-setup: no effort '$EFFORT'; it takes medium, high or xhigh" >&2; exit 2;; esac
# A critical round's work is its bounds: one with none would launch no finder and judge nothing.
[ "$PRESET" != critical ] || [ ${#TOPICS[@]} -gt 0 ] || { echo "review-setup: --preset critical runs only the bounds it is given; pass each as --topic, grouped under --group" >&2; exit 2; }
# The runner passes --evidence yes to round assemble, and a binary built before that flag takes any --flag and ignores
# it, so the evidence gate would fail open: such a binary stops the launch. A skills head reviewed by its own copy builds
# its round binary first, which cargo leaves as it is where nothing the binary needs moved.
if [ -z "$PLAN_ONLY$SOURCE_ONLY" ] && [ "$(cd "$HEAD_WT/scripts" 2>/dev/null && pwd -P)" = "$HERE" ] && [ -f "$HEAD_WT/tools/Cargo.toml" ]; then
  cargo build --release -q --manifest-path "$HEAD_WT/tools/Cargo.toml" >&2 || { echo "review-setup: cargo build of $HEAD_WT/tools failed" >&2; exit 1; }
fi
usage=$("$HERE/round" assemble 2>&1 || true)
grep -q -- '--evidence yes' <<<"$usage" || { echo "review-setup: round assemble has no --evidence: the round binary is stale; rebuild the tools, cargo build --release --manifest-path $(dirname "$HERE")/tools/Cargo.toml, then re-run" >&2; exit 2; }
# A binary built before --disclosure-in-review ignores it and exits 3 on a disclosure the consumer posts in review.
grep -q -- '--disclosure-in-review yes' <<<"$usage" || { echo "review-setup: round assemble has no --disclosure-in-review: the round binary is stale; rebuild the tools, cargo build --release --manifest-path $(dirname "$HERE")/tools/Cargo.toml, then re-run" >&2; exit 2; }
# Each judge returns at once under the runner's DISK_MB floor. Setup checks the scratch filesystem against it before its
# first write and again after its last, the blanked head copy included, so a disk under it stops the launch rather than
# the judge; the finders' worktrees, about 150 MB each, still come after both checks. The floor is read from the
# runner, a bare integer or nothing, so the two cannot drift.
floor=$(sed -n 's/^const DISK_MB = \([0-9][0-9]*\)[[:space:]]*;\?[[:space:]]*\(\/\/.*\)\?$/\1/p' "$RUNNER")
[ -n "$floor" ] || { echo "review-setup: no const DISK_MB = <integer> in $RUNNER to check the disk against" >&2; exit 2; }
disk_floor() {
  local d=$SCRATCH mb; while [ ! -d "$d" ]; do d=$(dirname "$d"); done
  mb=$(df -Pm "$d" | awk 'NR==2{print $4}')
  [ "$mb" -ge "$floor" ] || { echo "review-setup: $mb MB free on the filesystem of $SCRATCH $1, under the $floor MB floor the judges refuse under; free space, then re-run" >&2; exit 2; }
}
disk_floor "before setup writes"
# A group is its topics: one with none would start a bound finder with nothing to break.
for k in "${!TGROUPS[@]}"; do
  case " ${OWNER[*]-} " in *" $k "*) ;; *) echo "review-setup: --group '${TGROUPS[$k]}' carries no --topic; put its bounds after it" >&2; exit 2;; esac
done
# A bare number becomes <owner>/<repo>#<number>: the claims heading is built from it, and a bare #<n>
# links to the workspace repo it renders in.
case "$TARGET" in \#[0-9]*|[0-9]*) [ -n "$REPO" ] && [ -z "${TARGET//[#0-9]/}" ] && TARGET="$REPO#${TARGET#\#}";; esac
# The pull request's author, head branch and head commit, read from the forge, never remembered. The head commit goes in
# args.pr_head, what a later read of the forge is compared with to see whether another push moved it mid-round.
# The number is the target's first #<n>, so a target carrying its title after the number still resolves.
n=$(printf '%s' "$TARGET" | grep -oE '#[0-9]+' | head -1 | tr -d '#' || true)
[ -n "$n" ] || n=$(printf '%s' "$TARGET" | grep -oE '[0-9]+$' || true); author=""; BRANCH=""; PR_HEAD=""; title=""; BASE_TIP=""
if [ -n "$REPO" ] && [ -n "$n" ]; then
  read -r author BRANCH PR_HEAD BASE_TIP title < <(gh pr view "$n" -R "$REPO" --json author,headRefName,headRefOid,baseRefOid,title --jq '.author.login + " " + .headRefName + " " + .headRefOid + " " + .baseRefOid + " " + .title' 2>/dev/null || true) || true
  # A forge answering no base tip leaves the title's first word there.
  [[ $BASE_TIP =~ ^[0-9a-f]{40}([0-9a-f]{24})?$ ]] || { title="$BASE_TIP${title:+ $title}"; BASE_TIP=""; }
fi
[ -n "$BRANCH" ] || BRANCH=$(git -C "$HEAD_WT" symbolic-ref --short -q HEAD || true)
# The forge's other answers are read in the background while the local steps run, each drained where it is used.
# An exit before a read is drained stops it and every process it started, rather than leaving gh running.
# A parent dies before its children are reaped, so it starts no next step; and only a read still setup's own child is
# reaped, never a process that took a finished read's PID. Never failing: under set -e a failed kill in the trap would
# replace setup's own exit status.
reap() { local p k; for p; do k=$(pgrep -P "$p" || true); kill "$p" 2>/dev/null || true; reap $k; done; }
reap_reads() { local p; for p; do [ "$(ps -o ppid= -p "$p" 2>/dev/null | tr -d ' ')" != $$ ] || reap "$p"; done; }
trap 'reap_reads ${threads_pid-} ${related_pid-} ${warm_pid-}' EXIT
# Where the threads sit: a pull request with none says so, so no stage spends a call finding out.
exec {threads_fd}< <(
  if [ -n "$PR_HEAD" ] && [ -z "$BLIND" ]; then
    nt=$(( $(gh api "repos/$REPO/issues/$n/comments" --jq length 2>/dev/null || echo 1) + $(gh api "repos/$REPO/pulls/$n/comments" --jq length 2>/dev/null || echo 1) + $(gh api "repos/$REPO/pulls/$n/reviews" --jq length 2>/dev/null || echo 1) ))
    [ "$nt" != 0 ] || echo "none: the pull request has no comment, review or inline comment"
  fi)
threads_pid=$!
# Own PR: the round stops at findings.md where the reviewer wrote the target.
# AUTHORED is the forge's answer alone, since --own-pr yes can be forced on someone else's pull request.
AUTHORED=no
if [ -n "$REPO" ] && [ -n "$n" ]; then
  me=$(gh api user --jq .login 2>/dev/null || true)
  [ -n "$author" ] && [ "$author" = "$me" ] && AUTHORED=yes
fi
if [ "$OWN_PR" = auto ]; then
  OWN_PR=$AUTHORED
  [ -z "$REPO" ] || [ -z "$n" ] || echo ":: author ${author:-unknown}, signed in as ${me:-unknown}: own pull request $OWN_PR"
fi
# The own-PR loop's round count and cap need the round's directory, and so does a refusal on its first round.
[ -z "$LOOP" ] || [ -n "$ROUND_DIR" ] || { echo "review-setup: a --loop round is counted against the loop's cap in review/own-pr.md, so pass --round-dir" >&2; exit 2; }
# A prebuilt gno finds its standard library through GNOROOT, else through the source path compiled into it, so a binary
# whose build worktree was removed fails every gno test on the stdlib. The root is resolved here and pinned in toolchain_env.
GNOROOT_PIN=""
if [ -z "$PLAN_ONLY" ] && [ "${PREBUILT##*/}" = gno ]; then
  bin=$(PATH="$SCRATCH/bin:$HOME/bin:$PATH" command -v gno || true)
  # A relative --scratch makes command -v answer a relative path, which the `cd /` below cannot run.
  [ -n "$bin" ] && bin=$(realpath "$bin")
  if [ -n "$bin" ]; then
    # It may be built from the head, the author's code, so it is asked its root from inside the sandbox.
    # The head is resolved first, since a relative path names nothing once the call runs from /.
    head_abs=$(cd "$HEAD_WT" && pwd -P)
    root=$(cd / && env -u GNOROOT WORKSPACE_ROOT="$ROOT" SANDBOX_BIN="$(dirname "$bin")" "$HERE/sandbox-run.sh" "$head_abs" -- gno env GNOROOT || true)
    # Resolved through every link and `..`, from /, so the directory checked is the directory pinned.
    real=$(cd / && cd -P -- "$root" 2>/dev/null && pwd -P || true)
    redo="rebuild it from the head worktree"
    [ -d "$HEAD_WT/gnovm" ] || redo="install it at the gno revision the target names, per skills/review.md"
    { [ -n "$real" ] && [ -d "$real/gnovm/stdlibs" ]; } || { echo "review-setup: $bin resolves GNOROOT to ${root:-nothing}, which holds no gnovm/stdlibs; $redo" >&2; exit 2; }
    # A head carrying gno's source built the binary, so its answer is the author's and only the head
    # worktree or a directory in it is pinned: any other gno tree it named, a private worktree included,
    # would be mounted into every later sandbox of the round. A head without that source runs the
    # round's own gno, built at a pinned revision per skills/review.md, whose root lies outside it.
    if [ -d "$HEAD_WT/gnovm" ]; then
      case "$real/" in "$head_abs"/*) ;;
        *) echo "review-setup: $bin resolves GNOROOT to $real, outside the head worktree $HEAD_WT, which carries gno's source; rebuild it from the head worktree" >&2; exit 2;;
      esac
    fi
    GNOROOT_PIN=$real; echo ":: gno at $bin, GNOROOT $real"
  else echo ":: gno is not under $SCRATCH/bin or on PATH yet, so its GNOROOT is unchecked"; fi
fi
# A Go head runs the toolchain its go.mod pins, first in toolchain_env: the system Go is a newer minor that
# GOTOOLCHAIN=auto accepts, and its go/types text drifts. A pin with no unpacked toolchain is fetched below.
GO_BIN=""
gover=$(sed -n 's/^go[[:space:]]\+\([0-9][0-9a-z.]*\).*/\1/p' "$HEAD_WT/go.mod" 2>/dev/null | head -1 || true)
# From Go 1.21 a go line of 1.N names the release 1.N.0, the version its download carries; 1.26rc1 is a release of its
# own.
if [[ $gover =~ ^1\.([0-9]+)$ ]] && [ "${BASH_REMATCH[1]}" -ge 21 ]; then gover=$gover.0; fi
# A toolchain line is the toolchain GOTOOLCHAIN=auto switches to where it is newer than the one PATH runs.
gotc=$(sed -n 's/^toolchain[[:space:]]\+\(go[0-9][0-9a-z.]*\).*/\1/p' "$HEAD_WT/go.mod" 2>/dev/null | head -1 || true)
if [ -n "$gover" ]; then
  pin="go.mod pins go $gover${gotc:+ and toolchain $gotc, which GOTOOLCHAIN=auto switches to where it is newer}"
  # A pin with no unpacked toolchain is fetched here, once: Go's own download, checked against the checksum database,
  # run from an empty directory so no go.mod of the head is read, into a cache of its own and copied under the
  # workspace's .worktrees/, which no /tmp wipe reaches, once it reports the pinned version: a Go older than 1.21
  # ignores GOTOOLCHAIN and names its own root. A failed fetch leaves the note below. Go writes its module cache
  # read-only whatever GOFLAGS says, so the copy is made writable and nothing left behind stops setup.
  if [ -z "$PLAN_ONLY" ] && [ ! -d "$ROOT/.worktrees/toolchain/go$gover/bin" ] && command -v go >/dev/null 2>&1; then
    tcwork=$(mktemp -d "${TMPDIR:-/tmp}/review-go-toolchain.XXXXXX")
    if tcroot=$(cd "$tcwork" && GOMODCACHE="$tcwork/mod" GOFLAGS=-modcacherw GOTOOLCHAIN="go$gover" go env GOROOT 2>/dev/null) && [ -x "$tcroot/bin/go" ] \
       && [ "$(cd "$tcwork" && GOTOOLCHAIN=local "$tcroot/bin/go" env GOVERSION 2>/dev/null)" = "go$gover" ] \
       && mkdir -p "$ROOT/.worktrees/toolchain" && cp -a "$tcroot" "$ROOT/.worktrees/toolchain/.go$gover.$$" \
       && chmod -R u+w "$ROOT/.worktrees/toolchain/.go$gover.$$" && mv -T "$ROOT/.worktrees/toolchain/.go$gover.$$" "$ROOT/.worktrees/toolchain/go$gover"; then echo ":: fetched go$gover into $ROOT/.worktrees/toolchain/go$gover"
    else chmod -R u+w "$ROOT/.worktrees/toolchain/.go$gover.$$" 2>/dev/null || true; rm -rf "$ROOT/.worktrees/toolchain/.go$gover.$$" || true
      echo ":: could not fetch go$gover"; fi
    chmod -R u+w "$tcwork" 2>/dev/null || true; rm -rf "$tcwork" || true
  fi
  if [ -d "$ROOT/.worktrees/toolchain/go$gover/bin" ]; then GO_BIN=$ROOT/.worktrees/toolchain/go$gover/bin; echo ":: $pin; go$gover first on the stages' PATH from $GO_BIN"
  else echo ":: $pin, and $ROOT/.worktrees/toolchain/go$gover/bin does not exist, so the stages run whatever go PATH finds; fetch it there per the project's AGENTS.md, then re-run setup"; fi
fi
HEAD_SHA=$(git -C "$HEAD_WT" rev-parse HEAD)
# The forge's head and the worktree's differ for a snapshot of an uncommitted build, and also when a push has not
# reached the forge yet: args.pr_head then holds a head the round never read, so the launch re-reads it first.
if [ -n "$PR_HEAD" ] && [ "$PR_HEAD" != "$HEAD_SHA" ]; then
  echo ":: the pull request's head ${PR_HEAD:0:9} is not the worktree's ${HEAD_SHA:0:9}: a snapshot, or a push the forge has not shown yet; re-read it before the launch"
fi
# args.pr names the pull request at the head the round reads; a snapshot round carries none.
PR_REF=""; [ -n "$PR_HEAD" ] && [ "$PR_HEAD" = "$HEAD_SHA" ] && PR_REF="$REPO#$n"
BASE_SHA=$(git -C "$BASE_WT" rev-parse HEAD)
# A change to the review machinery reviewed by the workspace's older copy of it never runs the code under review. Only
# on a pull request the signed-in login wrote: anyone else's scripts are code setup must not run. Three dots, since a base
# worktree on a newer base would list that base's own script changes.
# The master's own steps, round stop among them, still run the workspace's copies.
# A skills checkout holds its tools/ and its own setup; a consumer's scripts/ links its setup into skills/.
if [ "$AUTHORED" = yes ] && [ -f "$HEAD_WT/tools/Cargo.toml" ] && [ -f "$HEAD_WT/scripts/review-setup.sh" ] && [ ! -L "$HEAD_WT/scripts/review-setup.sh" ]; then
  # The pull request's whole diff, from the base's tip where the clone holds it: a later loop round's base worktree is
  # the last round's head, and a fix's own round's a snapshot, either of which hides the branch's earlier script edits.
  from=$BASE_SHA
  if [ -n "$BASE_TIP" ] && git -C "$HEAD_WT" cat-file -e "$BASE_TIP^{commit}" 2>/dev/null; then from=$BASE_TIP; fi
  machinery=$(git -C "$HEAD_WT" diff --name-only "$from...$HEAD_SHA" -- scripts tools)
  if [ -n "$machinery" ] && [ "$(cd "$HEAD_WT/scripts" && pwd -P)" != "$HERE" ]; then
    echo "review-setup: this change edits the review machinery, $(head -3 <<<"$machinery" | paste -sd, -), and setup runs the copy in $HERE; run the head's own: WORKSPACE_ROOT=$ROOT $(cd "$HEAD_WT" && pwd -P)/scripts/review-setup.sh $(printf '%q ' "${ALL_ARGS[@]}")" >&2; exit 2
  fi
fi
# How far the head is behind its base's tip, for the own-PR loop, which merges the base before its first round. Only
# on a --loop round: the head against the tip, whatever the base worktree, which a later round sets to the last head.
BEHIND=""
if [ -n "$LOOP" ] && [ -n "$BASE_TIP" ]; then
  if git -C "$HEAD_WT" cat-file -e "$BASE_TIP^{commit}" 2>/dev/null; then BEHIND=$(git -C "$HEAD_WT" rev-list --count "$HEAD_SHA..$BASE_TIP")
  else BEHIND=unfetched; fi
fi
mkdir -p "$SCRATCH" "$SCRATCH/bin"
# The warm Go cache, which exists whether or not anything built it, since sandbox-run refuses a missing one. It sits
# outside the sandbox's own caches, which a sweep can take mid-round. Every head naming the module writes it through a
# build that runs none of its code, so it crosses sandbox-run's one cache per tree and commit by that trust alone.
# Each path resolves from the workspace root before the cd, since one given relative names a directory there.
test_check() {
  local head base scratch
  head=$(cd "$HEAD_WT" && pwd -P); base=$(cd "$BASE_WT" && pwd -P); scratch=$(cd "$SCRATCH" && pwd -P)
  (cd / && PATH="${GO_BIN:+$GO_BIN:}$PATH" WORKSPACE_ROOT="$ROOT" SANDBOX_BIN="$scratch/bin" SANDBOX_GOCACHE="$GOWARM" \
    "$HERE/test-check" "$head" "$base" "$@" --sandbox "$HERE/sandbox-run.sh")
}
GOWARM=""
if [ -z "$PLAN_ONLY$SOURCE_ONLY" ] && [ -f "$HEAD_WT/go.mod" ]; then
  mod=$(sed -n 's/^module[[:space:]]\+"\{0,1\}\([^[:space:]"]*\).*/\1/p' "$HEAD_WT/go.mod" | head -1 | tr -c 'A-Za-z0-9._\n-' _)
  # A leading dot would name . or .., or a .trash. directory the sweep below deletes.
  case $mod in ''|.*) mod=unnamed;; esac
  # This module's cache is marked, as sandbox-run marks the one it reads, since Go never changes its mtime; every other
  # module's unmarked for three days goes. One setup at a time, so none sweeps a cache another is marking.
  warmdir="$ROOT/.worktrees/gocache-warm"; mkdir -p "$warmdir"
  (
    flock 9
    mkdir -p "$warmdir/$mod" && touch "$warmdir/$mod"
    find -P "$warmdir" -mindepth 1 -maxdepth 1 -type d ! -name '.trash.*' -mmin +4320 \
      -exec sh -c 'mv -T "$1" "$(mktemp -u "${1%/*}/.trash.XXXXXX")"' _ {} \; 2>/dev/null || true
  ) 9> "$warmdir/.lock"
  # What the sweep renamed goes with no lock held. u+rwx first: a read-only directory in a cache stops rm.
  for d in "$warmdir"/.trash.*; do
    if [ -d "$d" ] && [ ! -L "$d" ]; then chmod -R u+rwx "$d" 2>/dev/null || true; rm -rf "$d" 2>/dev/null || true; fi
  done
  GOWARM=$(cd "$warmdir/$mod" && pwd -P)
  exec {warm_fd}< <(test_check "$(cd "$SCRATCH" && pwd -P)" --warm "$GOWARM" --warm-only 2>&1 || echo ":: warm: no Go cache built, test-check exit $?")
  warm_pid=$!
fi
echo ":: head $HEAD_SHA base $BASE_SHA"
[ -n "$PR_HEAD" ] && [ "$PR_HEAD" != "$HEAD_SHA" ] && echo ":: pull request head $PR_HEAD differs from the head worktree's $HEAD_SHA"
# The pull requests changing a file this diff changes, the open ones first, then the closed and merged ones, then those
# whose full text, title, body and comments, carries the target's title words, per Prepare in
# skills/review.md: one fixing the same defect makes the target a duplicate, and one closing a candidate turns
# that finding into a link to it. Open and closed are two queries, so a long closed history never pushes an open
# duplicate past the limit. The title stands in for the symbol the change fixes, which no finder has named yet: its
# conventional-commit prefix, fix(scope):, is dropped, and so is any word holding a colon, a qualifier such as repo:
# that would widen the search. Each row names owner/repo#n, which links wherever it is pasted. The queries run in the
# background, both lists at once, and their rows print after test-check's line.
exec {related_fd}< <(if [ -n "$REPO" ] && [ -z "$BLIND" ]; then
  git -C "$HEAD_WT" diff --name-only "$BASE_SHA" "$HEAD_SHA" > "$SCRATCH/changed-paths.txt"
  for st in open closed; do
    { gh pr list -R "$REPO" --state $st --limit 300 --json number,state,title,files > "$SCRATCH/related-$st.json" 2>/dev/null \
      || { echo ":: $st pull requests unread: gh pr list failed"; echo '[]' > "$SCRATCH/related-$st.json"; }; } &
  done
  wait
  python3 -I -c '
import json, sys
paths = set(open(sys.argv[1]).read().split()); me, repo = sys.argv[2], sys.argv[3]
for f, kind in ((sys.argv[4], "open"), (sys.argv[5], "closed or merged")):
    try: prs = json.load(open(f))
    except ValueError: print(":: %s pull requests unread: gh pr list answered no JSON" % kind); continue
    rows = [(sorted(paths & {x["path"] for x in pr["files"]}), pr) for pr in prs if str(pr["number"]) != me]
    rows = sorted((r for r in rows if r[0]), key=lambda r: -len(r[0]))
    for hit, pr in rows[:6]:
        print(":: %s %s#%d also changes %d of these files, %s: %s" % (pr["state"].lower(), repo, pr["number"], len(hit), ", ".join(hit[:4]), pr["title"]))
    if len(rows) > 6:
        print(":: %d more %s pull requests change one or more of these files" % (len(rows) - 6, kind))
' "$SCRATCH/changed-paths.txt" "$n" "$REPO" "$SCRATCH/related-open.json" "$SCRATCH/related-closed.json"
  if [ -n "$n" ]; then
    # One argument a word: gh quotes an argument holding a space, which makes the search an exact phrase.
    read -ra all <<<"$(printf '%s' "$title" | sed -E 's/^[[:alnum:]_-]+(\([^)]*\))?!?:[[:space:]]*//')"
    words=(); for w in "${all[@]}"; do case "$w" in *:*) ;; *) words+=("$w");; esac; done
    if [ ${#words[@]} -gt 0 ]; then
      gh search prs --repo "$REPO" --limit 30 --json number,state,title,repository -- "${words[@]}" 2>/dev/null | python3 -I -c '
import json, sys
me, repo = sys.argv[1], sys.argv[2]
rows = [pr for pr in json.load(sys.stdin) if not (str(pr["number"]) == me and pr["repository"]["nameWithOwner"] == repo)]
for pr in rows[:6]:
    print(":: %s %s#%d carries the title words in its text: %s" % (pr["state"].lower(), pr["repository"]["nameWithOwner"], pr["number"], pr["title"]))
if len(rows) > 6:
    print(":: %d more pull requests carry the title words" % (len(rows) - 6))
' "$n" "$REPO" || echo ":: full-text search unread: gh search prs failed"
    fi
  fi
fi)
related_pid=$!
# --own-commits: the risk table and the plan measure DIFF_BASE..DIFF_HEAD, each named commit's
# `git diff <sha>^ <sha>` applied in history order onto the oldest one's parent. A commit sitting on the one before it
# is taken as is, so a contiguous run is its own real pair; any other is cherry-picked in memory, and a conflict stops
# setup naming it. Reverse-applying the commits onto the head is no substitute: the merges after them rewrote their lines.
DIFF_BASE=$BASE_SHA; DIFF_HEAD=$HEAD_SHA
if [ ${#OWN[@]} -gt 0 ]; then
  declare -A want=()
  for c in "${OWN[@]}"; do
    s=$(git -C "$HEAD_WT" rev-parse --verify -q "$c^{commit}") || { echo "review-setup: own commit $c resolves to nothing in $HEAD_WT" >&2; exit 2; }
    want[$s]=1
  done
  ordered=()
  while read -r s; do [ -n "${want[$s]-}" ] && ordered+=("$s"); done < <(git -C "$HEAD_WT" rev-list --topo-order --reverse "$BASE_SHA..$HEAD_SHA")
  [ ${#ordered[@]} -eq ${#want[@]} ] || { echo "review-setup: ${#ordered[@]} of the ${#want[@]} own commits lie between the base and the head" >&2; exit 2; }
  DIFF_BASE=$(git -C "$HEAD_WT" rev-parse "${ordered[0]}^"); DIFF_HEAD=$DIFF_BASE
  for c in "${ordered[@]}"; do
    p=$(git -C "$HEAD_WT" rev-parse "$c^")
    if [ "$p" = "$DIFF_HEAD" ]; then DIFF_HEAD=$c; continue; fi
    tree=$(git -C "$HEAD_WT" merge-tree --write-tree --merge-base "$p" "$DIFF_HEAD" "$c") \
      || { echo "review-setup: own commit ${c:0:9} conflicts with the own commits before it; name a run that applies in order" >&2; exit 1; }
    DIFF_HEAD=$(git -C "$HEAD_WT" commit-tree "${tree%%$'\n'*}" -p "$DIFF_HEAD" -m "review-setup: own commit $c on the ones before it")
  done
  echo ":: own commits ${#ordered[@]}, measured on ${DIFF_BASE:0:9}..${DIFF_HEAD:0:9}:$(git -C "$HEAD_WT" diff --shortstat "$DIFF_BASE" "$DIFF_HEAD"), against base to head:$(git -C "$HEAD_WT" diff --shortstat "$BASE_SHA" "$HEAD_SHA"); the diff's line numbers are at ${DIFF_HEAD:0:9}, which later commits may have moved at the head"
fi
# Earlier rounds of the same change, in every review tree: a target with no projects/<repo>/ of its own is filed wherever
# its first round was written, so a round directory anywhere else starts the count over. A draft's first line links the
# pull request; a slug made before the pull request had a number carries no link, so a round whose claims heading opens
# on the head branch's name, or whose sha is an ancestor of the head that the base does not hold, is the same change;
# under --own-commits the parent their run sits on is a base too, so a stacked parent's rounds are not this change's.
BLIND="$BLIND" LOOP="$LOOP" PLAN_ONLY="$PLAN_ONLY" PROFILE_FILE="$PROFILE_FILE" HERE="$HERE" PRESET="$PRESET" PAST_CAP="$PAST_CAP" BEHIND="$BEHIND" BASE_TIP="$BASE_TIP" OWN_COMMITS="${OWN[*]-}" \
  python3 - "$REPO" "$TARGET" "$ROUND_DIR" "$HEAD_WT" "$HEAD_SHA" "$BASE_SHA" "$BRANCH" "$DIFF_BASE" <<'PY' || exit $?
import glob, os, re, subprocess, sys
repo, target, round_dir, head_wt, head, base, branch, own_base = sys.argv[1:]
own = os.path.realpath(os.path.dirname(round_dir.rstrip('/'))) if round_dir else None
slugs = {}
n = re.search(r'#(\d+)|/pull/(\d+)', target)
if repo and n:
    pr = re.compile(rf'github\.com/{re.escape(repo)}/pull/{n.group(1) or n.group(2)}\)')
    for pat in ('projects/*/reviews/**/comment_*.md', 'projects/*/checkout/reviews/**/comment_*.md'):
        for f in glob.glob(pat, recursive=True):
            try: first = open(f).readline()
            except OSError: continue
            rnd = os.path.dirname(f)
            # A critical pass writes inside the round it closes, critical-<n>/, one level deeper.
            if os.path.basename(rnd).startswith('critical-'): rnd = os.path.dirname(rnd)
            if pr.search(first): slugs.setdefault(os.path.realpath(os.path.dirname(rnd)), set()).add(os.path.basename(rnd))
# A review tree may nest its slugs, reviews/pr/5xxx/<slug>/ in one, so the round directories are found at any depth.
rounds = [r for pat in ('projects/*/reviews/**/[0-9]*-*', 'projects/*/checkout/reviews/**/[0-9]*-*') for r in glob.glob(pat, recursive=True)
          if re.fullmatch(r'\d+-[0-9a-f]{7,40}', os.path.basename(r)) and os.path.isdir(r)]
# Every <n>-<sha>/ beside the round directory is an earlier round of it, whatever files it holds: a round written under
# an older naming carries neither a comment_*.md nor a claims.md, and its sha may be gone from the head's history.
if own and os.path.isdir(own):
    for d in os.listdir(own):
        p = os.path.join(own, d)
        if re.fullmatch(r'\d+-[0-9a-f]{7,40}', d) and os.path.isdir(p) and os.path.realpath(p) != os.path.realpath(round_dir):
            slugs.setdefault(own, set()).add(d)
if rounds:
    # One batch resolves every round's sha prefix; a round of another repository resolves to nothing here.
    q = ''.join(os.path.basename(r).split('-', 1)[1] + '^{commit}\n' for r in rounds)
    out = subprocess.run(['git', '-C', head_wt, 'cat-file', '--batch-check'], input=q, capture_output=True, text=True).stdout.split('\n')
    # The commits the head holds and neither base does, read once rather than tested a round at a time.
    between = set(subprocess.run(['git', '-C', head_wt, 'rev-list', head, '--not', base, own_base], capture_output=True, text=True).stdout.split())
    for r, line in zip(rounds, out):
        sha, kind = (line.split(' ') + [''])[:2]
        if kind == 'commit' and sha in between:
            slugs.setdefault(os.path.realpath(os.path.dirname(r)), set()).add(os.path.basename(r))
# A rewritten branch leaves no ancestor behind, and its name survives in the heading; a default branch names no change.
if branch and branch not in ('main', 'master'):
    named = re.compile(rf'# Claims: (?:branch )?{re.escape(branch)}(?=[\s:,]|$)')
    for r in rounds:
        try: first = open(os.path.join(r, 'claims.md')).readline()
        except OSError: continue
        if named.match(first): slugs.setdefault(os.path.realpath(os.path.dirname(r)), set()).add(os.path.basename(r))
# A round directory made before setup, as review-start.sh makes it, or a re-run over one, is found above as this
# change's; it is no earlier round, so it neither counts its slug as holding the change's rounds nor in the numbering.
if own:
    name = os.path.basename(round_dir.rstrip('/'))
    slugs.get(own, set()).discard(name)
    if not slugs.get(own): slugs.pop(own, None)
others = sorted(s for s in slugs if s != own)
# A change whose rounds already sit in two slugs takes its next round in either; refusing each in favour of the
# other would refuse every round. Only a slug holding none of its rounds is refused.
if others and own in slugs:
    print(':: earlier rounds of this change also in ' + ', '.join(f'{os.path.relpath(s)} ({", ".join(sorted(slugs[s]))})' for s in others))
# A blind round is measured against those rounds and reads none of them, so it counts in a slug of its own.
elif others and os.environ.get('BLIND'):
    print(':: blind: earlier rounds of this change in ' + ', '.join(os.path.relpath(s) for s in others) + ' stay unread')
elif others:
    print(f'review-setup: {target or "this change"} already has rounds in ' + ', '.join(f'{os.path.relpath(s)} ({", ".join(sorted(slugs[s]))})' for s in others) +
          '; put --round-dir there as the next round, or name a stack\'s own commits with --own-commits', file=sys.stderr)
    sys.exit(1)
if own:
    # The next round is numbered after the highest, so a round dir numbered from 1 beside earlier ones stops here.
    num = lambda r: int(r.split('-', 1)[0])
    top = max(map(num, slugs.get(own, ())), default=0)
    later = [r for r in slugs.get(own, ()) if num(r) > num(name)] if re.fullmatch(r'\d+-[0-9a-f]{7,40}', name) else []
    profile_file = os.environ['PROFILE_FILE']
    resume = False
    if later and os.path.isdir(round_dir) and head.startswith(name.split('-', 1)[1]) and not os.environ['PLAN_ONLY']:
        from pathlib import Path
        sys.path.insert(0, os.environ['HERE'])
        from review_profile import FILENAME, read
        selected = read(Path(profile_file)) if profile_file else {'name': None}
        def separate_profile(r):
            sibling_path = Path(own) / r / FILENAME
            if profile_file and not sibling_path.exists() and not sibling_path.is_symlink():
                return head.startswith(r.split('-', 1)[1])
            try:
                sibling = read(sibling_path)
            except (OSError, ValueError):
                return False
            return sibling['head'] == head and sibling['name'] != selected['name']
        resume = all(separate_profile(r) for r in later)
    valid = re.fullmatch(r'\d+-[0-9a-f]{7,40}', name)
    if not valid or (num(name) != top + 1 and not resume and not os.environ['PLAN_ONLY']):
        print(f'review-setup: {os.path.relpath(own)} holds rounds up to {top}, so this round is {top + 1}-<head sha>, not {name}', file=sys.stderr)
        sys.exit(1)
    print(f':: slug {os.path.relpath(own)}, ' + (f'earlier rounds {", ".join(sorted(slugs[own], key=num))}' if own in slugs else 'no earlier round of this change') + f'; this is round {num(name)}')
    if os.environ['LOOP']:
        # The own-PR loop's count, per review/own-pr.md: every round and critical pass of the change, in every slug,
        # that a --loop setup marked, and this one. A fix's own round, step 10 of Fix in change.md, carries no mark.
        loop = lambda d: os.path.isfile(os.path.join(d, 'loop'))
        marked = lambda d: loop(d) + sum(loop(p) for p in glob.glob(os.path.join(d, 'critical-[0-9]*')))
        dirs = [os.path.join(s, r) for s, rs in slugs.items() for r in rs]
        # A critical pass closing round_dir counts round_dir too, which the slug check left out as this round's own.
        passing = os.environ['PRESET'] == 'critical' and os.path.isfile(os.path.join(round_dir, 'claims.md'))
        count = sum(map(marked, dirs + ([round_dir] if passing else []))) + 1
        print(f':: own-PR loop: round {count} of at most 5, 3 where round stop names a mechanism an earlier round named')
        if count > 5 and not os.environ['PAST_CAP']:
            print(f'review-setup: this is round {count} of the own-PR loop, past its cap of five in review/own-pr.md; a further round runs only on the user\'s word, passed as --past-cap', file=sys.stderr)
            sys.exit(2)
        behind, tip = os.environ['BEHIND'], os.environ['BASE_TIP'][:9]
        late = f'the head is {behind} commit{"" if behind == "1" else "s"} behind its base\'s tip {tip}' if behind not in ('', '0', 'unfetched') else \
            f'the base\'s tip {tip} is not in this clone: fetch it' if behind == 'unfetched' else ''
        # A stack named by its own commits sits on a parent that moved, which no merge of the base settles.
        if late and count == 1 and not os.environ['OWN_COMMITS']:
            print(f'review-setup: {late}; merge the base first, per Merging in skills/git.md, then re-run', file=sys.stderr)
            sys.exit(2)
        if late: print(f':: {late}')
PY
# Each step's own status, never the pipe's: `cmd | tail -1` exits with tail's 0, so a `round`
# built before a subcommand existed printed the usage text and this script ran on past it.
step() { local out; if ! out=$("$@" 2>&1); then printf '%s\n' "$out" >&2; echo "review-setup: ${1##*/} ${2-} failed" >&2; exit 1; fi; printf '%s\n' "$out" | tail -1; }
# A re-run over its own scratch blanks the head afresh: the copy is this script's output, and the head may have moved.
rm -rf "$SCRATCH/head-nocomments"
# Every line, never the last alone: above its summary it names each language left on the full-line rule.
blanked=$("$HERE/blank-comments.py" "$HEAD_WT" "$SCRATCH/head-nocomments" 2>&1) \
  || { printf '%s\n' "$blanked" >&2; echo "review-setup: blank-comments.py failed" >&2; exit 1; }
printf '%s\n' "$blanked"
# The slice pack every finder and judge reads first: each changed function at the head and the merge base, with its
# callers and callees, written once for the round.
"$HERE/review-slices.py" "$HEAD_WT" "$BASE_SHA" "$HEAD_SHA" "$SCRATCH/slices.md" \
  || { echo "review-setup: review-slices.py failed" >&2; exit 1; }
echo ":: slices: $(grep -c '^## ' "$SCRATCH/slices.md") changed functions and removed-line blocks in $SCRATCH/slices.md"
step "$HERE/round" risk "$HEAD_WT" "$DIFF_BASE" "$DIFF_HEAD" ${ROUND_DIR:+--prior "$(dirname "$ROUND_DIR")"} --out "$SCRATCH/risk.md" --json "$SCRATCH/risk.json"
# Each changed file's own diff with its enclosing functions, so a judge reads its candidates' hunks, never the whole change:
# a rename keeps its old path beside the new, each path taken literally, and a re-run starts from an empty directory.
rm -rf "$SCRATCH/diffs"
git -C "$HEAD_WT" diff -M --name-status -z "$DIFF_BASE" "$DIFF_HEAD" | while IFS= read -r -d '' st && IFS= read -r -d '' f; do
  old=$f
  case $st in R*|C*) IFS= read -r -d '' f;; esac
  mkdir -p "$SCRATCH/diffs/$(dirname "$f")"
  GIT_LITERAL_PATHSPECS=1 git -C "$HEAD_WT" diff -W -M "$DIFF_BASE" "$DIFF_HEAD" -- "$old" "$f" > "$SCRATCH/diffs/$f.diff"
done
# The catalog's sections this diff touches, each with its files and its lines, and the files no section maps:
# round sections writes them, args.sections carries them, and the catalog angle checks the diff against the lines.
# No catalog, or no section touched, leaves args.sections empty and no catalog angle runs.
echo '{"sections": [], "unmapped": []}' > "$SCRATCH/sections.json"
if [ -z "$CATALOG" ]; then
  echo ":: sections: no catalog, so args.sections is empty and no catalog angle runs"
# Exit 1 names changed code no section maps and still prints the JSON; only exit 2 is a failure.
elif { "$HERE/round" sections --catalog "$CATALOG" --diff "$HEAD_WT" "$DIFF_BASE" "$DIFF_HEAD" > "$SCRATCH/sections.json.new" 2> "$SCRATCH/sections.err"; rc=$?; [ "$rc" -le 1 ]; }; then
  mv "$SCRATCH/sections.json.new" "$SCRATCH/sections.json"
  python3 -I - "$SCRATCH/sections.json" <<'PY'
import json, sys
s = json.load(open(sys.argv[1]))
touched = s.get('sections') or []
lines = sum(len(x.get('lines') or []) for x in touched)
unmapped = len(s.get('unmapped') or [])
print(f':: sections: {len(touched)} touched, {lines} lines for the catalog angle, {unmapped} unmapped files' if touched
      else ':: sections: the catalog has no section this diff touches, so args.sections is empty and no catalog angle runs')
PY
else
  rm -f "$SCRATCH/sections.json.new"
  echo ":: sections: round sections failed, $(tail -1 "$SCRATCH/sections.err"); args.sections is empty and no catalog angle runs"
fi
# Snapshot ownership once so preview and execution use the same manifest.
if [ -n "$GUARANTEES" ]; then
  GUARANTEE_SNAPSHOT="$SCRATCH/guarantees.json"
  jq -e 'if type == "array" then . else .guarantees end | select(type == "array")' "$GUARANTEES" > "$GUARANTEE_SNAPSHOT.new" \
    || { echo "review-setup: --guarantees needs a JSON array or a guarantees field" >&2; exit 2; }
  mv "$GUARANTEE_SNAPSHOT.new" "$GUARANTEE_SNAPSHOT"
  PLAN_X+=(--guarantees "$GUARANTEE_SNAPSHOT")
fi
# The project delta's sections reach the finders, the judges and the master through args.project_rules, written below.
plan_out=$("$HERE/review-plan.py" --preset "$PRESET" --scope "$SCOPE" ${EFFORT:+--set "finder.effort=$EFFORT"} --rules-out "$SCRATCH/rules" --diff "$HEAD_WT" "$DIFF_BASE" "$DIFF_HEAD" ${CATALOG:+--catalog "$CATALOG"} \
  --material-out "$SCRATCH/material.json" --projection-out "$SCRATCH/projection.json" --diff-out "$SCRATCH/diff.md" --risk "$SCRATCH/risk.json" --sections "$SCRATCH/sections.json" ${MODEL:+--model "$MODEL"} ${HARNESS:+--harness "$HARNESS"} ${PROFILE_FILE:+--review-profile-file "$PROFILE_FILE"} $([ "$OWN_PR" = yes ] && echo --own-pr) "${EXTRA[@]}" "${PLAN_X[@]}" 2>&1) \
  || { printf '%s\n' "$plan_out" >&2; echo "review-setup: review-plan.py failed" >&2; exit 1; }
# The cross-family finders the plan packed: a twin of each finder of the session's model, where the config names that model.
NXF=$(printf '%s\n' "$plan_out" | sed -n 's/^Bundles: [0-9]* of at most [0-9]* lines of code, [0-9]* hot, \([0-9]*\) cross-family finders*\..*/\1/p')
XF_CUT=$(printf '%s\n' "$plan_out" | sed -n 's/^Cut: \(.*\)\.$/\1/p')
# The stage table with its topics and the projection, the rules table aside: the one table the launch reply pastes.
printf '%s\n' "$plan_out" | awk '/^Focus width:|^Review mode:/{print; next} /^\| Stage \| Model/{t=1} /^\| Stage \| Rules/{t=0} /^Projected round/{t=1} t'
# The risk table: the finder table above is the runner's packing.
cat "$SCRATCH/risk.md"
# The names the round must not carry, for round check --private, one a line: the private_names of the workspace's
# workspace.json, read now and never remembered. A workspace with no list writes no file.
python3 -I -c 'import json, sys; n = json.load(open(sys.argv[1])).get("private_names") or []; n and print("\n".join(n))' \
  "$ROOT/workspace.json" > "$SCRATCH/private-names.txt" 2>/dev/null && [ -s "$SCRATCH/private-names.txt" ] || rm -f "$SCRATCH/private-names.txt"
# A private target reviewed from a private tree names itself in every link the draft must carry, so its own name leaves the list.
rd=$ROUND_DIR; while [ -n "$rd" ] && [ ! -d "$rd" ]; do rd=$(dirname "$rd"); done
# A round directory outside any repository, or in one with no origin, has no remote: git's failure would end setup
# under pipefail.
rd_remote=$(git -C "${rd:-.}" remote get-url origin 2>/dev/null | sed -E 's#^(https://github.com/|git@github.com:)##; s#\.git$##' || true)
if [ -f "$SCRATCH/private-names.txt" ] && [ -n "$REPO" ] && [ -n "$rd_remote" ] \
  && [ "$(gh repo view "$REPO" --json visibility --jq .visibility 2>/dev/null)" = PRIVATE ] \
  && [ "$(gh repo view "$rd_remote" --json visibility --jq .visibility 2>/dev/null)" = PRIVATE ]; then
  grep -vxF -e "$REPO" -e "${REPO#*/}" "$SCRATCH/private-names.txt" > "$SCRATCH/private-names.tmp" || true
  mv "$SCRATCH/private-names.tmp" "$SCRATCH/private-names.txt"
fi
disk_floor "after setup's own writes"
THREADS=$(cat <&"$threads_fd"); exec {threads_fd}<&-; unset threads_pid
SOURCE_ONLY="$SOURCE_ONLY" LOOP="$LOOP" CONFIG="$CONFIG" DELTA="$DELTA" OWNER="${OWNER[*]-}" ROOT="$ROOT" HERE="$HERE" GNOROOT_PIN="$GNOROOT_PIN" GO_BIN="$GO_BIN" GOWARM="$GOWARM" PR_HEAD="$PR_HEAD" PR_REF="$PR_REF" NOTES="$NOTES" BLIND="$BLIND" THREADS="$THREADS" ANALYZERS="$ANALYZERS" CRITICAL_PATH="$CRITICAL_PATH" SECOND_JUDGE="$SECOND_JUDGE" NXF="${NXF:-0}" XF_CUT="$XF_CUT" SCOPE="$SCOPE" EFFORT="$EFFORT" HARNESS="$HARNESS" PROFILE_FILE="$PROFILE_FILE" PLAN_ONLY="$PLAN_ONLY" GUARANTEE_SNAPSHOT="${GUARANTEE_SNAPSHOT:-}" python3 - "$SCRATCH" "$HEAD_WT" "$BASE_WT" "$HEAD_SHA" "$BASE_SHA" "$PRESET" "$REPO" "$TARGET" "$ROUND_DIR" "$CATALOG" "$PREBUILT" "$MODEL" "$OWN_PR" "${#TOPICS[@]}" "${TOPICS[@]}" "${#TGROUPS[@]}" "${TGROUPS[@]}" <<'PY'
import json, os, re, shlex, shutil, subprocess, sys
S, head_wt, base_wt, head, base, preset, repo, target, round_dir, catalog, prebuilt, model, own_pr, ntopics = sys.argv[1:15]
topics = sys.argv[15:15 + int(ntopics)]; rest = sys.argv[15 + int(ntopics):]
groups = rest[1:1 + int(rest[0])]
cfg = json.load(open(os.environ['CONFIG']))
cfg.pop('_doc', None); cfg.get('presets', {}).pop('_doc', None)
# Each stage's model comes from models.json, the one file a model is set in, per Invariant 11: the workspace's, never
# the one models.py finds beside the real skills checkout, which a consumer linking skills/ from elsewhere does not hold.
sys.path.insert(0, os.environ['HERE'])
import models
profile = None
try:
    if os.environ['PROFILE_FILE']:
        from review_profile import apply_profile
        profile = apply_profile(cfg, os.environ['PROFILE_FILE'])
        if profile['head'] != head:
            raise ValueError('the review profile was pinned at a different head')
    else:
        models.review_models(cfg, models.load(path=os.path.join(os.environ['ROOT'], 'models.json')))
    models.review_workspace(cfg, os.environ['ROOT'])
except ValueError as e:
    sys.exit(f'review-setup: {e}')
# Without an override, the runner inherits these jobs' settings from the owning stages.
for optional in ('content_finder', 'reflector'):
    if not any(cfg.get(optional, {}).get(key) for key in ('model', 'harness', 'effort', 'variants')):
        cfg.pop(optional, None)
# The review_cross_family model runs on the user's word, --second-judge, as both finder twin and second judge, or in
# the roles the review profile names for it: without either the stage goes.
if os.environ.get('SECOND_JUDGE') and cfg.get('cross_family'): cfg['cross_family']['roles'] = ['finder', 'judge']
elif not (cfg.get('cross_family') or {}).get('roles'): cfg.pop('cross_family', None)
# The launch words, after models.json so the user's --effort wins: the scope's angles, never on the critical preset,
# whose empty list the runner would otherwise join them to, and every finder's effort.
if preset != 'critical':
    cfg.setdefault('finder', {})['angles'] = list(cfg['finder'].get('scopes', {}).get(os.environ['SCOPE']) or [])
if os.environ.get('EFFORT'): cfg['finder']['effort'] = os.environ['EFFORT']
risk = json.load(open(f'{S}/risk.json'))
free = shutil.disk_usage(S).free // (1024 * 1024)
# Every stage's shell opens with toolchain_env, so the memory cap there bounds each process it starts: a finder
# building the input that exhausts memory gets its own out-of-memory error at a fifth of RAM, never the kernel's
# OOM killer taking the desktop session and every agent with it. The cap is on writable data, ulimit -d, never on
# address space: V8's WebAssembly memory and headless Chromium reserve tens of gigabytes they never write, so ulimit -v
# stops vitest and Playwright from starting. The gno build, its test binaries, go test -race and a txtar run fit.
mem_kb = next((int(l.split()[1]) for l in open('/proc/meminfo') if l.startswith('MemTotal:')), 0) if os.path.exists('/proc/meminfo') else 0
cap = f'ulimit -d {mem_kb // 5}; ' if mem_kb else ''
args = {
    'target': target or 'the target', 'repo': repo or 'the repository', 'sha': head, 'base_sha': base,
    'head_worktree': head_wt, 'base_worktree': base_wt, 'round_dir': round_dir if round_dir and not os.environ['PLAN_ONLY'] else f'{S}/round',
    'review_sandbox': os.path.join(os.environ['HERE'], 'review-sandbox'),
    'scratch': f'{S}/work', 'toolchain_env': f'{cap}export PATH=' + (f'{os.environ["GO_BIN"]}:' if os.environ.get('GO_BIN') else '') + f'{S}/bin:$HOME/bin:$PATH' + (f'; export GNOROOT={shlex.quote(os.environ["GNOROOT_PIN"])}' if os.environ.get('GNOROOT_PIN') else '') + f'; export WORKSPACE_ROOT={shlex.quote(os.environ["ROOT"])} SANDBOX={shlex.quote(os.environ["HERE"] + "/sandbox-run.sh")} SANDBOX_BIN={shlex.quote(os.path.abspath(S) + "/bin")}' + (f' SANDBOX_GOCACHE={shlex.quote(os.environ["GOWARM"])}' if os.environ.get('GOWARM') else ''),
    'material': json.load(open(f'{S}/material.json')), 'diff_file': f'{S}/diff.md', 'diff_file_blank': f'{S}/diff-blank.md', 'diff_dir': f'{S}/diffs', 'slice_pack': f'{S}/slices.md',
    'head_nocomments': f'{S}/head-nocomments', 'file_lines': {f['path']: f['added'] + f['deleted'] for f in risk.get('files', [])},
    'file_kinds': {f['path']: f['kind'] for f in risk.get('files', []) if f.get('kind')},
    'file_length': {f['path']: sum(1 for _ in open(os.path.join(head_wt, f['path']), errors='replace'))
                    for f in risk.get('files', []) if os.path.isfile(os.path.join(head_wt, f['path']))},
    'risk': {k: risk.get(k, []) for k in ('hot', 'warm', 'cold')}, 'risk_file': f'{S}/risk.md', 'risk_json': f'{S}/risk.json',
    'free_mb': free, 'stages': cfg, 'preset': preset, 'scope': os.environ['SCOPE'], 'rules_dir': f'{S}/rules',
    # The round tool whose --evidence setup checked above, so the assemble command the run returns runs that build.
    'round_bin': os.path.join(os.environ['HERE'], 'round'),
}
if os.environ.get('CRITICAL_PATH'): args['critical_path'] = True
if os.environ.get('SOURCE_ONLY'): args['source_only'] = True
# A stage on another provider's model, the second finder or any stage whose model runs off claude, reads whatever tree
# it is shown, so the round's trees come from a bare repository holding exactly the head and the merge base, which
# run-local.mjs requires before such a stage reads one. A stage naming no model runs on the session's.
xf = (cfg.get('cross_family') or {}).get('model') or ''
default_harness = os.environ['HARNESS']
scope_overrides = cfg.get('scope_stages', {}).get(os.environ['SCOPE'], {})
preset_overrides = cfg.get('presets', {}).get(preset, {})
stages_run = {}
for table in (cfg, scope_overrides, preset_overrides):
    for key, stage in table.items():
        if key not in ('presets', 'scope_stages', 'review_adapters') and not key.startswith('_') and isinstance(stage, dict):
            stages_run.setdefault(key, {}).update(stage)
def off_claude(stage):
    stage_model = stage.get('model') or model or ''
    auto_harness = 'claude' if stage_model.startswith('claude-') else default_harness or ('opencode' if stage_model else 'claude')
    return (stage.get('harness') or auto_harness) != 'claude'
if profile:
    args['review_profile'] = profile.get('name')
if not args.get('source_only') and ((profile and profile['drafting']['harness'] != 'claude') or any(off_claude(stage) for stage in stages_run.values())):
    import subprocess
    out = os.path.abspath(f'{S}/trees')
    # A re-run replaces the directory whole, so it may hold only what setup puts there: the bare repository and its
    # own head and base worktrees. Anything else, another repository's worktree at any depth among them, is named and
    # kept: the bare repository holds no .git, so every .git below the directory but head's and base's is another's.
    bare = os.path.join(out, 'repo.git')
    def repo_of(d):
        r = subprocess.run(['git', '-C', d, 'rev-parse', '--git-common-dir'], capture_output=True, text=True)
        return os.path.realpath(os.path.join(d, r.stdout.strip())) if r.returncode == 0 else None
    stray = [e.path for e in os.scandir(out) if e.name not in ('repo.git', 'head', 'base') or repo_of(e.path) != os.path.realpath(bare)] if os.path.isdir(out) else []
    stray += [d for d, dirs, files in os.walk(out) if '.git' in dirs + files and d not in stray + [os.path.join(out, 'head'), os.path.join(out, 'base')]]
    if stray:
        print(f'review-setup: {out} holds what setup did not make, so it is not removed: {", ".join(stray)}; move each elsewhere, then re-run', file=sys.stderr)
        sys.exit(2)
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
    try:
        subprocess.run(['bash', os.path.join(os.environ['HERE'], 'workflows/review-trees.sh'),
                        head_wt, head, base, out], check=True)
    except subprocess.CalledProcessError:
        shutil.rmtree(out)
        sys.exit('review-setup: could not prepare the pinned trees')
    args['head_worktree'] = os.path.join(out, 'head')
    args['base_worktree'] = os.path.join(out, 'base')
    nxf = int(os.environ.get('NXF') or 0)
    cut = os.environ.get('XF_CUT') or ''  # the twins finder.max_per_bundle cut, as the plan's Cut line names them
    runs = (f'{nxf} more finder{" runs" if nxf == 1 else "s run"} on {xf}, a twin of each finder over a bundle'
            + (f', {cut}' if cut else '') + ', so launch under run-local.mjs' if nxf
            else f'no finder runs on {xf}: ' + (cut or ('this round packs no finder over a bundle' if 'finder' in (cfg['cross_family'].get('roles') or ['finder'])
                                                       else 'its roles name the second judge alone'))) \
        if xf and not xf.startswith('claude-') else 'a stage runs off claude'
    print(f':: trees: {runs}; the head and the merge base are read from {out}, a bare repository holding those two commits alone')
# A finder and a judge read their folder skill and no corpus section, per Invariant 13, so the project's own review
# notes reach them as a file of their own, cut from the --delta file alone and never from an --extra:
# args.project_rules names one per stage where the delta carries any of its sections.
if os.environ.get('DELTA'):
    lines = open(os.environ['DELTA'], encoding='utf-8').read().split('\n')
    def own(heading):
        at = next((i for i, l in enumerate(lines) if l.strip() == f'## {heading}'), None)
        if at is None: return ''
        end = next((j for j in range(at + 1, len(lines)) if re.match(r'#{1,2} ', lines[j])), len(lines))
        return '\n'.join(lines[at:end]).strip() + '\n'
    os.makedirs(f'{S}/project', exist_ok=True)
    # The master drafts: the sections on links, output, bands and the final check go to project/master.md, which it
    # reads before the draft.
    for stage, heads in (('finder', ('Review the diff', 'The catalog', 'Calibration')), ('verifier', ('Run tests', 'Write tests', 'Calibration')),
                         ('master', ('Links & citations', 'Output', 'Calibration', 'Rules', 'Final check'))):
        parts = [p for p in map(own, heads) if p]
        if parts:
            open(f'{S}/project/{stage}.md', 'w', encoding='utf-8').write(f'<!-- {os.environ["DELTA"]} -->\n' + '\n'.join(parts))
            args.setdefault('project_rules', {})[stage] = f'{S}/project/{stage}.md'
# The judges run the tool the project names for a crash, a race, a nondeterminism or a cost, per Steps in
# skills/review-judge/SKILL.md: the `## Review tools` section of projects/<project>/AGENTS.md joins project/verifier.md.
# The project is the one whose directory holds the head's main checkout, else the round directory.
def project_of(path):
    rel = os.path.relpath(os.path.realpath(path), os.path.realpath(os.environ['ROOT'])).split(os.sep)
    return rel[1] if len(rel) > 1 and rel[0] == 'projects' else None
listed = os.popen(f'git -C {shlex.quote(head_wt)} worktree list --porcelain 2>/dev/null').read().split('\n')
main_wt = next((l[len('worktree '):] for l in listed if l.startswith('worktree ')), '')
for p in [x for x in (main_wt and project_of(main_wt), round_dir and project_of(round_dir)) if x]:
    agents = os.path.join(os.environ['ROOT'], 'projects', p, 'AGENTS.md')
    text = open(agents, encoding='utf-8').read().split('\n') if os.path.isfile(agents) else []
    at = next((i for i, l in enumerate(text) if l.strip() == '## Review tools'), None)
    if at is None: continue
    end = next((j for j in range(at + 1, len(text)) if re.match(r'#{1,2} ', text[j])), len(text))
    os.makedirs(f'{S}/project', exist_ok=True)
    # Appended to what the delta wrote this run, else a fresh file: a re-run's scratch holds the last run's.
    path, cut = f'{S}/project/verifier.md', 'verifier' in args.get('project_rules', {})
    with open(path, 'a' if cut else 'w', encoding='utf-8') as f:
        f.write(('\n' if cut else '') + f'<!-- projects/{p}/AGENTS.md -->\n' + '\n'.join(text[at:end]).strip() + '\n')
    args.setdefault('project_rules', {})['verifier'] = path
    print(f':: review tools: projects/{p}/AGENTS.md reaches the judges through project/verifier.md')
    break
if repo: args['blob_url'] = f'https://github.com/{repo}/blob/{head}'
# A repository the workspace's workspace.json lists under disclosure_in_review is itself the private tree a disclosure
# goes to: the runner neither stops on one nor has round assemble refuse it, and the draft carries it; the reviewer's
# own pull request fixes it as any finding.
try: in_review = json.load(open(os.path.join(os.environ['ROOT'], 'workspace.json'))).get('disclosure_in_review')
except (OSError, ValueError, AttributeError): in_review = None
if isinstance(in_review, list) and repo in in_review: args['disclosure_in_review'] = True
if os.path.exists(f'{S}/private-names.txt'): args['private_names'] = f'{S}/private-names.txt'
if catalog: args['catalog'] = os.path.abspath(catalog)
args['sections'] = json.load(open(f'{S}/sections.json'))
if prebuilt: args['prebuilt'] = prebuilt
if model: args['model'] = model
# A consumer defining .claude/agents/review-reader.md, a link to scripts/workflows/review-reader.md here or its own,
# runs every stage as that agent type, per agent_type in workflows/review-pipeline.js; one that does not keeps the
# default agent, since an unknown type fails every stage.
if os.path.isfile(os.path.join(os.environ['ROOT'], '.claude', 'agents', 'review-reader.md')): args['agent_type'] = 'review-reader'
if topics: args['topics'] = topics
if os.environ['GUARANTEE_SNAPSHOT']:
    with open(os.environ['GUARANTEE_SNAPSHOT']) as ownership:
        args['guarantees'] = json.load(ownership)
# Each --group with the topics after it, a bound finder of its own; OWNER names each topic's group, -1 for none.
owner = [int(o) for o in os.environ.get('OWNER', '').split()]
if groups: args['topic_groups'] = [{'group': g, 'topics': [t for t, o in zip(topics, owner) if o == k]} for k, g in enumerate(groups)]
if own_pr == 'yes': args['own_pr'] = True
# A critical pass nests under critical-<n>/ and folds into the round it closes only where that round's claims.md is on
# disk; a first round under the critical preset, the user keeping a review to one concern, writes into its own directory.
if preset == 'critical':
    closed = not os.environ['PLAN_ONLY'] and bool(round_dir) and os.path.isfile(os.path.join(round_dir, 'claims.md'))
    if closed:
        args['parent_round'] = round_dir
        # The next pass after every critical-<n>/ the round already holds, so a second pass never overwrites the first.
        done = [int(m.group(1)) for d in os.listdir(round_dir) for m in [re.fullmatch(r'critical-(\d+)', d)] if m and os.path.isdir(os.path.join(round_dir, d))]
        args['critical_pass'] = max(done, default=0) + 1
    print(f":: critical: {'a pass closing ' + round_dir + ', recorded under critical-' + str(args['critical_pass']) + '/ inside it' if closed else 'no claims.md under the round directory, so a first round written there itself'}")
# The round's directory exists before any agent runs: review-sandbox mounts it, and a finder writes its candidates there.
rd = os.path.join(args['parent_round'], f"critical-{args['critical_pass']}") if args.get('parent_round') else args['round_dir']
os.makedirs(rd, exist_ok=True)
# The mark the next --loop setup counts this round by.
if os.environ['LOOP']: open(os.path.join(rd, 'loop'), 'w').write('a round of the own-PR loop in review/own-pr.md\n')
if os.environ.get('PR_HEAD'): args['pr_head'] = os.environ['PR_HEAD']
if os.environ.get('PR_REF'): args['pr'] = os.environ['PR_REF']
for k in ('notes', 'threads'):
    if os.environ.get(k.upper()): args[k] = os.environ[k.upper()]
args['blind'] = bool(os.environ.get('BLIND'))
if os.environ.get('ANALYZERS'):
    found = json.load(open(os.environ['ANALYZERS']))
    args['analyzer_candidates'] = found['candidates'] if isinstance(found, dict) else found
    print(f":: analyzers: {len(args['analyzer_candidates'])} candidate(s) new at the head go to the judges")
bound = f', {len(groups)} of them bound finders, one per topic group' if groups else ''
print(f":: shape: the finders the runner packs from the work, the finder table above{bound}; own pull request {own_pr}")
print(f":: session model {model or 'unnamed, pass --model'}")
os.makedirs(f'{S}/work', exist_ok=True)
# The skills commit the round runs, +dirty where the checkout carries edits, which each finder's share records.
skills = os.path.dirname(os.environ['HERE'])
rev = subprocess.run(['git', '-C', skills, 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip()
dirty = subprocess.run(['git', '-C', skills, 'status', '--porcelain'], capture_output=True, text=True).stdout.strip()
if rev: args['skills_sha'] = rev + ('+dirty' if dirty else '')
json.dump(args, open(f'{S}/args.json', 'w'), indent=1)
PY
# The warm build ends here, before anything reads the cache: a judge copies it once.
if [ -n "$GOWARM" ]; then cat <&"$warm_fd"; exec {warm_fd}<&-; unset warm_pid; fi
# test-check, on a Go head with --coverage alone: the change's own tests run under the sandbox at the head, reading the
# warm cache, what they leave uncovered written by it to the round's candidates/tests.json and folded here into
# args.test_candidates, which the judges take like an analyzer's. The finders carry no tests angle.
if [ -n "$GOWARM" ] && [ -z "$COVERAGE" ]; then echo ":: test-check: no coverage run, the round names no +coverage"
elif [ -n "$GOWARM" ]; then
  tc_round=$(python3 -I -c 'import json, os, sys; a = json.load(open(sys.argv[1])); print(os.path.join(a["parent_round"], "critical-%d" % a["critical_pass"]) if a.get("parent_round") else a["round_dir"])' "$SCRATCH/args.json")
  tc_round=$(cd "$tc_round" && pwd -P)
  # Marks the run's start: a tests.json an earlier setup of this round left is older, and stands in for no run.
  touch "$SCRATCH/test-check.start"
  tc_rc=0
  tc_out=$(test_check "$tc_round" 2>&1) || tc_rc=$?
  # A crash, a traceback or a SyntaxError, also exits 1, so a tests.json this run wrote decides what 1 means.
  [ "$tc_rc" = 1 ] && [ ! "$tc_round/candidates/tests.json" -nt "$SCRATCH/test-check.start" ] && tc_rc='1 with no tests.json from this run'
  case $tc_rc in
    0|1) python3 -I - "$SCRATCH/args.json" "$tc_round/candidates/tests.json" <<'PY'
import json, sys
args_path, tests = sys.argv[1:3]
A = json.load(open(args_path))
found = json.load(open(tests)).get('candidates', [])
A['test_candidates'] = found
json.dump(A, open(args_path, 'w'), indent=1)
print(f":: test-check: {len(found)} candidate{'' if len(found) == 1 else 's'} over the change's own tests go to the judges")
PY
      ;;
    *) echo ":: test-check ran nothing, exit $tc_rc: ${tc_out##*$'\n'}";;
  esac
fi
cat <&"$related_fd"; exec {related_fd}<&-; unset related_pid
# What earlier rounds of this change ran and closed, read by the finders and the judge: round prior over the slug, when
# one exists and the round is not blind. Then the script the workflow loads, so the launch is the Workflow call alone.
PRIOR=()
slug=$(dirname "${ROUND_DIR:-$SCRATCH/round}")
if [ -z "$BLIND$SOURCE_ONLY" ] && ls "$slug"/*/claims.md >/dev/null 2>&1; then
  "$HERE/round" prior "$slug" --repo "$HEAD_WT" --sha "$HEAD_SHA" --json "$SCRATCH/prior.json" --applied "$SCRATCH/applied.json" | tail -1
  PRIOR=(prior_checks="$SCRATCH/prior.json" prior_applied="$SCRATCH/applied.json")
  # A re-review sizes on what moved, per Re-review rounds in skills/review.md: the plan above measured base to head.
  last=$(find "$slug" -mindepth 1 -maxdepth 1 -type d -printf '%f\n' | grep -E '^[0-9]+-[0-9a-f]+$' | sort -n | tail -1 || true)
  if [ ${#OWN[@]} -eq 0 ] && [ -n "$last" ] && git -C "$HEAD_WT" merge-base --is-ancestor "${last#*-}" "$HEAD_SHA" 2>/dev/null && [ "$(git -C "$HEAD_WT" rev-parse "${last#*-}")" != "$HEAD_SHA" ]; then
    echo ":: head moved past round ${last%%-*} at ${last#*-}:$(git -C "$HEAD_WT" diff --shortstat "${last#*-}" "$HEAD_SHA"), so re-run setup with --own-commits $(git -C "$HEAD_WT" rev-list --reverse --no-merges "${last#*-}..$HEAD_SHA" | cut -c1-9 | xargs)"
  fi
fi
"$HERE/workflows/args-script.py" "$SCRATCH/args.js" "$SCRATCH/args.json" "${PRIOR[@]}" >/dev/null
echo ":: args at $SCRATCH/args.json${THREADS:+, no threads}${PRIOR:+, priors from $slug: pass ${PRIOR[*]} to run-local.mjs}; put a prebuilt tool on PATH under $SCRATCH/bin, then launch per Launch in skills/review.md with this copy's runner: WORKSPACE_ROOT=$ROOT node $HERE/workflows/run-local.mjs"
# A Gradle project's first unit test run downloads its dependencies and builds every module: on one Android project the first
# :core:testDebugUnitTest took 24 minutes, run by a judge, since nothing had built before the judges started. The head
# worktree runs the task once here, detached so it outlives setup, and its log ends on the exit code. JAVA_HOME is the
# caller's, so a project pinning a JDK in its AGENTS.md has it exported before setup runs.
# A plan never runs a task from the head.
[ -z "$PLAN_ONLY" ] || exit 0
# The warm-up runs the head's gradlew outside any sandbox, so a pull request's author must be one the forge trusts:
# an outside author's, or one whose association cannot be read, gets none.
if [ -x "$HEAD_WT/gradlew" ] && [ "$WARM" != no ] && [ -n "$REPO" ] && [ -n "$n" ]; then
  assoc=$(gh api "repos/$REPO/pulls/$n" --jq .author_association 2>/dev/null || true)
  case "$assoc" in OWNER|MEMBER|COLLABORATOR|CONTRIBUTOR) ;;
    *) WARM=no; echo ":: gradle warm-up skipped: the author is ${assoc:-unknown} to $REPO, and the warm-up would run their gradlew outside the sandbox";; esac
fi
if [ -x "$HEAD_WT/gradlew" ] && [ "$WARM" != no ]; then
  abs=$(realpath "$SCRATCH"); log=$abs/gradle-warm.log
  ( cd "$HEAD_WT" && PATH="$abs/bin:$HOME/bin:$PATH" setsid nohup bash -c './gradlew --console=plain "$1"; echo "exit $?"' _ "$WARM" > "$log" 2>&1 < /dev/null & echo $! > "$abs/gradle-warm.pid" )
  echo ":: gradle warm-up: ./gradlew $WARM in the head worktree, pid $(cat "$abs/gradle-warm.pid"), JAVA_HOME ${JAVA_HOME:-unset}, log $log, its last line exit <code> once it ends; --gradle-warm no skips it"
fi
