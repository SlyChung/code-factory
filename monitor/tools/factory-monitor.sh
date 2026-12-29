#!/usr/bin/env bash
# One command to bring the fleet monitor up: runs tools/start-collector.sh in a detached tmux session (its name is
# the factory's monitor.tmux_session, read through the collector) and prints the collector's
# `open http://localhost:PORT/login#<token>` line on this terminal.
#
# The login token is printed once by the collector, on the pane's tty. It lives only in tmux's scrollback (server
# memory). This script never writes it to a file, a redirect, the environment or a command line: it is read with
# `tmux capture-pane` into a shell variable and printed with the printf builtin. Failure output has every line
# containing "login#" removed. Arguments to this script pass through to the collector (start-collector.sh).
# Idempotent: a live session is reported ("already running") and its login line is re-read; a session whose pane is
# dead is cleared before a fresh start.
set -u

# FACTORY_MONITOR_TMUX_SOCKET (tmux -L name), FACTORY_MONITOR_WAIT_SECONDS and (via start-collector.sh)
# FACTORY_COLLECTOR_PY exist ONLY so tests can use a private tmux server, a short wait and a stub collector. Do not set
# them otherwise.
wait_s="${FACTORY_MONITOR_WAIT_SECONDS:-120}"   # the first-day faults brief (K6): opening a large history takes time

if [ ! -t 1 ]; then
    echo "factory-monitor.sh: refusing to run: stdout is not a terminal; the login token printed there would be stored (file) or passed on (pipe). Run it directly in a terminal." >&2
    exit 1
fi

# readlink -f so a symlink such as ~/bin/factory-monitor still finds start-collector.sh next to the real script.
here="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"

# The session's name, from the same settings the collector will read (the arguments pass through, so --config counts).
name="$(python3 "$here/../collector/collector.py" --print-tmux-session "$@")" && [ -n "$name" ] || {
    echo "factory-monitor.sh: cannot read monitor.tmux_session from the factory's settings" >&2; exit 1; }

tm() {
    if [ -n "${FACTORY_MONITOR_TMUX_SOCKET:-}" ]; then
        tmux -L "$FACTORY_MONITOR_TMUX_SOCKET" "$@"
    else
        tmux "$@"
    fi
}

command -v tmux >/dev/null 2>&1 || { echo "factory-monitor.sh: tmux is not installed" >&2; exit 1; }

# Pane scrollback, wrapped lines joined. Empty (status 1) when there is no such session.
pane_text() { tm capture-pane -p -J -S - -t "=$name:" 2>/dev/null; }
# Prints "0" (alive) or "1 <exit status>" (dead); status 1 and no output when there is no session.
pane_state() { tm list-panes -t "=$name:" -F '#{pane_dead} #{pane_dead_status}' 2>/dev/null | head -n 1; }
# tmux marks a pane dead a moment before it records the exit status: a dead pane with no status yet is read again, for
# up to a second, so the report says how the collector exited. When the collector dies at once, tmux may never record it
# (seen with tmux 3.4 under load); the session's own last line says it then (exit_status_in_pane)
settled_state() {
    local state tries
    state="$(pane_state)"
    for (( tries = 0; tries < 10; tries++ )); do
        case "$state" in 1|"1 ") sleep 0.1; state="$(pane_state)" ;; *) break ;; esac
    done
    printf '%s\n' "$state"
}
login_line() { printf '%s\n' "$1" | grep -m1 '^open http://' || true; }
exit_status_in_pane() {
    local found
    found="$(pane_text | sed -n 's/^\[collector exit status \([0-9][0-9]*\)\]$/\1/p' | tail -n 1)"
    printf '%s\n' "${found:-unknown}"
}

# Failure report: the pane's output with the token line removed, then the session is killed (so the next run
# starts clean).
fail() {
    echo "factory-monitor.sh: $1" >&2
    local text
    text="$(pane_text)"
    echo "--- collector output (login line removed) ---" >&2
    # blank lines (tmux pads the pane to its height) are dropped along with the token line
    printf '%s\n' "$text" | grep -v 'login#' | grep -v '^[[:space:]]*$' >&2 || true
    echo "--- end ---" >&2
    tm kill-session -t "=$name" 2>/dev/null
    echo "factory-monitor.sh: tmux session $name killed" >&2
    exit 1
}

