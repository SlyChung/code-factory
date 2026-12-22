"""
usage_gate.py -- the weekly-usage meter and the gate that reads it. The factory stops new work at the
owner's weekly-usage threshold, so the owner is never cut off by agents using the same account.

  meter file     {"used_percentage": 0-100, "resets_at": epoch seconds, "observed_at": epoch seconds}, at the
                 factory's gate.meter_file; written by statusline_meter.py from the Claude Code statusline's
                 rate_limits.seven_day
  threshold      gate.threshold in factory.toml, the owner's to set; the default below applies when it is
                 missing or outside 1..100

v19.6 (K1): the meter also holds "limits", {window: {used_percentage, resets_at, observed_at}}, every window the
status line reports (five_hour, seven_day), and the gate shuts on whichever is at the threshold. The top-level fields
stay the seven-day window's, for readers of the old shape. The pace line (pace()) is the weekly limit's alone.

v21.3: a window also holds agent, whose reading it is, `unproven` (_later), and responded_at, when the session that brought it got that response from Claude (readings.py),
where that can be told. Between two readings that say it, the later response wins, whichever is higher and whichever
was written last; HOLD_SECONDS holds off only a reading that cannot say when its response came.

The decision is a pure function of the meter, the threshold and the clock. Staleness is deliberately not an input:
a stale reading below the threshold allows (an idle fleet uses nothing), and a reading at or above the
threshold holds until a fresher reading is below it or resets_at has passed.
Standard library only. No function here writes anything except `write_meter`.
"""
import json
import math
import os
import tempfile
import time

DEFAULT_THRESHOLD = 87.0
DEFAULT_STOP_MARGIN = 5.0
# A higher reading is kept for this long against a lower one for the same window, so an idle session that
# is still showing its last cached rate_limits cannot lift the gate that a busy session has just set. v21.3: only where
# the lower reading, or the one stored, cannot say when its response came.
HOLD_SECONDS = 600  # gate.hold_seconds


def _number(value):
    """A finite JSON number, never a bool or a string."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("not a number")
    if not math.isfinite(value):
        raise ValueError("not finite")
    return float(value)


WEEK = "seven_day"
WEEK_SECONDS = 7 * 86400.0
SAME_WINDOW_SECONDS = 3600.0     # v19.6 (K1): two readings' resets_at this close are one window (it moves by seconds)


def same_window(a, b):
    """v19.6 (K1): whether two resets_at name the same window of a limit."""
    try:
        return abs(float(a) - float(b)) < SAME_WINDOW_SECONDS
    except (TypeError, ValueError):
        return False


def _window(m):
    used, resets, seen = _number(m.get("used_percentage")), _number(m.get("resets_at")), _number(m.get("observed_at"))
    if not 0 <= used <= 100:
        raise ValueError("used_percentage outside 0..100")
    if resets <= 0 or seen <= 0:
        raise ValueError("a timestamp is not positive")
    out = {"used_percentage": used, "resets_at": resets, "observed_at": seen}
    try:                                 # v21.3: a response time that does not read is none, never a malformed meter
        if _number(m.get("responded_at")) > 0:
            out["responded_at"] = float(m["responded_at"])
    except ValueError:
        pass
    if isinstance(m.get("agent"), str):  # v21.3: whose reading it is
        out["agent"] = m["agent"]
    if m.get("unproven") is True and "responded_at" not in out:       # ... and whether no response of its session
        out["unproven"] = True                                        # has been seen yet
    return out


def parse_meter(text):
    """-> {limits: {window: reading}} and, when the seven-day window is there, its reading at the top level too. A
    file of the old shape (the top-level fields alone) is the seven-day window. Raises ValueError."""
    m = json.loads(text)
    if not isinstance(m, dict):
        raise ValueError("meter is not an object")
    limits = m.get("limits")
    if limits is None:
        limits = {WEEK: m}
    if not isinstance(limits, dict) or not limits:
        raise ValueError("limits is not an object of windows")
    out = {"limits": {}}
    for name, w in limits.items():
        if not isinstance(name, str) or not isinstance(w, dict):
            raise ValueError("a limit is not an object")
        out["limits"][name] = _window(w)
    if WEEK in out["limits"]:
        out.update(out["limits"][WEEK])
    elif "used_percentage" in m:
        raise ValueError("a top-level reading without its seven-day window")
    return out


def read_threshold(value):
    """The owner's number; the default when it is missing, not a number, or outside 1..100."""
    try:
        value = _number(value)
        if 1 <= value <= 100:
            return value
    except ValueError:
        pass
    return DEFAULT_THRESHOLD


