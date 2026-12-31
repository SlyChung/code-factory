#!/usr/bin/env python3
"""placelog.py -- v21.7: where every place is, now and in any past hour. The dashboard's Places screen and the record
behind it. Nothing in the factory reads any of this, and no agent is woken by it. Standard library only.

A place is one order's room in work, from its pick to its verdict: each trade has one of its own, and the factory has
extra places on top (bin/places.py, whose counts these are; nothing is counted a second time here). Every open place is
in exactly one state:

  working   its order is picked (a denial back in work included)
  lent      its order is reported: the inspector has the place until the verdict
  could     free, and matched to an order a trade could pick now (places.fill, kept by the watcher each turn)
  free      free, with no order that could take it

Records, beside bin/places.py's in <tools_dir>/floor/, never trimmed:
  capacity.jsonl      each line also says the places open and by state (line_parts)
  place-events.jsonl  one line for each thing that happens to an order's place: told, taken back (an offer that ended
                      unpicked), picked, reported, ruling started, verdict, released; {t, at, event, agent, order, repo,
                      ...}. Its first line, `start`, says when the record began: nothing before it is made up; `stopped`
                      (why: halt, gate or restart) says when the watcher's turns stopped, and the places' measure with them
  place-log.json      what the watcher keeps between turns to write it (follow)

An order's own and extra: a pick takes the trade's own place when it is free, else an extra one, and the order keeps it to
its verdict. The kit itself counts places and not which (places.share), so where that count needs an order counted on its
trade's own place, it is drawn there (labels).
"""
import datetime
import json
import os
import time

import places
import names as naming  # noqa: E402  (hooks/, on the path from places)

STATES = ("working", "lent", "could", "free")
STRIPE_MINUTES = 10           # a place that could be filled takes the red stripe once it has stood so long
LINE_HOLDS = 2 * places.MEASURE_EVERY   # a capacity line stands until the next one, and no longer than this, or than the
#                               `gap` it says: a watcher told to turn seldom (fleetwatch.turns_every)
LINES_BACK = 86400            # how long before a stretch the lines are read from, for one that still stands in it
TELL_KINDS = ("told", "picked", "reported", "ruling started", "verdict", "released")
WAITS_SHOWN = 6               # the waiting orders listed for one trade; the rest are counted
RANGES = (("24h", "hour", 24), ("14d", "day", 14))


def events_path(config):
    return os.path.join(os.path.dirname(places.capacity_path(config)), "place-events.jsonl")


def state_path(config):
    return os.path.join(os.path.dirname(places.capacity_path(config)), "place-log.json")


def read_state(config):
    try:
        with open(state_path(config), encoding="utf-8") as h:
            got = json.load(h)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_state(config, data):
    path = state_path(config)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as h:
        json.dump(data, h, sort_keys=True)
    os.replace(path + ".tmp", path)


def _append_events(config, lines, state):
    """All of these lines on the record and the state that marks them as recorded, or none of it and the error raised:
    what could not be written now is tried again on the next turn, and nothing is on the record twice."""
    if not lines:
        return _write_state(config, state)
    path = events_path(config)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    was = os.path.getsize(path) if os.path.exists(path) else 0
    try:
        with open(path, "a", encoding="utf-8") as h:
            h.write("".join(json.dumps(places._beside(config, line), sort_keys=True) + "\n" for line in lines))
        _write_state(config, state)
    except OSError:
        try:
            os.truncate(path, was)                # a full disk took a part of them: none, so that none is said twice
        except OSError:
            pass
        raise


def zone(config):
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(config.timezone)
    except Exception:
        return None                               # the machine's own


def offsets(since, now, tz=None):
    """[[from (epoch), seconds east of UTC]] over the time from `since` to now, the oldest first: where the clocks went
    back or forward, to the minute. The page shows each epoch time at the offset it had."""
    at = lambda t: int(datetime.datetime.fromtimestamp(t, datetime.timezone.utc).astimezone(tz)      # noqa: E731
                       .utcoffset().total_seconds())
    out, t = [[int(since), at(since)]], since
    while t < now:
        lo, t = t, min(t + 86400, now)
        if at(t) != out[-1][1]:
            hi = t
            while hi - lo > 1:
                mid = (lo + hi) / 2
                lo, hi = (lo, mid) if at(mid) != out[-1][1] else (mid, hi)
            out.append([round(hi / 60) * 60, at(t)])
    return out


def iso(t, tz=None):
    """The moment as local ISO time with its offset, to the second."""
    at = datetime.datetime.fromtimestamp(t, tz)
    return (at if tz is not None else at.astimezone()).isoformat(timespec="seconds")


# ---------------------------------------------------------------- the watcher's turn

def _tells(loop, log):
    """The orders the loop named to each agent since the last turn: [(agent, order, when)]. log["seen_tells"]: the time
    of the newest one read already (a pass writes all of its own at once, of one time)."""
    said, seen = loop.get("tells_said") or [], log.get("seen_tells") or 0
    log["seen_tells"] = max([seen] + [t for t, _, _ in said])
    return [(stem, oid, t) for t, stem, oid in said if t > seen]


