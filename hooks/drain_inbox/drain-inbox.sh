#!/usr/bin/env bash
# drain-inbox.sh — the factory's Stop hook.
#
# Keeps an agent working while it has unread correspondence, so nobody has to
# tell it to check its mail.
#
# Each agent's settings call it with the agent's stem:
#
#   "command": "<kit>/hooks/drain_inbox/drain-inbox.sh --python <ops.system_python> --config <factory.toml> <stem>"
#
# The stem is passed explicitly rather than inferred from cwd, because an
# agent's directory need not be named after it.
#
# Its settings come from factory.toml (drain_settings.py): the --config file,
# else FACTORY_TOML, else the one beside the kit. --config is exported as
# FACTORY_TOML for the helpers, so nothing depends on Claude Code passing the
# settings' env to hooks.
#
# Contract with Claude Code:
#   exit 0  -> allow the agent to end its turn
#   exit 2  -> block the stop; stderr becomes the agent's next instructions
#   other   -> non-blocking error; the stop proceeds
#
# THIS SCRIPT NEVER WRITES TO correspondence/.
# Moving a message to handled/ is the recipient agent's act and the only signal
# that anything happened. A hook that filed mail would erase the queue it exists
# to protect.

set -uo pipefail

# v20.6: --python names the factory's own interpreter (ops.system_python, 3.11+), which runs every helper below. The
# session's activated environment may put a Python 3.10 first on PATH, which cannot read factory.toml (tomllib): the
# helpers then failed and the mail was never checked. Given none, or one that cannot import tomllib (settings written
# before v20.6), the first of $FACTORY_PYTHON, python3, /usr/bin/python3, python3.13, python3.12, python3.11 that can.
PY=""
while :; do
  case "${1:-}" in
    --python) PY="${2:-}"; shift 2 2>/dev/null || shift $# ;;
    --config) export FACTORY_TOML="${2:-}"; shift 2 2>/dev/null || shift $# ;;
    *) break ;;
  esac
done
AGENT="${1:-}"
if [ -z "$AGENT" ]; then
  echo "drain-inbox: no agent name argument; allowing stop." >&2
  exit 0
fi

# INBOX BROADCAST BROADCAST_NAME HANDLED_NAME FROZEN STATE_DIR KIT RULES_PAGE, and the numbers:
# MAX_LISTED (messages quoted per continuation), MAX_SURFACED (hard ceiling per session, against a
# runaway loop), BROADCAST_DAYS (only surface recently-touched broadcasts), HEADER_LINES, LETTER_CAP.
# Unreadable settings must not trap the agent in a turn it cannot end (it cannot fix them), so they
# are reported and the stop proceeds: exit 1, which Claude Code shows and does not block on.
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
py_ok() { [ -n "$1" ] && "$1" -c 'import tomllib' >/dev/null 2>&1; }
GIVEN_PY="$PY"
if ! py_ok "$PY"; then
  PY=""
  for c in "${FACTORY_PYTHON:-}" python3 /usr/bin/python3 python3.13 python3.12 python3.11; do
    if py_ok "$c"; then PY="$(command -v "$c")"; break; fi
  done
fi
if [ -z "$PY" ]; then
  echo "drain-inbox: no Python 3.11+ to read the factory's settings (given: ${GIVEN_PY:-none}; python3 is $(python3 --version 2>&1 || echo missing)); mail was not checked. Tell the owner: ops.system_python." >&2
  exit 1
fi
if ! SETTINGS="$("$PY" "$HERE/drain_settings.py" "$AGENT")"; then
  echo "drain-inbox: the factory's settings could not be read with $PY; mail was not checked. Tell the owner." >&2
  exit 1
fi
eval "$SETTINGS"

