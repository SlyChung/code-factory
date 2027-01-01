#!/usr/bin/env python3
"""placelog.py -- v21.7: where every place is, now and in any past hour. The dashboard's Places screen and the record
behind it. Nothing in the factory reads any of this, and no agent is woken by it. Standard library only.

v2.0.0 (part 4, K3 and K7): a place is one running subagent, and every open one is in exactly one state:

  own        a subagent runs on a place of its room's own baseline, or of the inspection's
  borrowed   a subagent runs past its agent's baseline, on a place nobody else needed when it started
  kept       free, for an agent in line that is told of it
  free       free, and nobody waits for it

Records, in <tools_dir>/floor/, never trimmed:
  subagents.jsonl     the count's own (hooks/place_count/count.py): each start, end, refusal and tell, as it happens
  capacity.jsonl      the watcher's line at each change and every ten minutes (places.measure): the places by state, who has them
  place-events.jsonl  `stopped` (why: halt, gate or fault): when the watcher's turns stopped, and the places' measure with them
  place-log.json      what the watcher keeps between turns for that
"""
import datetime
import json
import os
import time

import places
import seats
import names as naming  # noqa: E402  (hooks/, on the path from places)

STATES = ("own", "borrowed", "kept", "free")
LINE_HOLDS = 2 * places.MEASURE_EVERY   # a capacity line stands until the next one, and no longer than this, or than the
#                               `gap` it says: a watcher told to turn seldom (fleetwatch.turns_every)
LINES_BACK = 86400            # how long before a stretch the lines are read from, for one that still stands in it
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

def turned(config, now):
    """A turn of the watcher's: whether it is the first since a halt or a shut gate, so the measure writes its line again."""
    log, tz = read_state(config), zone(config)
    last, day = log.get("t"), lambda t: datetime.datetime.fromtimestamp(t, tz).date()
    if last and day(last) != day(now):
        log["day_before"] = last                  # the last turn of the last day it turned in, for the day's files (monitor)
    resumed = bool(log.get("stopped"))
    _write_state(config, {"t": now, "day_before": log.get("day_before"), "since": log.get("since") or now, "stopped": None,
                          "stopped_at": log.get("stopped_at")})
    return resumed


def note_stop(config, now, why):
    """A halt or a shut gate stops the watcher's turns: said once, so the last capacity line stands no longer (spans)."""
    import halt
    log = read_state(config)
    if log.get("since") is None:                             # no turn yet since the install: no record to end
        return
    if log.get("stopped"):                                   # said already; but a gate that shut in a halt is what stops it now
        if log["stopped"] != why:
            _write_state(config, dict(log, stopped=why))
        return
    began = [a for a, _ in halt.spans(config, now) if a <= now] if why == "halt" else []
    last = places.read_state(config).get("t") or 0
    at = max(last, began[-1]) if began else now              # a halt's own moment, never before the last turn
    places._append(events_path(config), places._beside(config, {"t": min(at, now), "event": "stopped", "why": why}))
    _write_state(config, dict(log, stopped=why, stopped_at=now))


# ---------------------------------------------------------------- the places by state

def standing(config, runs, waiting, allowed, now, holding=False):
    """Every open place in its state. runs, waiting: the count's (seats). -> {running, own ({agent: its baseline}), states, held ({agent:
    {own, borrowed}} for those that hold one), in_line, lent}. A place a subagent still holds is open until it ends, whatever the
    watcher's figure has come down to. kept: for those in line, as the hook keeps them (count.keeps): none in a hold, nor for one that could not be
    told. lent: how many baseline places others run on."""
    own = {s: config.baseline(s) for s in config.agents if config.baseline(s)}
    held = {}
    for stem in sorted({r["stem"] for r in runs}):
        n = seats.count.load(runs, stem)
        held[stem] = {"own": min(n, own.get(stem, 0)), "borrowed": max(0, n - own.get(stem, 0))}
    states = {s: sum(h[s] for h in held.values()) for s in ("own", "borrowed")}
    running = states["own"] + states["borrowed"]
    left = max(0, allowed - running)
    starts = lambda claims: sum(c.get("n") or 1 for c in claims)                                                  # noqa: E731
    states["kept"] = 0 if holding else min(left, starts(c for c in waiting if seats.count.keeps(c, config, now)))
    states["free"] = left - states["kept"]
    return {"running": running, "own": own, "states": states, "held": held, "in_line": starts(waiting),
            "lent": max(0, states["borrowed"] - max(0, allowed - sum(own.values())))}