def note_stop(config, now, why):
    """A halt or a shut gate stops the watcher's turns: said once, so the last capacity line stands no longer (spans),
    after what happened since the last turn (follow, which says a halt itself, where it started). Said whether or not
    the rest of the record can be written; what stopped that is raised."""
    log, failed = read_state(config), None
    turned = (places.read_state(config).get("t") or 0) > (log.get("stopped_at") or 0)      # a turn since: a new stop
    if log.get("stopped") == why and not turned:
        return
    said = bool(log.get("stopped")) and not turned           # a gate found shut when a halt ends: stopped all along
    if isinstance(log.get("held"), dict) and not said:     # else no turn yet since the install: no record to end
        try:
            log = (follow(config, places.read_state(config), now) or (log,))[0]
            said = log.get("halted") is not None
        except Exception as problem:
            failed = problem
    log = dict(log, stopped=why, stopped_at=now)
    if isinstance(log.get("held"), dict) and not said:
        line = {"t": now, "event": "stopped", "why": why}
        try:
            _append_events(config, [line], log)
        except OSError as problem:                # kept, for the next turn that can write it
            failed = failed or problem
            _write_state(config, dict(log, unsaid=(log.get("unsaid") or []) + [line]))
    else:
        _write_state(config, log)
    if failed is not None:
        raise failed


def _entry(rec, oid, held, **extra):
    """An order taken into the places held: on its trade's own place when that is free, else on an extra one."""
    o = rec.orders[oid]
    own = any(h.get("agent") == o.get("agent") and h.get("place") == "own" for h in held.values())
    held[oid] = dict({"agent": o.get("agent"), "repo": places.repo_of(rec, o), "place": "extra" if own else "own",
                      "status": o.get("status")}, **extra)
    return held[oid]


def _held_of(config, rec):
    """The orders that hold a place now, by the board: {order id: order}."""
    return {o["id"]: o for t in places.trades(config) for o in places.in_work(rec, t)}