# The fifth review of #44 (S3): each time this hook lets a turn end (any exit but 2), it stamps
# $STATE_DIR/<agent>.turn-ended. The millwright has no monitor lane, and a quiet pane is not a turn over (a permission
# prompt or a long silent call is quiet too); the loop reads this stamp beside the pane (theloop.turn_ended).
stamp_turn_end() {
  local rc=$?
  if [ "$rc" != 2 ] && [[ "$AGENT" =~ ^[A-Za-z0-9_-]+$ ]]; then
    mkdir -p "$STATE_DIR" 2>/dev/null && touch "$STATE_DIR/${AGENT}.turn-ended" 2>/dev/null
  fi
  exit "$rc"
}
trap stamp_turn_end EXIT

payload="$(cat)"

# V20, the halt (H2): while the owner has the factory halted (bin/halt.py's record is there, readable or not: a record
# that cannot be read halts too), the hook never blocks a stop and files nothing, as for a shut gate. Nothing types
# into a session until he resumes, so the mail waits for that.
if [ -e "$HALT_RECORD" ] || [ -L "$HALT_RECORD" ]; then
  echo "Factory halted by the owner: mail held until he resumes." >&2
  exit 0
fi

# v2.0.0 (part 6, K1): while the kit starts the whole factory again (bin/restarts.py's record is there), each turn is let
# end: the session started after it reads the mail. Not once the owner's factory down has ended it (restarts.quiet).
launch="$(dirname "$(dirname "${RESTART_RECORD:-/x/x}")")/launch"
owner_down="$(cat "$launch/+all.owner" 2>/dev/null || true)"
if [ -e "${RESTART_RECORD:-}" ] && { [ -z "$owner_down" ] || [ "$owner_down" = "$(cat "$launch/+all.undone" 2>/dev/null || true)" ]; }; then
  echo "The kit is starting the factory again: mail held until it is up." >&2
  exit 0
fi

# While the weekly-usage gate is shut the write fence lets an agent write only new letters, so it cannot move mail
# to handled/. Waking it over unread mail would burn the usage the gate exists to save. So hold the mail: say so in one
# line, record nothing in the ledger (the mail surfaces once the gate opens), and never block the turn's end.
# Only GATED stands down. A missing, malformed or unreadable meter, or no meter_status.py at all, leaves the hook as it was.
# The decision is usage_gate.py's, through meter_status.py; this hook reads no meter itself. FACTORY_GATE_NOW is for tests.
GATE_STATUS="$("$PY" "$KIT/hooks/usage_gate/meter_status.py" ${FACTORY_GATE_NOW:+--now "$FACTORY_GATE_NOW"} 2>/dev/null || true)"
case "$GATE_STATUS" in
  GATED\ *)
    gate_pct="${GATE_STATUS#*used=}"
    gate_pct="${gate_pct%%%*}"
    echo "Factory stopped at ${gate_pct}%: mail held until it resumes." >&2
    exit 0
    ;;
esac

json_field() {
  if command -v jq >/dev/null 2>&1; then
    printf '%s' "$payload" | jq -r --arg k "$1" '.[$k] // empty' 2>/dev/null
  else
    printf '%s' "$payload" \
      | grep -o "\"$1\"[[:space:]]*:[[:space:]]*\"[^\"]*\"" \
      | head -1 | sed 's/.*:[[:space:]]*"//; s/"$//'
  fi
}

SESSION_ID="$(json_field session_id)"
[ -z "$SESSION_ID" ] && SESSION_ID="nosession-$$"

mkdir -p "$STATE_DIR" 2>/dev/null || exit 0
SEEN="$STATE_DIR/${AGENT}.${SESSION_ID}.seen"
touch "$SEEN" 2>/dev/null || exit 0

