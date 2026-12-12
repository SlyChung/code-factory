"""V20 (H5): the owner's halt as the dashboard reads it, straight from the record on disk. Standard library only.

`factory halt` and `factory resume` keep one record for each factory, in <tools_dir>/halt/ (bin/, the addendum's H1):

  halt.json         present only while halted: {"since": ISO 8601 UTC, "why": str or null, "now": bool}
  spans.jsonl       one line for each finished halt: {"halted": ISO, "resumed": ISO, "why": str or null, "now": bool}
  interrupted.json  while a halt has interrupted sessions: {"sessions": [{agent, order, uncommitted, at}]}

The halted spans are the lines of spans.jsonl and, while halted, the open one from `since` to now. Fail closed: a
halt.json that is there but cannot be read, or has the wrong shape, is a halt whose start is unknown; its span runs from
the record file's own time, as the kit's clocks take it (none when even that cannot be read). Nothing at the record's path is a factory not halted. halt.json is read through
the kit's own reader (bin/halt.read), so the dashboard and the door never disagree (H-2 of the halt review). This
module reads; it never writes, locks or makes anything, and the monitor's being down changes nothing about the halt.

What is served (block()): halted or not, since when and why (the owner's own words, cut), the spans, the minutes
halted each day in the factory's zone, who the watcher named still working past the grace (its own "halt working"
entries in <tools_dir>/watch/pokes.jsonl, H-8 of the halt review), and the interrupted sessions as names and counts
only (ruling 6; none, since the kit interrupts nothing, but one left by hand is shown): the agent, its order, how many
changes its repository has uncommitted. Never a path, a diff or a file name.

`where` is the folder, or the record itself as {file name: text}: the sample server builds a halted factory that way,
writing no file, through this same reader.
"""
import datetime
import io
import json
import math
import os
import re
import sys

HALT, SPANS, INTERRUPTED = "halt.json", "spans.jsonl", "interrupted.json"
WHY_MAX = 240                 # the reason shown, cut past this many characters (as the board's own short texts)
SPANS_MAX = 500               # the last this many finished halts are read
SESSIONS_MAX = 100
STEM_RE = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
ORDER_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
UNKNOWN = {"since": None, "why": None, "now": False, "unknown": True}


def kit_halt():
    """The kit's own reader of the record, bin/halt.py, beside this monitor in the kit's tree: the dashboard reads the
    halt exactly as the door does."""
    kit_bin = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "bin")
    if kit_bin not in sys.path:
        sys.path.insert(0, kit_bin)
    import halt
    return halt


def _open(where, name):
    """The record's file `name`, to read as text: from the folder, or from a record given as {name: text}."""
    if isinstance(where, dict):
        if name not in where:
            raise FileNotFoundError(name)
        return io.StringIO(where[name])
    return open(os.path.join(where, name), encoding="utf-8", errors="replace" if name == SPANS else "strict")


def folder(config):
    """<factory root>/<layout.tools_dir>/halt, as the commands write it; None for a config that names no tools_dir."""
    try:
        return config.at_root(os.path.join(config.layout["tools_dir"], "halt"))
    except (AttributeError, KeyError, TypeError):
        return None


def parse_time(text):
    """An ISO 8601 time with its zone (`Z` or an offset) -> epoch seconds; None for anything else (a time without a
    zone is not the record's shape)."""
    if not isinstance(text, str) or not text:
        return None
    try:
        got = datetime.datetime.fromisoformat(text[:-1] + "+00:00" if text.endswith("Z") else text)
    except ValueError:
        return None
    return got.timestamp() if got.tzinfo is not None else None


def _why(value):
    return value[:WHY_MAX] if isinstance(value, str) else None


def state(where):
    """-> None when not halted, else {since: epoch or None, why, now, unknown}; unknown, `since` is the record file's
    own time (None when even that cannot be read), as the kit takes it. One reading, the kit's (bin/halt.read,
    H-2 of the halt review): nothing at the record's path is not halted; anything else that fails, or a record not of
    its shape, is halted, since unknown. A missing `why` is no reason. A record given as {name: text} is read by the
    kit's halt.parse."""
    if not where:
        return None
    if isinstance(where, dict):
        if HALT not in where:
            return None
        got = kit_halt().parse(where[HALT])
        if not isinstance(got, dict):
            got = {"problem": got}
    else:
        got = kit_halt().read(where)
        if got is None:
            return None
    if got.get("problem"):
        return dict(UNKNOWN, since=got.get("t"))      # H-9: the record file's own time, as the kit's clocks take it
    return {"since": got["t"], "why": _why(got["why"]), "now": got["now"], "unknown": False}