def follow(config, st, now):
    """One turn: what happened to each place since the last, from the board's log and the loop's tells, into the record;
    and how long each order that could take a place has stood so. st: places.json's state this turn. -> the new log state.
    The first turn replays nothing: the orders in work then are taken in with no times of their own."""
    import board
    import halt
    import theloop
    vault = config.vault_dir
    if not board.exists(vault):
        return None
    log = read_state(config)
    with board._shared(vault):                    # the record and its log, one moment
        rec = board.load_cached(vault)
        entries, seen = board.log_since(vault, log.get("log_seen"))
    trades, events = set(places.trades(config)), []
    first = not isinstance(log.get("held"), dict)
    held, told = ({}, {}) if first else (log["held"], log.get("told") or {})

    def add(t, event, oid, **extra):
        h = held.get(oid) or {}
        o = rec.orders.get(oid) or {}
        line = dict({"t": t, "event": event, "order": oid,
                     "agent": h.get("agent") or o.get("agent"),
                     "repo": h.get("repo") if h else places.repo_of(rec, o)}, **extra)
        if h.get("place"):
            line["place"] = h["place"]
        events.append(line)

    def start_of(oid, until=None):
        """When the inspector was named the report in hand, or None. The loop's tells carry the time its turn began, and
        a report made during that turn is told of in it: never before the report. until: its verdict, and what was named
        up to it is done with: a tell after it is of the next report."""
        h, named = held[oid], begun.get(oid) or []
        mine = [t for t in named if until is None or t <= until]
        begun[oid] = named[len(mine):]
        return max(mine[0], h["reported"]) if h.get("reported") and mine else None

    def report(t, oid):
        h = held.get(oid) or _entry(rec, oid, held, old=True)
        h.update(status="reported", reported=t, ruling=None)
        add(t, "reported", oid)

    def ruled(t, oid, verdict):
        h = held.get(oid) or _entry(rec, oid, held, old=True)
        start = start_of(oid, t)
        if h.get("ruling"):
            start = None                                     # on the record already
        if start is not None and start <= t:
            add(start, "ruling started", oid)                # named and ruled on between two turns
        add(t, "verdict", oid, verdict=verdict)
        h.update(status="picked", reported=None, ruling=None, denied=t if verdict == "denied" else None)

    def release(t, oid, how):
        add(t, "released", oid, how=how)
        held.pop(oid)

    loop = theloop.read_state(config)
    tells = _tells(loop, log)
    if first:
        events.append({"t": now, "event": "start"})
        for oid in sorted(_held_of(config, rec), key=lambda i: (rec.orders[i].get("picked_at") or 0, naming.sort_key(i))):
            _entry(rec, oid, held, old=True)
        entries, tells = [], []
    inspectors = set(places.inspectors(config))
    begun = {}                                    # {order: when the inspector was named it, each time}
    for stem, oid, t in sorted(tells, key=lambda x: x[2]):
        if stem in inspectors:
            begun.setdefault(oid, []).append(t)
    lanes = theloop.read_lanes(config, now)
    ends = [(t, "", oid) for oid, t in (loop.get("tells_ended") or {}).items()]      # each before a tell of its moment
    ends += [(t, "", oid) for t, oid in theloop.gone_since(loop, lanes)]
    halts = [] if first or log.get("t") is None else [a for a, _ in halt.spans(config, now) if log["t"] < a <= now]
    for t in halts:                               # each since the last turn, one that has ended too: where it started
        ends.append((t, "", None))                # ... every offer ends, and the last capacity line
        if not log.get("stopped") or t > (log.get("stopped_at") or 0):       # else said by note_stop, this one
            events.append({"t": t, "event": "stopped", "why": "halt"})
    tells = sorted([(t, stem, oid) for stem, oid, t in tells if stem in trades] + ends, key=lambda x: x[:2])
    early = []

    def tell(until):
        """The trades' tells up to `until`, and the ends of their offers. A tell stands until its order is picked or its
        offer ends: told again meanwhile (beside another order, after a hold it goes on through), it is one tell. An
        order that holds a place then was not told to be picked, unless it was freed in that turn."""
        while tells and tells[0][0] <= until:
            t, stem, oid = tells.pop(0)
            if not stem:                          # an offer ended, unpicked (None: every one)
                for i in [oid] if oid is not None else sorted(told):
                    last = told.get(i)
                    if last and "picked" not in last and "back" not in last and t > last["t"] and i not in held:
                        last["back"] = t
                        add(t, "taken back", i)
                continue
            last = told.get(oid) or {}
            if oid not in rec.orders or not places.is_work(rec.orders[oid]):
                continue
            if oid in held:
                early.append(oid)
            elif not last or t > last.get("picked", t) or t >= last.get("back", t + 1):
                told[oid] = {"t": t}
                add(t, "told", oid)
    for e in entries:
        oid, what, t = e.get("id"), e.get("what"), e.get("t") or now
        tell(t)
        o = rec.orders.get(oid)
        if e.get("kind") != "order" or o is None or not places.is_work(o) or o.get("agent") not in trades:
            continue
        status = (e.get("fields") or {}).get("status") if isinstance(e.get("fields"), dict) else None
        if what == "pick":
            if oid not in held:
                _entry(rec, oid, held, picked=t)
                add(t, "picked", oid)
            held[oid]["status"] = "picked"
            if oid in told:
                told[oid]["picked"] = t
        elif status == "reported" and (what == "done" or (held.get(oid) or {}).get("status") != "reported"):
            report(t, oid)
        elif what in ("rule confirm", "rule deny"):
            ruled(t, oid, "confirmed" if what == "rule confirm" else "denied")
            if status != "picked":
                release(t, oid, status)
        elif oid in held and status is not None and status not in ("picked", "reported"):
            release(t, oid, status)
    tell(now)
    work = _held_of(config, rec)                  # what the log did not say (a move it names no order of) is put right
    for oid in [i for i in held if i not in work]:
        o = rec.orders.get(oid) or {}
        if o.get("status") == "done" and held[oid].get("status") == "reported":      # `done accepted`
            ruled(o.get("since") or now, oid, "confirmed")
        if o.get("status") in ("picked", "reported"):        # not moved: its trade is one of the factory's no longer
            release(now, oid, "trade retired")
        else:
            release(o.get("since") or now, oid, o.get("status"))
    for oid, o in sorted(work.items()):
        if oid not in held and (o["status"] == "reported" or (o.get("since") or now) < (log.get("t") or 0)):
            _entry(rec, oid, held, picked=o.get("picked_at") if o["status"] == "reported" else o.get("since"),
                   reported=(o.get("report") or {}).get("at") or o.get("since") if o["status"] == "reported" else None)
            # its trade is one of the factory's again, or for the first time: what came before that is no event of today
        elif oid not in held:
            _entry(rec, oid, held, picked=o.get("since") or now)
            add(o.get("since") or now, "picked", oid)
        elif o["status"] == "reported" and held[oid].get("status") != "reported":    # the floor's own move, `unpick`'s
            report(o.get("since") or now, oid)
        elif o["status"] != held[oid].get("status"):         # back in work: a denial, or a report taken back
            last = (o.get("rulings") or [{}])[-1]
            if last.get("verdict") == "deny" and (last.get("at") or 0) >= (held[oid].get("reported") or now):
                ruled(last["at"], oid, "denied")
            held[oid].update(status=o["status"], reported=None, ruling=None)
    for oid in early:
        o = rec.orders[oid]
        if oid not in held and o["status"] == "open" and o.get("since"):
            tells.append((o["since"], o.get("agent") or "?", oid))
    tell(now)
    ruling = [o["id"] for o in places.to_rule_now(config, rec)[0]]
    slots = [oid for oid in ruling if oid in held]
    waiting = [oid for oid in slots if held[oid].get("reported") and not held[oid].get("ruling")]
    if waiting:                                   # begun: named to it, or it is at work with the report in a slot
        busy = any((lanes.get(s) or {}).get("state") == "working" or (lanes.get(s) or {}).get("subs_running")
                   for s in inspectors)           # not one that is down, silent or asking: `offline`, `stale`, `waiting`
        # what its work is on when no tell says: nothing else it has begun, so the report that has waited longest
        free = (busy and ruling[0] == waiting[0] and not any(held[i].get("ruling") for i in slots)
                and not any(places.busy(rec, s) for s in inspectors))
        named = {oid: start_of(oid) for oid in waiting}
        guess = waiting[0] if free and not any(named.values()) else None
        for oid in waiting:
            t = named[oid] or (max(now, held[oid]["reported"]) if oid == guess else None)
            if t is not None:
                held[oid]["ruling"] = t
                add(t, "ruling started", oid)
    for i, t in told.items():                     # withdrawn before its pick: it is told no longer, and followed no longer
        o = rec.orders.get(i) or {}
        if o.get("status") in (None, "done", "withdrawn") and "picked" not in t and "back" not in t:
            add(max(o.get("since") or now, t["t"]), "taken back", i)
    ready = could_take(config, st, rec, now)
    was, last = log.get("could") or {}, log.get("t")
    ran = None if log.get("stopped") else last    # no time of a halt or a shut gate is time a place stood
    kept = (st.get("fillable") or {}).get("stood") if places.enabled(config) else None    # v21.5's own time of each
    said = (log.pop("unsaid", None) or []) + sorted(events, key=lambda e: e["t"])
    day = lambda t: datetime.datetime.fromtimestamp(t, zone(config)).date()                      # noqa: E731
    if last is not None and day(last) != day(now):
        log["day_before"] = last                  # the last turn of the last day it turned in, for the day's files
    log.update(resumed=bool(log.get("stopped") or halts), halted=halts[-1] if halts else None, held=held, log_seen=seen, t=now, stopped=None, stopped_at=None, since=now if first else log.get("since"),
               told={i: v for i, v in told.items()
                     if (rec.orders.get(i) or {}).get("status") not in (None, "done", "withdrawn")},
               ready=ready, could={i: kept.get(i, 0) if kept is not None else
                                   places.counted(config, was[i], ran, now) if i in was else 0
                                   for ids in ready.values() for i in ids})
    _append_events(config, said, log)
    return log, rec


