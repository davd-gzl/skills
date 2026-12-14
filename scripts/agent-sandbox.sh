#!/usr/bin/env bash
#
# Runs a model's CLI, any of them, so whatever it is told to run finds no credential to publish with
# and keeps nothing but what it writes where the caller reads results: inside, a network of its own
# that reaches the internet and nothing listening on this machine; the directories named with --tmp,
# writable, every write gone when the command ends; the directories named with --rw, read-write,
# mounted over those; read-only, /usr, /etc, the Go module cache and each path named with --ro; a
# fresh home under /tmp holding only the files named with --file; of the caller's environment, only
# TERM, LANG and the variables named with --env. No SSH agent, no GitHub token, no git or gh config,
# no keyring, no /run, so git and gh find no credential to push, open a pull request or post with.
# The model's own key or login file is what --env or --file carries in, a file read-write, so a
# login the CLI refreshes reaches the caller's copy. A git worktree added in a
# --rw directory keeps its files but not its metadata, which sits in the repository's own directory,
# so git no longer knows it once the command ends: the command removes what it adds.
#
#   ./scripts/agent-sandbox.sh [--empty <dir>]... [--tmp <dir>]... [--rw <dir>]... [--ro <path>]...
#        [--file <src>:<path in home>]... [--env <NAME>]... -- <command> [args...]
#
# --empty shows a directory as an empty one whose writes vanish, so only the paths named after it
# under it are seen: an allow list over a tree that holds more than the command may read.
#
# The command runs in the current directory, which a --tmp, --rw or --ro path must hold. PATH keeps
# every entry of the caller's outside the home, /run and /tmp, so a command under the home is named
# by path.
set -euo pipefail

usage() { sed -n '3,24p' "$0" | sed 's/^# \?//'; exit 2; }
die() { echo "agent-sandbox: $*" >&2; exit 2; }
for c in bwrap pasta; do command -v "$c" >/dev/null || die "no $c here, so nothing runs"; done

# The command's whole environment, handed to bwrap through env -i rather than --setenv, since bwrap
# runs as the sandbox's pid 1 and /proc/1/environ shows its own. GIT_TERMINAL_PROMPT=0: git fails
# at once rather than prompting for a username it has no credential for, which a CLI giving its
# commands a terminal would leave waiting until the stage times out.
envs=(HOME=/tmp/home TMPDIR=/tmp GIT_TERMINAL_PROMPT=0)
# DNS goes to the address pasta forwards to this machine's own resolvers, a router's or a local
# stub's included, which the routes below would otherwise leave unreachable; fd 8 carries it.
# /proc/keys still lists the caller's keys by name and size, since a path covered under /proc stops
# a nested bwrap from mounting its own, and the filter below refuses the keyring calls themselves.
dns=198.51.100.53
args=(--die-with-parent --new-session
  --ro-bind /usr /usr --ro-bind /etc /etc --ro-bind-data 8 /etc/resolv.conf
  --proc /proc --dev /dev --tmpfs /tmp --dir /tmp/home)
# /bin, /lib and their siblings are links into /usr on a merged-usr system and real directories elsewhere.
for d in /bin /sbin /lib /lib64; do
  if [ -L "$d" ]; then args+=(--symlink "$(readlink "$d")" "$d")
  elif [ -d "$d" ]; then args+=(--ro-bind "$d" "$d"); fi
done
gomod=$(cd / && GOTOOLCHAIN=local go env GOMODCACHE 2>/dev/null || true)
if [ -d "$gomod" ]; then args+=(--ro-bind "$gomod" "$gomod"); envs+=("GOMODCACHE=$gomod"); fi
for v in TERM LANG; do
  if [ -n "${!v:-}" ]; then envs+=("$v=${!v}"); fi
done