# Per-session ledger of what has already been surfaced.
# Keyed by session id, so:
#   - a message the agent cannot act on is surfaced once, not forever
#   - a fresh session is told about outstanding mail again, which is correct
# v19.2 (K1, K7): an agent with a picked order and nothing filed for it is told, once a session for that order, the three
# endings; the next stop is let through, so the line never answers itself. A mail or issue order whose letter is filed
# has ended (the kit closes it on its next pass), so it asks for nothing (the fifth review of #44). During an order, mail holds no session open:
# it is read at housekeeping.
if [ -n "${VAULT:-}" ]; then
  PICKED_LINE="$("$PY" "$HERE/picked_order.py" "$VAULT" "$AGENT" "${CORR:-}" "${IN_LINE:-}" "${RULES:-}" 2>/dev/null || true)"
  PICKED="${PICKED_LINE%% *}"
  if [ -n "$PICKED" ]; then
    # v2.0.0 (part 4, K3): each order it has picked waits for a place for its subagent. It was told to end its turn, and the kit tells it
    # when a place frees, so nothing is to be filed
    [ "$PICKED" = "-" ] && exit 0
    TOLD="$STATE_DIR/${AGENT}.${SESSION_ID}.endings-${PICKED}"
    if [ -e "$TOLD" ]; then
      exit 0
    fi
    touch "$TOLD" 2>/dev/null || exit 0
    case "$PICKED_LINE" in
      *" merge "*)                # the review of #46 (7): a merge order ends by the commit checked
        {
          echo "You have $PICKED picked, a merge order, and nothing recorded for it. Before you stop (method/inspection.md):"
          echo "  checked: factory board checked $PICKED ${PICKED_LINE##* }"
          echo "  stuck:   factory board stuck $PICKED --where \"<where it stopped>\" --why \"<why nothing can be named>\""
        } >&2
        exit 2 ;;
      *" phase")                  # v22.3 (K6): a phase's check ends by its own command, once its items are recorded
        {
          echo "You have $PICKED picked, a phase check. If its subagents are running in the background, file nothing: end your turn, and go on when they return."
          echo "If none is running, go on with it (method/closing-a-phase.md): factory board brief $PICKED says what comes next:"
          echo "  record: factory board check record $PICKED <item> --answer <file>, for each answer that has come back"
          echo "  end:    factory board check end $PICKED, once every item has its answer or its points are used"
        } >&2
        exit 2 ;;
    esac
    {
      if [ "${SEVERAL:-0}" = 1 ]; then      # v21.5: told by the kit to hand it over and end the turn
        echo "You have $PICKED picked. If its subagents are running it in the background, file nothing: end your turn, and file its ending when they return. The same goes for each other order you have in work."
        echo "If none of its subagents is running, dispatch it again or file one ending before you stop (method/the-loop.md):"
      else
        echo "You have $PICKED picked and nothing filed for it. Before you stop, file one ending (method/the-loop.md):"
      fi
      echo "  done:  factory board done $PICKED --commit <sha> --test <requirement>=<test> ..."
      echo "  held:  a link that holds it: ask (a question), run (a run request) or wait (on another order)"
      echo "  stuck: factory board stuck $PICKED --where \"<where it stopped>\" --why \"<why nothing can be named>\""
    } >&2
    exit 2
  fi
fi

surfaced_count="$(wc -l < "$SEEN" | tr -d ' ')"
if [ "${surfaced_count:-0}" -ge "$MAX_SURFACED" ]; then
  echo "drain-inbox: ceiling of $MAX_SURFACED items reached this session; allowing stop." >&2
  exit 0
fi

# An inbox that does not exist must be LOUD. An inbox exists before its agent, or its
# first message has nowhere to go (mail/PROTOCOL.md). Exiting 0 here meant a mis-named
# or unprovisioned agent simply never appeared to have mail — no error, no bounce,
# nothing to notice. Agents have gone unaddressable for weeks that way.
# A retired agent's mailbox is archived, not deleted. That is a THIRD state, and it
# must not look like the second: "retired" and "never provisioned" have the same
# symptom -- no directory -- and opposite correct responses. Retired: let it stop.
if [ ! -d "$INBOX" ] && [ -d "$FROZEN" ]; then
  {
    echo "drain-inbox: '$AGENT' is retired. Its mailbox is archived at:"
    echo "  $FROZEN"
    echo
    echo "Mail for it now goes to the agent that took over its work."
    echo "Nothing is owed here. End your turn."
  } >&2
  exit 0
fi

