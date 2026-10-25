"""
usage_gate.py -- the weekly-usage meter and the gate that reads it (WO-30, the owner 2026-10-05:
"i need the agents to stop at 90% weekly usage, since i use the product at work and dont want to be cut off").

Three files sit in `usage/` beside the hook, and only the orchestrator (and the owner by hand) can write them:
  meter.json     {"used_percentage": 0-100, "resets_at": epoch seconds, "observed_at": epoch seconds}
                 written by statusline_meter.py from the Claude Code statusline's rate_limits.seven_day
  threshold      one number, the owner's to edit; the default below applies when it is missing or unreadable

The decision is a pure function of those two files and the clock. Staleness is deliberately not an input:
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
# A higher reading is kept for this long against a lower one for the same window, so an idle session that
# is still showing its last cached rate_limits cannot lift the gate that a busy session has just set.
HOLD_SECONDS = 600


def _number(value):
    """A finite JSON number, never a bool or a string."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("not a number")
    if not math.isfinite(value):
        raise ValueError("not finite")
    return float(value)


def parse_meter(text):
    m = json.loads(text)
    if not isinstance(m, dict):
        raise ValueError("meter is not an object")
    used, resets, seen = _number(m.get("used_percentage")), _number(m.get("resets_at")), _number(m.get("observed_at"))
    if not 0 <= used <= 100:
        raise ValueError("used_percentage outside 0..100")
    if resets <= 0 or seen <= 0:
        raise ValueError("a timestamp is not positive")
    return {"used_percentage": used, "resets_at": resets, "observed_at": seen}


def read_threshold(path):
    """the owner's number; the default when the file is missing, empty, not a number, or outside 1..100."""
    try:
        with open(path, encoding="utf-8") as h:
            value = _number(float(h.read().strip()))
        if 1 <= value <= 100:
            return value
    except (OSError, ValueError):
        pass
    return DEFAULT_THRESHOLD


def state(meter_path, threshold_path, now=None):
    """-> dict(state=ok|gated|missing|malformed, used, threshold, resets_at, observed_at, detail)."""
    now = time.time() if now is None else now
    threshold = read_threshold(threshold_path)
    out = {"state": "ok", "threshold": threshold, "used": None, "resets_at": None, "observed_at": None, "detail": ""}
    try:
        with open(meter_path, encoding="utf-8") as h:
            meter = parse_meter(h.read())
    except FileNotFoundError:
        out.update(state="missing", detail="no meter file at %s" % meter_path)
        return out
    except (OSError, ValueError) as problem:  # json errors are ValueErrors
        out.update(state="malformed", detail="the meter file cannot be read (%s)" % type(problem).__name__)
        return out
    out.update(used=meter["used_percentage"], resets_at=meter["resets_at"], observed_at=meter["observed_at"])
    if meter["used_percentage"] >= threshold and now < meter["resets_at"]:
        out["state"] = "gated"
    return out


def stop_routing(info, now=None):
    """The orchestrator's earlier line: threshold minus 5, same meter, same reset rule. An unreadable meter holds."""
    now = time.time() if now is None else now
    if info["state"] in ("missing", "malformed"):
        return True
    return now < info["resets_at"] and info["used"] >= info["threshold"] - 5


def merge(existing, incoming, now):
    """The reading to store: the incoming one, unless it is a stale lower reading of the same window."""
    if existing is None:
        return incoming
    if incoming["resets_at"] < existing["resets_at"]:
        return existing  # an older window
    same_window = incoming["resets_at"] == existing["resets_at"]
    if same_window and incoming["used_percentage"] < existing["used_percentage"] and now - existing["observed_at"] < HOLD_SECONDS:
        return existing
    return incoming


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
