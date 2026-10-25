#!/usr/bin/env bash
#
# eliot-up.sh — thin wrapper. Everything lives in eliot-agents.sh and agents.conf.
#
#   eliot-up.sh                 -> eliot-agents.sh up
#   eliot-up.sh status          -> eliot-agents.sh status
#   eliot-up.sh down trunk      -> eliot-agents.sh down trunk
#
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# ---------------------------------------------------------------- the monitor's state mod
#
# THE OFF SWITCH. Comment this line out and restart the fleet: the mod is gone from every agent.
# Outside the Fence, entry B: the mod runs inside every session and sends names, state, timing,
# tool name, task title, counts, tokens and context %. Never content.
#
# It must be set HERE, in the launcher's own environment: eliot-agents.sh reads it and injects it
# into each agent's command string. An export cannot reach a tmux session any other way once the
# tmux server is already running -- the server hands new shells ITS environment, not this script's.
#
export CLAUDE_CODE_PLUGIN_DIRS="$HOME/Projects/ELIOT/monitor/mod"

if [ "$#" -eq 0 ]; then
  exec "$HERE/eliot-agents.sh" up
fi
exec "$HERE/eliot-agents.sh" "$@"