if [ ! -d "$INBOX" ]; then
  {
    echo "drain-inbox: NO INBOX at $INBOX for agent '$AGENT'."
    echo
    echo "An inbox exists before its agent (mail/PROTOCOL.md). Either the agent name"
    echo "passed to this hook is wrong, or the directory was never created."
    echo "Create '$INBOX' and '$INBOX/$HANDLED_NAME', or fix the name in the agent's settings."
  } >&2
  exit 2
fi

new_mail=()
new_bcast=()

# v17.1 (K4): the letters at the top of the inbox that are finished: about a closed task (the board says done), or a
# notice older than drain.notice_days. Listed at EVERY stop, one line each, never quoted as mail: they are safe to file,
# so repeating them costs nothing and empties the inbox. bin/mailclosed.py decides (the monitor and `factory mail sweep`
# use the same test); it reads only header blocks. Any failure lists nothing, and the mail is surfaced as before.
finished=()
declare -A finished_name=()
if [ -n "${VAULT:-}" ] && [ -f "$KIT/bin/mailclosed.py" ]; then
  while IFS= read -r line; do
    [ -n "$line" ] || continue
    finished+=("$line")
    name="${line#*$'\t'}"; name="${name%%$'\t'*}"
    finished_name["$name"]=1
  done < <("$PY" "$KIT/bin/mailclosed.py" list "$INBOX" --vault "$VAULT" \
             --notice-days "${NOTICE_DAYS:-1}" --skip-sender "$AGENT" --owner "${OWNER_INBOX##*/}" 2>/dev/null || true)
fi

# Outstanding mail is exactly the *.md files at the top level of the inbox.
# The handled folder is the finished pile. There is no status field, by design.
# v16.8 (K1): a ledger line is `mail:<name> <epoch>`, the time it was surfaced. A letter still here RESURFACE_SECONDS after
# its last line is surfaced again (a letter seen and deferred is not lost); each surfacing is a line, so MAX_SURFACED still
# caps them. A line without a time (written before v16.8) is never surfaced again, as before.
NOW_S="$(date +%s)"
while IFS= read -r f; do
  [ -e "$f" ] || continue
  last="$(awk -v n="mail:$(basename "$f")" '$1 == n { t = (NF > 1 ? $2 : "never") } END { print t }' "$SEEN")"
  if [ -n "$last" ]; then
    [ "$last" = "never" ] && continue
    case "$last" in *[!0-9]*) continue ;; esac
    [ $(( NOW_S - last )) -lt "${RESURFACE_SECONDS:-1800}" ] && continue
  fi
  # a letter the agent filed itself is not mail to it: the millwright files its reports in issues, its own inbox (v14)
  case "$(basename "$f")" in [0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]-"$AGENT"-*) continue ;; esac
  [ -n "${finished_name[$(basename "$f")]:-}" ] && continue     # v17.1 (K4): listed below, to file
  new_mail+=("$f")
done < <(find "$INBOX" -maxdepth 1 -type f -name '*.md' 2>/dev/null | sort)

# Broadcasts are edited in place by anyone and are never filed to handled/.
# Surface only recently-touched ones, once per session.
if [ -d "$BROADCAST" ]; then
  while IFS= read -r f; do
    [ -e "$f" ] || continue
    grep -qxF "bcast:$(basename "$f"):$(stat -c %Y "$f")" "$SEEN" && continue
    new_bcast+=("$f")
  done < <(find "$BROADCAST" -maxdepth 1 -type f -name '*.md' -mtime "-$BROADCAST_DAYS" 2>/dev/null | sort)
fi

# v14 (K3): letters this agent filed in the owner's mailbox today, not yet named this session. No agent but the vault
# writes to the owner; the nudge says so once per letter, and never touches the letter.
new_owner=()
if [ "${NUDGE:-0}" = "1" ] && [ -d "$OWNER_INBOX" ]; then
  while IFS= read -r f; do
    [ -e "$f" ] || continue
    grep -qxF "owner:$(basename "$f")" "$SEEN" && continue
    new_owner+=("$f")
  done < <(find "$OWNER_INBOX" "$OWNER_INBOX/$HANDLED_NAME" -maxdepth 1 -type f -name "${TODAY}-${AGENT}-*.md" 2>/dev/null | sort)