def state(meter_path, threshold, now=None):
    """-> dict(state=ok|gated|missing|malformed, used, threshold, resets_at, observed_at, detail)."""
    now = time.time() if now is None else now
    threshold = read_threshold(threshold)
    out = {"state": "ok", "threshold": threshold, "used": None, "resets_at": None, "observed_at": None, "detail": "",
           "limit": None, "limits": {}}
    try:
        with open(meter_path, encoding="utf-8") as h:
            meter = parse_meter(h.read())
    except FileNotFoundError:
        out.update(state="missing", detail="no meter file at %s" % meter_path)
        return out
    except (OSError, ValueError) as problem:  # json errors are ValueErrors
        out.update(state="malformed", detail="the meter file cannot be read (%s)" % type(problem).__name__)
        return out
    week = meter["limits"].get(WEEK) or {}
    out.update(used=week.get("used_percentage"), resets_at=week.get("resets_at"), observed_at=week.get("observed_at"),
               limits=meter["limits"])
    at = sorted((-w["used_percentage"], name) for name, w in meter["limits"].items()
                if w["used_percentage"] >= threshold and now < w["resets_at"])
    if at:
        out.update(state="gated", limit=at[0][1])
    return out


def stop_routing(info, now=None, margin=DEFAULT_STOP_MARGIN):
    """The kit's earlier routing line: threshold minus gate.stop_margin, same meter, same reset rule. An unreadable
    meter holds."""
    now = time.time() if now is None else now
    if info["state"] in ("missing", "malformed"):
        return True
    limits = info.get("limits") or {WEEK: {"used_percentage": info["used"], "resets_at": info["resets_at"]}}
    return any(now < w["resets_at"] and w["used_percentage"] >= info["threshold"] - margin
               for w in limits.values())


def _later(existing, incoming, now):
    """v21.3: whether the incoming reading's response is the later one: True, False, or None when that cannot be told
    and the rule from before decides. `unproven`: its session's status line does say when a response comes, and none has
    been seen from it yet (readings.py), so it never replaces one that was seen, and one that was seen replaces it at
    once: its time is when it was last drawn, which says nothing of its response. Any other stored reading that does not say was written at observed_at, so its response is no later than that. A time ahead of
    the clock says nothing."""
    then, came = existing.get("responded_at"), incoming.get("responded_at")
    then = then if then is not None and then <= now else None
    came = came if came is not None and came <= now else None
    if came is None:
        return False if then is not None and incoming.get("unproven") else None
    if then is not None:
        return came >= then
    if existing.get("unproven") or existing.get("responded_at") is not None:
        return True
    return True if came >= existing["observed_at"] else None


def judge(existing, incoming, now, hold):
    """Whether the incoming reading of a window replaces the stored one -> (taken, why not)."""
    if existing is None:
        return True, None
    if not same_window(incoming["resets_at"], existing["resets_at"]):       # a later week, or an older
        return (True, None) if incoming["resets_at"] > existing["resets_at"] else (False, "it is of an earlier window")
    later = _later(existing, incoming, now)
    if later is None:                                       # the rule from before: a lower reading waits
        if incoming["used_percentage"] < existing["used_percentage"] and now - existing["observed_at"] < hold:
            return False, "it is lower than one stored less than %d s ago, and does not say when its response came" % hold
        return True, None
    if later:
        return True, None
    return False, ("no response of its session has been seen, and the stored reading is from one that was"
                   if incoming.get("unproven") else "the stored reading is from a later response")


def _merge_one(existing, incoming, now, hold):
    if not judge(existing, incoming, now, hold)[0]:
        return existing
    if existing is None or not same_window(incoming["resets_at"], existing["resets_at"]):
        return incoming
    return dict(incoming, resets_at=max(incoming["resets_at"], existing["resets_at"]))       # one window, one time: the
    #                                                         watcher's letter for a shut is one for each reset time