# v16.4: with monitor.public_host set, the one command the owner runs once to reach the monitor from his tailnet,
# printed after the login line and never run (tailscale is the owner's, and system-wide).
serve_line() {
    local serve host port pport
    serve="$(python3 "$here/../collector/collector.py" --print-serve "$@" 2>/dev/null)" || return 0
    # v17.11 (K5): unset, one line says where the phone route is explained
    [ -n "$serve" ] || { echo "On a phone: Health, Devices."; return 0; }
    # V20 addendum (package 20, K1): the public host, the collector's port and monitor.public_port
    read -r host port pport <<< "$serve"
    # K2: on any port but 443 the address and the command carry it; on 443 they read as before
    local at="$host"
    [ "${pport:-443}" = 443 ] || at="$host:$pport"
    printf '%s\n' "On your phone: https://$at (through Tailscale Serve). Run this once, yourself:" \
        "  tailscale serve --bg --https=${pport:-443} http://127.0.0.1:$port" \
        "HTTPS and MagicDNS must be on in your tailnet's admin page, and the phone needs the Tailscale app signed in" \
        "to the same tailnet. Then on Health, Add a device, and enter the code on the phone."
}

# Wait up to wait_s seconds for the login line. Capture first, then check the pane is alive, so a collector that
# printed the line and then died is a failure. The first-day faults brief (K6): a collector alive and silent is waited
# for (it may be opening its history), and after two seconds the script says so, once.
wait_for_login() {
    local ticks=$(( wait_s * 10 )) i text state line said=0
    for (( i = 0; i <= ticks; i++ )); do
        if [ "$said" -eq 0 ] && [ "$i" -eq 20 ]; then
            echo "factory-monitor: waiting for the collector's login line (it may be opening its history; up to ${wait_s}s)"
            said=1
        fi
        text="$(pane_text)"
        state="$(settled_state)"
        case "$state" in
            0*) ;;
            "") fail "the tmux session $name is gone (the collector exited)" ;;
            1|"1 ") fail "the collector exited (status $(exit_status_in_pane)) before printing its login line" ;;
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
            echo "factory-monitor: already running (tmux session $name)"
            wait_for_login
            serve_line "$@"
            exit 0
            ;;
        *)
            echo "factory-monitor.sh: session $name exists but its collector is dead; clearing it" >&2
            tm kill-session -t "=$name" 2>/dev/null
            ;;
    esac
fi

# remain-on-exit is set in the same tmux command queue as the new session, so a collector that dies at once leaves
# its output to report instead of taking the session with it.
env_args=()
if [ -n "${FACTORY_COLLECTOR_PY:-}" ]; then env_args=(-e "FACTORY_COLLECTOR_PY=$FACTORY_COLLECTOR_PY"); fi
if [ -n "${FACTORY_TOML:-}" ]; then env_args+=(-e "FACTORY_TOML=$FACTORY_TOML"); fi
# the collector's exit status is printed as the pane's last line too, for when tmux does not record it
# v2.0.0 (part 6, K1): asked for up to three times, as factory-up asks for an agent's: the tmux server ends with its last
# session (the dead one cleared above), and a start that meets it ending is told "server exited unexpectedly".
for try in 1 2 3; do
    tm new-session -d -s "$name" -x 200 -y 50 "${env_args[@]}" \
        bash -c '"$0" "$@"; s=$?; printf "[collector exit status %s]\n" "$s"; exit "$s"' "$here/start-collector.sh" "$@" \; \
        set-option -w -t "=$name:" remain-on-exit on && break
    if [ "$try" = 3 ] || tm has-session -t "=$name" 2>/dev/null; then
        echo "factory-monitor.sh: could not start tmux session $name" >&2
        exit 1
    fi
    sleep 0.5
done

echo "factory-monitor: started (tmux session $name)"
wait_for_login
serve_line "$@"
