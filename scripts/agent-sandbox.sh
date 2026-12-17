#!/usr/bin/env bash
# Launch a review model through the host's Agent OS installation.
# The --empty, --tmp, --ro, --rw, --file and --env arguments are forwarded unchanged.
set -euo pipefail
here=$(dirname "$(readlink -f "$0")")
exec "$here/agent-os-bridge" model "$@"