def merge(existing, incoming, now, hold=HOLD_SECONDS):
    """The reading to store, window by window: of one window, the later response's (v21.3); where that cannot be told,
    the incoming one unless it is a lower reading of the same window within `hold` of the last write. A window the incoming reading lacks is kept until its reset (the CLI drops a window once it resets); the week's until the
    next week's comes (v21.6): it decides nothing past its reset, and says a hold ended there (bin/usagecheck.py)."""
    if existing is None:
        return incoming
    if "limits" not in existing and "limits" not in incoming:
        return _merge_one(existing, incoming, now, hold)      # two readings of the old shape
    limits = {}
    for name in set(existing.get("limits") or {}) | set(incoming.get("limits") or {}):
        old, new = (existing.get("limits") or {}).get(name), (incoming.get("limits") or {}).get(name)
        got = _merge_one(old, new, now, hold) if new is not None else old
        if got is not None and (new is not None or name == WEEK or now < got["resets_at"]):
            limits[name] = got
    out = {"limits": limits}
    if WEEK in limits:
        out.update(limits[WEEK])
    return out


def pace(info, settings, now, holding=False, anchor=None):
    """v19.6 (K1): the weekly limit's pace line, from state()'s info and the [gate] settings. -> {line, ceiling,
    holding, resumes_at, used}. line, at any moment: the share of the week elapsed x (threshold - owner_reserve) +
    pace_lead, never above threshold - owner_reserve (the ceiling of the pace; threshold itself shuts the gate).
    holding: at or above the line; once holding, until the reading is pace_resume under it. resumes_at: when the line,
    rising with the clock, is pace_resume above the reading (None when not holding; the reset when the line does not
    get there first). anchor ({resets_at, t, used}, the reading taken when v19.6 was installed, bin/fleetwatch.py's
    pace_anchor): in that window the line also runs from that reading, plus the lead, to the ceiling at the reset, so a
    factory installed mid-week is not held for a week already ahead of the line. With pace off or no weekly reading: never holding, line None."""
    def num(key, default):
        try:
            v = _number(settings.get(key, default))
            return v if v >= 0 else default
        except ValueError:
            return default
    threshold = read_threshold(settings.get("threshold"))
    ceiling = max(0.0, threshold - num("owner_reserve", 0.0))
    lead, resume = num("pace_lead", 12.0), num("pace_resume", 2.0)
    week = (info.get("limits") or {}).get(WEEK)
    out = {"line": None, "ceiling": ceiling, "holding": False, "resumes_at": None,
           "used": week["used_percentage"] if week else None}
    if settings.get("pace", True) is False or week is None or now >= week["resets_at"]:
        return out
    resets, used = week["resets_at"], week["used_percentage"]
    start = resets - WEEK_SECONDS

    def line_at(t):
        share = min(1.0, max(0.0, (t - start) / WEEK_SECONDS))
        line = share * ceiling + lead
        if anchor and same_window(anchor.get("resets_at"), resets) and resets > anchor.get("t", resets):
            run = min(1.0, max(0.0, (t - anchor["t"]) / (resets - anchor["t"])))
            line = max(line, anchor["used"] + run * max(0.0, ceiling - anchor["used"]) + lead)
        return min(ceiling, line)
    line = line_at(now)
    if line <= 0:                          # the first review of #49 (gate 3): a line at 0 (no lead at the week's start,
        out.update(line=line)              # or no ceiling) holds nothing
        return out
    held = used > line - resume if holding else used >= line
    out.update(line=line, holding=held)
    if held:
        lo, hi = now, resets                   # the line only rises: the first moment it is resume above the reading
        if line_at(hi) < used + resume:
            out["resumes_at"] = resets         # not before the reset
        else:
            for _ in range(60):
                mid = (lo + hi) / 2
                lo, hi = (lo, mid) if line_at(mid) >= used + resume else (mid, hi)
            out["resumes_at"] = hi
    return out


def write_meter(path, reading):
    """Atomic: a temp file in the same directory, then rename. Readers see the old file or the new one."""
    directory = os.path.dirname(path)
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".meter.", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as h:
            json.dump(reading, h)
            h.write("\n")
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
