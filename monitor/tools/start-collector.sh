#!/usr/bin/env bash
# Start the collector only when stdout is a terminal. The collector prints its login token once to stdout, so a
# redirect to a file or a pipe would store it. No attempt is made to tell logged from unlogged output.
# Sets no flags of its own; arguments pass through unchanged.
set -eu

if [ ! -t 1 ]; then
    echo "start-collector.sh: refusing to start: stdout is not a terminal; the login token printed there would be stored (file) or passed on (pipe). Run it directly in a terminal." >&2
    exit 1
fi

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# FACTORY_COLLECTOR_PY exists ONLY so tests can substitute a stub collector. Do not set it otherwise.
collector="${FACTORY_COLLECTOR_PY:-$here/../collector/collector.py}"
exec python3 "$collector" "$@"