# ---------------------------------------------------------------- the screen, now

def _short(landing, target, holding, base):
    """Why the target is what it is, in words."""
    if holding:
        return "The factory holds to its pace, so no subagent starts"
    if "landing" not in landing:
        return "The baselines, %d: %s" % (base, landing.get("why") or "no landing yet")
    if landing.get("line") is not None and landing["used"] >= landing["line"]:
        return "The week is at its pace's line, so the target is the baselines, %d" % base
    short = round((landing.get("ceiling") or 0) - landing["landing"])
    if short <= 0:
        return "The week lands at its ceiling or over, so the target is the baselines, %d" % base
    return "The week is %d point%s short of the ceiling, so the target is %d places" % (short, "" if short == 1 else "s", target)


def stopped(config, st, log, now):
    """Why the watcher's turns move no place now, though it runs: "halt" (the owner's), "gate" (the usage gate is shut)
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
        return {"gate": "gate", "halt": "resumed"}.get(log["stopped"]) if beats else None
    except (OSError, ValueError):
        return None


def view(config, rec, now):
    """The Places screen's upper half: the counts, each room and the inspection with what runs there, and who waits."""
    import fleetwatch
    st, log = places.read_state(config), read_state(config)
    still = stopped(config, st, log, now)
    config = places.as_watched(config, st, now, still=still)
    mx = places.settings(config)[0]
    allowed = min(st.get("places") or 0, mx) if still else places.allowed(config, now)
    holding = bool(st["holding"] if "holding" in st else fleetwatch.pace_holds(config, now))      # the watcher's word, as its figures
    runs, waiting, unread = seats.counted(config) if mx else ([], [], None)
    s, base = standing(config, runs, waiting, allowed, now, holding), places.baselines(config)
    if unread:                                    # never 0 running, and every place free: not known
        s.update(states=dict.fromkeys(s["states"]), lent=None, in_line=None)
    agents, fold, by_number = [], [], seats.by_number(rec)
    for stem in sorted(s["own"], key=lambda t: (config.agents[t]["type"] == "inspector", t)):
        mine = [r for r in runs if r["stem"] == stem]
        ids = {r["agent"] for r in mine if r.get("agent")}
        helped = {r.get("parent") for r in mine if r.get("parent")}
        rows = []
        for r in sorted(mine, key=lambda r: r.get("since") or 0):
            o = by_number.get(r.get("order")) or {}
            rows.append({"order": o.get("id") or r.get("order"), "task": o.get("task"), "repo": places.repo_of(rec, o) if o else None, "type": r.get("type"),
                         "since": r.get("since"), "helper": r.get("parent") in ids, "waits": r.get("agent") in helped})
        of = lambda i: by_number.get(i) or {}                                                                     # noqa: E731
        line = [{"order": of(c.get("order")).get("id") or c.get("order"), "task": of(c.get("order")).get("task"), "since": c["since"], "told": c.get("told")} for c in waiting if c["stem"] == stem]
        picked = [o["id"] for o in places.busy(rec, stem) if o["status"] == "picked" and o["id"] not in {r["order"] for r in rows + line}]
        held = s["held"].get(stem) or {"own": 0, "borrowed": 0}
        if not rows and not line and not picked:
            fold.append(stem)
            continue
        agents.append(dict(held, agent=stem, inspection=config.agents[stem]["type"] == "inspector", baseline=s["own"][stem], rows=rows,
                           waiting=sorted(line, key=lambda c: c["since"]), picked=[{"order": i, "task": rec.orders[i].get("task")} for i in sorted(picked, key=naming.sort_key)]))
    ruling, queued, rest = places.to_rule_now(config, rec, now=now)
    waits = [o["since"] for o in ruling + rest if o.get("since")]
    land = st.get("landing") or {}
    return {
        "now": now, "turning": places.turning(st, now), "stopped": still, "holding": holding, "most": mx, "uncounted": unread or st.get("uncounted"),
        "measured_since": log.get("since"),
        "counts": dict(s["states"], open=max(allowed, s["running"]), running=None if unread else s["running"], baseline=base, lent=s["lent"], in_line=s["in_line"],
                       waiting_since=min((c["since"] for c in waiting), default=None)),
        "why": _short(land, st.get("target") or 0, holding, base) if mx else None,
        "next": places.next_step(config, st, now) if mx and not still else None,
        "agents": agents, "folded": {"agents": fold, "places": sum(s["own"][t] for t in fold)},
        "reports": {"ruling": len(ruling), "queued": len(rest), "why": places.rulings_cap(config, now)[1], "longest_since": min(waits, default=None)}}


