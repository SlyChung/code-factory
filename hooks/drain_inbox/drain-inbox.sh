#!/usr/bin/env bash
# drain-inbox.sh — ELIOT Stop hook.
#
# Keeps an agent working while it has unread correspondence, so nobody has to
# tell it to check its mail.
#
# Install one copy at:  ${ELIOT}/_tools/drain-inbox.sh
# Reference it per repo in .claude/settings.json, passing the AGENT NAME:
#
#   "command": "${HOME}/Projects/ELIOT/_tools/drain-inbox.sh price_parser"
#
# The agent name is passed explicitly rather than inferred from cwd, because
# vault_agent's root is not named after it and calender_pipeline is misspelled
# on purpose.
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

AGENT="${1:-}"
if [ -z "$AGENT" ]; then
  echo "drain-inbox: no agent name argument; allowing stop." >&2
  exit 0
fi

ELIOT_ROOT="${ELIOT_ROOT:-$HOME/Projects/ELIOT}"
INBOX="$ELIOT_ROOT/correspondence/$AGENT"
BROADCAST="$ELIOT_ROOT/correspondence/everybody"

STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/eliot-drain"

MAX_LISTED=8           # messages quoted per continuation
MAX_SURFACED=25        # hard ceiling per session, against a runaway loop
BROADCAST_DAYS=7       # only surface recently-touched broadcasts

payload="$(cat)"

# WO-31. While the weekly-usage gate is shut the write fence lets an agent write only new letters, so it cannot move mail
# to handled/. Waking it over unread mail would burn the usage the gate exists to save. So hold the mail: say so in one
# line, record nothing in the ledger (the mail surfaces once the gate opens), and never block the turn's end.
# Only GATED stands down. A missing, malformed or unreadable meter, or no meter_status.py at all, leaves the hook as it was.
# The decision is usage_gate.py's, through meter_status.py; this hook reads no meter itself. ELIOT_GATE_NOW is for tests.
GATE_STATUS="$(python3 "$ELIOT_ROOT/_tools/write_fence/meter_status.py" --root "$ELIOT_ROOT" ${ELIOT_GATE_NOW:+--now "$ELIOT_GATE_NOW"} 2>/dev/null || true)"
case "$GATE_STATUS" in
  GATED\ *)
    gate_pct="${GATE_STATUS#*used=}"
    gate_pct="${gate_pct%%%*}"
    echo "Fleet stopped at ${gate_pct}%: mail held until it resumes." >&2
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
surfaced_count="$(wc -l < "$SEEN" | tr -d ' ')"
if [ "${surfaced_count:-0}" -ge "$MAX_SURFACED" ]; then
  echo "drain-inbox: ceiling of $MAX_SURFACED items reached this session; allowing stop." >&2
  exit 0
fi

# An inbox that does not exist must be LOUD. Delegation Policy §7: an inbox exists
# before its agent, "or its first message has nowhere to go". Exiting 0 here meant a
# mis-named or unprovisioned agent simply never appeared to have mail — no error, no
# bounce, nothing to notice. Three agents were unaddressable for two weeks that way.
# A retired agent's mailbox is archived, not deleted. That is a THIRD state, and it
# must not look like the second: "retired" and "never provisioned" have the same
# symptom -- no directory -- and opposite correct responses. Retired: let it stop.
FROZEN="$ELIOT_ROOT/correspondence/_frozen/$AGENT"
if [ ! -d "$INBOX" ] && [ -d "$FROZEN" ]; then
  {
    echo "drain-inbox: '$AGENT' is retired. Its mailbox is archived at:"
    echo "  $FROZEN"
    echo
    echo "Mail for this component now goes to its TYPE agent -- Decision Log DL-046."
    echo "Nothing is owed here. End your turn."
  } >&2
  exit 0
fi

if [ ! -d "$INBOX" ]; then
  {
    echo "drain-inbox: NO INBOX at $INBOX for agent '$AGENT'."
    echo
    echo "An inbox exists before its agent — Delegation Policy §7. Either the agent name"
    echo "passed to this hook is wrong, or the directory was never created."
    echo "Create '$INBOX' and '$INBOX/handled', or fix the name in .claude/settings.json."
  } >&2
  exit 2
fi

new_mail=()
new_bcast=()

# Outstanding mail is exactly the *.md files at the top level of the inbox.
# handled/ is the finished pile. There is no status field, by design.
while IFS= read -r f; do
  [ -e "$f" ] || continue
  grep -qxF "mail:$(basename "$f")" "$SEEN" && continue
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

total=$(( ${#new_mail[@]} + ${#new_bcast[@]} ))
[ "$total" -eq 0 ] && exit 0

# Record before emitting, so a crash mid-emit cannot cause a re-surface loop.
for f in ${new_mail[@]+"${new_mail[@]}"};  do echo "mail:$(basename "$f")"  >> "$SEEN"; done
for f in ${new_bcast[@]+"${new_bcast[@]}"}; do echo "bcast:$(basename "$f"):$(stat -c %Y "$f")" >> "$SEEN"; done

emit_headers() {
  # The header block is universal: **From:** appears within the first lines of
  # every message file. Quote it verbatim; do not parse "Asking for:" as a closed
  # set — the corpus holds ~160 distinct strings in that field.
  #
  # Widened 8 -> 10 on 2026-09-20. The envelope gained a **Component:** field
  # (DL-046), and four already-filed letters carry header blocks of eight or more
  # lines, one reaching eleven. At 8 the extra field pushed "Asking for:" out of
  # the quote — the one field a recipient triages on, lost with no symptom.
  local f="$1"
  echo "--- $f"
  sed -n '1,10p' "$f" | sed 's/^/    /'
  echo
}

{
  echo "UNREAD CORRESPONDENCE — $total item(s) for ${AGENT}."
  echo
  echo "Fleet rules: How the Fleet Works.md (01 Method/shared). Handle correspondence only."
  echo
  echo "  1. Read each file listed below, in full, at the path given."
  echo "  2. Act on what is addressed to you. Where a letter and a covering"
  echo "     message differ, the letter governs."
  echo "  3. Write only when you are blocked or done. No acknowledgements, no"
  echo "     status updates, no thanks. 400 words maximum. A letter is filed in"
  echo "     the recipient's directory and followed by a one-line SendMessage poke."
  echo "  4. Once you have acted, move the letter to handled/. Never edit or"
  echo "     delete a letter you did not write."
  echo "  5. Broadcasts in everybody/ are edited in place by anyone and are"
  echo "     never moved to handled/. Read them; do not file them."
  echo
  echo "Anything still in your directory afterwards is outstanding by design."
  echo "When nothing is left to act on, end your turn normally."
  echo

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

# ---------------------------------------------------------------------------
# Structured alternative, if exit 2 + stderr does not behave as expected on
# 2.1.276. Replace the block above with a stdout JSON document and exit 0:
#
#   printf '%s\n' "$(jq -n --arg r "$instructions" '{
#     hookSpecificOutput: {
#       hookEventName: "Stop",
#       permissionDecision: "block",
#       permissionDecisionReason: $r
#     }}')"
#   exit 0
#
# Precedence between the exit code and this JSON is not documented. Test one,
# do not emit both.
# ---------------------------------------------------------------------------