def _aside(config):
    """The trades that take no order now: the loop's (places.set_aside), and with extra places off, where it sets aside
    none that is down, those too."""
    import theloop
    return set(places.set_aside(config)) | set(theloop.read_state(config).get("absent") or ())


def could_take(config, st, rec, now):
    """{trade: [order ids]}: the orders that could take a free place now. The watcher's own count (places.json's
    `fillable`), and with no ceiling set, where it keeps none, the order each idle trade could pick."""
    import fleetwatch
    if places.enabled(config):
        return dict((st.get("fillable") or {}).get("orders") or {})
    if fleetwatch.pace_holds(config, now):
        return {}
    return places.fill(config, rec, now, 0, _aside(config))


# ---------------------------------------------------------------- the places by state

def labels(rec, by_trade, held, ready, extra_open):
    """{order id: "own" or "extra"} for the orders in work (by_trade: {trade: [order]}) and those that could take a place
    (ready). Each order keeps the place it was picked on; a trade whose own place is empty has an order of its extra
    ones drawn on it when the extra places would otherwise not go round, as the kit counts them (places.share)."""
    out = {}
    for stem, orders in by_trade.items():
        own = next((o["id"] for o in orders if (held.get(o["id"]) or {}).get("place") == "own"), None)
        for o in orders:
            known = o["id"] in held
            if own is None and not known:
                own = o["id"]
            out[o["id"]] = "own" if o["id"] == own else "extra"

    def with_ready():
        got = dict(out)
        for stem, ids in ready.items():
            free = not any(out[o["id"]] == "own" for o in by_trade.get(stem) or [])
            for n, oid in enumerate(ids):
                got[oid] = "own" if free and n == 0 else "extra"
        return got

    got = with_ready()
    for stem in sorted(by_trade, key=lambda s: (s in ready, s)):
        if sum(1 for v in got.values() if v == "extra") <= extra_open:
            break
        orders = by_trade[stem]
        if orders and not any(out[o["id"]] == "own" for o in orders):
            out[orders[0]["id"]] = "own"
            got = with_ready()
    return got


def standing(config, rec, held, ready, allowed):
    """Every open place in its state. -> {own, extra (open), states: {state: n}, split: {state: [own, extra]}, trades:
    {trade: {state: n}} for those that hold one, place: {order id: own or extra}, by_trade, ready}. An extra place an
    order still holds is open until its verdict, whatever the pool has come down to."""
    trades = places.trades(config)
    by_trade = {t: places.in_work(rec, t) for t in trades}
    used = sum(max(0, len(v) - 1) for v in by_trade.values())
    extra = max(allowed, used)
    ready = {t: [i for i in ids if (rec.orders.get(i) or {}).get("status") == "open"] for t, ids in ready.items()
             if t in by_trade}
    ready = {t: ids for t, ids in ready.items() if ids}
    place = labels(rec, by_trade, held, ready, extra)
    split = {s: [0, 0] for s in STATES}
    held_by = {}
    for t, orders in by_trade.items():
        for o in orders:
            state = "lent" if o["status"] == "reported" else "working"
            split[state][place[o["id"]] == "extra"] += 1
            held_by.setdefault(t, {"working": 0, "lent": 0})[state] += 1
    room = [len(trades) - split["working"][0] - split["lent"][0], extra - split["working"][1] - split["lent"][1]]
    fits = {}
    for t, ids in ready.items():
        for oid in ids:                           # never more than the places free now (picked since the count)
            side = int(place[oid] == "extra")
            if split["could"][side] < room[side]:
                split["could"][side] += 1
                fits.setdefault(t, []).append(oid)
    split["free"] = [room[0] - split["could"][0], room[1] - split["could"][1]]
    return {"own": len(trades), "extra": extra, "states": {s: sum(split[s]) for s in STATES}, "split": split,
            "trades": held_by, "place": place, "by_trade": by_trade, "ready": fits}


def line_parts(config, st, log, rec, now):
    """What a capacity line says of the places. -> (parts a change of which writes a line, parts that only move)."""
    import fleetwatch
    land = st.get("landing") or {}
    s = standing(config, rec, log["held"], log["ready"], places.allowed(config, now))
    ruling, _, _ = places.to_rule_now(config, rec)
    seldom = {"gap": places.GAP} if places.GAP > LINE_HOLDS else {}
    return ({"places": dict(s["states"], own=s["own"], extra=s["extra"]), "held": s["trades"],
             "max": places.settings(config)[0], "target": st.get("target") or 0, "ruling": len(ruling),
             "holding": bool(fleetwatch.pace_holds(config, now))},
            dict(seldom, week_used=land.get("used"), week_landing=land.get("landing")))