# ---------------------------------------------------------------- any past hour, from the lines

def spans(lines, until, part="places"):
    """Each capacity line with the time it stands for: [(line, from, to)], up to the next line, LINE_HOLDS at most (a
    watcher that stopped measured nothing), and no further than a halt or a shut gate (stops). A line that does
    not say its places by these states (one from before v2.0.0 counted orders), or the part of it asked for, is left out: not measured."""
    lines = sorted((l for l in lines if isinstance(l.get("t"), (int, float))), key=lambda l: l["t"])
    out = []
    for n, l in enumerate(lines):
        end = min(lines[n + 1]["t"] if n + 1 < len(lines) else until, l["t"] + max(LINE_HOLDS, l.get("gap") or 0), until)
        said = l.get(part)
        if isinstance(said, dict) and end > l["t"] and (part != "places" or "borrowed" in said):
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
    """The place-seconds of each stretch in `bounds`, from the lines: [{from, to, measured (seconds), own, borrowed, kept, free,
    agents: {agent: {own, borrowed}}}]."""
    out = [dict({s: 0.0 for s in STATES}, **{"from": a, "to": b, "measured": 0.0, "agents": {}})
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
            for s in STATES:
                c[s] += secs * (line["places"].get(s) or 0)
            for stem, h in (line.get("held") or {}).items():
                mine = c["agents"].setdefault(stem, {"own": 0.0, "borrowed": 0.0})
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


def happened(lines, steps, installs, since, until):
    """The period's own events, in order: [{t, text, release (an install's)}]: each pace hold and its lift, each change
    of the ceiling, the pool's steps (a run of them the same way, each within LINE_HOLDS of the one before, in one), each
    release installed."""
    out, last = [], {}
    for l in sorted((l for l in lines if isinstance(l.get("places"), dict) and "borrowed" in l["places"]), key=lambda l: l["t"]):
        if last and l.get("holding") != last.get("holding"):
            out.append({"t": l["t"], "text": "pace hold" if l.get("holding") else "hold lifted"})
        if last and l.get("max") != last.get("max"):
            up = (l.get("max") or 0) > (last.get("max") or 0)
            out.append({"t": l["t"], "text": "the most places %s to %d" % ("raised" if up else "lowered", l.get("max") or 0)})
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
            e["text"] = "places %d to %d" % (e.pop("was"), e.pop("to"))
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
    events, halted = count_events(config, first), stops(read_events(config, first - 86400))
    installs = fleetkit.read_installs(config)
    out = {}
    for name, unit, _ in RANGES:
        got = totals(lines + halted, bounds[name], now)
        since = bounds[name][0][0]
        hours = {s: sum(c[s] for c in got) / 3600.0 for s in STATES}
        whole = sum(hours.values())
        refused = [e for e in events if e["event"] == "refused" and e["t"] >= since]
        out[name] = {
            "unit": unit,
            "columns": [{"at": iso(c["from"], tz), "measured": round(c["measured"] / min(c["to"] - c["from"],
                                                                                        max(1.0, now - c["from"])), 3),
                         "places": {s: round(c[s] / c["measured"], 2) for s in STATES} if c["measured"] else None}
                        for c in got],
            "events": [dict({k: v for k, v in e.items() if k != "t"}, at=iso(e["t"], tz))
                       for e in happened(lines, steps, installs, since, now)],
            "totals": dict({s: round(hours[s], 1) for s in STATES}, open=round(whole, 1),
                           running_share=round(100 * (hours["own"] + hours["borrowed"]) / whole) if whole else None,
                           measured=any(c["measured"] for c in got), refused=len(refused),
                           started=sum(1 for e in events if e["event"] == "started" and e["t"] >= since))}
    return out


# ---------------------------------------------------------------- the exports

EVENT_COLS = ("t", "event", "agent", "order", "subagent", "type", "why")
HOUR_COLS = ("from", "agent", "open", "own", "borrowed", "kept", "free", "measured_minutes")


def count_events(config, since=None):
    """The count's log, as the exports and the screen read it: [{t, event, agent, order, subagent, type, why}]."""
    return count_rows(places.read_lines(seats.count.log_path(config), since))


def count_rows(lines):
    kinds, first = {}, {}
    out = []
    for e in lines:
        if e.get("event") == "taken":
            kinds[e.get("id")] = (e.get("entry") or {}).get("type")
        if e.get("event") in ("taken", "line") or e.get("event") == "ended" and e.get("again"):
            continue                              # it is on the record when the subagent starts
        if e.get("event") == "started" and e.get("again"):
            if e.get("agent") in first:           # no second start: it had another's place, and this is its own order (count.righted)
                first[e["agent"]].update(order=e.get("order"), type=kinds.get(e.get("id")) or first[e["agent"]]["type"])
            continue
        out.append({"t": e["t"], "event": e["event"], "agent": e.get("stem"), "order": e.get("order"), "subagent": e.get("agent"),
                    "type": e.get("type") or kinds.get(e.get("id")), "why": e.get("why")})
        if e["event"] == "started":
            first[e.get("agent")] = out[-1]
    return [e for e in out if e["event"] != "ended" or e["subagent"]]      # a place taken for a start that never came


def event_rows(events, lo, hi, tz):
    return [[iso(e["t"], tz)] + [e.get(k) or "" for k in EVENT_COLS[1:]] for e in events if lo <= e["t"] < hi]


def hour_rows(lines, lo, hi, tz, unit=3600, until=None):
    """Place-hours, an hour a stretch (or `unit` seconds): the factory's row (agent empty), and one for each agent that held a
    place. Nothing for a stretch not measured."""
    out, bounds, a = [], [], lo
    while a < hi:
        bounds.append((a, min(a + unit, hi)))
        a += unit
    h = lambda secs: round(secs / 3600.0, 3)                                                    # noqa: E731
    for c in totals(lines, bounds, min(hi, time.time() if until is None else until)):
        if not c["measured"]:
            continue
        at, mins = iso(c["from"], tz), round(c["measured"] / 60.0, 1)
        out.append([at, "", h(sum(c[s] for s in STATES))] + [h(c[s]) for s in STATES] + [mins])
        for stem, v in sorted(c["agents"].items()):
            out.append([at, stem, h(v["own"] + v["borrowed"]), h(v["own"]), h(v["borrowed"]), "", "", mins])
    return out
