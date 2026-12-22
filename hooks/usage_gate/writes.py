"""
writes.py -- v21.4 (K2): the meter's write record, <the meter's folder>/meter-writes.jsonl. One line, for each window of
the limits, when a status line brings a figure that is new to its session, when its figure changes what is stored, and
when it is refused: once for the same figure and reason, so a session drawn again every minute adds nothing.

  {t, at, agent, window, used, resets_at, was, was_resets_at, was_agent, taken, why}

`was`, `was_resets_at` and `was_agent` are the reading stored before it (null when there was none); `why` is the reason
of a refusal, null when it was taken. Kept KEEP_SECONDS. statusline_meter.py is the one writer, under the meter's lock.
Standard library only.
"""
import json
import os

import localtime
import usage_gate
from readings import CHECK

KEEP_SECONDS = 14 * 86400.0


def path_of(meter_path):
    return os.path.join(os.path.dirname(meter_path), "meter-writes.jsonl")


def _differs(a, b):
    """Whether two readings of one window say different things: the figure, or the window it is of (its reset time moves
    a second between two of them)."""
    return (a is None or b is None or a.get("used_percentage") != b.get("used_percentage")
            or not usage_gate.same_window(a.get("resets_at"), b.get("resets_at")))


def lines(agent, before, stored, windows, now, hold, timezone=None):
    """What this drawing adds to the record. before: the session's last drawing ({limits, refused}); stored: the
    meter's windows; windows: this drawing's. -> (lines, refused: {window: [used, resets_at, why]}, for the session's
    own reading, so that the same refusal is not written again)."""
    held = before.get("limits") if isinstance(before.get("limits"), dict) else {}
    said = before.get("refused") if isinstance(before.get("refused"), dict) else {}
    out, refused = [], {}
    for window, new in sorted(windows.items()):
        old = stored.get(window)
        taken, why = usage_gate.judge(old, new, now, hold)
        moved = _differs(old, new)
        fresh = _differs(held.get(window), new)
        if not taken and moved:
            refused[window] = [new["used_percentage"], new["resets_at"], why]
            last = said.get(window)
            fresh = fresh or not (isinstance(last, list) and last[:1] + last[2:] == [new["used_percentage"], why])
        elif moved:
            fresh = True
        if fresh:
            old = old or {}
            out.append(localtime.beside({
                "t": now, "agent": agent, "window": window, "used": new["used_percentage"],
                "resets_at": new["resets_at"], "was": old.get("used_percentage"),
                "was_resets_at": old.get("resets_at"), "was_agent": old.get("agent"), "taken": taken, "why": why},
                timezone=timezone))
    return out, refused


def _when(line):
    try:
        return float(json.loads(line)["t"])
    except (ValueError, KeyError, TypeError):
        return None


def append(meter_path, new, now):
    """The lines, at the record's end; those past KEEP_SECONDS leave it first. Never raises: the meter does not wait on
    its record."""
    if not new:
        return
    path = path_of(meter_path)
    try:
        try:
            with open(path, encoding="utf-8", errors="replace") as h:
                first = _when(h.readline())
                if first is None or first <= now - KEEP_SECONDS:
                    h.seek(0)
                    kept = [line for line in h if (_when(line) or 0) > now - KEEP_SECONDS]
                    with open(path + ".tmp", "w", encoding="utf-8") as out:
                        out.writelines(kept)
                    os.replace(path + ".tmp", path)
        except FileNotFoundError:
            pass
        with open(path, "a", encoding="utf-8") as h:
            h.write("".join(json.dumps(line, sort_keys=True) + "\n" for line in new))
    except (OSError, TypeError, ValueError):
        pass


def stale(readings, stored):
    """The meter's stale writers: the agents whose last response is older than the weekly reading now stored, by name.
    One whose response has not been seen is named when its figure is another."""
    week = (stored or {}).get(usage_gate.WEEK)
    if not week:
        return []
    came = week.get("responded_at") or week.get("observed_at") or 0
    out = []
    for name, r in readings.items():
        if name == CHECK:
            continue                              # v21.6: the usage check's session is no agent
        mine = (r.get("limits") or {}).get(usage_gate.WEEK) if isinstance(r.get("limits"), dict) else None
        if not isinstance(mine, dict):
            continue                              # it has brought no figure: it writes nothing
        then = r.get("responded_at")
        if (then < came) if isinstance(then, (int, float)) else _differs(mine, week):
            out.append(name)
    return sorted(out)