fi

# v15.2 (K5): letters this agent filed today, in any mailbox or its handled/, whose header is not the protocol's block
# (a YAML front matter block, or none): shown with the template path once per letter. Only the first line that is not
# blank is read, never the rest; the letter is never touched.
new_format=()
if [ -n "${CORR:-}" ] && [ -d "$CORR" ]; then
  while IFS= read -r f; do
    [ -e "$f" ] || continue
    case "$f" in "${RUNS:-$CORR/runs}"/*) continue ;; esac      # v21.11: a run request, which the kit wrote (factory board run)
    grep -qxF "format:$(basename "$f")" "$SEEN" && continue
    first="$(grep -m1 -v '^[[:space:]]*$' "$f" 2>/dev/null || true)"
    case "$first" in '**'[A-Za-z]*':**'*) continue ;; esac
    new_format+=("$f")
  done < <(find "$CORR" -mindepth 2 -maxdepth 3 -type f -name "${TODAY}-${AGENT}-*.md" -not -path '*/.*' 2>/dev/null | sort)
fi

total=$(( ${#new_mail[@]} + ${#new_bcast[@]} + ${#new_owner[@]} + ${#new_format[@]} ))
[ $(( total + ${#finished[@]} )) -eq 0 ] && exit 0
# a stop that lists finished letters is one line of the ledger, so max_surfaced still ends a session that cannot file
[ "${#finished[@]}" -gt 0 ] && echo "finished-stop $NOW_S" >> "$SEEN"

# Record before emitting, so a crash mid-emit cannot cause a re-surface loop.
for f in ${new_mail[@]+"${new_mail[@]}"};  do echo "mail:$(basename "$f") $NOW_S"  >> "$SEEN"; done
for f in ${new_bcast[@]+"${new_bcast[@]}"}; do echo "bcast:$(basename "$f"):$(stat -c %Y "$f")" >> "$SEEN"; done
for f in ${new_owner[@]+"${new_owner[@]}"}; do echo "owner:$(basename "$f")" >> "$SEEN"; done
for f in ${new_format[@]+"${new_format[@]}"}; do echo "format:$(basename "$f")" >> "$SEEN"; done

emit_headers() {
  # The header block is universal: **From:** appears within the first lines of
  # every message file. Quote it verbatim; do not parse "Asking for:" as a closed
  # set — what follows the stem is free prose.
  #
  # HEADER_LINES must reach "Asking for:" in every real header block, the one
  # field a recipient triages on. Too few loses it with no symptom: a factory's
  # default went from 8 to 10 when a Component: field was added.
  local f="$1"
  echo "--- $f"
  sed -n "1,${HEADER_LINES}p" "$f" | sed 's/^/    /'
  echo
}

{
  if [ "$total" -gt 0 ]; then
  echo "UNREAD CORRESPONDENCE — $total item(s) for ${AGENT}."
  echo
  if [ -n "$RULES_PAGE" ]; then
    echo "Factory rules: $KIT/method/how-the-factory-works.md, and in the vault $RULES_PAGE. Handle correspondence only."
  else
    echo "Factory rules: $KIT/method/how-the-factory-works.md. Handle correspondence only."
  fi
  echo
  echo "  1. Read each file listed below, in full, at the path given."
  echo "  2. Act on what is addressed to you. Where a letter and a covering"
  echo "     message differ, the letter governs."
  echo "  3. Write only when you are blocked or done. No acknowledgements, no"
  echo "     status updates, no thanks. $LETTER_CAP words maximum. A letter is filed in"
  echo "     the recipient's directory and followed by a one-line SendMessage poke."
  echo "  4. Once you have acted, move the letter to $HANDLED_NAME/. Never edit or"
  echo "     delete a letter you did not write."
  echo "  5. Broadcasts in $BROADCAST_NAME/ are edited in place by anyone and are"
  echo "     never moved to $HANDLED_NAME/. Read them; do not file them."
  echo
  echo "Anything still in your directory afterwards is outstanding by design."
  echo "When nothing is left to act on, end your turn normally."
  echo
  else
  echo "MAIL TO FILE — ${#finished[@]} finished letter(s) for ${AGENT}."
  echo
  fi

  if [ "${#finished[@]}" -gt 0 ]; then
    echo "== Finished, file these (${#finished[@]}) =="
    echo
    # the review of #22 (item 2): a closed task's letters are filed unread or not; a notice is read, then filed
    closed=(); notices=()
    for line in "${finished[@]}"; do
      if [ "${line%%$'\t'*}" = "closed task" ]; then closed+=("$line"); else notices+=("$line"); fi
    done
    show() {
      local i=0 line rest name why
      for line in "$@"; do
        i=$((i+1))
        if [ "$i" -gt 60 ]; then
          echo "    ... and $(( $# - 60 )) more"
          break
        fi
        rest="${line#*$'\t'}"; name="${rest%%$'\t'*}"; why="${rest#*$'\t'}"
        if [ "${line%%$'\t'*}" = "closed task" ]; then
          echo "    $name · about a closed task: $why"
        else
          echo "    $name · a notice: $why"
        fi
      done
    }
    if [ "${#closed[@]}" -gt 0 ]; then
      echo "About a closed task: move each to $HANDLED_NAME/, unread or not (${#closed[@]})"
      show "${closed[@]}"
      echo
    fi
    if [ "${#notices[@]}" -gt 0 ]; then
      echo "Notices: read each, then move it to $HANDLED_NAME/ (${#notices[@]})"
      show "${notices[@]}"
      echo
    fi
    echo "mail/PROTOCOL.md, \"Finishing with a letter\". They are listed at every stop until they are filed."
    echo
  fi

  if [ "${#new_mail[@]}" -gt 0 ]; then
    echo "== Mail addressed to you (${#new_mail[@]}) =="
    echo
    i=0
    for f in "${new_mail[@]}"; do
      i=$((i+1))
      if [ "$i" -gt "$MAX_LISTED" ]; then
        echo "    ... and $(( ${#new_mail[@]} - MAX_LISTED )) more in $INBOX"
        echo
        break
      fi
      emit_headers "$f"
    done
  fi

  if [ "${#new_owner[@]}" -gt 0 ]; then
    echo "== Letters you filed to the owner today (${#new_owner[@]}) =="
    echo
    for f in "${new_owner[@]}"; do echo "    $f"; done
    echo
    echo "No agent but the vault writes to the owner ($KIT/method/working-with-the-owner.md)."
    echo "A question for him goes to the vault, which carries it in its daily digest; an emergency"
    echo "goes to the vault too, which sends it at once. Send the vault what you asked, and say"
    echo "which letter it replaces. The letter above stays as it is: never edit or delete it."
    echo
  fi

  if [ "${#new_format[@]}" -gt 0 ]; then
    echo "== Letters you filed today not in the protocol's header block (${#new_format[@]}) =="
    echo
    for f in "${new_format[@]}"; do echo "    $f"; done
    echo
    echo "A letter opens with the protocol's header block, **From:**, **To:**, **Date:**, **Subject:** and"
    echo "**Asking for:**, one per line, as the templates in $KIT/mail/templates/ show. A YAML front matter"
    echo "block is not read as one: the owner's monitor shows such a letter from no one. Write the next one"
    echo "from a template. The letter above stays as it is: never edit or delete it."
    echo
  fi

  if [ "${#new_bcast[@]}" -gt 0 ]; then
    echo "== Broadcasts touched in the last ${BROADCAST_DAYS} days (${#new_bcast[@]}) =="
    echo
    i=0
    for f in "${new_bcast[@]}"; do
      i=$((i+1))
      if [ "$i" -gt "$MAX_LISTED" ]; then
        echo "    ... and $(( ${#new_bcast[@]} - MAX_LISTED )) more in $BROADCAST"
        echo
        break
      fi
      emit_headers "$f"
    done
  fi
} >&2

exit 2
