#!/usr/bin/env bash
#
# eliot-agents.sh — fleet runner for ELIOT
#
# Naming standard (the owner, 2026-10-05):
#   repo dir = tmux session = `claude -n <name>` = correspondence/<name>/ = column 1 of agents.conf
#   conda env = eliot_<name>
#
# Python 3.10 is a fleet CONSTRAINT, not a default. Reason on record in the vault:
# local LLM tooling must stay viable for the AI capability on the roadmap. Do not
# bump PY_VERSION here to work around a package; a repo that cannot run on 3.10 is
# a finding to resolve, not a reason to move the target.
#
# Commands: up | down | restart | status | envs | attach
#
set -uo pipefail

ELIOT_ROOT="${ELIOT_ROOT:-$HOME/Projects/ELIOT}"
CONF="${CONF:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/agents.conf}"
STAGGER="${STAGGER:-2}"
STOP_TIMEOUT="${STOP_TIMEOUT:-15}"
ENV_PREFIX="${ENV_PREFIX:-eliot_}"
PY_VERSION="${PY_VERSION:-3.10}"
CREATE_ENVS="${CREATE_ENVS:-1}"
LOGDIR="${LOGDIR:-${TMPDIR:-/tmp}/eliot-env-logs}"

# Marker written inside an env only after it is FULLY built (create + requirements).
# Its absence means "exists but incomplete" and is treated as an error, not as ready.
STAMP=".eliot-env-complete"

die()  { printf '!! %s\n' "$*" >&2; exit 1; }
warn() { printf '!! %s\n' "$*" >&2; }

# ---------------------------------------------------------------- roster

# Emits: name<TAB>dir<TAB>envspec   (comments and blank lines stripped,
# $ELIOT_ROOT expanded literally — no eval, so a conf line cannot run code)
roster() {
  [ -f "$CONF" ] || die "roster not found: $CONF"
  local name dir spec
  while read -r name dir spec _; do
    [ -n "${name:-}" ] || continue
    case "$name" in \#*) continue ;; esac
    dir="${dir//\$ELIOT_ROOT/$ELIOT_ROOT}"
    dir="${dir//\$\{ELIOT_ROOT\}/$ELIOT_ROOT}"
    printf '%s\t%s\t%s\n' "$name" "$dir" "${spec:-auto}"
  done < <(sed -e 's/#.*//' "$CONF")
}

# Filter the roster to the names given on the command line (all of it if none).
selected() {
  if [ "$#" -eq 0 ]; then roster; return; fi
  local want="$*" name dir spec hit=0
  while IFS=$'\t' read -r name dir spec; do
    for w in $want; do
      if [ "$w" = "$name" ]; then printf '%s\t%s\t%s\n' "$name" "$dir" "$spec"; hit=1; fi
    done
  done < <(roster)
  [ "$hit" -eq 1 ] || die "no agent in $CONF matches: $want"
}

env_for() {
  local name="$1" spec="$2"
  case "$spec" in
    ""|auto) printf '%s%s' "$ENV_PREFIX" "$name" ;;
    -)       printf '' ;;
    *)       printf '%s' "$spec" ;;
  esac
}

# ---------------------------------------------------------------- conda

conda_sh() {
  local base
  base="$(conda info --base 2>/dev/null)" || return 1
  [ -f "$base/etc/profile.d/conda.sh" ] || return 1
  printf '%s' "$base/etc/profile.d/conda.sh"
}

env_prefix_path() {
  conda run -n "$1" printenv CONDA_PREFIX 2>/dev/null
}

env_exists() {
  conda env list 2>/dev/null | awk '{print $1}' | grep -qx -- "$1"
}

env_complete() {
  local p; p="$(env_prefix_path "$1")" || return 1
  [ -n "$p" ] && [ -f "$p/$STAMP" ]
}

# Build an env from the repo's declarations. Returns non-zero on ANY failure,
# and leaves no completion marker, so a half-built env is never mistaken for ready.
build_env() {
  local env="$1" dir="$2" log="$LOGDIR/$env.log"
  mkdir -p "$LOGDIR"
  : > "$log"

  {
    echo "=== $(date -Is)  build $env  from $dir"
    if   [ -f "$dir/environment.yml"  ]; then
      echo "--- conda env create -f environment.yml"
      conda env create -n "$env" -f "$dir/environment.yml"
    elif [ -f "$dir/environment.yaml" ]; then
      echo "--- conda env create -f environment.yaml"
      conda env create -n "$env" -f "$dir/environment.yaml"
    else
      echo "--- conda create python=$PY_VERSION"
      conda create -y -n "$env" "python=$PY_VERSION"
    fi
  } >>"$log" 2>&1 || { warn "$env: environment creation failed — see $log"; return 1; }

  if [ -f "$dir/requirements.txt" ]; then
    {
      echo "--- pip install -r requirements.txt"
      conda run -n "$env" python -m pip install -r "$dir/requirements.txt"
    } >>"$log" 2>&1 || { warn "$env: requirements install failed — see $log"; return 1; }
  else
    echo "--- no requirements.txt in $dir" >>"$log"
  fi

  local p; p="$(env_prefix_path "$env")"
  [ -n "$p" ] || { warn "$env: built but prefix not resolvable — see $log"; return 1; }
  printf 'built %s from %s\n' "$(date -Is)" "$dir" > "$p/$STAMP"
  echo "=== complete" >>"$log"
  return 0
}

