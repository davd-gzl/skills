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
#     [SANDBOX_GOCACHE=<dir>] ./scripts/sandbox-run.sh <tree> -- <command> [args...]
#
# SANDBOX_GOCACHE names a warm Go build cache, built in this sandbox by a build that runs none of the
# tree's code, test-check --warm's: under bwrap a tree's own cache that is missing or empty starts as
# a copy of it, so what the warm build compiled is not compiled again. Docker does not use it.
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

run_bwrap() {
  local args d m e gomod fd seed rc=0
  mkdir -p "$state/gocache"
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
  # The script removes no cache: freeing the disk is the system's job. The touch keeps a cache's mtime at
  # its last use.
  mkdir -p "$state/gocache/$key"
  touch "$state/gocache/$key"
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
  bwrap "${args[@]}" --seccomp 9 --chdir "$cwd" \
    --setenv PATH "$path" --setenv HOME /tmp/home --setenv TMPDIR /tmp --setenv GNOHOME /tmp/home/gno \
    --setenv GOCACHE "$state/gocache/$key" --setenv GOPROXY off --setenv GOTOOLCHAIN local \
    -- "$@" 9< "$tmp/keyring.bpf" < /dev/null > >(cat) 2> >(cat >&2) || rc=$?
  wait
  return $rc
}

run_docker() {
  local ver image base args m e mod=$cwd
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
