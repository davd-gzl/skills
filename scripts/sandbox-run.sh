#!/usr/bin/env bash
#
# Runs a command over a tree someone else wrote, a pull request's head or its merge base, so a test
# that turns out hostile reaches nothing but that tree and leaves nothing behind that a later
# command outside the sandbox runs. Inside the sandbox: the tree, whose writes vanish when the
# command ends; read-only, the pinned toolchains, a gno source tree for GNOROOT, the Go module cache
# and a bin directory of its own holding each executable SANDBOX_BIN's directories carry; a Go build
# cache of the tree's own; no home, no network beyond loopback, no Docker, no GitHub token, no
# kernel keyring, and pipes rather than the caller's own descriptors.
#
#   [SANDBOX_BIN=<dir>[:<dir>...]] [GNOROOT=<gno source tree>] [SANDBOX_RO=<dir>[:<dir>...]] [SANDBOX_RW=<dir>[:<dir>...]]
#     [SANDBOX_GOCACHE=<dir>] [SANDBOX_MIN_FREE_GB=<GiB>] ./scripts/sandbox-run.sh <tree> -- <command> [args...]
#
# SANDBOX_GOCACHE names a warm Go build cache, built in this sandbox by a build that runs none of the
# tree's code, test-check --warm's: under bwrap a tree's own cache that is missing or empty starts as
# a copy of it, so what the warm build compiled is not compiled again. Docker does not use it.
#
# Under bwrap each run first removes the other trees' caches under .worktrees/sandbox/gocache unused
# for three days, then, while their disk has less than SANDBOX_MIN_FREE_GB GiB free, 20 by default,
# those unused for an hour, oldest first. Never the run's own, and never one a running sandbox holds.
#
# SANDBOX_RO shows each directory it names read-only beside the tree, and SANDBOX_RW each it names
# writable, its writes staying; each is held to the tree's rule, never one holding the home, the
# workspace or a socket. A writable one must also sit under the workspace's .worktrees/ or under
# [SANDBOX_SCRATCH_ROOT=<dir>] outside the workspace, and carry no .git. ./scripts/review-sandbox
# passes a review round's directory and an agent's scratch through them.
#
# The workspace is WORKSPACE_ROOT, else the directory above the scripts/ link this was called
# through, else the nearest directory at or above the current one whose skills/scripts is this
# file's own directory; with none, nothing runs.
#
# The command runs in the current directory when it sits inside <tree>, else in <tree>. Where bwrap
# can lay an overlay on x86_64 it is the sandbox, with /usr and /etc read-only from the machine and
# the tree under that overlay. Elsewhere, inside a container with no capabilities for one, a
# throwaway container on a rootless Docker engine is, from golang:<the module's go line>-bookworm,
# with the tree read-only; the engine must see <tree> and the workspace at their own paths. A go
# test missing a module fails on `module lookup disabled by GOPROXY=off`: under bwrap, run
# `GOPROXY=https://proxy.golang.org go mod download` in the tree outside the sandbox, which fetches
# and verifies the module without running any of it or reaching a host the go.mod names, and retry;
# under Docker that download runs first, alone with the network.
#
# --backend prints the sandbox that would run here, bwrap or docker, and exits 0, or 2 with neither.
#
# -h or --help prints this text and exits 0. Exit codes: the command's own status once it runs;
# 2, nothing ran: no <tree> -- <command>, no workspace found, a tree or a SANDBOX_RO, SANDBOX_RW or
# SANDBOX_GOCACHE directory that does not exist, holds the home, the workspace or a socket, or is no scratch, or
# neither bwrap nor a rootless Docker engine answers; 125 to 127 and 1 are also bwrap's or Docker's
# own, where the sandbox itself could not start the command.
set -euo pipefail

# bwrap only where it can do all it is asked: namespaces, an overlay, and the x86_64 filter.
backend() {
  if [ "$(uname -m)" = x86_64 ] && command -v bwrap >/dev/null &&
     bwrap --unshare-all --ro-bind / / --overlay-src /usr --tmp-overlay /usr true 2>/dev/null; then echo bwrap
  elif docker info --format '{{.SecurityOptions}}' 2>/dev/null | grep -q rootless; then echo docker
  else return 1
  fi
}