# Empties first, then overlays, so an overlay or a --rw or --ro directory inside one is mounted over
# it rather than under it, whatever order the caller named them in.
empties=() overlays=() binds=()
while [ $# -gt 0 ] && [ "$1" != -- ]; do
  [ $# -ge 2 ] || die "$1 takes a value"
  case $1 in
    --empty|--tmp|--rw|--ro) [[ $2 = /* && -e $2 ]] || die "$1 $2: no such absolute path";;&
    --empty) empties+=(--tmpfs "$2");;
    --tmp) overlays+=(--overlay-src "$2" --tmp-overlay "$2");;
    --rw) binds+=(--bind "$2" "$2");;
    --ro) binds+=(--ro-bind "$2" "$2");;
    --file) [ -f "${2%:*}" ] || die "--file $2: no such file"; binds+=(--bind "${2%:*}" "/tmp/home/${2##*:}");;
    --env) [[ $2 =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || die "--env $2: not a variable name"
      if [ -n "${!2:-}" ]; then envs+=("$2=${!2}"); fi;;
    *) usage;;
  esac
  shift 2
done
[ $# -ge 2 ] || usage
shift

path=()
IFS=: read -ra entries <<< "$PATH"
for p in "${entries[@]}"; do
  case $p/ in "$HOME"/*|/run/*|/tmp/*) ;; *) path+=("$p");; esac
done

# Run as root of pasta's namespace, before bwrap. pasta relays the namespace's traffic through this
# machine's sockets, so an address of this machine, of its containers, the LAN or the VPN would reach
# whatever listens there: this machine's own addresses, the private ranges and multicast become
# unreachable, and a gateway is reached without the route to its subnet. The seccomp filter goes in on fd 9,
# its file gone once open, and the resolver line on fd 8.
netns='set -e
exec 9< "$1" 8< <(echo "nameserver $2"); rm -f "$1"
dev= gw=
read -ra route < <(ip -4 route show default) || true
for i in "${!route[@]}"; do
  case ${route[i]} in dev) dev=${route[i + 1]};; via) gw=${route[i + 1]};; esac
done
[ -n "$dev" ] || { echo "agent-sandbox: no IPv4 default route to reach the model through" >&2; exit 2; }
if [ -n "$gw" ]; then ip -4 route replace default via "$gw" dev "$dev" onlink; fi
ip -4 route show scope link | while read -r net _; do ip -4 route del "$net" dev "$dev"; done
ip -6 route show proto kernel | grep -v ^fe80 | while read -r net _ d _; do ip -6 route del "$net" dev "$d"; done
for n in 10.0.0.0/8 172.16.0.0/12 192.168.0.0/16 100.64.0.0/10 169.254.0.0/16 224.0.0.0/4 fc00::/7 ff00::/8 $3; do
  ip route replace unreachable "$n"
done
shift 3
ns=(--unshare-all --share-net)
# A single mapping from root to an unprivileged UID proves Pasta made the user namespace.
# Since Linux 5.12, mapping its root again requires CAP_SETFCAP, which Pasta drops.
# Reuse that user namespace, keep the other namespace boundaries, and drop all
# capabilities before the command can reach the network namespace it shares with Pasta.
if awk "NR == 1 { ok = (\$1 == 0 && \$2 > 0 && \$3 == 1) } END { exit !(ok && NR == 1) }" /proc/self/uid_map; then
  ns=(--unshare-ipc --unshare-pid --unshare-uts --unshare-cgroup-try --cap-drop ALL)
fi
exec bwrap "${ns[@]}" --seccomp 9 "$@"'
filter=$(mktemp)
# For a failure before the exec; past it, the netns script removes the file.
trap 'rm -f "$filter"' EXIT
"$(dirname "$(readlink -f "$0")")/keyring-filter.py" > "$filter"
mine=$(ip -o addr show scope global | awk '{sub(/\/.*/, "", $4); print $4}' | sort -u | tr '\n' ' ')
# -T and -U none: pasta forwards nothing to this machine's loopback, and --no-map-gw keeps the
# gateway address from standing for it.
exec env -i "${envs[@]}" PATH="$(IFS=:; echo "${path[*]}")" \
  pasta --config-net --quiet --no-map-gw -t none -u none -T none -U none --dns-forward "$dns" -- \
  bash --norc --noprofile -c "$netns" agent-sandbox "$filter" "$dns" "$mine" \
  "${args[@]}" "${empties[@]}" "${overlays[@]}" "${binds[@]}" --chdir "$PWD" -- "$@"
