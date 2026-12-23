"""localtime.py -- v21.4 (K4): the time a person can read, beside a record's epoch time. A record's `at` is the same
moment as its `t`, in the factory's time zone (project.timezone), with its offset, to the second:
"2026-11-12T22:25:07-05:00". For reading only: nothing in the kit decides by it, and every reader takes a line with
or without it. Standard library only; 3.10 works.
"""
import datetime

_ZONE = [None]                    # what use() was told; None is the machine's own zone


def use(timezone):
    """The factory's zone, for the writers that are given no config (the board's log). A name that is no zone: the
    machine's."""
    _ZONE[0] = zone(timezone)


def zone(timezone):
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(timezone)
    except Exception:
        return None


def stamp(t, timezone=None):
    """The epoch time t as its record's `at`, or None for what is no time. Never raises: a record is written with or
    without it."""
    try:
        where = zone(timezone) if timezone else _ZONE[0]
        at = datetime.datetime.fromtimestamp(float(t), datetime.timezone.utc)
        return at.replace(microsecond=0).astimezone(where).isoformat()
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def beside(entry, key="t", timezone=None):
    """entry with `at` beside its epoch time (a copy); unchanged where that is no time."""
    at = stamp(entry.get(key), timezone)
    return dict(entry, at=at) if at else entry
