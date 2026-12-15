#!/usr/bin/env bash
#
# Run a command against an author's tree through the host's Agent OS installation.
#
#   ./scripts/sandbox-run.sh <tree> -- <command> [args...]
#   ./scripts/sandbox-run.sh --backend
#   ./scripts/sandbox-run.sh --supports-warm-cache
#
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
  --backend|--supports-warm-cache) ;;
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
exec "$here/agent-os-bridge" exec "$@"