case "${1:-}" in
  -h|--help) sed -n '3,/^set -euo pipefail$/p' "$0" | sed '$d; s/^# \?//'; exit 0;;
  --backend) backend || exit 2; exit 0;;
esac
tree=${1:-}
[ -n "$tree" ] && [ "${2:-}" = -- ] && [ -n "${3:-}" ] || { sed -n '3,/^set -euo pipefail$/p' "$0" | sed '$d; s/^# \?//'; exit 2; }
shift 2
# Physical paths throughout: a link committed in the tree must not carry the sandbox onto the home.
abs=$(cd "$tree" 2>/dev/null && pwd -P) || { echo "sandbox-run: no directory at $tree" >&2; exit 2; }
tree=$abs
# The workspace, never this file's own directory, and never a directory merely holding skills/scripts/: a tree
# under review can plant one.
self=$(cd "$(dirname "$(readlink -f "$0")")" && pwd -P)
root=$("$self/workspace-root" "$0") || { echo "sandbox-run: no workspace: set WORKSPACE_ROOT, call this through the workspace's scripts/ link, or run inside the workspace mounting this skills checkout" >&2; exit 2; }
home=$(cd "$HOME" && pwd -P)
# Whether $1 is $2 or a directory above it.
holds() { [ "$1" = / ] || case "$2/" in "$1"/*) true;; *) false;; esac; }
# A directory the sandbox may show: none that holds the home, the workspace or a directory of the
# machine's sockets, and none carrying a socket, since a read-only mount still lets connect() through.
showable() {
  local top
  for top in "$home" "$root" /tmp /run /var/run /dev/shm; do holds "$1" "$top" && return 1; done
  [ -z "$(find "$1" -type s -print -quit 2>/dev/null)" ]
}
showable "$tree" || { echo "sandbox-run: $tree holds the home, the workspace or a socket; pass the tree itself" >&2; exit 2; }
here=$(pwd -P)
holds "$tree" "$here" && cwd=$here || cwd=$tree
# The build cache belongs to this tree at its checkout's commit: a test that plants objects in it
# reaches no other tree's run, nor this tree's at another commit. A tree inside the workspace's own
# repository, a scratch copy, keys on its path alone.
top=$(git -C "$tree" rev-parse --show-toplevel 2>/dev/null || true)
head=""
[ -n "$top" ] && [ "$top" != "$root" ] && head=$(git -C "$tree" rev-parse --verify -q HEAD || true)
key=$(printf '%s\n%s' "$tree" "$head" | sha256sum | cut -c1-40)
warm=""
if [ -n "${SANDBOX_GOCACHE:-}" ]; then
  warm=$(cd "$SANDBOX_GOCACHE" 2>/dev/null && pwd -P) || { echo "sandbox-run: no directory at SANDBOX_GOCACHE $SANDBOX_GOCACHE" >&2; exit 2; }
  showable "$warm" || { echo "sandbox-run: $warm in SANDBOX_GOCACHE holds the home, the workspace or a socket" >&2; exit 2; }
  # Marked as read, on either backend, so a sweep of unused warm caches, review-setup's, keeps one a round still reads.
  touch -c "$warm" 2>/dev/null || true
fi

# The workspace's scratch for this run: a bin directory of named executables, a /tmp on the home
# disk and the seccomp filter. Removed on exit, read-only directories a test left included.
state=$root/.worktrees/sandbox
mkdir -p "$state"
tmp=$(mktemp -d "$state/tmp.XXXXXX")
# The chmod reaches only the sandbox's own /tmp: the bin directory holds hard links whose mode is the caller's file's.
trap 'chmod -R u+rwx "$tmp/tmp" 2>/dev/null; rm -rf "$tmp" || true' EXIT
mkdir -p "$tmp/bin" "$tmp/tmp/home"

# Executables reach the sandbox one file at a time, never their directory, so nothing beside them
# does: each regular executable file directly in a SANDBOX_BIN directory, a round's prebuilt gno among them.
IFS=: read -ra named <<< "${SANDBOX_BIN:-}"
for b in ${named[@]+"${named[@]}"}; do
  [ -d "$b" ] || continue
  for f in "$b"/*; do
    [ -f "$f" ] && [ -x "$f" ] && { ln -f "$f" "$tmp/bin/" 2>/dev/null || cp "$f" "$tmp/bin/"; }
  done
done
mounts=()
path="$tmp/bin"
[ -d "$root/.worktrees/toolchain" ] && mounts+=("$root/.worktrees/toolchain")
# PATH keeps the pinned toolchains, mounted, and every entry outside the home, the workspace, /run
# and /tmp, unmounted, so it finds only what the read-only /usr and /etc already show.
IFS=: read -ra entries <<< "$PATH"
for p in "${entries[@]}"; do
  p=$(cd "$p" 2>/dev/null && pwd -P) || continue
  if holds "$root/.worktrees/toolchain" "$p"; then path+=":$p"
  elif ! holds "$home" "$p" && ! holds "$root" "$p" && ! holds /run "$p" && ! holds /tmp "$p"; then path+=":$p"
  fi
done
pass=()
for v in GOFLAGS CGO_ENABLED TERM LANG; do
  [ -n "${!v:-}" ] && pass+=("$v=${!v}")
done
# A prebuilt gno finds its standard library through GNOROOT, a gno source tree wherever a round built it.
if [ -n "${GNOROOT:-}" ]; then
  g=$(cd "$GNOROOT" 2>/dev/null && pwd -P || true)
  if [ -n "$g" ] && [ -d "$g/gnovm/stdlibs" ] && { holds "$tree" "$g" || showable "$g"; }; then
    holds "$tree" "$g" || mounts+=("$g")
    pass+=("GNOROOT=$g")
  else
    echo "sandbox-run: GNOROOT $GNOROOT is no gno source tree the sandbox may show, so it stays out" >&2
  fi
fi
# The directories a caller shows beside the tree, each held to the tree's rule: read-only ones join the
# mounts, writable ones mount after them, so a writable directory inside a read-only one stays writable.
# A writable directory is scratch, never the workspace's own files or a checkout: one under .worktrees/, the
# sandbox's own state aside, or under SANDBOX_SCRATCH_ROOT, a directory outside the workspace and the home's parent
# chain, with no .git in or above it.
writable() {
  local s="" top d
  # Never a sandbox's own state, this workspace's or another's: a cache planted there is bound on a later run.
  case "$1/" in */.git/*|*/.worktrees/sandbox/*) return 1;; esac
  [ -z "$(find "$1" -name .git -print -quit 2>/dev/null)" ] || return 1
  if holds "$root/.worktrees" "$1" && [ "$1" != "$root/.worktrees" ] && ! holds "$root/.worktrees/sandbox" "$1"; then top=$root/.worktrees
  elif [ -n "${SANDBOX_SCRATCH_ROOT:-}" ] && s=$(cd "$SANDBOX_SCRATCH_ROOT" 2>/dev/null && pwd -P) \
    && ! holds "$root" "$s" && ! holds "$s" "$root" && ! holds "$s" "$home" && holds "$s" "$1" && [ "$1" != "$s" ]; then top=$s
  else return 1; fi
  # Nothing from the directory up to its root is a checkout: a .git file, a worktree's, or a .git directory on the way.
  d=$1
  while :; do
    [ -e "$d/.git" ] && return 1
    [ "$d" = "$top" ] || [ "$d" = / ] && break
    d=$(dirname "$d")
  done
}
rw=()
for v in SANDBOX_RO SANDBOX_RW; do
  IFS=: read -ra dirs <<< "${!v:-}"
  for d in ${dirs[@]+"${dirs[@]}"}; do
    p=$(cd "$d" 2>/dev/null && pwd -P) || { echo "sandbox-run: no directory at $d in $v" >&2; exit 2; }
    showable "$p" || { echo "sandbox-run: $p in $v holds the home, the workspace or a socket" >&2; exit 2; }
    [ "$v" = SANDBOX_RO ] || writable "$p" || { echo "sandbox-run: $p in $v is no scratch: it is not under .worktrees/ or SANDBOX_SCRATCH_ROOT, or it carries a .git" >&2; exit 2; }
    if [ "$v" = SANDBOX_RO ]; then mounts+=("$p"); else rw+=("$p"); fi
  done
done

# While the disk holding <cache dir> has less than SANDBOX_MIN_FREE_GB GiB free, every other cache there
# marked over an hour ago goes, oldest first: a day of new heads fills the disk before any cache reaches
# three days. A cache a running bwrap holds, under the shared lock run_bwrap takes on it, stays whatever
# its age. A value that is no whole number of at most six digits skips the sweep with a message, and so
# does a tmpfs, a cage's fresh mount, whose size says nothing of the disk. A cache goes by a rename to a
# .trash. name, deleted once the lock is released, so the KiB it held count as freed from then.
sweep_low_disk() {
  local dir=$1 keep=$2 gb=${SANDBOX_MIN_FREE_GB:-20} low old size freed=0
  case $gb in *[!0-9]*|???????*) echo "sandbox-run: SANDBOX_MIN_FREE_GB is not a whole number of at most six digits" >&2; return 0;; esac
  [ "$(stat -f -c %T "$dir" 2>/dev/null)" = tmpfs ] && return 0
  low=$(( 10#$gb * 1024 * 1024 ))
  # df -Pk counts free space in KiB, as low and du -sk do. Read before the find, so a disk with room lists nothing.
  short() { local f; f=$(df -Pk "$dir" 2>/dev/null | awk 'NR==2 {print $4}'); [ -n "$f" ] && [ $(( f + freed )) -lt "$low" ]; }
  # Trash a killed run left, or another run is still deleting, is as good as freed too.
  for old in "$dir"/.trash.*; do
    if [ -d "$old" ] && [ ! -L "$old" ]; then size=$(du -sk "$old" 2>/dev/null | cut -f1) || true; freed=$(( freed + ${size:-0} )); fi
  done
  short || return 0
  while IFS= read -r -d '' old; do
    short || return 0
    old=$dir/${old#* }
    # Its age read again under its own lock, which narrows the window for a seed renamed onto the
    # path since find listed it. One marked in the future is the three-day sweep's, which runs first.
    chmod u+rwx "$old" 2>/dev/null || true
    size=$(flock -n -x "$old" sh -c '[ -n "$(find "$1" -maxdepth 0 -type d -mmin +60)" ] || exit 0
      s=$(du -sk "$1" 2>/dev/null | cut -f1) && mv -T "$1" "$(mktemp -u "${1%/*}/.trash.XXXXXX")" && echo "$s"' _ "$old" 2>/dev/null) || true
    freed=$(( freed + ${size:-0} ))
  done < <(find -P "$dir" -mindepth 1 -maxdepth 1 -type d ! -name "$keep" ! -name '.trash.*' -mmin +60 -printf '%T@ %f\0' 2>/dev/null | sort -zn)
}

run_bwrap() {
  local args d m e gomod fd lock held seed rc=0
  mkdir -p "$state/gocache"
  # u+rwx first, never through a link: a test that took its own cache's search bit away would fail the cd below.
  if [ -d "$state/gocache/$key" ] && [ ! -L "$state/gocache/$key" ]; then chmod u+rwx "$state/gocache/$key" 2>/dev/null || true; fi
  # The key's cache is bound writable, so a link planted there would hand the sandbox whatever it leads to,
  # the home for one: a path that is a link, or that resolves anywhere but where it sits, is refused.
  if [ -L "$state/gocache/$key" ] || { [ -e "$state/gocache/$key" ] &&
    [ "$(cd "$state/gocache/$key" && pwd -P)" != "$(cd "$state/gocache" && pwd -P)/$key" ]; }; then
    echo "sandbox-run: $state/gocache/$key is a link or leads elsewhere; nothing ran" >&2; exit 2
  fi
  # A warm cache seeds the key's while it is missing or empty, the warm build's own run leaving it empty, by a copy
  # and never a link, so a test planting an object in its own cache reaches no other tree's. The copy lands whole or
  # not at all: a second first run keeps the one that landed. Touched, since cp -a carries the warm cache's age.
  if [ -n "$warm" ] && [ -z "$(ls -A "$state/gocache/$key" 2>/dev/null)" ]; then
    seed=$(mktemp -d "$state/gocache/.seed.XXXXXX")
    { cp -a "$warm/." "$seed/" && touch -c "$seed" && mv -T "$seed" "$state/gocache/$key" 2>/dev/null; } || rm -rf "$seed"
  fi
  # One run at a time sweeps and marks: find picks a cache before rm removes it, so a run marking
  # that cache in between would lose it, or find a plain file where its directory was.
  exec {lock}> "$state/gocache.lock"
  flock "$lock"
  # Every other key's cache unused for three days goes, a read-only directory a test planted in it
  # included: a review head's next round stays warm, a finished one's gigabytes go. -P: a cache that
  # is a link leads the sweep nowhere. One a running bwrap holds stays, as in sweep_low_disk. One
  # marked in the future, which the sandbox can do to its own cache, counts as unused.
  find -P "$state/gocache" -mindepth 1 -maxdepth 1 -type d ! -name "$key" ! -name '.trash.*' \( -mmin +4320 -o -newermt now \) \
    -exec chmod u+rwx {} \; -exec flock -n -x {} sh -c 'mv -T "$1" "$(mktemp -u "${1%/*}/.trash.XXXXXX")"' _ {} \; 2>/dev/null || true
  sweep_low_disk "$state/gocache" "$key"
  # The touch keeps a cache's mtime at its last use, which both sweeps read.
  mkdir -p "$state/gocache/$key"
  touch "$state/gocache/$key"
  exec {lock}>&-
  # What the sweeps renamed goes with no lock held, so another run starts while it is deleted.
  for d in "$state/gocache"/.trash.*; do
    if [ -d "$d" ] && [ ! -L "$d" ]; then chmod -R u+rwx "$d" 2>/dev/null || true; rm -rf "$d" 2>/dev/null || true; fi
  done
  # The keyring calls refused: the sandbox shares the caller's uid and so the caller's keyrings.
  "$self/keyring-filter.py" > "$tmp/keyring.bpf"
  args=(--unshare-all --die-with-parent --new-session --clearenv
    --ro-bind /usr /usr --ro-bind /etc /etc --proc /proc --dev /dev
    --bind "$tmp/tmp" /tmp --ro-bind "$tmp/bin" "$tmp/bin")
  # /bin, /lib and their siblings are links into /usr on a merged-usr system and real directories elsewhere.
  for d in /bin /sbin /lib /lib64; do
    if [ -L "$d" ]; then args+=(--symlink "$(readlink "$d")" "$d")
    elif [ -d "$d" ]; then args+=(--ro-bind "$d" "$d"); fi
  done
  for m in ${mounts[@]+"${mounts[@]}"}; do args+=(--ro-bind "$m" "$m"); done
  for m in ${rw[@]+"${rw[@]}"}; do args+=(--bind "$m" "$m"); done
  # After the read-only mounts, so one that holds the tree never covers its overlay.
  args+=(--overlay-src "$tree" --tmp-overlay "$tree" --bind "$state/gocache/$key" "$state/gocache/$key")
  # Asked from /, so the tree's go.mod never picks the toolchain that answers.
  gomod=$(cd / && GOTOOLCHAIN=local go env GOMODCACHE 2>/dev/null || true)
  [ -d "$gomod" ] && args+=(--ro-bind "$gomod" "$gomod" --setenv GOMODCACHE "$gomod")
  for e in ${pass[@]+"${pass[@]}"}; do args+=(--setenv "${e%%=*}" "${e#*=}"); done
  # Every descriptor the caller left open past stderr would reach the command; bash's own 255 is close-on-exec.
  for fd in /proc/$$/fd/*; do
    fd=${fd##*/}
    case $fd in 0|1|2|255) ;; *) eval "exec $fd>&-" 2>/dev/null || true;; esac
  done
  # Pipes stand in for the caller's stdout and stderr, which /proc/self/fd would let a test reopen,
  # read and rewrite where they are files. No exec: the trap runs once bwrap returns, status kept.
  # A shared lock on the key's cache, held here while bwrap runs and closed in bwrap alone, so
  # sweep_low_disk in another run never removes a cache in use and bwrap's parent stays this shell.
  # u+rwx first: a test that took its own cache's modes away would leave it unopenable.
  chmod u+rwx "$state/gocache/$key"
  exec {held}< "$state/gocache/$key"
  flock -s "$held"
  bwrap "${args[@]}" --seccomp 9 --chdir "$cwd" \
    --setenv PATH "$path" --setenv HOME /tmp/home --setenv TMPDIR /tmp --setenv GNOHOME /tmp/home/gno \
    --setenv GOCACHE "$state/gocache/$key" --setenv GOPROXY off --setenv GOTOOLCHAIN local \
    -- "$@" {held}<&- 9< "$tmp/keyring.bpf" < /dev/null > >(cat) 2> >(cat >&2) || rc=$?
  # Marked again at its end, still held: a run over an hour long leaves its cache as used now, not when it began.
  touch "$state/gocache/$key" 2>/dev/null || true
  exec {held}<&-
  wait
  return $rc
}

