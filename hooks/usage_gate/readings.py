"""
readings.py -- v21.3: each agent's own usage reading, and when its session last got a response from Claude.

Every session of an account shows the rate limits its own last response brought, and its status line draws them again
every time it is drawn: a session that has asked nothing for an hour shows an hour-old figure, freshly drawn. So the
time of a drawing says nothing about the figure; the time of the response does.

How a response is told: the status line's cost.total_api_duration_ms, "total time spent waiting for API responses"
(code.claude.com/docs/en/statusline, read 2026-12-22; seen on Claude Code 2.1.356: it moves when a response comes back,
never on a redraw, and starts at 0 again after /clear). A drawing of the same session with more of it, or one whose
figures differ from that agent's last, follows a response. A new session starts its count again, so it is a response
only once its figures differ or its own count moves.

  readings file  <the meter's folder>/readings.json: {"agents": {name: {session, api_ms, limits: {window:
                 {used_percentage, resets_at}}, read_at, first_seen, responded_at, version}}}

responded_at is None until a response has been seen. first_seen is when this session's count was first read: with no
response seen since, its last one is no later than that. Standard library only; statusline_meter.py is the one writer,
under a lock (hold()).
"""
import contextlib
import errno
import fcntl
import json
import os
import time

import usage_gate

KEEP_SECONDS = 14 * 86400.0       # an agent not drawn in this long leaves the file
LOCK_SECONDS = 2.0                # a status line waits this long for another's write, then leaves the meter alone
NAME_CHARS = 120


def path_of(meter_path):
    return os.path.join(os.path.dirname(meter_path), "readings.json")


def read(meter_path):
    """{name: reading}; {} when there is none, or none that can be read (each agent's next drawing starts it again)."""
    try:
        with open(path_of(meter_path), encoding="utf-8") as h:
            got = json.load(h)
    except (OSError, ValueError):
        return {}
    got = got.get("agents") if isinstance(got, dict) else None
    return {k: v for k, v in got.items() if isinstance(v, dict)} if isinstance(got, dict) else {}


@contextlib.contextmanager
def hold(meter_path, seconds=LOCK_SECONDS):
    """The meter and the readings, one writer at a time -> True; False when another held them past `seconds`: nothing is
    written then, and the next drawing, within the minute, brings the same reading."""
    folder = os.path.dirname(meter_path)
    os.makedirs(folder, exist_ok=True)
    fd = os.open(os.path.join(folder, ".meter.lock"), os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600)
    try:
        end, got = time.monotonic() + seconds, False
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                got = True
                break
            except OSError as problem:
                if problem.errno not in (errno.EAGAIN, errno.EACCES) or time.monotonic() >= end:
                    break
            time.sleep(0.02)
        yield got
    finally:
        os.close(fd)


def _time(value):
    try:
        value = usage_gate._number(value)
    except ValueError:
        return None
    return value if value > 0 else None


def api_ms(document):
    """The session's time waiting for responses so far, or None where the status line does not say."""
    cost = document.get("cost")
    try:
        value = usage_gate._number((cost if isinstance(cost, dict) else {}).get("total_api_duration_ms"))
    except ValueError:
        return None
    return value if value >= 0 else None


def note(readings, name, document, windows, now):
    """This drawing's reading for `name`, put into readings (in place). windows: {window: {used_percentage, resets_at,
    ...}}, those that read; {} before the session's first response. -> the reading, its responded_at the time its
    figures' response came, or None when that cannot be told."""
    was = readings.get(name) or {}
    session, ms = document.get("session_id"), api_ms(document)
    figures = {k: {"used_percentage": w["used_percentage"], "resets_at": w["resets_at"]} for k, w in windows.items()}
    held = was.get("limits") if isinstance(was.get("limits"), dict) else {}
    same = bool(was) and was.get("session") == session
    now_seen = {"session": session, "api_ms": ms, "limits": dict(held, **figures), "read_at": now,
                "first_seen": _time(was.get("first_seen")) or now, "responded_at": _time(was.get("responded_at")),
                "version": document.get("version") if isinstance(document.get("version"), str) else None}
    if ms is None:                                    # nothing to tell a response by: as before v21.3
        now_seen["responded_at"] = None
        now_seen["first_seen"] = now
    elif not was or was.get("api_ms") is None:        # seen for the first time: its last response is before now
        now_seen["responded_at"] = None
        now_seen["first_seen"] = now
    elif any(held.get(k) != w for k, w in figures.items()) or (same and ms > was["api_ms"]):
        now_seen["responded_at"] = now
    readings[name] = now_seen
    for other in [k for k, r in readings.items() if now - (_time(r.get("read_at")) or 0) > KEEP_SECONDS]:
        readings.pop(other)
    return now_seen


def write(meter_path, readings):
    usage_gate.write_meter(path_of(meter_path), {"agents": readings})
