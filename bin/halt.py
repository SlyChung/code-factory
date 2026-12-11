#!/usr/bin/env python3
"""halt.py -- V20, the halt addendum: the owner halts the factory and keeps it up. Standard library only.

The record, one for each factory, in its own folder (<tools_dir>/halt/, the rulings of 2026-12-10 evening, 7):

  halt.json         present only while the factory is halted: {"since": "<ISO 8601 UTC>", "why": <str or null>,
                    "now": <bool>}. Written and removed by `factory halt` and `factory resume` alone, atomically. A
                    record that is there but cannot be read, or is not of that shape, means halted (fails closed).

The door (H2): every call that types into a session, starts one for a job, or runs the CLI headless asks door(config)
first, and types nothing while it answers. The write and read fences do not ask it (ruling 4).

    python3 halt.py door        exit 0 when the factory may type; 1, and why on stdout, while it is halted
"""
import calendar
import json
import os
import sys
import time

FOLDER = "halt"
RECORD = "halt.json"
SPANS = "spans.jsonl"
INTERRUPTED = "interrupted.json"
STAMP = "%Y-%m-%dT%H:%M:%SZ"


def folder(config):
    return config.at_root(os.path.join(config.layout["tools_dir"], FOLDER))


def path(config, name=RECORD):
    return os.path.join(folder(config), name)


def iso(t):
    return time.strftime(STAMP, time.gmtime(t))


def epoch(text):
    """An ISO 8601 UTC stamp as the record writes it -> seconds, or None."""
    try:
        return float(calendar.timegm(time.strptime(text, STAMP)))
    except (TypeError, ValueError):
        return None


def _mtime(p):
    try:
        return os.stat(p).st_mtime
    except OSError:
        return None


def read(config):
    """-> None when the factory is not halted; else {since, t, why, now, problem}: `since` as the record has it, `t` its
    seconds (the record file's time when it cannot be read), `problem` None or why the record cannot be read. A record
    that is there but cannot be read, or is not of its shape, is a halt (fails closed)."""
    p = path(config)
    try:
        with open(p, encoding="utf-8") as h:
            text = h.read()
    except FileNotFoundError:
        return None
    except OSError as problem:
        return _unreadable(p, "it cannot be read (%s)" % (problem.strerror or type(problem).__name__))
    try:
        doc = json.loads(text)
    except ValueError:
        return _unreadable(p, "it is not JSON")
    if not isinstance(doc, dict):
        return _unreadable(p, "it is not a table")
    t = epoch(doc.get("since"))
    why = doc.get("why")
    if t is None:
        return _unreadable(p, "its `since` is not an ISO 8601 UTC time")
    if why is not None and not isinstance(why, str):
        return _unreadable(p, "its `why` is neither text nor null")
    if not isinstance(doc.get("now"), bool):
        return _unreadable(p, "its `now` is not true or false")
    return {"since": doc["since"], "t": t, "why": why, "now": doc["now"], "problem": None}


def _unreadable(p, why):
    return {"since": None, "t": _mtime(p), "why": None, "now": False, "problem": why}


halted = read


def clock(config, t):
    """A time as the owner reads it, in the factory's zone: `2026-12-10 12:00 -05:00`; UTC when the zone cannot be read."""
    try:
        import fleetlib
        return fleetlib.letter_date(config, t)[1]
    except Exception:
        return time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(t))


def words(config, h=None):
    """`halted since <time>` (`, why: ...` when the owner gave one), or, for a record that cannot be read, `halted: its
    record <path> cannot be read (...)`. None when not halted."""
    h = read(config) if h is None else h
    if h is None:
        return None
    if h["problem"]:
        return "halted: its record %s is there and %s, so the factory is held as halted" % (path(config), h["problem"])
    return "halted since %s%s" % (clock(config, h["t"]), "" if not h["why"] else " (%s)" % h["why"])


def door(config):
    """H2, the door: None when the kit may type into a session, start one for a job, or run the CLI; else why not, one
    line. Every typist asks it; nothing gets through a halt, the owner's poke included (ruling 11)."""
    said = words(config)
    return None if said is None else "the factory is %s; nothing is typed until the owner runs factory resume" % said


def main(argv):
    if argv[:1] != ["door"] or len(argv) != 1:
        print("usage: halt.py door", file=sys.stderr)
        return 2
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    try:
        import fleetlib
        refused = door(fleetlib.config())
    except Exception as problem:          # fails closed: what cannot be read cannot say the factory may type
        print("the factory's settings cannot be read (%s): whether it is halted cannot be told" % problem)
        return 1
    if refused:
        print(refused)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