# Ready an env for use. Distinguishes three states rather than two:
#   complete  -> ok
#   missing   -> build it (if CREATE_ENVS)
#   exists but incomplete -> ERROR. Never silently accepted.
ensure_env() {
  local env="$1" dir="$2"
  [ -n "$env" ] || return 0

  if env_exists "$env"; then
    if env_complete "$env"; then return 0; fi
    warn "$env: exists but is INCOMPLETE (no $STAMP). Its last build failed partway."
    warn "$env: fix with  $(basename "$0") envs --repair $(basename "$dir")   — refusing to start on it."
    return 1
  fi

  if [ "$CREATE_ENVS" != "1" ]; then
    warn "$env: missing and CREATE_ENVS=0"
    return 1
  fi
  printf '   creating env %s\n' "$env"
  build_env "$env" "$dir"
}

# ---------------------------------------------------------------- tmux

# Targets, deliberately without tmux's `=` exact-match prefix: it is rejected on PANE targets by the
# tmux on this server (`send-keys -t =vault` -> "can't find pane"), and silently differs by version.
# Instead: exact matching is done here, by comparing against the session list, and pane targets use the
# `<session>:` form (that session's current window), which every tmux accepts. A bare session name is
# safe for session targets because tmux resolves an exact name before trying it as a prefix.
tmux_sessions() { tmux list-sessions -F '#{session_name}' 2>/dev/null; }
session_up()    { tmux_sessions | grep -qxF -- "$1"; }
pane_cmd()      { tmux display-message -p -t "$1:" '#{pane_current_command}' 2>/dev/null; }

is_shell() {
  case "$1" in bash|sh|zsh|fish|dash|-bash|login) return 0 ;; *) return 1 ;; esac
}

start_one() {
  local name="$1" dir="$2" env="$3"

  # Fail loudly on a missing directory. The old eliot-up.sh did this and it was
  # the right behaviour: a roster pointing at a path that does not exist means
  # the rename has not happened yet, and silently skipping hides that.
  [ -d "$dir" ] || { warn "$name: directory does not exist: $dir"; return 1; }

  if session_up "$name"; then printf '=  %s already up\n' "$name"; return 0; fi
  ensure_env "$env" "$dir" || { warn "$name: not started"; return 1; }

  local cmd; cmd="cd $(printf '%q' "$dir")"
  if [ -n "$env" ]; then
    local csh; csh="$(conda_sh)" || { warn "$name: conda not found"; return 1; }
    cmd="$cmd && source $(printf '%q' "$csh") && conda activate $(printf '%q' "$env")"
  fi
  # Variables that must reach the agent are injected into the command string, not exported here.
  # `tmux new-session` hands a new shell the tmux SERVER's environment, not this script's, and the
  # server keeps whatever it was started with. With a server already running -- which it is, as soon
  # as one agent or the monitor is up -- an `export` in eliot-up.sh never crosses. Putting it in the
  # command the shell actually runs is the only form that works without killing the tmux server.
  for v in CLAUDE_CODE_PLUGIN_DIRS; do
    if [ -n "${!v:-}" ]; then
      cmd="$cmd && export $v=$(printf '%q' "${!v}")"
    fi
  done
  cmd="$cmd && export ELIOT_AGENT=$(printf '%q' "$name")"
  cmd="$cmd && claude -n $(printf '%q' "$name") ${CLAUDE_ARGS:-}"

  tmux new-session -d -s "$name" -c "$dir" || { warn "$name: tmux new-session failed"; return 1; }
  # send-keys rather than passing the command to new-session, deliberately: the
  # shell outlives claude, so an exit shows as shell(!) in status instead of the
  # session vanishing and looking like it was never started.
  tmux send-keys -t "$name:" "$cmd" C-m
  printf '>  %s up%s\n' "$name" "${env:+  (env $env)}"
}

# Stop one agent. Reports CLEAN and KILLED distinctly — the old version printed
# the same line either way, so a hard kill was invisible.
# Exit: 0 clean, 2 killed, 1 error.
stop_one() {
  local name="$1"
  session_up "$name" || { printf '=  %s already down\n' "$name"; return 0; }

  tmux send-keys -t "$name:" Escape 2>/dev/null
  sleep 0.3
  tmux send-keys -t "$name:" "/exit" C-m 2>/dev/null

  local i=0
  while [ "$i" -lt "$STOP_TIMEOUT" ]; do
    session_up "$name" || { printf 'x  %s stopped (clean)\n' "$name"; return 0; }
    if is_shell "$(pane_cmd "$name")"; then
      tmux kill-session -t "$name" 2>/dev/null
      printf 'x  %s stopped (clean)\n' "$name"
      return 0
    fi
    sleep 1; i=$((i+1))
  done

  tmux kill-session -t "$name" 2>/dev/null
  printf 'X  %s KILLED after %ss — did not exit on /exit\n' "$name" "$STOP_TIMEOUT"
  printf '   a kill can leave a working tree mid-write; check `git status` in its repo\n'
  return 2
}