# ---------------------------------------------------------------- the screen, now

def _short(landing, target, holding):
    """Why the target is what it is, in words."""
    if holding:
        return "The factory holds to its pace, so no order starts and the target is no extra place"
    if "landing" not in landing:
        return "No extra place: %s" % (landing.get("why") or "no landing yet")
    if landing.get("line") is not None and landing["used"] >= landing["line"]:
        return "The week is at its pace's line, so the target is no extra place"
    short = round((landing.get("ceiling") or 0) - landing["landing"])
    if short <= 0:
        return "The week lands at its ceiling or over, so the target is no extra place"
    return "The week is %d point%s short of the ceiling, so the target is %d extra place%s" % (
        short, "" if short == 1 else "s", target, "" if target == 1 else "s")


def _times(o, h, log):
    """(picked, reported, ruling, denied) of an order in work. One already in work when the record began has none until its
    next event; one that moved since the watcher's last turn is read from the board."""
    if h is None and not log.get("t"):            # no turn yet since the install
        return None, None, None, None
    h, last = h or {}, log["t"]
    ruled = ((o.get("rulings") or [{}])[-1])
    denied = h.get("denied")
    if ruled.get("verdict") == "deny" and (ruled.get("at") or 0) >= max(log.get("since") or last, denied or 0):
        denied = ruled["at"]                      # since the last turn, or before the order was freed and picked again
    picked = h.get("picked") if h else o.get("since") if o["status"] == "picked" else o.get("picked_at")
    reported = h.get("reported")
    if o["status"] == "reported":
        at = (o.get("report") or {}).get("at")
        if at is not None and (at > max(last, reported or 0) or not h):       # `last` is when that turn began
            return picked, at, None, denied
    return picked, reported, h.get("ruling"), denied


UNMATCHED = {"halt": "the factory is halted", "gate": "the usage gate is shut", "restart": "the kit is starting the whole factory again",
             "resumed": "the watcher matches it at its next turn"}


def _waits_for(config, rec, stem, o, mine, ready, allowed, holding, aside, unmatched=None):
    """(state in words, detail) of an open order that has no place now. unmatched: why the watcher matches none now."""
    import theloop
    other = places.clash(rec, o, mine)
    if other is not None:
        return "Repository in use", "behind %s" % other["id"]
    if unmatched:
        return "Waits", unmatched
    first = places.clash(rec, o, [places.begun(config, rec, rec.orders[i]) for i in ready])
    if first is not None:
        return "Higher order first", "behind %s, in the same repository" % first["id"]
    through = holding and theloop.goes_on(o)      # an order freed again, or the owner's own: the hold is none for it
    if holding and not through:
        return "Pace hold", "picks wait for the hold to lift"
    if stem in aside:
        return "Trade not taking orders", "its session is down, or past its context's threshold"
    why = places.refusal(config, rec, stem, o["id"], allowed, aside=aside)
    if why is None and through:
        return "Waits", "its trade can pick it now: the pace hold lets it go on"
    if why is None:
        return "Waits", "behind the orders named before it" if ready else "the watcher has not matched it yet"
    if why.startswith("no extra place"):          # places.holds, with a ceiling set or none
        return "No place free", ("its trade's own place is held, and extra places are off" if not places.enabled(config)
                                 else "every extra place is held" if allowed else
                                 "its trade's own place is held, and no extra place is open now")
    return "Higher order first", why


def stopped(config, st, log, now):
    """Why the watcher's turns move no place now, though it runs: "halt" (the owner's), "gate" (the usage gate is shut),
    "restart" (the kit is starting the whole factory again),
    "resumed" (a halt has ended, and its first turn after it is to come) or None. All but the halt by the watcher's own
    word (note_stop): the monitor's settings are those of its own start. Only while it beats: one that died is a fault."""
    import fleetwatch
    import halt
    if halt.read(config) is not None:
        return "halt"
    if not log.get("stopped") or (st.get("t") or 0) > (log.get("stopped_at") or 0):     # none, or a turn has run since
        return None
    try:
        with open(fleetwatch.log_path(config, fleetwatch.LAST_PASS), encoding="utf-8") as h:
            beats = places.turning(json.load(h), now)
        return {"gate": "gate", "restart": "restart", "halt": "resumed"}.get(log["stopped"]) if beats else None
    except (OSError, ValueError):
        return None


