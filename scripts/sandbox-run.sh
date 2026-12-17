#!/usr/bin/env bash
#
# Run a command against an author's tree through the host's Agent OS installation.
#
#   ./scripts/sandbox-run.sh <tree> -- <command> [args...]
#   ./scripts/sandbox-run.sh --backend
#   ./scripts/sandbox-run.sh --preflight
#   ./scripts/sandbox-run.sh --supports-warm-cache
#
# Preflight runs a harmless command through the model sandbox and its nested
# author sandbox. The probe passes no credentials or review files.
# SANDBOX_RO selects read-only inputs. SANDBOX_RW and SANDBOX_SCRATCH_ROOT select
# writable scratch. SANDBOX_BIN names tool directories. SANDBOX_GOCACHE and GNOROOT
# select the pinned cache and source paths. Agent OS checks every path before launch.
#
# Exit codes: the command's status if it runs. Exit 2 if the launcher or workspace
# is unavailable or the request is refused. Help exits 0.
set -euo pipefail
usage() { sed -n '3,/^set -euo pipefail$/p' "$0" | sed '$d; s/^# \?//'; }
case "${1:-}" in
  -h|--help) usage; exit 0 ;;
  --backend|--preflight|--supports-warm-cache) ;;
  *) [ "${2:-}" = -- ] && [ -n "${3:-}" ] || { usage; exit 2; } ;;
esac
here=$(dirname "$(readlink -f "$0")")
case "$1" in
  --backend|--supports-warm-cache) ;;
  *) WORKSPACE_ROOT=$("$here/workspace-root" "$0") || {
       echo "sandbox-run: no workspace found; set WORKSPACE_ROOT or invoke from the workspace" >&2
       exit 2
     }
     export WORKSPACE_ROOT ;;
esac
if [ "$1" = --preflight ]; then
  if ! backend=$("$here/agent-os-bridge" exec --backend) || [ -z "$backend" ]; then
    echo "sandbox-run: no usable Agent OS backend in this session" >&2
    exit 2
  fi
  probe=$(mktemp -d "${TMPDIR:-/tmp}/review-sandbox-probe.XXXXXXXX") || exit 2
  trap 'rmdir -- "$probe/tree" "$probe" 2>/dev/null || true' EXIT
  mkdir "$probe/tree" || exit 2
  # The model sandbox provides the nested author runner. Probe with an empty tree and no credentials.
  if ! (cd "$probe" && WORKSPACE_ROOT="$probe" "$here/agent-os-bridge" model --tmp "$probe" \
    --env WORKSPACE_ROOT -- /opt/agent-os/bin/agent-os exec "$probe/tree" -- /usr/bin/true); then
    echo "sandbox-run: preflight failed to run /usr/bin/true through both model and author sandboxes" >&2
    exit 2
  fi
  printf ':: sandbox preflight passed (%s)\n' "$backend"
  exit 0
fi
exec "$here/agent-os-bridge" exec "$@"