def _finished(where):
    """-> (spans from spans.jsonl, oldest first, the last SPANS_MAX; lines skipped)."""
    out, skipped = [], 0
    try:
        with _open(where, SPANS) as handle:
            for line in handle:
                if not line.strip():
                    continue
                try:
                    got = json.loads(line)
                except ValueError:
                    skipped += 1
                    continue
                a = kit_halt().epoch(got.get("halted")) if isinstance(got, dict) else None   # the kit's stamp
                b = kit_halt().epoch(got.get("resumed")) if isinstance(got, dict) else None
                if a is None or b is None or b <= a:
                    skipped += 1
                    continue
                out.append({"from": a, "to": b, "why": _why(got.get("why")), "now": got.get("now") is True,
                            "open": False})
    except (OSError, TypeError):
        pass
    out.sort(key=lambda s: s["from"])
    return out[-SPANS_MAX:], skipped


def merged(halts):
    """H-13 of the halt review: the spans merged where they overlap or touch, oldest first, as the kit merges them
    (bin/halt.spans): a line written twice counts once. A merged span keeps the first one's reason; it is open when
    any of its parts is."""
    out = []
    for s in sorted((dict(x) for x in halts or ()), key=lambda x: x["from"]):
        if out and s["from"] <= out[-1]["to"]:
            last = out[-1]
            last["to"] = max(last["to"], s["to"])
            last["open"] = bool(last.get("open") or s.get("open"))
        else:
            out.append(s)
    return out


def spans(where, now, st=None):
    """The halted spans, oldest first and merged (merged()): [{from, to, why, now, open}] in epoch seconds; the open
    halt runs to now. A halt with no time at all has none."""
    if not where:
        return []
    out = _finished(where)[0]
    st = state(where) if st is None else st
    if st and st.get("since") is not None and st["since"] < now:
        out.append({"from": st["since"], "to": now, "why": st["why"], "now": st["now"], "open": True})
    return merged(out)


def skipped(where):
    """How many lines of spans.jsonl could not be read as a span."""
    return _finished(where)[1] if where else 0


def overlap(halts, a, b):
    """Seconds of [a, b) inside the halted spans."""
    total = 0.0
    for s in merged(halts):
        lo, hi = max(a, s["from"]), min(b, s["to"])
        if hi > lo:
            total += hi - lo
    return total


def inside(halts, t):
    """t falls inside a halted span (its start counted, its end not)."""
    return any(s["from"] <= t < s["to"] for s in halts or ())


def waited(halts, since, now):
    """The time from since to now that was not halted: the one reading of elapsed time a clock on the dashboard uses
    (the kit's own clocks have theirs, the addendum's H4)."""
    return max(0.0, (now - since) - overlap(halts, since, now))


def minutes_by_day(halts, tz):
    """{YYYY-MM-DD: whole minutes halted that day, in the zone tz}, only the days with any."""
    out = {}
    for s in merged(halts):
        t = s["from"]
        while t < s["to"]:
            day = datetime.datetime.fromtimestamp(t, tz).date()
            nxt = datetime.datetime(day.year, day.month, day.day, tzinfo=tz) + datetime.timedelta(days=1)
            end = min(s["to"], nxt.timestamp())
            out[day.isoformat()] = out.get(day.isoformat(), 0) + (end - t)
            t = end
    return {d: int(round(v / 60.0)) for d, v in sorted(out.items()) if round(v / 60.0) > 0}