def view(config, rec, now):
    """The Places screen's upper half: the five counts, the pool, each trade, the inspector."""
    import fleetwatch
    import score
    st, log = places.read_state(config), read_state(config)
    still = stopped(config, st, log, now)
    config = places.as_watched(config, st, now, still=still)
    mx, held = places.settings(config)[0], log.get("held") or {}
    turning = places.turning(st, now)
    allowed = places.allowed(config, now)
    holding = st["holding"] if "holding" in st else fleetwatch.pace_holds(config, now)     # the watcher's word, as `max`
    failed = st.get("record_failed")              # the watcher's word: its turns run, and this record is not written
    behind = (log.get("t") or failed) if failed else None
    if still:                                     # none moves: those the watcher left open, however long it has stopped
        allowed = min(st.get("places") or 0, mx)
    ready = (log.get("ready") or {}) if turning and not still and not behind else {}     # stopped: none can be filled
    unmatched = (UNMATCHED[still] if still else "the watcher has not turned" if not turning
                 else "the watcher's record of the places has failed" if behind else None)
    s = standing(config, rec, held, ready, allowed)
    aside = _aside(config)
    scores = score.table(config, rec) if score.on(config) else {}
    stood, ran = log.get("could") or {}, None if log.get("stopped") else log.get("t")
    lent = sorted((o for v in s["by_trade"].values() for o in v if o["status"] == "reported"),
                  key=lambda o: (o.get("since") or 0, naming.sort_key(o["id"])))
    marks = {o["id"]: n + 1 for n, o in enumerate(lent)}
    trades, fold, chips = [], [], []
    open_by = {}
    for o in rec.orders.values():
        if o.get("status") == "open" and places.is_work(o):
            open_by.setdefault(o.get("agent"), []).append(o)
    for stem in places.trades(config):
        mine, rows = s["by_trade"][stem], []
        for o in mine:
            picked, reported, _, denied = _times(o, held.get(o["id"]), log)
            state = "lent" if o["status"] == "reported" else "denied" if places.order_class(rec, o) == 0 else "working"
            rows.append({"state": state, "at": {"lent": reported, "denied": denied}.get(state, picked)})
            _row(rec, o, rows[-1], s["place"][o["id"]], marks)
        rows.sort(key=lambda r: (r["place"] != "own", r["at"] or 0, r["order"]))
        fits = s["ready"].get(stem) or []
        for oid in fits:
            o = rec.orders[oid]
            secs = places.counted(config, stood.get(oid), ran, now, gap=st.get("gap"))
            rows.append(_row(rec, o, {"state": "could", "at": o.get("since"), "stripe": secs >= STRIPE_MINUTES * 60,
                                      "score": score.words(scores[oid]) if oid in scores
                                      else places.CLASSES[places.order_class(rec, o)]}, s["place"][oid], marks))
        import board
        left = [o for o in open_by.get(stem) or [] if o["id"] not in fits and not board.unresolved(rec, o)]
        can = [o for o in left if places.clash(rec, o, mine) is None]
        if not rows and not can:
            fold.append(stem)
            continue
        left.sort(key=lambda o: places.pick_key(config, rec, scores, o))
        for o in left[:WAITS_SHOWN]:
            word, detail = _waits_for(config, rec, stem, o, mine, fits, allowed, holding, aside, unmatched)
            rows.append(_row(rec, o, {"state": "waits", "word": word, "detail": detail}, None, marks))
        trades.append({"agent": stem, "holds": len(mine), "could": len(fits), "rows": rows,
                       "more": max(0, len(left) - WAITS_SHOWN)})
    for t in trades:
        chips += [dict({k: r.get(k) for k in ("state", "place", "order", "mark", "stripe")}, agent=t["agent"])
                  for r in t["rows"] if r["state"] != "waits"]
    blank = {"state": "free", "order": None}
    side = lambda p: [c for c in chips if c["place"] == p]                                      # noqa: E731
    could = [r for t in trades for r in t["rows"] if r["state"] == "could"]
    land = st.get("landing") or {}
    return {
        "now": now, "turning": turning, "stopped": still, "behind": behind, "holding": bool(holding), "ceiling": mx, "stripe_minutes": STRIPE_MINUTES,
        "measured_since": log.get("since"),
        "counts": dict(s["states"], open=s["own"] + s["extra"], own=s["own"], extra=s["extra"],
                       free_own=s["split"]["free"][0], free_extra=s["split"]["free"][1],
                       working_agents=sorted(t for t, h in s["trades"].items() if h["working"]),
                       could_since=min((r["at"] for r in could if r["at"]), default=None),
                       could_stripe=any(r["stripe"] for r in could)),
        "why": _short(land, st.get("target") or 0, holding) if mx else None,
        "next": places.next_step(config, st, now) if mx and not still else None,
        "pool": side("extra") + [dict(blank)] * s["split"]["free"][1],
        "own": side("own") + [dict(blank)] * s["split"]["free"][0],
        "trades": trades,
        "folded": {"agents": fold, "free": len(fold)},
        "inspector": _inspector(config, rec, held, log, marks, now)}


def _row(rec, o, row, place, marks):
    row.update(order=o["id"], task=o.get("task"), repo=places.repo_of(rec, o), place=place)
    if o["id"] in marks:
        row["mark"] = marks[o["id"]]
    return row


def _inspector(config, rec, held, log, marks, now):
    """One slot for each report it may rule at once, the rest queued, and the longest a report has waited."""
    ruling, _, rest = places.to_rule_now(config, rec)
    limit, trades = places.rulings_limit(config), set(places.trades(config))

    def part(o):
        _, reported, began, _ = _times(o, held.get(o["id"]), log)
        row = {"agent": o.get("agent"), "reported": reported, "ruling": began}
        if o.get("agent") not in trades or not places.is_work(o):      # one that holds no place: the record follows the places alone
            row.update(untracked=True, reported=(o.get("report") or {}).get("at") or o.get("since"))
        return _row(rec, o, row, None, marks)
    waits = [o["since"] for o in ruling + rest if o.get("since")]
    cap = config.board.get("inspector_rulings") if places.enabled(config) else 1      # v22.2 (K2): None, no fixed number
    return {"names": places.inspectors(config), "limit": limit, "cap": cap if cap == limit else None,
            "why": places.rulings_cap(config)[1], "ruling": len(ruling), "slots": [part(o) for o in ruling],
            "queue": [part(o) for o in rest], "longest_since": min(waits, default=None)}


