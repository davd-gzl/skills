#!/usr/bin/env bash
#
# Prints the targets of a `/ws:review` whose words name a set rather than one pull request, `all` or an intent such
# as `prs of <login> in <repo> we did not do`, per skills/commands/ws/review.md, so the session launches each through
# review-start.sh and loads no review rule. It reads the forge and the workspace's review directories and writes
# nothing.
#
#   <workspace>/scripts/review-set.sh <owner/repo> [--author <login>]...
#
# Run by its absolute path, alone on its line: the gate counts no other call's output as the set it printed.
#
# Kept: an open pull request on <owner/repo> that is no draft, no bot's, no WIP, not the user's own and not yet
# reviewed; each prints as `owner/repo#n` on stdout, and each other one it reads as `drop owner/repo#n: <reason>` on
# stderr. Where an --author is given, it reads that author's pull requests alone. Reviewed means the user's login left
# a review on it, or a round under projects/*/reviews/ or projects/*/checkout/reviews/, at any depth, names it: an
# overview's `PR:` line, a result.json target, a draft's first line, or a `<n>-<words>` slug directory, an empty one
# included, in the reviews/ of the project whose checkout has a remote on <owner/repo>, in a tree whose README.md links
# it, or holding a file that names it. An author outside the repository, by its author_association, is dropped unless an --author names that
# login, the user's word for that contributor.
#
# -h or --help prints this text and exits 0. Exit codes: 0, the set printed, an empty one included; 1, a forge read
# failed; 2, a usage error or no workspace found.
set -euo pipefail
case "${1:-}" in -h|--help) sed -n '3,/^set -euo pipefail$/p' "$0" | sed '$d; s/^# \?//'; exit 0;; esac
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd -P)
ROOT=$("$HERE/workspace-root" "$0") || { echo "review-set: no workspace found" >&2; exit 2; }
usage() { echo "usage: $ROOT/scripts/review-set.sh <owner/repo> [--author <login>]..." >&2; exit 2; }
[[ ${1:-} =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]] || usage
REPO=${1,,}; shift
AUTHORS=" "
while [ $# -gt 0 ]; do
  [ "$1" = --author ] && [ -n "${2:-}" ] || usage
  AUTHORS+="${2,,} "; shift 2
done

# Every pull request a round in the workspace names, lowercased `owner/repo#n`.
reviewed=$(
  cd "$ROOT"
  # As review-setup.sh finds earlier rounds: both trees, at any depth, since a tree may nest its slugs.
  trees=(); for d in projects/*/reviews projects/*/checkout/reviews; do [ -d "$d" ] && trees+=("$d"); done
  [ ${#trees[@]} -gt 0 ] || exit 0
  { find "${trees[@]}" -name overview.md -exec grep -hiE '^PR: ' {} + | grep -oE '\[[^]#]+#[0-9]+\]' | tr -d '[]' || true
    find "${trees[@]}" -name result.json -exec grep -hoE '"target": *"[^"]+"' {} + \
      | grep -oE '[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+#[0-9]+' || true
    # A draft's first line, its last link: the pull request post-review.sh posts to.
    find "${trees[@]}" -name 'comment_*.md' -exec awk 'FNR == 1' {} + \
      | sed -nE 's#.*github\.com/([^/]+)/([^/]+)/pull/([0-9]+).*#\1/\2\#\3#p' || true
    # A slug directory, `<n>-<words>`, records a round whatever it holds, as review-start.sh reads it, at any depth of
    # a tree that is the repository's: the reviews/ of the project whose checkout has a remote on it, or one whose
    # README.md links it, as review-start.sh writes one, unless it names only another repository's pull request of that
    # number, since a checkout may serve several. Elsewhere it counts where one of its files names that pull request.
    R=${REPO//./\\.}
    P=""
    # A bracket, since awk -v reads \. as a plain dot.
    for c in projects/*/checkout; do
      git -C "$c" remote -v 2>/dev/null | awk -v r="github[.]com[:/]${REPO//./[.]}([.]git)?$" 'tolower($2) ~ r {f = 1} END {exit !f}' \
        && { P=${c%/checkout}; break; }
    done
    for t in "${trees[@]}"; do
      own=""
      { [ "$t" = "$P/reviews" ] || head -n5 "$t/README.md" 2>/dev/null | grep -qiF "github.com/$REPO)"; } && own=1
      # A round directory, `<n>-<sha>` with a suffix or none, sits under its slug, whose name opens on a number or on
      # none, as a branch's does; a slug whose title opens on a hex word sits at the tree's top or holds rounds of its
      # own, and stays one.
      find "$t" -type d -regextype posix-extended -regex '.*/[0-9]+-[^/]+' \
          ! -regex '.*/[0-9]+(-[^/]*)?/[0-9]+-[0-9a-f]{7,40}(-[^/]*)?' \
        | while read -r d; do
            if [[ ${d##*/} =~ ^[0-9]+-[0-9a-f]{7,40}(-.*)?$ ]] && [ "${d%/*}" != "$t" ] && [ -z "$(find "$d" -mindepth 1 \
                 -maxdepth 1 -type d -regextype posix-extended -regex '.*/[0-9]+-[0-9a-f]{7,40}(-[^/]*)?' -print -quit)" ]; then
              continue
            fi
            n=${d##*/}; n=${n%%-*}
            if grep -rqiE -e "github\.com/$R/pull/$n([^0-9]|$)" -e "(^|[^A-Za-z0-9_.-])$R#$n([^0-9]|$)" "$d"; then
              echo "$REPO#$n"
            elif [ -n "$own" ] && ! grep -rqiE -e "github\.com/[^/]+/[^/]+/pull/$n([^0-9]|$)" \
                   -e "[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+#$n([^0-9]|$)" "$d"; then
              echo "$REPO#$n"
            fi
          done || true
    done
  } | tr '[:upper:]' '[:lower:]' | sort -u
)

ME=$(gh api user --jq .login) || exit 1
ME=${ME,,}
open=$(gh api --paginate "repos/$REPO/pulls?state=open&per_page=100" --jq \
  '.[] | [.number, (.user.login // "-" | ascii_downcase), .user.type // "-", .draft, .author_association,
          .base.repo.full_name, (.title | gsub("[\t\n]"; " "))] | @tsv') || exit 1

# A target prints as the forge spells its repository, so review-start.sh reuses the worktree a run made before.
drop() { echo "drop $t: $1" >&2; }
while IFS=$'\t' read -r n login type draft assoc full title; do
  [ -n "$n" ] || continue
  t="$full#$n"
  [ "$AUTHORS" != " " ] && [[ $AUTHORS != *" $login "* ]] && continue
  # A login holds no hyphen first, so `-` stands for the author the forge no longer names.
  [ "$login" = - ] && { drop "no author on the forge"; continue; }
  [ "$draft" = true ] && { drop "a draft"; continue; }
  { [ "$type" = Bot ] || [[ $login == *'[bot]' ]]; } && { drop "a bot's, $login"; continue; }
  [[ ${title,,} =~ ^[[:space:]]*[\[\(]?wip([^a-z]|$) ]] && { drop "a WIP title"; continue; }
  [ "$login" = "$ME" ] && { drop "the user's own, reviewed only when named by number"; continue; }
  case "$assoc" in OWNER|MEMBER|COLLABORATOR) ;;
    *) [[ $AUTHORS == *" $login "* ]] || { drop "an external contributor, $login, reviewed only when named"; continue; };;
  esac
  grep -qxF "${t,,}" <<<"$reviewed" && { drop "a round in the workspace's review trees names it"; continue; }
  # Its stderr carries a hint per call, which would bury the drop lines; a failed read still exits 1.
  mine=$(gh api --paginate "repos/$REPO/pulls/$n/reviews" --jq "[.[] | select(.user.login // \"\" | ascii_downcase == \"$ME\")] | length" \
    2>/dev/null | awk '{s += $1} END {print s + 0}') || { echo "review-set: reading the reviews of $t failed" >&2; exit 1; }
  [ "$mine" -eq 0 ] || { drop "the user reviewed it on the forge"; continue; }
  echo "$t"
done <<<"$open"