def interrupted(where):
    """-> None without the record, else {sessions: [{agent, order, uncommitted, at}], skipped, [unreadable]}: names and
    counts only; an entry of another shape is skipped and counted."""
    if not where:
        return None
    try:
        with _open(where, INTERRUPTED) as handle:
            got = json.load(handle)
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        return {"sessions": [], "skipped": 0, "unreadable": True}
    rows = got.get("sessions") if isinstance(got, dict) else None
    if not isinstance(rows, list):
        return {"sessions": [], "skipped": 0, "unreadable": True}
    out, bad = [], 0
    for r in rows[:SESSIONS_MAX]:
        ok = isinstance(r, dict) and isinstance(r.get("agent"), str) and STEM_RE.fullmatch(r["agent"]) \
            and (r.get("order") is None or (isinstance(r.get("order"), str) and ORDER_RE.fullmatch(r["order"]))) \
            and isinstance(r.get("uncommitted"), int) and not isinstance(r.get("uncommitted"), bool) \
            and r["uncommitted"] >= 0
        if not ok:
            bad += 1
            continue
        out.append({"agent": r["agent"], "order": r.get("order"), "uncommitted": r["uncommitted"],
                    "at": parse_time(r.get("at"))})
    return {"sessions": out, "skipped": bad + max(0, len(rows) - SESSIONS_MAX)}


def _iso(t, tz):
    return None if t is None else datetime.datetime.fromtimestamp(t, tz).replace(microsecond=0).isoformat()


def working(pokes, st):
    """H-8 of the halt review: who is still working past the halt's grace, as the watcher named them: the last
    {"kind": "halt working", "since", "agents", "t"} entry of its log (<tools_dir>/watch/pokes.jsonl, a path, or its
    entries as a list) whose `since` is the halt under way's start (the record's, or its file's own time to the second,
    as bin/fleetwatch.halt_pass writes it). -> {agents, at (epoch)} or None: not halted, no entry, or no one left."""
    if not st or st.get("since") is None or not pokes:
        return None
    start, last = math.floor(st["since"]), None
    if isinstance(pokes, list):
        rows = pokes
    else:
        rows = []
        try:
            with open(pokes, encoding="utf-8", errors="replace") as handle:
                for line in handle:
                    if '"halt working"' in line:
                        try:
                            rows.append(json.loads(line))
                        except ValueError:
                            continue
        except OSError:
            return None
    for e in rows:
        if isinstance(e, dict) and e.get("kind") == "halt working" and kit_halt().epoch(e.get("since")) == start:
            last = e
    if last is None:
        return None
    names = last.get("agents") if isinstance(last.get("agents"), list) else []
    agents = [a for a in names[:SESSIONS_MAX] if isinstance(a, str) and STEM_RE.fullmatch(a)]
    t = last.get("t")
    return {"agents": agents, "at": t if isinstance(t, (int, float)) and not isinstance(t, bool) else None} \
        if agents else None


def block(where, now, tz, pokes=None):
    """What the snapshot, Health and the time axes are given: {halted, since, why, now, unknown, spans: [{from, to,
    why, now}] (the open one's to: null), days: {day: minutes}, interrupted, working: {agents, at} or null}, times in
    the factory's zone. pokes: the watcher's log, for who still works past the grace (working())."""
    st = state(where)
    halts = spans(where, now, st)
    got = interrupted(where)
    if got is not None:
        got = dict(got, sessions=[dict(r, at=_iso(r["at"], tz)) for r in got["sessions"]])
    return {"halted": st is not None, "since": _iso(st["since"], tz) if st else None, "why": st["why"] if st else None,
            "now": bool(st and st["now"]), "unknown": bool(st and st["unknown"]),
            "spans": [{"from": _iso(s["from"], tz), "to": None if s["open"] else _iso(s["to"], tz), "why": s["why"],
                       "now": s["now"]} for s in halts],
            "days": minutes_by_day(halts, tz), "interrupted": got, "working": _working_iso(working(pokes, st), tz)}


def _working_iso(w, tz):
    return None if w is None else {"agents": w["agents"], "at": _iso(w["at"], tz)}


def held_since(where, now, st=None):
    """The halted spans for holding a clock or an alarm: the spans, the open halt from `since` (the record file's own
    time when the record cannot be read, as the kit's clocks take it: H-9 of the halt review). A halt with no time at
    all holds nothing by its start, as the kit's clocks count it."""
    return spans(where, now, st)