# ---------------------------------------------------------------- any past hour, from the lines

def spans(lines, until, part="places"):
    """Each capacity line with the time it stands for: [(line, from, to)], up to the next line, LINE_HOLDS at most (a
    watcher that stopped measured nothing), and no further than a halt or a shut gate (stops). A line that does
    not say its places (before v21.7), or the part of it asked for, is left out: not measured."""
    lines = sorted((l for l in lines if isinstance(l.get("t"), (int, float))), key=lambda l: l["t"])
    out = []
    for n, l in enumerate(lines):
        end = min(lines[n + 1]["t"] if n + 1 < len(lines) else until, l["t"] + max(LINE_HOLDS, l.get("gap") or 0), until)
        if isinstance(l.get(part), dict) and end > l["t"]:
            out.append((l, l["t"], end))
    return out


def stops(events):
    """The record's `stopped` lines, to go among the capacity lines: each ends the one before it, and says no places."""
    return [e for e in events if e["event"] == "stopped"]


def buckets(unit, count, now, tz):
    """The last `count` hours or days, the running one last: [(from, to)], at the factory's own hours and days."""
    at = datetime.datetime.fromtimestamp(now, tz)
    if unit == "hour":
        top = at.replace(minute=0, second=0, microsecond=0).timestamp()
        return [(top - 3600 * n, top - 3600 * (n - 1)) for n in reversed(range(count))]
    return [_day(at.date() - datetime.timedelta(days=n), tz) for n in reversed(range(count))]


def _day(d, tz):
    start = lambda x: datetime.datetime(x.year, x.month, x.day, tzinfo=tz).timestamp()          # noqa: E731
    return start(d), start(d + datetime.timedelta(days=1))


def totals(lines, bounds, until):
    """The place-seconds of each stretch in `bounds`, from the lines: [{from, to, measured (seconds), working, lent, could,
    free, ruling, trades: {trade: {working, lent}}}]. ruling is the inspector's: reports in its slots."""
    out = [dict({s: 0.0 for s in STATES}, **{"from": a, "to": b, "measured": 0.0, "ruling": 0.0, "trades": {}})
           for a, b in bounds]
    n = 0
    for line, a, b in spans(lines, until):
        while n < len(out) and out[n]["to"] <= a:
            n += 1
        k = n
        while k < len(out) and out[k]["from"] < b:
            c = out[k]
            secs = min(b, c["to"]) - max(a, c["from"])
            k += 1
            if secs <= 0:
                continue
            c["measured"] += secs
            c["ruling"] += secs * (line.get("ruling") or 0)
            for s in STATES:
                c[s] += secs * (line["places"].get(s) or 0)
            for stem, h in (line.get("held") or {}).items():
                mine = c["trades"].setdefault(stem, {"working": 0.0, "lent": 0.0})
                for s in mine:
                    mine[s] += secs * (h.get(s) or 0)
    return out


def read_events(config, since=None):
    return clean(places.read_lines(events_path(config), since))


def clean(lines):
    """The event lines in time order, each once (a turn that died between the record and its state writes them again)."""
    seen, out = set(), []
    for e in sorted((l for l in lines if l.get("event") and isinstance(l.get("t"), (int, float))),
                    key=lambda l: l["t"]):
        key = (e["t"], e["event"], e.get("order"))
        if key not in seen:
            seen.add(key)
            out.append(e)
    return out


def order_times(events):
    """The four times of one order, in seconds, from its events: {told_to_pick, working, slot_wait, ruled}; None: not
    measured. An order denied or taken through two phases adds up each stretch."""
    out = dict.fromkeys(("told_to_pick", "working", "slot_wait", "ruled"))
    told = work = reported = ruling = None

    def add(key, frm, to):
        if frm is not None:
            out[key] = (out[key] or 0) + to - frm
    for e in events:
        t, what = e["t"], e["event"]
        if what == "told":
            told = t                              # told again: the offer before it was taken back
        elif what == "taken back":
            told = None
        elif what == "picked":
            add("told_to_pick", told, t)
            told, work = None, t
        elif what == "reported":
            add("working", work, t)
            work, reported, ruling = None, t, None
        elif what == "ruling started":
            add("slot_wait", reported, t)
            ruling = t
        elif what == "verdict":
            add("ruled", ruling, t)
            work, reported, ruling = t, None, None          # back in work, unless it is released with this verdict
        elif what == "released":
            if work is not None and work != t:
                add("working", work, t)
            work = reported = ruling = None
    return out


def tell_to_pick(events, since):
    """The seconds from a tell to its pick, for each pick since `since` that a tell came before. An order is told again
    only when the offer was taken back (follow): the last tell is the one its trade could act on."""
    told, out = {}, []
    for e in events:
        if e["event"] == "told":
            told[e["order"]] = e["t"]
        elif e["event"] == "taken back":          # a pick with no tell after it was prompted by none
            told.pop(e["order"], None)
        elif e["event"] == "picked":
            t = told.pop(e["order"], None)
            if t is not None and e["t"] >= since:
                out.append(e["t"] - t)
    return out