run_docker() {
  local ver image base args m e lock k mod=$cwd used=${XDG_CACHE_HOME:-$HOME/.cache}/sandbox-run/docker-used
  # Each sandbox-gocache-<key> volume's last use is a file named <key> here, in the user's home, where no
  # container reaches and which every workspace on the user's rootless engine shares. A volume with no
  # mark gets one now; one whose mark is three days old goes unless a container holds it, which rm refuses.
  # This run's mark is fresh before the sweep, so its own volume stays. A run that finds another sweeping
  # skips the sweep rather than wait on the engine, and a home it cannot write skips it too.
  if mkdir -p "$used" 2>/dev/null && touch "$used/$key" "$used.lock" 2>/dev/null; then
    exec {lock}> "$used.lock"
    if flock -n "$lock"; then
      while IFS= read -r k; do
        k=${k#sandbox-gocache-}
        [[ $k =~ ^[0-9a-f]{40}$ ]] && [ ! -e "$used/$k" ] && touch "$used/$k"
      done < <(docker volume ls -q --filter name=sandbox-gocache- 2>/dev/null || true)
      while IFS= read -r k; do
        [[ $k =~ ^[0-9a-f]{40}$ ]] || continue
        # Its age read again: a run that marked it since find listed it keeps it.
        [ -n "$(find "$used/$k" -maxdepth 0 -mmin +4320 2>/dev/null)" ] || continue
        if docker volume rm "sandbox-gocache-$k" >/dev/null 2>&1 || ! docker volume inspect "sandbox-gocache-$k" >/dev/null 2>&1; then
          rm -f "$used/$k"
        fi
      done < <(find "$used" -mindepth 1 -maxdepth 1 -type f -mmin +4320 -printf '%f\n')
    fi
    exec {lock}>&-
  fi
  # The module the command runs in is the one whose dependencies and Go it needs, a nested go.mod
  # included, found by walking up from it, since the agent's container may hold no Go to ask.
  while [ ! -f "$mod/go.mod" ] && [ "$mod" != "$tree" ]; do mod=$(dirname "$mod"); done
  ver=$(sed -n 's/^go[[:space:]]\+\([0-9][0-9.]*\).*/\1/p' "$mod/go.mod" 2>/dev/null | head -1 || true)
  image=golang:${ver:+$ver-}bookworm
  # The caches are volumes the engine holds, so neither the tree nor the agent's home carries them.
  base=(--rm --cap-drop ALL --security-opt no-new-privileges --pids-limit 4096
    -e GOMODCACHE=/gomod -e GOTOOLCHAIN=local -e HOME=/tmp/home --tmpfs /tmp:exec -v "$tree:$tree:ro")
  if [ -f "$mod/go.mod" ]; then
    docker run "${base[@]}" -e GOPROXY=https://proxy.golang.org -v sandbox-gomod:/gomod -w "$mod" "$image" go mod download >&2
  fi
  args=("${base[@]}" --network none -v sandbox-gomod:/gomod:ro -v "sandbox-gocache-$key:/gocache" -e GOCACHE=/gocache
    -e GOPROXY=off -e GNOHOME=/tmp/home/gno -e TMPDIR=/tmp -v "$tmp/bin:$tmp/bin:ro" -w "$cwd")
  for m in ${mounts[@]+"${mounts[@]}"}; do args+=(-v "$m:$m:ro"); done
  for m in ${rw[@]+"${rw[@]}"}; do args+=(-v "$m:$m"); done
  for e in ${pass[@]+"${pass[@]}"}; do args+=(-e "$e"); done
  # The image's own Go and system directories follow the named ones. Docker's default seccomp
  # profile already refuses the keyring calls, and the container's streams are the engine's pipes.
  docker run "${args[@]}" -e PATH="$path:/usr/local/go/bin:/go/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" \
    "$image" "$@" < /dev/null
}

case "$(backend || true)" in
  bwrap) run_bwrap "$@";;
  # The command runs as the container's root, which a rootless engine maps to its own unprivileged user.
  docker) run_docker "$@";;
  *) echo "sandbox-run: no bwrap with overlays here and no rootless Docker engine answers, so nothing runs" >&2
     exit 2;;
esac
