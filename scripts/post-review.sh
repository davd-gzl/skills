#!/usr/bin/env bash
#
# Post a drafted pull-request review from a comment_<model>.md.
#
# Reads the draft, checks every anchor against the pull request diff, posts one
# review carrying the Body and every inline comment, thumbs-up each duplicate a
# SKIP section credits with `Already raised:`, and writes the resulting URLs back
# into the draft. Nothing is committed. A pending review the user already holds
# on the target takes the comments and is submitted with the body, so the two go
# out as one review. Nothing is ever posted as a plain issue comment.
#
# A draft already carrying a `Posted: <url>` line aborts: re-posting by rewriting
# the submitted review in place is not handled here. A run that fails midway
# through a pending review leaves the threads it already added in that review;
# remove them by hand before running again.
#
#   ./scripts/post-review.sh projects/<repo>/reviews/<slug>/<n>-<sha>/comment_<model>.md --dry-run
#   ./scripts/post-review.sh projects/<repo>/reviews/<slug>/<n>-<sha>/comment_<model>.md
#   ./scripts/post-review.sh <draft> --as-ai
#   ./scripts/post-review.sh <draft> --event COMMENT
#
#   --dry-run   print the event, the body, every comment and every write, and touch nothing
#   --as-ai     open the Body with the review's recorded model and effort, force COMMENT,
#               and carry the verdict on the marker's Status: field
#   --no-model  with --as-ai, omit the model and effort for a project that keeps them private
#   --event     post with this event instead of the draft's: APPROVE, COMMENT or REQUEST_CHANGES
#   --band      post only sections whose header carries one of these bands, comma-separated:
#               Critical, Warning, Missing test, Nit, Suggestion, Refactor, Test. A section with no band
#               tag is never selected by this flag, and is named in a warning
#   --only      post only these anchors, comma-separated, each '<path>:<line>' as the header writes it
#   --list      print every section with its band and its first sentence, and touch nothing
#   --link      with --as-ai, add '[<label>](<url>)' to the marker after the overview link;
#               given as <label>=<url>, repeatable, for a record the user asked to link
#   --preface   with --as-ai, a file whose text the user wrote goes above the marker, verbatim
#   --words     with --as-ai, words the user typed for the marker, on its line behind a second '·', verbatim
#   --args      the round's args.json: the pull request's head must still be its pr_head
#   --disclosure-heard  the user's word that every disclosure the round's record flags went to them: the
#               disclosure lock then posts, unless a flagged finding has no file and line, or what the run
#               sends names its file within 3 lines of it: an inline comment's anchor, or a link or a
#               <file>:<line> in any text sent. A '<!-- disclosure-heard: <file>:<line> -->' line above
#               the first section, written on the user's word that a finding near that flagged line is
#               another one, clears what lands near it, never what names the line itself
#
# Five locks hold every post, a dry run's included. A round whose candidates/*.json or verdicts/*.json,
# a critical pass's beside them included, carries "disclosure": true, or whose disclosure.json
# ({"disclosures": [...]}, the master's copy of the runner's return) lists one, posts nothing, but on a repository
# the workspace's workspace.json lists under disclosure_in_review, where it posts in the review; so does
# a round named by --args with no candidates/ record, and one whose tests/ holds a symlink. The pull
# request's head must be the commit the round directory names, and args.pr_head where --args is given.
# On a round named by --args, every row ./scripts/prose-check.py prints for the draft must be fixed or
# acknowledged by a line above the first section, which never posts, quoting the row's last line as
# printed: <!-- prose-check: <that line> -->.
#
# The marker's skills link is the skills_repo of the workspace's workspace.json, and scrub-text reads
# its private_names there: the workspace is WORKSPACE_ROOT, else the directory above the scripts/ link
# this was called through, else the nearest directory at or above the current one whose skills/scripts
# is this file's own directory. With none, the marker is refused and scrub-text finds its own.
# prose-check.py and scrub-text are the ones beside this file.
#
# Exit codes:
#   0  The review posted and the draft was updated, or a dry run, --list or help printed.
#   1  The script refused a draft or a check failed. See stderr for the reason. A missing
#      GitHub write scope is also recorded on the draft's Status: line.
#   2  The invocation is invalid, such as a missing draft, an invalid flag or a WORKSPACE_ROOT
#      that names no directory.
# A failed command such as gh or python3 can return its own status, including 1 or 2. After a
# failed live run, check the pull request's reviews before retrying. A failure can leave threads
# in a pending review or leave a submitted review without a Posted: line in the draft.

set -euo pipefail

print_help() { sed -n '3,/^set -euo pipefail$/p' "$0" | sed '$d; s/^# \{0,1\}//'; }

case "${1:-}" in -h|--help) print_help; exit 0;; esac

HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd -P)
# No workspace leaves ROOT empty; a WORKSPACE_ROOT naming no directory stops here.
ROOT=$("$HERE/workspace-root" "$0") || [ $? = 1 ] || exit 2

DRAFT=""; DRY=0; AS_AI=0; NO_MODEL=0; HEARD=0; EVENT_FLAG=""; BANDS=""; ONLY=""; LIST=0; LINKS=(); PREFACE=""; WORDS=""; ARGS_FILE=""
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY=1 ;;
    --args)    [ $# -ge 2 ] && [ -f "$2" ] || { echo "--args needs the round's args.json" >&2; exit 2; }; ARGS_FILE=$2; shift ;;
    --list)    LIST=1 ;;
    --band)    [ $# -ge 2 ] || { echo "--band needs a value" >&2; exit 2; }; BANDS=$2; shift ;;
    --band=*)  BANDS=${1#--band=} ;;
    --only)    [ $# -ge 2 ] || { echo "--only needs a value" >&2; exit 2; }; ONLY=$2; shift ;;
    --only=*)  ONLY=${1#--only=} ;;
    --as-ai)   AS_AI=1 ;;
    --preface) [ $# -ge 2 ] && [ -f "$2" ] || { echo "--preface needs a file" >&2; exit 2; }; PREFACE=$(cat "$2"); shift ;;
    --words)   [ $# -ge 2 ] || { echo "--words needs a value" >&2; exit 2; }; WORDS=$2; shift ;;
    --no-model) NO_MODEL=1 ;;
    --disclosure-heard) HEARD=1 ;;
    --link)    [ $# -ge 2 ] || { echo "--link needs <label>=<url>" >&2; exit 2; }
               case "$2" in *=https://*) LINKS+=("$2") ;; *) echo "--link must be <label>=https://...: $2" >&2; exit 2 ;; esac; shift ;;
    --event)   [ $# -ge 2 ] || { echo "--event needs a value" >&2; exit 2; }; EVENT_FLAG=$2; shift ;;
    --event=*) EVENT_FLAG=${1#--event=} ;;
    -h|--help) print_help; exit 0 ;;
    -*)        echo "unknown flag: $1" >&2; exit 2 ;;
    *)         [ -z "$DRAFT" ] || { echo "one draft at a time: $1" >&2; exit 2; }
               [ -f "$1" ] || { echo "no such file: $1" >&2; exit 2; }
               DRAFT=$1 ;;
  esac
  shift
done
[ -n "$DRAFT" ] || { echo "usage: $0 <path-to-comment_<model>.md> [--dry-run] [--as-ai] [--event APPROVE|COMMENT|REQUEST_CHANGES]" >&2; exit 2; }
# Report skipped Criticals and Warnings before filtering the draft.
grep -E '^## SKIP .*· (Critical|Warning)[[:space:]]*$' "$DRAFT" 2>/dev/null | sed 's/^/post-review: skipped Critical or Warning: /' >&2 || true
[ $NO_MODEL = 0 ] || [ $AS_AI = 1 ] || { echo "--no-model only changes the --as-ai marker" >&2; exit 2; }
case "$EVENT_FLAG" in ""|APPROVE|COMMENT|REQUEST_CHANGES) ;; *) echo "--event must be APPROVE, COMMENT or REQUEST_CHANGES: $EVENT_FLAG" >&2; exit 2 ;; esac

