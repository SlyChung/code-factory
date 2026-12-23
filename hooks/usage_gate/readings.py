"""
readings.py -- v21.3: each agent's own usage reading, and when its session last got a response from Claude.

Every session of an account shows the rate limits its own last response brought, and its status line draws them again
every time it is drawn: a session that has asked nothing for an hour shows an hour-old figure, freshly drawn. So the
time of a drawing says nothing about the figure; the time of the response does.

How a response is told: the status line's cost.total_api_duration_ms, "total time spent waiting for API responses"
(code.claude.com/docs/en/statusline, read 2026-12-22; seen on Claude Code 2.1.356: it moves when a response ends,
never on a redraw nor for a call that failed (400, 529), and starts at 0 again after /clear). A drawing of a session
with more of it than that session's last drawing, or with other figures, follows a response. The first drawing of a
session says only that its last response, if it had one, came before.
A response is dated by when its request was sent (now, less the time waited since the last
drawing): the limits come with a response's first bytes and the wait ends with its last, so a long response that began
before another session's does not read as the later one. Calls made side by side (a session's subagents) each add
their own wait, so a rise that reaches back past the last time the count moved is several calls: the last drawing then.

  readings file  <the meter's folder>/readings.json: {"agents": {name: {session, api_ms, limits: {window:
                 {used_percentage, resets_at}}, read_at, at, responded_at, responded, version, refused, sessions:
                 {id: {api_ms, limits, read_at, responded_at, moved_at, refused}}}}}. v21.4 (K2, K4): `at` and
                 `responded` are the same times for a person to read (localtime.py); `refused` is what the write record
                 already says of this reading (writes.py)

responded_at is None until a response of that session has been seen; a new session showing the same figures as the
agent's last one keeps that one's. `sessions` keeps the agent's last few apart, so two sessions under one name (one
replaced while it still draws) never read as each other's response. Standard library only; statusline_meter.py is the
one writer, under a lock (hold()).
"""
import contextlib
import errno
import fcntl
import json
import os
import time

import usage_gate

KEEP_SECONDS = 14 * 86400.0       # an agent not drawn in this long leaves the file
LOCK_SECONDS = 10.0               # a status line waits this long for another's write, then leaves the meter alone
DRAWN_WITHIN = 2.0                # a response is drawn this soon after it ends (0.3 s, and the script's start)
SESSIONS_KEPT = 4                 # an agent's last sessions kept apart
NAME_CHARS = 120
CHECK = "usage-check"             # v21.6: the usage check's session (bin/usagecheck.py): drawn, and no agent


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


def last_drawn(meter_path, now):
    """When any agent's status line was last drawn, or None: whether the meter is being written at all. The usage check's
    own line (v21.6) is drawn whatever happens to the agents', and says nothing of them."""
    return max((t for t in (_clock(r.get("read_at"), now) for name, r in read(meter_path).items()
                if name != CHECK) if t is not None),
               default=None)


@contextlib.contextmanager
def hold(meter_path, seconds=LOCK_SECONDS):
    """The meter and the readings, one writer at a time -> True; False when another held them past `seconds`: nothing is
    written then, and the next drawing, within the minute, brings the same reading. A folder that takes no locks (some
    network mounts) is written without one, as before v21.3: a meter that stops moving would leave the gate open."""
    folder = os.path.dirname(meter_path)
    os.makedirs(folder, exist_ok=True)
    fd = os.open(os.path.join(folder, "meter.lock"), os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600)
    try:
        end, got = time.monotonic() + seconds, False
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                got = True
                break
            except OSError as problem:
                if problem.errno not in (errno.EAGAIN, errno.EACCES):
                    got = True
                    break
                if time.monotonic() >= end:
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


def _clock(value, now):
    """A kept time, or None: one ahead of the clock (the machine's was set back) says nothing."""
    value = _time(value)
    return value if value is not None and value <= now else None


def _kept(reading):
    got = reading.get("sessions")
    return {k: v for k, v in got.items() if isinstance(v, dict)} if isinstance(got, dict) else {}


def _session(document):
    return str(document.get("session_id") or "")[:NAME_CHARS]


def last_of(readings, name, document):
    """What this session last drew ({limits, refused, ...}); a new session's, what the agent's last one did."""
    was = readings.get(name) or {}
    return _kept(was).get(_session(document)) or was


def stamp(readings, name, refused, timezone=None):
    """v21.4: the refusals the write record has of this drawing, kept with the session's reading so that none is written
    twice; and the times a person can read, `at` beside read_at and `responded` beside responded_at."""
    import localtime
    r = readings[name]
    r["sessions"][r["session"]]["refused"] = r["refused"] = refused
    r["at"], r["responded"] = localtime.stamp(r["read_at"], timezone), localtime.stamp(r["responded_at"], timezone)


def note(readings, name, document, windows, now, drawn_at):
    """This drawing's reading for `name`, put into readings (in place). windows: {window: {used_percentage, resets_at,
    ...}}, those that read; {} before the session's first response. drawn_at: when Claude Code drew it, at or before
    now, the time it is written (it may have waited for the lock). -> the reading, its responded_at the time its figures'
    response came, or None when that cannot be told; None when a later drawing of the session is already written."""
    was = readings.get(name) or {}
    session, ms = _session(document), api_ms(document)
    figures = {k: {"used_percentage": w["used_percentage"], "resets_at": w["resets_at"]} for k, w in windows.items()}
    sessions = _kept(was)
    mine = sessions.get(session) or {}
    if (_clock(mine.get("read_at"), now) or 0.0) > drawn_at:
        return None
    before = mine if mine else was                    # a new session's figures against the agent's last ones
    held = before.get("limits") if isinstance(before.get("limits"), dict) else {}
    changed = any(held.get(k) != w for k, w in figures.items())
    then, came = _clock(before.get("responded_at"), now), None
    drawn, moved = _clock(mine.get("read_at"), now) or 0.0, _clock(mine.get("moved_at"), now)
    if ms is not None and mine and _number(mine.get("api_ms")) is not None:
        waited = ms - mine["api_ms"]
        if waited > 0:
            came = drawn_at - waited / 1000.0
            if moved is not None and moved - DRAWN_WITHIN > came:      # the count moved while this call would have
                came = max(came, drawn)                               # been waited for: several at once
            moved = drawn_at
        if changed:                                   # they came since this session's last drawing
            came = max(came or 0.0, drawn) or drawn_at
        came = max(came or 0.0, then or 0.0) or None
    elif ms is not None and not changed:              # its first drawing, the figures the agent had: that response's
        came = then
    entry = {"api_ms": ms, "limits": dict(held, **figures), "read_at": drawn_at, "responded_at": came,
             "moved_at": moved}
    sessions[session] = entry
    others = sorted((k for k in sessions if k != session), key=lambda k: _clock(sessions[k].get("read_at"), now) or 0)
    for old in others[:-(SESSIONS_KEPT - 1)]:         # never the one drawn; one ahead of the clock goes first
        sessions.pop(old)
    readings[name] = dict({k: v for k, v in entry.items() if k != "moved_at"}, session=session, sessions=sessions,
                          version=document.get("version") if isinstance(document.get("version"), str) else None)
    for other in [k for k, r in readings.items() if now - (_time(r.get("read_at")) or 0) > KEEP_SECONDS]:
        readings.pop(other)
    return readings[name]


def _number(value):
    try:
        return usage_gate._number(value)
    except ValueError:
        return None


def write(meter_path, readings):
    usage_gate.write_meter(path_of(meter_path), {"agents": readings})