# ---------------------------------------------------------------- commands

cmd_up() {
  local cont=0
  if [ "${1:-}" = "-c" ]; then cont=1; shift; fi
  [ "$cont" -eq 1 ] && export CLAUDE_ARGS="${CLAUDE_ARGS:-} -c"

  local name dir spec env rc=0 first=1
  while IFS=$'\t' read -r name dir spec; do
    env="$(env_for "$name" "$spec")"
    [ "$first" -eq 1 ] || sleep "$STAGGER"
    first=0
    start_one "$name" "$dir" "$env" || rc=1
  done < <(selected "$@")
  return "$rc"
}

cmd_down() {
  local name dir spec rc=0 r
  while IFS=$'\t' read -r name dir spec; do
    stop_one "$name"; r=$?
    [ "$r" -eq 0 ] || rc="$r"
  done < <(selected "$@")
  [ "$rc" -eq 2 ] && warn "one or more agents were killed rather than exiting cleanly"
  return "$rc"
}

cmd_restart() {
  [ "$#" -gt 0 ] || die "restart needs agent names (use after a _roots/ page changes)"
  cmd_down "$@"; sleep 1; cmd_up "$@"
}

cmd_status() {
  local name dir spec env st
  printf '%-14s %-10s %-22s %s\n' AGENT STATE ENV DIR
  while IFS=$'\t' read -r name dir spec; do
    env="$(env_for "$name" "$spec")"
    if ! session_up "$name"; then st="down"
    elif is_shell "$(pane_cmd "$name")"; then st="shell(!)"
    else st="up"; fi
    printf '%-14s %-10s %-22s %s%s\n' \
      "$name" "$st" "${env:--}" "$dir" "$([ -d "$dir" ] || printf '  <MISSING>')"
  done < <(selected "$@")
}

cmd_envs() {
  local create=0 repair=0
  case "${1:-}" in
    --create) create=1; shift ;;
    --repair) repair=1; shift ;;
  esac

  local name dir spec env state rc=0
  printf '%-14s %-22s %s\n' AGENT ENV STATE
  while IFS=$'\t' read -r name dir spec; do
    env="$(env_for "$name" "$spec")"
    if   [ -z "$env" ];              then state="n/a (no env)"
    elif env_complete "$env";        then state="complete"
    elif env_exists   "$env";        then state="INCOMPLETE"
    else                                  state="missing"; fi
    printf '%-14s %-22s %s\n' "$name" "${env:--}" "$state"

    if [ -n "$env" ]; then
      if [ "$repair" -eq 1 ] && [ "$state" = "INCOMPLETE" ]; then
        printf '   removing and rebuilding %s\n' "$env"
        conda env remove -y -n "$env" >>"$LOGDIR/$env.log" 2>&1
        build_env "$env" "$dir" || rc=1
      elif [ "$create" -eq 1 ] && [ "$state" = "missing" ]; then
        build_env "$env" "$dir" || rc=1
      fi
    fi
  done < <(selected "$@")
  return "$rc"
}

cmd_attach() {
  [ "$#" -eq 1 ] || die "attach needs exactly one agent name"
  session_up "$1" || die "$1 is not up"
  tmux attach -t "$1"
}

usage() {
  cat <<EOF
usage: $(basename "$0") <command> [args]

  up [-c] [names...]      start agents (skips ones already up; -c continues last conversation)
  down [names...]         /exit then close the session; reports clean vs KILLED
  restart <names...>      use after a _roots/ page changes
  status [names...]       up / down / shell(!) per agent, and flags missing directories
  envs [--create|--repair] [names...]
                          expected env vs actual: complete / INCOMPLETE / missing
  attach <name>

roster: $CONF
root:   $ELIOT_ROOT
python: $PY_VERSION (fleet constraint — see header)
logs:   $LOGDIR
EOF
}

main() {
  command -v tmux  >/dev/null || die "tmux not found"
  command -v conda >/dev/null || warn "conda not found — only no-env agents can start"
  local c="${1:-}"; [ "$#" -gt 0 ] && shift
  case "$c" in
    up)      cmd_up      "$@" ;;
    down)    cmd_down    "$@" ;;
    restart) cmd_restart "$@" ;;
    status)  cmd_status  "$@" ;;
    envs)    cmd_envs    "$@" ;;
    attach)  cmd_attach  "$@" ;;
    ""|-h|--help|help) usage ;;
    *) usage; die "unknown command: $c" ;;
  esac
}

main "$@"