die()  { echo "$*" >&2; exit 1; }
note() { printf '%s\n' "$*"; }

TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
DIR=$(dirname "$DRAFT")

# Writes go through here. A dry run prints the command and returns nothing.
run_gh() {
  if [ "$DRY" = 1 ]; then printf 'DRY RUN: gh' >&2; printf ' %q' "$@" >&2; printf '\n' >&2; return 0; fi
  gh "$@" 2> "$TMP/err" && return 0
  local rc=$?
  cat "$TMP/err" >&2
  if grep -q 'Resource not accessible' "$TMP/err"; then
    # A missing scope: record the refused command in the draft, never retry.
    local cmd; cmd=$(printf 'gh'; printf ' %q' "$@")
    awk -v s="Status: refused 403, missing scope: $cmd" 'NR==1{print; print s; next} /^Status: refused 403/{next} {print}' "$DRAFT" > "$TMP/st" && cat "$TMP/st" > "$DRAFT"
    die "refused with a missing scope; recorded on the draft's Status: line"
  fi
  return "$rc"
}

# In a dry run, show the payload a call would carry, bodies reduced to their length.
show_payload() { [ "$DRY" = 1 ] || return 0; python3 -c '
import json, sys
def walk(x):
    if isinstance(x, dict):
        return {k: (f"<{len(v)} chars>" if k == "body" and isinstance(v, str) else walk(v)) for k, v in x.items()}
    if isinstance(x, list):
        return [walk(i) for i in x]
    return x
print(json.dumps(walk(json.load(open(sys.argv[1])))))' "$1" >&2; }

# Drop blank lines at both ends, keep the ones in between.
trim() { awk 'NF{ if (buf != "") { printf "%s", buf; buf="" } s=1; print; next } s{ buf=buf $0 "\n" }'; }

# ---------------------------------------------------------------- the draft

TOTAL=$(awk 'END{print NR}' "$DRAFT")
# Section headers with their line numbers. A '## ' inside a fenced block is text.
mapfile -t HDR < <(awk '/^[[:space:]]*(```|~~~)/{f=!f} !f && /^## /{print NR "\t" $0}' "$DRAFT")
[ ${#HDR[@]} -gt 0 ] || die "no '## ' section in $DRAFT"
FIRST=${HDR[0]%%$'\t'*}

TITLE=$(sed -n '1p' "$DRAFT")
# The number and the repository come from the link, never from the words around it: every round
# before the header change opens '# PR [#<n>](<url>): <title>' and only the link is common to both.
[[ $TITLE =~ ^#\ .*\[#([0-9]+)\]\(https://github\.com/([^/]+/[^/]+)/pull/([0-9]+)\) ]] \
  || die "line 1 must carry '[#<n>](https://github.com/<owner>/<repo>/pull/<n>)', got: $TITLE"
REPO=${BASH_REMATCH[2]}; NUM=${BASH_REMATCH[3]}

# Metadata sits between the title and the first section.
PL=$(awk -v n="$FIRST" 'NR>1 && NR<n && /^Posted:/{print NR; exit}' "$DRAFT")
if [ -n "$PL" ]; then
  posted=$(sed -n "${PL}p" "$DRAFT" | sed 's/^Posted:[[:space:]]*//')
  [ -z "$posted" ] || [ "$LIST" = 1 ] || die "already posted: $posted. Re-posting rewrites that review in place, which this script does not do."
fi
DRAFT_EVENT=$(awk -v n="$FIRST" 'NR>1 && NR<n && /^Event:/{sub(/^Event:[[:space:]]*/,""); sub(/[[:space:]]*$/,""); print; exit}' "$DRAFT")
case "$DRAFT_EVENT" in
  APPROVE|COMMENT|REQUEST_CHANGES) ;;
  "") die "no Event: line under the title" ;;
  *)  die "Event: $DRAFT_EVENT is not a pull-request review; this script posts APPROVE, COMMENT or REQUEST_CHANGES only" ;;
esac
DRAFT_STATUS=$(awk -v n="$FIRST" 'NR>1 && NR<n && /^Status:/{print; exit}' "$DRAFT")

# Where a claims.md sits beside the draft, no inline section and no Body reference lands on a finding
# it leaves UNVERIFIED or REFUTED, and an inline section on a PLAUSIBLE one carries PLAUSIBLE: in the
# header fold that is its first line, per skills/review-comment.md. The draft carries no claim id, so a
# reference takes the claims rows of its file nearest its lines, within 3 lines either side: a writer
# re-anchors a finding a line or two off. Of rows equally near, one CONFIRMED clears it, and a
# PLAUSIBLE one never clears a REFUTED or UNVERIFIED one beside it. The Body's references are its
# blob links, its diff links and every <file>:<line>, a bare file name matching a path's last part
# where one path alone ends in it. A critical pass's rows, in critical-<n>/claims.md, count as the
# round's own, since its kept findings go into this draft. On a repository the workspace's
# workspace.json lists under disclosure_in_review, a Related bullet of the Body is left out: it carries
# the disclosure, per skills/review.md, whose finding a judge may have refuted at the head it fixes.
IN_REVIEW=""
[ -z "$ROOT" ] || IN_REVIEW=$(python3 -I -c 'import json, sys; l = json.load(open(sys.argv[1])).get("disclosure_in_review"); print("yes" if isinstance(l, list) and sys.argv[2] in l else "")' \
  "$ROOT/workspace.json" "$REPO" 2>/dev/null) || IN_REVIEW=""
if [ "$LIST" = 0 ] && [ -f "$DIR/claims.md" ]; then
  why=$(BANDS="$BANDS" ONLY="$ONLY" IN_REVIEW="$IN_REVIEW" python3 -I - "$DRAFT" "$DIR/claims.md" "$DIR"/critical-*/claims.md 2>&1 <<'PY'
import hashlib, os, re, sys
# A section --band or --only holds back is never sent, so it is never checked.
bands, only = ({x.strip() for x in os.environ[k].split(',') if x.strip()} for k in ('BANDS', 'ONLY'))
def sent(anchor, header):
    band = re.search(r'(?:·|\|)\s*(Critical|Warning|Missing\stest|Nit|Suggestion|Refactor|Test)\s*$', header)
    return not (bands or only) or anchor in only or bool(band and band[1] in bands)
rows = [(s, p, int(l)) for s, p, l in re.findall(r'^### \d+ · [^·]* · ([A-Z]+) · `(\S+?):(\d+)(?:-\d+)?`',
                                                    '\n'.join(open(f, errors='replace').read() for f in sys.argv[2:]
                                                              if os.path.isfile(f)), re.M)]
digest = {hashlib.sha256(p.encode()).hexdigest(): p for _, p, _ in rows}
refs, body, fence, in_body = [], [], False, False
fold, cur = {}, None  # each inline section's header fold summary, by its index in refs
for line in open(sys.argv[1], errors='replace').read().split('\n'):
    if re.match(r'\s*(```|~~~)', line):
        fence = not fence
    if not fence and line.startswith('## '):
        in_body = bool(re.match(r'## Body\b', line))
        m = re.match(r'## (?!SKIP )(\S+?):(\d+)(?:-(\d+))?(?:\s|$)', line)
        anchor = m and f'{m[1]}:{m[2]}' + (f'-{m[3]}' if m[3] else '')
        cur = None
        if m and sent(anchor, line):
            refs.append((f'## {anchor}', m[1], int(m[2]), int(m[3] or m[2])))
            cur = len(refs) - 1
            fold[cur] = ''
    elif cur is not None and line.strip():
        # The fold is the section's first line, never one further down or inside a fence.
        s = None if fence else re.match(r'>\s*<details><summary>(.*?)</summary>', line)
        fold[cur], cur = (s[1] if s else ''), None
    elif in_body and not (os.environ['IN_REVIEW'] and re.match(r'[-*]\s+(\*\*)?Related( \(follow-up\))?( [a-z]+)?:', line)):
        body.append(line)
body = '\n'.join(body)
refs += [(f"the Body's {m[0]}", m[1], int(m[2]), int(m[3] or m[2]))
         for m in re.finditer(r'/blob/[0-9a-f]{7,40}/([^)#?\s]+)(?:\?plain=1)?#L(\d+)(?:-L(\d+))?', body)]
refs += [(f"the Body's {m[0]}", digest[m[1]], int(m[2]), int(m[3] or m[2]))
         for m in re.finditer(r'#diff-([0-9a-f]{64})[RL](\d+)(?:-[RL](\d+))?', body) if m[1] in digest]
refs += [(f"the Body's {m[0]}", m[1], int(m[2]), int(m[3] or m[2]))
         for m in re.finditer(r'(?<![\w./-])([\w./-]+\.\w+):(\d+)(?:-(\d+))?', body)]
bad = []
for i, (name, path, a, z) in enumerate(refs):
    near = [(0 if a <= l <= z else min(abs(l - a), abs(l - z)), s, p, l) for s, p, l in rows
            if p == path or p.endswith('/' + path)]
    near = [n for n in near if n[0] <= 3]
    if len({p for _, _, p, _ in near}) > 1 and '/' not in path:
        continue
    best = [n for n in near if n[0] == min(n[0] for n in near)]
    states = {s for _, s, _, _ in best}
    if not best or 'CONFIRMED' in states:
        continue
    at = ', '.join(f'{s} at {p}:{l}' for _, s, p, l in best)
    if states - {'PLAUSIBLE'}:
        bad.append(f'{name} is {at}')
    elif not re.search(r'\bPLAUSIBLE:', fold.get(i, 'PLAUSIBLE:')):
        bad.append(f'{name} is {at}, and its header fold carries no PLAUSIBLE:')
if bad:
    sys.exit('only a CONFIRMED finding, or a PLAUSIBLE one marked as such, posts; in claims.md '
             + '; '.join(dict.fromkeys(bad))
             + ': verify each, carry PLAUSIBLE: in its header fold, or make it a ## SKIP section')
PY
) || die "$why"
fi

BODY_SECTION=""
# The verdict's own reason, the draft header's Verdict: line past the band. It stands in for a Body
# the submit call refuses to leave empty, and is cleared once the review lands.
VERDICT_WHY=$(awk 'NR>1 && /^Verdict:/{sub(/^Verdict:[[:space:]]*[A-Z][A-Z ]*[A-Z][,:.]?[[:space:]]*/, ""); print; exit}' "$DRAFT")
# It reaches every subscriber in the submit notification before the clear lands, so it goes out as
# a sentence rather than the tail of the header line it was cut from.
VERDICT_WHY=${VERDICT_WHY^}
C_PATH=(); C_START=(); C_END=(); C_BODY=(); C_LINE=(); C_LABEL=()
R_URL=(); R_LABEL=()
NSKIP=0; NHELD=0; UNTAGGED=()

# The band a header carries, as ' · <Band>' at its end. Empty when the draft predates the tag.
band_of() {
  local h=$1
  [[ $h =~ (·|\|)[[:space:]]*(Critical|Warning|Missing[[:space:]]test|Nit|Suggestion|Refactor|Test)[[:space:]]*$ ]] \
    && printf '%s' "${BASH_REMATCH[2]}"
}
in_list() { # in_list <needle> <comma-separated list>
  local n=$1 l=$2 x
  local IFS=,
  for x in $l; do x=$(printf '%s' "$x" | sed 's/^[[:space:]]*//;s/[[:space:]]*$//'); [ "$x" = "$n" ] && return 0; done
  return 1
}
for ((i = 0; i < ${#HDR[@]}; i++)); do
  ln=${HDR[i]%%$'\t'*}; hdr=${HDR[i]#*$'\t'}
  if ((i + 1 < ${#HDR[@]})); then end=$(( ${HDR[i+1]%%$'\t'*} - 1 )); else end=$TOTAL; fi
  text=$(sed -n "$((ln + 1)),${end}p" "$DRAFT" | trim)
  name=${hdr#"## "}
  skip=0
  if [[ $name =~ ^SKIP[[:space:]]+(.*)$ ]]; then skip=1; name=${BASH_REMATCH[1]}; fi
  anchor=${name%% *}
  if [ "$anchor" = Body ] && [ $skip = 0 ]; then
    # The Body posts whole, so a SKIP bullet inside it would go out.
    ! grep -qE '^[-*] SKIP' <<<"$text" || die "line $ln: a Body bullet opens on SKIP and would post; move it to its own '## SKIP <path>:<line>' section"
    # A security fix's Nits fold is the Nit band's, so a --band leaving Nit out holds it back with the Nit sections.
    if [ -n "$BANDS" ] && ! in_list Nit "$BANDS"; then
      text=$(perl -0pe 's/\n*<details><summary>Nits \(\d+\)<\/summary>.*?<\/details>[ \t]*//s' <<<"$text")
    fi
    BODY_SECTION=$text; continue
  fi
  [[ $anchor =~ ^(.+):([0-9]+)(-([0-9]+))?$ ]] \
    || die "line $ln: expected '## <path>:<line>' or '## <path>:<start>-<end>', got: $hdr"
  path=${BASH_REMATCH[1]}; s=${BASH_REMATCH[2]}; e=${BASH_REMATCH[4]:-$s}
  [ "$e" -ge "$s" ] || die "line $ln: range ends before it starts: $anchor"
  # The section's first sentence: the line after the blockquoted header fold of skills/review-comment.md.
  first=$(printf '%s\n' "$text" | grep -v -m1 -E '^(>|[[:space:]]*$)' || true)
  if [ $skip = 1 ]; then
    NSKIP=$((NSKIP + 1))
    if [ "$LIST" = 1 ]; then
      printf '%-14s %-60s %s\n' "SKIP" "$anchor" "$(printf '%s\n' "$first" | cut -c1-90)"
    fi
    case "$first" in "Already raised:"*)
      url=$(printf '%s\n' "$first" | grep -oE 'https://github\.com/[^ )>,]+' | sed -n '1p' || true)
      url=${url%.}
      [ -z "$url" ] || { R_URL+=("$url"); R_LABEL+=("$anchor"); } ;;
    esac
    continue
  fi
  band=$(band_of "$hdr" || true)
  if [ "$LIST" = 1 ]; then
    printf '%-14s %-60s %s\n' "${band:--}" "$anchor" "$(printf '%s\n' "$first" | cut -c1-90)"
    continue
  fi
  if [ -n "$BANDS" ] || [ -n "$ONLY" ]; then
    keep=0
    [ -n "$BANDS" ] && [ -n "$band" ] && in_list "$band" "$BANDS" && keep=1
    [ -n "$ONLY" ] && in_list "$anchor" "$ONLY" && keep=1
    [ -n "$BANDS" ] && [ -z "$band" ] && UNTAGGED+=("$anchor")
    if [ $keep = 0 ]; then NHELD=$((NHELD + 1)); continue; fi
  fi
  case "$hdr" in *"[posted]("*) die "line $ln: header carries a [posted] link while the draft has no Posted: line: $hdr" ;; esac
  [ -n "$text" ] || die "line $ln: nothing under $hdr"
  C_PATH+=("$path"); C_START+=("$s"); C_END+=("$e"); C_BODY+=("$text"); C_LINE+=("$ln"); C_LABEL+=("$anchor")
done
NC=${#C_PATH[@]}
[ "$LIST" = 1 ] && exit 0

# ---------------------------------------------------------------- disclosure and prose locks

# A disclosure goes to the user before anything is written, per Invariant 6 of skills/core.md, so a round whose
# record flags one anywhere, a critical pass's included, or whose disclosure.json, the master's copy of the runner's
# return, lists one, posts nothing. A record that does not parse cannot be cleared. A repository the workspace's
# workspace.json lists under disclosure_in_review is itself the private tree a disclosure goes to, so there the lock
# reads the records for parsing alone, IN_REVIEW above; a workspace.json that cannot be read lists nothing.
# --disclosure-heard is the user's decision the rule waits for: each flagged finding must then carry a file and a
# line, written to $TMP/disclosed.tsv for the check of what the post sends, under links and media below.
shopt -s nullglob
RECORDS=("$DIR"/candidates/*.json "$DIR"/verdicts/*.json "$DIR"/critical-*/candidates/*.json "$DIR"/critical-*/verdicts/*.json)
CANDIDATES=("$DIR"/candidates/*.json)
shopt -u nullglob
DISCLOSED=""; [ -e "$DIR/disclosure.json" ] && DISCLOSED=$DIR/disclosure.json
if [ ${#RECORDS[@]} -gt 0 ] || [ -n "$DISCLOSED" ]; then
  why=$(python3 -I - "$HEARD" "$TMP/disclosed.tsv" "$IN_REVIEW" "$DISCLOSED" "${RECORDS[@]}" 2>&1 <<'PY'
import json, sys
heard, out = sys.argv.pop(1) == '1', sys.argv.pop(1)
in_review = sys.argv.pop(1) == 'yes'
def findings(x):
    """Each object carrying "disclosure": true."""
    if isinstance(x, dict):
        return ([x] if x.get('disclosure') is True else []) + [f for v in x.values() for f in findings(v)]
    return [f for v in x for f in findings(v)] if isinstance(x, list) else []
def load(f):
    try:
        with open(f) as fh: return json.load(fh), None
    except (OSError, ValueError) as e:
        return None, f'{f} does not parse, {e}'
bad, flag = [], []
def held(f, found, why):
    """A flagged finding refuses the post, or with --disclosure-heard joins the list the sent text is checked against."""
    if not found or in_review: return
    if heard: flag.extend((f, x) for x in found)
    else: bad.append(why)
if sys.argv[1]:
    rec, err = load(sys.argv[1])
    listed = rec.get('disclosures') if isinstance(rec, dict) else None
    if err: bad.append(err)
    elif not isinstance(listed, list): bad.append(f'{sys.argv[1]} holds no "disclosures" list')
    else: held(sys.argv[1], listed, f'{sys.argv[1]} lists {len(listed)} disclosure(s)')
for f in sys.argv[2:]:
    rec, err = load(f)
    if err: bad.append(err)
    else: held(f, findings(rec), f'{f} carries "disclosure": true')
rows = set()
for f, x in flag:
    file, line = (x.get('file'), x.get('line')) if isinstance(x, dict) else (None, None)
    if not isinstance(file, str) or not file or '\t' in file or type(line) is not int:
        bad.append(f'{f} flags a disclosure with no file and line to check the post against')
    else:
        rows.add(f'{file}\t{line}\t{f}\n')
if bad:
    sys.exit('; '.join(bad))
with open(out, 'w') as fh: fh.writelines(sorted(rows))
PY
) || die "refused, the round's record holds a disclosure or cannot be read: $why. A disclosure goes to the user, per Invariant 6 of skills/core.md. Nothing was posted."
fi
# A round posts with --args, per the head check of Handover in skills/review.md, and takes the candidates/ lock and
# the prose lock below; a draft posted without one takes the disclosure, symlink and head locks alone.
# The runner writes every finder's candidates/ record, so a round with none is a round whose record was lost or never
# written, and the disclosure lock above had nothing to read.
[ -z "$ARGS_FILE" ] || [ ${#CANDIDATES[@]} -gt 0 ] \
  || die "refused, $ARGS_FILE names a round, whose runner writes candidates/ records, and $DIR/candidates/ holds none. Nothing was posted."
# A symlink under tests/ points a reader, or a later push of the round, at a file outside it.
links=""; [ ! -d "$DIR/tests" ] || links=$(find "$DIR/tests" -type l)
[ -z "$links" ] || die "refused, $DIR/tests/ holds a symlink: $(printf '%s\n' "$links" | sed -n '1,5p' | tr '\n' ' ')copy the file in, or drop it. Nothing was posted."
# On a round, every row the prose check prints is fixed or acknowledged in the header, which never posts, by a
# '<!-- prose-check: <row's last line> -->' line quoting the row as printed.
if [ -n "$ARGS_FILE" ]; then
prose=$("$HERE/prose-check.py" "$DRAFT" 2>&1) || true
[[ ${prose##*$'\n'} =~ ^(clean|[0-9]+\ to\ fix)$ ]] || die "prose-check.py did not finish over $DRAFT: ${prose##*$'\n'}"
why=$(PROSE=$prose python3 -I - "$DRAFT" "$FIRST" 2>&1 <<'PY'
import os, re, sys
draft, first = sys.argv[1], int(sys.argv[2])
head = open(draft, errors='replace').read().split('\n')[1:first - 1]
acked = {m[1].strip() for l in head if (m := re.match(r'\s*<!--\s*prose-check:\s*(.*?)\s*-->\s*$', l))}
blocks = [b.strip('\n').split('\n') for b in os.environ['PROSE'].split('\n\n')]
rows = [[l.strip() for l in b] for b in blocks if b and b[0].startswith('  ')]
left = [r for r in rows if r[-1] not in acked]
if left:
    sys.exit('; '.join(' / '.join(r) for r in left))
PY
) || true
[ -z "$why" ] || die "refused, prose-check.py prints rows the draft neither fixed nor acknowledged: $why. Rewrite each, or quote its last line in a '<!-- prose-check: ... -->' line above the first section. Nothing was posted."
fi

# ---------------------------------------------------------------- event and body

EVENT=$DRAFT_EVENT
[ -z "$EVENT_FLAG" ] || EVENT=$EVENT_FLAG
if [ $AS_AI = 1 ]; then
  [ -z "$EVENT_FLAG" ] || [ "$EVENT_FLAG" = COMMENT ] || die "--as-ai posts as COMMENT; --event $EVENT_FLAG conflicts with it"
  EVENT=COMMENT
  # The Model: line comes from the draft when it carries one, which a comment-mode round
  # does with no review file beside it, else from the review file beside the draft: same
  # <model>, then the name with its last suffix dropped, then the only review_*.md there.
  RF=""
  mline=$(awk -v n="$FIRST" 'NR>1 && NR<n && /^Model:/{print; exit}' "$DRAFT" | sed 's/^Model:[[:space:]]*//; s/[[:space:]]*$//')
  if [ -z "$mline" ]; then
    stem=$(basename "$DRAFT" .md); stem=${stem#comment_}
    m=$stem
    while [ -z "$RF" ]; do
      for f in "$DIR/review_${m}_"*.md "$DIR/review_${m}.md"; do [ -f "$f" ] && { RF=$f; break; }; done
      [ -n "$RF" ] || [[ $m == *_* ]] || break
      m=${m%_*}
    done
    if [ -z "$RF" ]; then set -- "$DIR"/review_*.md; [ $# -eq 1 ] && [ -f "$1" ] && RF=$1; fi
    if [ -n "$RF" ]; then
      mline=$(grep -o 'Model:[^|]*' "$RF" | sed -n '1p' | sed 's/^Model:[[:space:]]*//; s/[[:space:]]*$//' || true)
    fi
  fi
  BYLINE=""
  if [ "$NO_MODEL" = 0 ]; then
    BYLINE=$(python3 -I "$HERE/review-byline.py" "$DIR" "$mline") || die "could not read the review byline for $DRAFT"
    [ -n "$BYLINE" ] || die "no recorded model for the review byline in $DRAFT"
  fi
  # The reviewed commit, from the draft's Commit: line, linked on the pull request so a fork's sha resolves.
  csha=$(awk -v n="$FIRST" 'NR>1 && NR<n && /^Commit:/{sub(/^Commit:[[:space:]]*/,""); gsub(/`/,""); print $1; exit}' "$DRAFT")
  [[ $csha =~ ^[0-9a-f]{7,40}$ ]] || die "no sha on the Commit: line of $DRAFT: the marker names the reviewed commit"
  CFULL=$(gh api "repos/$REPO/commits/$csha" --jq .sha) || die "the Commit: sha $csha does not resolve on $REPO"
  REVIEWED="reviewed at [${CFULL:0:9}](https://github.com/$REPO/pull/$NUM/commits/$CFULL)"
  # The verdict opens the draft's header; an older round carries it in claims.md or the review file.
  VERDICT=$(awk -v n="$FIRST" 'NR>1 && NR<n && /^Verdict:/{sub(/^Verdict:[[:space:]]*/,""); print; exit}' "$DRAFT" | sed -n 's/^\([A-Z][A-Z ]*[A-Z]\).*/\1/p')
  [ -n "$VERDICT" ] || [ -z "$RF" ] || VERDICT=$(sed -n 's/^\*\*Verdict:[[:space:]]*\([A-Z][A-Z ]*[A-Z]\)\*\*.*/\1/p; s/^Verdict:[[:space:]]*\([A-Z][A-Z ]*[A-Z]\).*/\1/p' "$RF" | sed -n '1p')
  [ -n "$VERDICT" ] || [ ! -f "$DIR/claims.md" ] || VERDICT=$(sed -n 's/^Verdict:[[:space:]]*\([A-Z][A-Z ]*[A-Z]\).*/\1/p' "$DIR/claims.md" | sed -n '1p')
  [ -n "$VERDICT" ] || VERDICT=${DRAFT_EVENT//_/ }
  # The overview beside the round rides on the marker whenever the repository holding it is
  # public, at its default branch so later edits stay reachable; a private one gets no link,
  # since it would 404 for every reader.
  OVERVIEW_LINK=""
  ov_line=$(awk -v n="$FIRST" 'NR>1 && NR<n && /^Overview:/{print; exit}' "$DRAFT")
  ov=$(printf '%s' "$ov_line" | sed -n 's/.*](\([^)]*\)).*/\1/p')
  # A bare URL or path after the colon is the writer's other spelling of the same line.
  [ -n "$ov" ] || ov=$(printf '%s' "$ov_line" | sed -n 's/^Overview:[[:space:]]*//p' | awk '{print $1}')
  case "$ov" in https://github.com/*) OVERVIEW_LINK="$ov";; esac
  if [ -n "$OVERVIEW_LINK" ]; then
    :
  elif [ -n "$ov" ] && [ -f "$DIR/$ov" ]; then
    top=$(git -C "$DIR" rev-parse --show-toplevel 2>/dev/null || true)
    if [ -n "$top" ]; then
      read -r ov_repo ov_vis ov_branch < <(cd "$top" && gh repo view --json nameWithOwner,visibility,defaultBranchRef --jq '"\(.nameWithOwner) \(.visibility) \(.defaultBranchRef.name)"' 2>/dev/null || echo "? unknown ?")
      if [ "$ov_vis" = PUBLIC ]; then
        rel=$(realpath --relative-to="$top" "$DIR/$ov")
        OVERVIEW_LINK="https://github.com/$ov_repo/blob/$ov_branch/$rel"
        git -C "$top" cat-file -e "origin/$ov_branch:$rel" 2>/dev/null || note "warning: $rel is not on origin/$ov_branch yet; push it, or the marker's overview link 404s"
      else
        note "note: the overview lives in $ov_repo ($ov_vis), so the marker carries no overview link"
      fi
    fi
  elif [ -n "$ov_line" ]; then
    note "warning: the Overview: line resolves to nothing, '${ov:-empty}' is neither a file beside the draft nor a github.com URL, so the marker carries no overview link"
  fi
  # claims.md beside the draft rides on the marker the same way, public repository only.
  CLAIMS_LINK=""
  ctop=$(git -C "$DIR" rev-parse --show-toplevel 2>/dev/null || true)
  if [ -f "$DIR/claims.md" ] && [ -n "$ctop" ]; then
    read -r c_repo c_vis c_branch < <(cd "$ctop" && gh repo view --json nameWithOwner,visibility,defaultBranchRef --jq '"\(.nameWithOwner) \(.visibility) \(.defaultBranchRef.name)"' 2>/dev/null || echo "? unknown ?")
    if [ "$c_vis" = PUBLIC ]; then
      crel=$(realpath --relative-to="$ctop" "$DIR/claims.md")
      CLAIMS_LINK="https://github.com/$c_repo/blob/$c_branch/$crel"
      git -C "$ctop" cat-file -e "origin/$c_branch:$crel" 2>/dev/null || note "warning: $crel is not on origin/$c_branch yet; push it, or the marker's claims link 404s"
    fi
  fi
  [ -n "$ROOT" ] || die "no workspace to read skills_repo from: set WORKSPACE_ROOT, or call this through the workspace's scripts/ link"
  skills_repo=$(jq -er '.skills_repo // empty' "$ROOT/workspace.json") || die "cannot read skills_repo from $ROOT/workspace.json"
  MARKER="> AI review${BYLINE:+, $BYLINE}, $REVIEWED, [skills](https://github.com/$skills_repo)"
  [ -z "$OVERVIEW_LINK" ] || MARKER+=" · [overview]($OVERVIEW_LINK)"
  [ -z "$CLAIMS_LINK" ] || MARKER+=" · [claims]($CLAIMS_LINK)"
  for l in "${LINKS[@]}"; do MARKER+=" · [${l%%=*}](${l#*=})"; done
  MARKER+=" · Status: $VERDICT"
  [ -z "$WORDS" ] || MARKER+=" · $WORDS"
  # The draft's finders and judges fold under the marker, as each inline comment folds its judges.
  MARKER=$(python3 -I "$HERE/marker-fold.py" "$DRAFT" "$FIRST" "$MARKER") || die "could not fold the finders and judges under the marker"
  BODY="$MARKER"
  [ -z "$PREFACE" ] || BODY="$PREFACE"$'\n\n'"$BODY"
  [ -z "$BODY_SECTION" ] || BODY+=$'\n\n'"$BODY_SECTION"
else
  BODY=$BODY_SECTION
fi
# A draft with no Body, its summary missing, ships none. GitHub refuses an empty one at submit on
# REQUEST_CHANGES and COMMENT and takes it on a later edit, so the submit carries the verdict's own
# reason and the review is cleared the moment it lands.
CLEAR_BODY=0
if [ -z "$BODY" ] && [ "$EVENT" != APPROVE ] && [ "$NC" -gt 0 ] && [ -n "$VERDICT_WHY" ]; then
  BODY=$VERDICT_WHY
  CLEAR_BODY=1
fi
[ -n "$BODY" ] || [ "$EVENT" = APPROVE ] || die "empty Body and no verdict reason to stand in for it: GitHub refuses it on $EVENT"
[ -n "$BODY" ] || [ "$NC" -gt 0 ] || die "nothing to post: no Body and no inline comment"
# A carry-forward Body says earlier rounds confirmed "these"; with no inline comment and no Related:
# bullet there are none, and the review posts a verdict over nothing.
if [ "$NC" = 0 ] && grep -qiE 'earlier (review )?rounds confirmed these' <<<"$BODY_SECTION" \
  && ! grep -qE '^[-*][[:space:]]+(\*\*)?Related( \(follow-up\))?( [a-z]+)?:' <<<"$BODY_SECTION"; then
  die "the Body carries forward what earlier rounds confirmed, but no inline section and no Related: bullet names any of it; name the findings, or post nothing. Nothing was posted."
fi

# ---------------------------------------------------------------- the target

LOGIN=$(gh api user --jq .login)
read -r PR_STATE PR_MERGED PR_AUTHOR PR_HEAD < <(gh api "repos/$REPO/pulls/$NUM" --jq '"\(.state) \(.merged) \(.user.login) \(.head.sha)"')
[ "$PR_STATE" = open ] && [ "$PR_MERGED" = false ] || die "$REPO#$NUM is $PR_STATE (merged: $PR_MERGED): the draft is a record, not a pending action"
if [ "$PR_AUTHOR" = "$LOGIN" ] && [ "$EVENT" != COMMENT ]; then
  die "$REPO#$NUM is $LOGIN's own pull request: GitHub rejects $EVENT from its author, and an own-PR target is not posted at all; --event COMMENT if you insist"
fi
REVIEWED=$(basename "$DIR"); REVIEWED=${REVIEWED#*-}
# The findings were read at one head; another push since makes them a review of code the author no longer proposes.
[[ $PR_HEAD == "$REVIEWED"* ]] \
  || die "refused, $REPO#$NUM is at ${PR_HEAD:0:9}, not the commit the round directory names, $REVIEWED: a push landed since the round read it. Run a new round at the head. Nothing was posted."
if [ -n "$ARGS_FILE" ]; then
  ARGS_HEAD=$(python3 -I -c 'import json, sys; print(json.load(open(sys.argv[1])).get("pr_head", ""))' "$ARGS_FILE") \
    || die "--args $ARGS_FILE does not parse as JSON"
  [ -z "$ARGS_HEAD" ] || [ "$PR_HEAD" = "$ARGS_HEAD" ] \
    || die "refused, $REPO#$NUM is at ${PR_HEAD:0:9}, not args.pr_head ${ARGS_HEAD:0:9} from $ARGS_FILE: a push landed since setup. Run a new round at the head. Nothing was posted."
fi

# A round posts only once it reviewed everything: each cell result.json leaves thin has a settled line in thin.json.
if [ -s "$DIR/result.json" ]; then
open=$(python3 -I "$HERE/review-thin.py" "$DIR/result.json" --head "$PR_HEAD") \
  || die "refused, $DIR/result.json or thin.json beside it cannot be read. Nothing was posted."
[ "$open" = 0 ] || die "refused, the round did not review everything: $open thin cell(s) with no settled line in $DIR/thin.json. Nothing was posted."
fi

PENDING_ID=""; PENDING_NODE=""; PENDING_BODY=""
while IFS=$'\t' read -r id node state url; do
  [ -n "$id" ] || continue
  if [ "$state" = PENDING ]; then PENDING_ID=$id; PENDING_NODE=$node
  else note "note: $LOGIN already reviewed $REPO#$NUM: $state $url"; fi
done < <(gh api --paginate "repos/$REPO/pulls/$NUM/reviews" --jq ".[]|select(.user.login==\"$LOGIN\")|\"\(.id)\t\(.node_id)\t\(.state)\t\(.html_url)\"")
[ -z "$PENDING_ID" ] || PENDING_BODY=$(gh api "repos/$REPO/pulls/$NUM/reviews/$PENDING_ID" --jq .body)

# ---------------------------------------------------------------- anchors

# GitHub refuses the whole diff past 20000 lines (HTTP 406, too_large); the files API still
# serves each file's patch, which is all the anchor check reads.
if ! gh pr diff "$NUM" -R "$REPO" > "$TMP/diff" 2>"$TMP/diff.err"; then
  grep -q too_large "$TMP/diff.err" || die "gh pr diff $NUM -R $REPO failed: $(cat "$TMP/diff.err")"
  note "note: the diff is past GitHub's 20000-line limit, so anchors are checked against the per-file patches"
  gh api --paginate "repos/$REPO/pulls/$NUM/files" \
    --jq '.[] | "diff --git a/\(.filename) b/\(.filename)\n+++ b/\(.filename)\n\(.patch // "")"' > "$TMP/diff" \
    || die "gh api repos/$REPO/pulls/$NUM/files failed"
fi
# Every head-side line the diff shows, added or context, as '<path>\t<line>'.
awk '
  /^diff --git /{ inhunk = 0; next }
  !inhunk && /^\+\+\+ /{ path = $2; sub(/^b\//, "", path); next }
  /^@@ /{ match($0, /\+[0-9]+/); n = substr($0, RSTART + 1, RLENGTH - 1) + 0; inhunk = 1; next }
  !inhunk { next }
  /^-/ || /^\\/ { next }
  { print path "\t" n; n++ }
' "$TMP/diff" | sort -u > "$TMP/lines"
for ((i = 0; i < NC; i++)); do
  for ((l = C_START[i]; l <= C_END[i]; l++)); do
    grep -qxF "${C_PATH[i]}	$l" "$TMP/lines" \
      || die "anchor outside the diff: '## ${C_LABEL[i]}' (draft line ${C_LINE[i]}), ${C_PATH[i]}:$l is not an added or context line on the head side. GitHub rejects the whole review for it; move the finding to the Body. Nothing was posted."
  done
done

# A section landing on lines another reviewer already commented is most often that thread said
# again: named here, before anything posts, so the draft marks it SKIP with `Already raised:`.
# A thread's first comment only, on the head side, still on a line: an outdated or left-side
# comment carries a line number that means nothing at the head.
if ! gh api --paginate "repos/$REPO/pulls/$NUM/comments?per_page=100" \
  --jq ".[]|select(.user.login!=\"$LOGIN\" and .in_reply_to_id==null and .line!=null and .side==\"RIGHT\")|[.path, (if .start_side==\"RIGHT\" then .start_line else null end // .line), .line, .user.login, .html_url]|@tsv" \
  > "$TMP/others.tsv" 2>/dev/null; then
  note "warning: could not read the pull request's comments, so no section was checked against other reviewers' threads"
  : > "$TMP/others.tsv"
fi
for ((i = 0; i < NC; i++)); do
  awk -F '\t' -v p="${C_PATH[i]}" -v s="${C_START[i]}" -v e="${C_END[i]}" \
    '$1 == p && $3 >= s && $2 <= e { print $4 " " $5 }' "$TMP/others.tsv" | while read -r who url; do
    note "warning: '## ${C_LABEL[i]}' lands on lines $who already commented, $url; if it says the same, mark it SKIP with Already raised: $url"
  done
done

# ---------------------------------------------------------------- links and media

OUT="$BODY"$'\n'
for ((i = 0; i < NC; i++)); do OUT+="${C_BODY[i]}"$'\n'; done
# A public target gets the scan a push to a public repository gets, over every text this run sends.
printf '%s' "$OUT" | WORKSPACE_ROOT=$ROOT "$HERE/scrub-text" "$REPO" || die "Nothing was posted."
# With --disclosure-heard, no flagged finding the disclosure lock listed may reach what this run sends: an inline
# comment's anchor, or a blob link, a diff link or a <file>:<line> of its text or the pending review's body, within 3
# lines of the flagged line, as the claims lock allows a writer. A '<!-- disclosure-heard: <file>:<line> -->' line
# above the first section, written on the user's word that a finding near that line is another one, clears what
# lands near it, never a reference whose range holds the line.
if [ -s "$TMP/disclosed.tsv" ]; then
  for ((i = 0; i < NC; i++)); do printf '%s\t%s\t%s\n' "${C_PATH[i]}" "${C_START[i]}" "${C_END[i]}"; done > "$TMP/sent.tsv"
  why=$(SENT="$OUT"$'\n'"$PENDING_BODY" python3 -I - "$TMP/disclosed.tsv" "$TMP/sent.tsv" "$DRAFT" "$FIRST" 2>&1 <<'PY'
import hashlib, os, re, sys
flagged, anchors, draft, first = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
text = os.environ['SENT']
norm = lambda p: os.path.normpath(p).lstrip('/')
refs = [(p, int(a), int(z)) for p, a, z in (l.rstrip('\n').split('\t') for l in open(anchors) if l.strip())]
refs += [(m[1], int(m[2]), int(m[3] or m[2])) for m in
         re.finditer(r'/blob/[^/\s]+/([^)#?\s]+)(?:\?[^#\s)]*)?#L(\d+)(?:C\d+)?(?:-L(\d+)(?:C\d+)?)?', text)]
refs += [('#diff-' + m[1], int(m[2]), int(m[3] or m[2])) for m in
         re.finditer(r'#diff-([0-9a-f]{64})[RL](\d+)(?:-[RL](\d+))?', text)]
header = open(draft, errors='replace').read().split('\n')[1:first - 1]
acks = {(norm(m[1]), int(m[2])) for l in header
        if (m := re.match(r'\s*<!--\s*disclosure-heard:\s*(\S+):(\d+)\s*-->\s*$', l))}
bad = []
for row in open(flagged):
    file, line, src = row.rstrip('\n').split('\t'); f, n = norm(file), int(line)
    digest = hashlib.sha256(f.encode()).hexdigest()
    bare = [(m[1], int(m[2]), int(m[3] or m[2])) for m in re.finditer(
        r'(?<![\w./-])((?:[\w./-]*/)?' + re.escape(os.path.basename(f)) + r'):(\d+)(?:-(\d+))?', text)]
    hits = set()
    for p, a, z in refs + bare:
        same = p[6:] == digest if p.startswith('#diff-') else \
            (lambda q: q == f or q.endswith('/' + f) or f.endswith('/' + q))(norm(p))
        if same and a - 3 <= n <= z + 3:
            hits.add('at' if a <= n <= z else 'near')
    if 'at' in hits or ('near' in hits and (f, n) not in acks):
        bad.append(f'this run sends {file}:{line}, which {src} flags as a disclosure')
if bad:
    sys.exit('; '.join(bad))
PY
) || die "refused: $why. Nothing was posted."
fi
for r in $(printf '%s' "$OUT" | grep -oE 'https://(github\.com|raw\.githubusercontent\.com)/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+' | sed -E 's#https://[^/]+/##' | sort -u); do
  [ "$r" != "$REPO" ] || continue
  vis=$(gh repo view "$r" --json visibility --jq .visibility 2>/dev/null || echo unknown)
  case "$vis" in
    PRIVATE) die "the text links $r, which is private, so the link 404s for the author; inline the substance instead" ;;
    PUBLIC|INTERNAL) ;;
    *) note "warning: cannot resolve the visibility of linked repo $r" ;;
  esac
done
if command -v curl > /dev/null; then
  for u in $(printf '%s' "$OUT" | grep -oE 'https://raw\.githubusercontent\.com/[^ )>"]+' | sort -u); do
    hdrs=$(curl -sIL "$u" | tr -d '\r') || die "cannot reach $u"
    code=$(printf '%s\n' "$hdrs" | awk 'toupper($1) ~ /^HTTP\//{c=$2} END{print c}')
    [ "$code" = 200 ] || die "media not live at $u (HTTP ${code:-none}): push the host first"
    len=$(printf '%s\n' "$hdrs" | awk 'tolower($1)=="content-length:"{l=$2} END{print l}')
    local_f=$(find "$DIR" -type f -name "${u##*/}" | sed -n '1p')
    if [ -n "$local_f" ] && [ -n "$len" ]; then
      size=$(stat -c %s "$local_f")
      [ "$size" = "$len" ] || die "stale media: $u serves $len bytes and $local_f holds $size; the raw URL lags the push by minutes"
    fi
  done
else
  note "warning: curl missing, embedded media not checked"
fi

# ---------------------------------------------------------------- the plan

note "Target: $REPO#$NUM, open at ${PR_HEAD:0:8}, by $PR_AUTHOR, posting as $LOGIN"
[ -z "$DRAFT_STATUS" ] || note "Draft $DRAFT_STATUS"
if [ "$EVENT" = "$DRAFT_EVENT" ]; then note "Event: $EVENT"; else note "Event: $EVENT (draft says $DRAFT_EVENT)"; fi
if [ -n "$PENDING_ID" ]; then
  note "Mode: folding into pending review $PENDING_ID, then submitting it${PENDING_BODY:+ (its own body stays on top)}"
  # Submitting it sends every comment the user left pending, so each is named first. This endpoint leaves `line`
  # null, so the line is counted from the diff hunk, which ends on the commented line.
  gh api --paginate "repos/$REPO/pulls/$NUM/reviews/$PENDING_ID/comments" --jq '.[]|{path, line, diff_hunk, body}|@json' \
    > "$TMP/pending.jsonl" || die "could not read the comments of pending review $PENDING_ID, which submitting it sends. Nothing was posted."
  python3 -c '
import json, re, sys
for k, l in enumerate(open(sys.argv[1]), 1):
    c = json.loads(l)
    line, hunk = c["line"], [r for r in (c["diff_hunk"] or "").splitlines() if not r.startswith("\\")]
    m = hunk and re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)", hunk[0])
    if line is None and m:
        old, new = int(m[1]) - 1, int(m[2]) - 1
        for r in hunk[1:]:
            old += not r.startswith("+"); new += not r.startswith("-")
        line = "%d (base)" % old if hunk[-1].startswith("-") else new
    print("Pending comment %d: %s:%s" % (k, c["path"], "file" if line is None else line))
    for b in (c["body"] or "").splitlines(): print("  | " + b)' "$TMP/pending.jsonl"
  [ -s "$TMP/pending.jsonl" ] || note "Pending comments: none"
else
  note "Mode: one new review"
fi
note "Body:"
if [ -n "$BODY" ]; then printf '%s\n' "$BODY" | sed 's/^/  | /'; else note "  (none)"; fi
for ((i = 0; i < NC; i++)); do
  note "Comment $((i + 1)): ${C_LABEL[i]} (draft line ${C_LINE[i]})"
  printf '%s\n' "${C_BODY[i]}" | sed 's/^/  | /'
done
[ "$NC" != 0 ] || note "No inline comment goes out from the draft: only its Body posts"
note "Skipped: $NSKIP section(s), ${#R_URL[@]} with an Already raised: URL"
[ "$NHELD" = 0 ] || note "Held by the selection: $NHELD section(s), neither posted nor marked SKIP"
[ ${#UNTAGGED[@]} = 0 ] || note "warning: no band tag on ${#UNTAGGED[@]} section(s), so --band never selects them: ${UNTAGGED[*]}"

# ---------------------------------------------------------------- posting

comment_json() {  # index
  # python3, not jq: jq is absent on this machine and everything else here uses python3.
  local i=$1
  P=${C_PATH[i]} S=${C_START[i]} E=${C_END[i]} B=${C_BODY[i]} python3 -c '
import json, os
p, s, e, b = os.environ["P"], int(os.environ["S"]), int(os.environ["E"]), os.environ["B"]
d = {"path": p, "line": e, "side": "RIGHT", "body": b}
if s != e:
    d = {"path": p, "start_line": s, "start_side": "RIGHT", "line": e, "side": "RIGHT", "body": b}
print(json.dumps(d))
'
}

REVIEW_URL=""; RID=""
if [ -n "$PENDING_ID" ]; then
  Q1='mutation($rid:ID!,$path:String!,$line:Int!,$body:String!){addPullRequestReviewThread(input:{pullRequestReviewId:$rid,path:$path,line:$line,side:RIGHT,body:$body}){thread{id}}}'
  Q2='mutation($rid:ID!,$path:String!,$line:Int!,$start:Int!,$body:String!){addPullRequestReviewThread(input:{pullRequestReviewId:$rid,path:$path,line:$line,side:RIGHT,startLine:$start,startSide:RIGHT,body:$body}){thread{id}}}'
  for ((i = 0; i < NC; i++)); do
    if [ "${C_START[i]}" = "${C_END[i]}" ]; then
      run_gh api graphql -f query="$Q1" -f rid="$PENDING_NODE" -f path="${C_PATH[i]}" -F line="${C_END[i]}" -f body="${C_BODY[i]}" > /dev/null
    else
      run_gh api graphql -f query="$Q2" -f rid="$PENDING_NODE" -f path="${C_PATH[i]}" -F line="${C_END[i]}" -F start="${C_START[i]}" -f body="${C_BODY[i]}" > /dev/null
    fi
  done
  FULL=$BODY
  [ -z "$PENDING_BODY" ] || FULL="$PENDING_BODY"$'\n\n'"$BODY"
  EVENT=$EVENT FULL=$FULL python3 -c '
import json, os
d = {"event": os.environ["EVENT"]}
if os.environ["FULL"] != "":
    d["body"] = os.environ["FULL"]
print(json.dumps(d))' > "$TMP/submit.json"
  resp=$(run_gh api -X POST "repos/$REPO/pulls/$NUM/reviews/$PENDING_ID/events" --input "$TMP/submit.json")
  show_payload "$TMP/submit.json"
  RID=$PENDING_ID
else
  : > "$TMP/comments.jsonl"
  for ((i = 0; i < NC; i++)); do comment_json "$i" >> "$TMP/comments.jsonl"; done
  python3 -c '
import json, sys
print(json.dumps([json.loads(l) for l in open(sys.argv[1]) if l.strip()]))' "$TMP/comments.jsonl" > "$TMP/comments.json"
  # commit_id pins the review to the head the check above compared: a push landing between that check and this call
  # would otherwise take the review and its anchors onto a commit nobody reviewed.
  EVENT=$EVENT BODY=$BODY COMMIT=$PR_HEAD python3 -c '
import json, os, sys
d = {"event": os.environ["EVENT"], "commit_id": os.environ["COMMIT"], "comments": json.load(open(sys.argv[1]))}
if os.environ["BODY"] != "":
    d["body"] = os.environ["BODY"]
print(json.dumps(d))' "$TMP/comments.json" > "$TMP/review.json"
  resp=$(run_gh api -X POST "repos/$REPO/pulls/$NUM/reviews" --input "$TMP/review.json")
  show_payload "$TMP/review.json"
  [ -z "$resp" ] || RID=$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("id",""))' <<< "$resp")
fi
[ -z "$resp" ] || REVIEW_URL=$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("html_url",""))' <<< "$resp")
[ "$DRY" = 1 ] || [ -n "$REVIEW_URL" ] || die "no html_url in the response: $resp"
note "review: ${REVIEW_URL:-(dry run)}"
if [ "$CLEAR_BODY" = 1 ]; then
  if [ "$DRY" = 1 ]; then
    note "would clear the Body after submit: the draft carries none"
  elif [ -n "$RID" ]; then
    # PUT, not PATCH: GitHub updates a review at this path with PUT and 404s on PATCH.
    run_gh api -X PUT "repos/$REPO/pulls/$NUM/reviews/$RID" -f body="" > /dev/null
    note "Body cleared: the draft carries none"
  fi
fi

# ---------------------------------------------------------------- write the URLs back
# Before the reactions: a reaction that fails must not leave a posted review unrecorded.

if [ "$DRY" = 1 ]; then
  if [ -n "$PL" ]; then note "would write 'Posted: <review-url>' on line $PL"; else note "would insert 'Posted: <review-url>' after line 1"; fi
  for ((i = 0; i < NC; i++)); do note "would append ' [posted](<comment-url>)' to line ${C_LINE[i]}: ${C_LABEL[i]}"; done
else
# The review's own comments endpoint answers in the legacy shape: `position`, a diff offset, with
# `line`, `start_line` and `side` all null, so matching on file:line finds nothing and every header
# keeps no link. The pull request's comments carry the modern fields; filter them by this review.
gh api --paginate "repos/$REPO/pulls/$NUM/comments?per_page=100" \
  --jq ".[]|select(.pull_request_review_id==$RID)|[.path, (.start_line // 0), .line, .html_url]|@tsv" > "$TMP/posted.tsv"
: > "$TMP/map"
declare -A SEEN TOTAL
for ((i = 0; i < NC; i++)); do
  start=0; [ "${C_START[i]}" = "${C_END[i]}" ] || start=${C_START[i]}
  key="${C_PATH[i]}:$start:${C_END[i]}"; TOTAL[$key]=$(( ${TOTAL[$key]:-0} + 1 ))
done
for ((i = 0; i < NC; i++)); do
  start=0; [ "${C_START[i]}" = "${C_END[i]}" ] || start=${C_START[i]}
  key="${C_PATH[i]}:$start:${C_END[i]}"; j=${SEEN[$key]:-0}; SEEN[$key]=$((j + 1))
  # The draft's comments are the last ones on their anchor, in posting order: a pending review can hold
  # earlier ones the user added. Of k sections on one anchor, the j-th takes the j-th of the last k matches.
  url=$(awk -F '\t' -v p="${C_PATH[i]}" -v s="$start" -v l="${C_END[i]}" -v k="${TOTAL[$key]}" -v j="$j" \
    '$1==p && $2==s && $3==l {m[++n] = $4} END{if (n - k + j + 1 >= 1) print m[n - k + j + 1]}' "$TMP/posted.tsv")
  if [ -n "$url" ]; then printf '%s\t%s\n' "${C_LINE[i]}" "$url" >> "$TMP/map"; note "comment: ${C_LABEL[i]} $url"
  else note "warning: no posted comment found for ${C_LABEL[i]}; its header keeps no [posted] link"; fi
done
awk -v url="$REVIEW_URL" -v pl="${PL:-0}" -v map="$TMP/map" '
  BEGIN{ while ((getline l < map) > 0) { i = index(l, "\t"); u[substr(l, 1, i - 1) + 0] = substr(l, i + 1) } }
  { line = $0 }
  NR == pl { line = "Posted: " url }
  (NR in u) { line = line " [posted](" u[NR] ")" }
  { print line }
  NR == 1 && pl == 0 { print "Posted: " url }
' "$DRAFT" > "$TMP/new" && cat "$TMP/new" > "$DRAFT"
note "draft updated: $DRAFT (not committed)"
fi

# ---------------------------------------------------------------- reactions on acknowledged duplicates

for ((i = 0; i < ${#R_URL[@]}; i++)); do
  u=${R_URL[i]}
  r=$(printf '%s' "$u" | sed -nE 's#^https://github\.com/([^/]+/[^/]+)/.*#\1#p')
  if [[ $u =~ \#(discussion_)?r([0-9]+)$ ]]; then
    ep="repos/$r/pulls/comments/${BASH_REMATCH[2]}/reactions"
  elif [[ $u =~ \#issuecomment-([0-9]+)$ ]]; then
    ep="repos/$r/issues/comments/${BASH_REMATCH[1]}/reactions"
  elif [[ $u =~ /pull/([0-9]+)\#pullrequestreview-([0-9]+)$ ]]; then
    # A review body is outside the REST reactions API: resolve its node id and react through GraphQL.
    rev=$(gh api "repos/$r/pulls/${BASH_REMATCH[1]}/reviews/${BASH_REMATCH[2]}" --jq '"\(.node_id)\t\(.user.login)"')
    node=${rev%%$'\t'*}
    if [ "${rev##*$'\t'}" = "$LOGIN" ]; then note "reaction: skipped, $u is this account's own (${R_LABEL[i]})"; continue; fi
    has=$(gh api graphql -f query='query($id:ID!){node(id:$id){... on PullRequestReview{reactions(content:THUMBS_UP,first:1){viewerHasReacted}}}}' -f id="$node" --jq .data.node.reactions.viewerHasReacted)
    if [ "$has" = true ]; then note "reaction: already on $u (${R_LABEL[i]})"; continue; fi
    run_gh api graphql -f query='mutation($id:ID!){addReaction(input:{subjectId:$id,content:THUMBS_UP}){reaction{content}}}' -f id="$node" > /dev/null
    note "reaction: +1 on $u (${R_LABEL[i]})"
    continue
  else
    note "warning: cannot react to $u (${R_LABEL[i]}): not a thread, issue comment or review URL"
    continue
  fi
  if [ "$(gh api "${ep%/reactions}" --jq .user.login)" = "$LOGIN" ]; then
    note "reaction: skipped, $u is this account's own (${R_LABEL[i]})"; continue
  fi
  mine=$(gh api --paginate "$ep" --jq ".[]|select(.content==\"+1\" and .user.login==\"$LOGIN\")|.id")
  if [ -n "$mine" ]; then note "reaction: already on $u (${R_LABEL[i]})"; continue; fi
  run_gh api -X POST "$ep" -f content=+1 > /dev/null
  note "reaction: +1 on $u (${R_LABEL[i]})"
done
