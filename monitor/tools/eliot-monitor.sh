#!/usr/bin/env bash
# One command to bring the fleet monitor up: runs tools/start-collector.sh in a detached tmux session named
# "eliot-monitor" and prints the collector's `open http://localhost:PORT/login#<token>` line on this terminal.
#
# The login token is printed once by the collector, on the pane's tty. It lives only in tmux's scrollback (server
# memory). This script never writes it to a file, a redirect, the environment or a command line: it is read with
# `tmux capture-pane` into a shell variable and printed with the printf builtin. Failure output has every line
# containing "login#" removed. Arguments to this script pass through to the collector (start-collector.sh).
# Idempotent: a live session is reported ("already running") and its login line is re-read; a session whose pane is
# dead is cleared before a fresh start.
set -u

# ELIOT_MONITOR_TMUX_SOCKET (tmux -L name), ELIOT_MONITOR_WAIT_SECONDS and (via start-collector.sh) ELIOT_COLLECTOR_PY
# exist ONLY so tests can use a private tmux server, a short wait and a stub collector. Do not set them otherwise.
name="eliot-monitor"
wait_s="${ELIOT_MONITOR_WAIT_SECONDS:-8}"

if [ ! -t 1 ]; then
    echo "eliot-monitor.sh: refusing to run: stdout is not a terminal; the login token printed there would be stored (file) or passed on (pipe). Run it directly in a terminal." >&2
    exit 1
fi

# readlink -f so a symlink such as ~/bin/eliot-monitor still finds start-collector.sh next to the real script.
here="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"

tm() {
    if [ -n "${ELIOT_MONITOR_TMUX_SOCKET:-}" ]; then
        tmux -L "$ELIOT_MONITOR_TMUX_SOCKET" "$@"
    else
        tmux "$@"
    fi
}

command -v tmux >/dev/null 2>&1 || { echo "eliot-monitor.sh: tmux is not installed" >&2; exit 1; }

# Pane scrollback, wrapped lines joined. Empty (status 1) when there is no such session.
pane_text() { tm capture-pane -p -J -S - -t "=$name:" 2>/dev/null; }
# Prints "0" (alive) or "1 <exit status>" (dead); status 1 and no output when there is no session.
pane_state() { tm list-panes -t "=$name:" -F '#{pane_dead} #{pane_dead_status}' 2>/dev/null | head -n 1; }
login_line() { printf '%s\n' "$1" | grep -m1 '^open http://' || true; }

# Failure report: the pane's output with the token line removed, then the session is killed (so the next run
# starts clean).
fail() {
    echo "eliot-monitor.sh: $1" >&2
    local text
    text="$(pane_text)"
    echo "--- collector output (login line removed) ---" >&2
    # blank lines (tmux pads the pane to its height) are dropped along with the token line
    printf '%s\n' "$text" | grep -v 'login#' | grep -v '^[[:space:]]*$' >&2 || true
    echo "--- end ---" >&2
    tm kill-session -t "=$name" 2>/dev/null
    echo "eliot-monitor.sh: tmux session $name killed" >&2
    exit 1
}

# Wait up to wait_s seconds for the login line. Capture first, then check the pane is alive, so a collector that
# printed the line and then died is a failure.
wait_for_login() {
    local ticks=$(( wait_s * 10 )) i text state line
    for (( i = 0; i <= ticks; i++ )); do
        text="$(pane_text)"
        state="$(pane_state)"
        case "$state" in
            0*) ;;
            "") fail "the tmux session $name is gone (the collector exited)" ;;
            *) fail "the collector exited (status ${state#* }) before printing its login line" ;;
        esac
        line="$(login_line "$text")"
        if [ -n "$line" ]; then
            printf '%s\n' "$line"
            return 0
        fi
        sleep 0.1
    done
    fail "no login line within ${wait_s}s"
}

if tm has-session -t "=$name" 2>/dev/null; then
    case "$(pane_state)" in
        0*)
            echo "eliot-monitor: already running (tmux session $name)"
            wait_for_login
            exit 0
            ;;
        *)
            echo "eliot-monitor.sh: session $name exists but its collector is dead; clearing it" >&2
            tm kill-session -t "=$name" 2>/dev/null
            ;;
    esac
fi

# remain-on-exit is set in the same tmux command queue as the new session, so a collector that dies at once leaves
# its output to report instead of taking the session with it.
env_args=()
if [ -n "${ELIOT_COLLECTOR_PY:-}" ]; then env_args=(-e "ELIOT_COLLECTOR_PY=$ELIOT_COLLECTOR_PY"); fi
tm new-session -d -s "$name" -x 200 -y 50 "${env_args[@]}" "$here/start-collector.sh" "$@" \; \
    set-option -w -t "=$name:" remain-on-exit on || { echo "eliot-monitor.sh: could not start tmux session $name" >&2; exit 1; }

echo "eliot-monitor: started (tmux session $name)"
wait_for_login