def happened(lines, steps, installs, since, until):
    """The period's own events, in order: [{t, text, release (an install's)}]: each pace hold and its lift, each change
    of the ceiling, the pool's steps (a run of them the same way, each within LINE_HOLDS of the one before, in one), each
    release installed."""
    out, last = [], {}
    for l in sorted((l for l in lines if isinstance(l.get("places"), dict)), key=lambda l: l["t"]):
        if last and l.get("holding") != last.get("holding"):
            out.append({"t": l["t"], "text": "pace hold" if l.get("holding") else "hold lifted"})
        if last and l.get("max") != last.get("max"):
            up = (l.get("max") or 0) > (last.get("max") or 0)
            out.append({"t": l["t"], "text": "ceiling %s to %d" % ("raised" if up else "lowered", l.get("max") or 0)})
        last = l
    run = None
    for s in sorted((s for s in steps if s.get("places") is not None and s.get("was") is not None), key=lambda s: s["t"]):
        up = s["places"] > s["was"]
        if run and run["up"] == up and s["t"] - run["t"] <= LINE_HOLDS:
            run.update(t=s["t"], to=s["places"])
        else:
            run = {"up": up, "t": s["t"], "to": s["places"], "was": s["was"], "pool": True}
            out.append(run)
    for i in installs:
        try:
            t = datetime.datetime.fromisoformat(str(i.get("at")).replace("Z", "+00:00")).timestamp()
        except ValueError:
            continue
        out.append({"t": t, "text": "%s installed" % i.get("release"), "release": i.get("release")})
    for e in out:
        if e.pop("pool", None):
            e["text"] = "extra places %d to %d" % (e.pop("was"), e.pop("to"))
            e.pop("up")
    return sorted((e for e in out if since <= e["t"] <= until), key=lambda e: e["t"])


def history(config, now, tz):
    """The screen's lower half, for each range: a column an hour (or a day), the period's events and its totals. A
    column with nothing measured says None, never zero."""
    import fleetkit
    bounds = {name: buckets(unit, count, now, tz) for name, unit, count in RANGES}
    first = min(b[0][0] for b in bounds.values())
    lines = places.read_lines(places.capacity_path(config), first - LINES_BACK)
    steps = places.read_lines(places.record_path(config), first)
    events = read_events(config, first - 86400)
    installs = fleetkit.read_installs(config)
    out = {}
    for name, unit, _ in RANGES:
        got = totals(lines + stops(events), bounds[name], now)
        since = bounds[name][0][0]
        hours = {s: sum(c[s] for c in got) / 3600.0 for s in STATES}
        whole = sum(hours.values())
        tells = sorted(tell_to_pick(events, since))
        mid = len(tells) // 2
        out[name] = {
            "unit": unit,
            "columns": [{"at": iso(c["from"], tz), "measured": round(c["measured"] / min(c["to"] - c["from"],
                                                                                        max(1.0, now - c["from"])), 3),
                         "places": {s: round(c[s] / c["measured"], 2) for s in STATES} if c["measured"] else None}
                        for c in got],
            "events": [dict({k: v for k, v in e.items() if k != "t"}, at=iso(e["t"], tz))
                       for e in happened(lines, steps, installs, since, now)],
            "totals": dict({s: round(hours[s], 1) for s in ("working", "lent", "could")}, open=round(whole, 1),
                           working_share=round(100 * hours["working"] / whole) if whole else None,
                           lent_share=round(100 * hours["lent"] / whole) if whole else None,
                           measured=any(c["measured"] for c in got), picks=len(tells),
                           tell_minutes=None if not tells else round(
                               (tells[mid] if len(tells) % 2 else (tells[mid - 1] + tells[mid]) / 2.0) / 60.0, 1))}
    return out


# ---------------------------------------------------------------- the exports

EVENT_COLS = ("t", "event", "agent", "order", "repo", "place", "verdict", "how")
HOUR_COLS = ("from", "agent", "open", "working", "lent", "could", "free", "ruling", "measured_minutes")


def event_rows(events, lo, hi, tz):
    return [[iso(e["t"], tz)] + [e.get(k) or "" for k in EVENT_COLS[1:]] for e in events if lo <= e["t"] < hi]


def hour_rows(lines, lo, hi, tz, unit=3600, until=None):
    """Place-hours, an hour a stretch (or `unit` seconds): the factory's row (agent empty), one for each trade that held a
    place, and the inspector's (its lent places, and the reports in its slots). Nothing for a stretch not measured."""
    out, bounds, a = [], [], lo
    while a < hi:
        bounds.append((a, min(a + unit, hi)))
        a += unit
    h = lambda secs: round(secs / 3600.0, 3)                                                    # noqa: E731
    for c in totals(lines, bounds, min(hi, time.time() if until is None else until)):
        if not c["measured"]:
            continue
        at, mins = iso(c["from"], tz), round(c["measured"] / 60.0, 1)
        out.append([at, "", h(sum(c[s] for s in STATES))] + [h(c[s]) for s in STATES] + [h(c["ruling"]), mins])
        for stem, v in sorted(c["trades"].items()):
            out.append([at, stem, h(v["working"] + v["lent"]), h(v["working"]), h(v["lent"]), "", "", "", mins])
        out.append([at, "inspector", h(c["lent"]), "", h(c["lent"]), "", "", h(c["ruling"]), mins])
    return out
