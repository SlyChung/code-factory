"""supply.py -- v2.0.0 (part 4, K5): how many places the factory has, from what a place costs.

    places = the burn still wanted / what one place costs in an hour

The burn wanted is the points of the week left to the pace's ceiling, over the hours left to its reset. The cost is measured: the token ledger
(the monitor's history database) says what was used, the capacity record (bin/placelog.py) how many places ran, and the week's own meter how
many points a token was worth over the last seven days. The meter moves in whole points; a week of them is no guess, and the ledger moves with
every call. The cost holds all the factory used, so the agents that hold no place are paid for too.

The number moves by one, at most every places.move_minutes, and only when the answer is more than one away; never under the baselines, never
over places.most. A factory without a week of its own figures estimates: one place more each time while the week runs behind its pace line, one
less while it does not. While the ledger is silent with subagents running, the number stays as it is. Standard library only.
"""
import os
import sqlite3
import sys

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOUR, WEEK = 3600.0, 7 * 86400.0
RECENT = 48.0                 # the place-hours the cost is read over, the newest
POINTS_MIN = 5.0              # a week that moved less says nothing of what a token is worth
SILENT = 3600                 # a ledger with no row this long, while subagents run, is not read


def wanted(used, ceiling, hours_left, cost):
    """The places the week still has room for, before the bounds."""
    return max(0.0, ceiling - used) / max(hours_left, 0.01) / cost


def move(have, want, base, most, since):
    """The places now: `have`, or one nearer to `want`. since: whether the last move is places.move_minutes ago."""
    have, want = max(base, min(most, have)), max(base, min(most, want))
    if not since or abs(want - have) <= 1:
        return have
    return have + (1 if want > have else -1)


def behind(land):
    """Whether the week runs behind its pace line; with no line (gate.pace off), behind an even week's."""
    line = land.get("line")
    if line is None:
        line = (land.get("ceiling") or 0) * max(0.0, 1 - land["hours_left"] / 168.0)
    return not land.get("holding") and land["used"] < line


# ---------------------------------------------------------------- what is measured

def figures(config, now):
    """-> {"cost": points a place costs in an hour, "place_hours", "points", "days"}, or {"why": why it is not measured, "stay": whether the places
    stay as they are meanwhile rather than be estimated}."""
    import placelog
    import places
    since = placelog.read_state(config).get("since")
    days = 0.0 if not since else (now - since) / 86400.0
    if days < 7:
        return {"why": "it has %s of its own figures yet, and a cost takes a week of them" % (
            "none" if days < 1 else "%d day%s" % (days, "" if int(days) == 1 else "s")), "stay": False}
    first = now - WEEK
    hours = [(now - HOUR * (n + 1), now - HOUR * n) for n in range(168)]
    lines = places.read_lines(places.capacity_path(config), first - HOUR) + placelog.stops(placelog.read_events(config, first - HOUR))
    ran = [(t["own"] + t["borrowed"]) / HOUR for t in reversed(placelog.totals(lines, hours[::-1], now))]            # the newest hour first
    tokens, newest = _ledger(config, first)
    if tokens is None:
        return {"why": "the token ledger cannot be read (%s)" % newest, "stay": False}
    if ran[0] > 0 and now - newest >= SILENT:
        return {"why": "the token ledger has said nothing for %d min while subagents ran" % ((now - newest) // 60), "stay": True}
    samples = _meter(config, first)
    points = sum(max(0.0, b[1] - a[1]) for a, b in zip(samples, samples[1:]) if abs(a[2] - b[2]) < HOUR)
    spent = sum(w for t, w in tokens if samples and samples[0][0] <= t <= samples[-1][0])
    if points < POINTS_MIN or not spent:
        return {"why": "the week's meter moved %d point%s in seven days, too few to say what a token is worth" % (points, "" if int(points) == 1 else "s"),
                "stay": False}
    got, back = 0.0, now
    for (a, _), n in zip(hours, ran):
        got, back = got + n, a
        if got >= RECENT:
            break
    if got < 1:
        return {"why": "no place ran an hour in seven days", "stay": False}
    cost = points / spent * sum(w for t, w in tokens if t >= back) / got
    if cost <= 0:
        return {"why": "the token ledger holds nothing for the hours the places ran", "stay": True}
    return {"cost": cost, "place_hours": round(got, 1), "points": round(points, 1), "days": 7}


def _open(config):
    import fleetfresh
    path = fleetfresh.history_db(config)
    if not os.path.isfile(path):
        raise sqlite3.Error("no history database")
    return sqlite3.connect("file:%s?mode=ro" % path, uri=True, timeout=5)


def _ledger(config, since):
    """-> ([(the minute's time, weighted tokens)], the newest row's time), or (None, why)."""
    sys.path[:0] = [p for p in (os.path.join(KIT, "monitor", "collector"),) if p not in sys.path]
    try:
        import efficiency
        efficiency.CACHE_LIFETIME.update(config.monitor.get("cache_lifetime") or {})
        con = _open(config)
        try:
            rows = con.execute("SELECT minute, sub != '', model, weighted_only, SUM(input), SUM(output), SUM(cache_read), SUM(cache_write), SUM(w) FROM ledger "
                               "WHERE minute >= ? AND marked = 0 GROUP BY minute, sub != '', model, weighted_only", (int(since // 60),)).fetchall()
        finally:
            con.close()
    except (sqlite3.Error, OSError, ImportError) as e:
        return None, e
    kinds, models, out = config.monitor["token_weights"], config.monitor["model_weights"], []
    for minute, sub, model, only, i, o, cr, cw, w in rows:
        out.append((minute * 60.0, efficiency.weigh({"sub": "s" if sub else "", "model": model, "weighted_only": only, "input": i, "output": o,
                                                     "cache_read": cr, "cache_write": cw, "w": w}, kinds, models)))
    return out, max((t for t, _ in out), default=0.0)


def _meter(config, since):
    """The week's meter as the monitor read it: [(t, points used, resets_at)], oldest first."""
    try:
        con = _open(config)
        try:
            return con.execute("SELECT t, used_pct, resets_at FROM usage_samples WHERE t >= ? ORDER BY t", (since,)).fetchall()
        finally:
            con.close()
    except (sqlite3.Error, OSError):
        return []


def an_order_takes(config, now):
    """The places an order holds while a subagent of it runs, the mean over seven days: 1.0 until there is something to go by."""
    import seats
    try:
        events = sorted(seats.count.lines(seats.count.log_path(config), now - WEEK), key=lambda e: e["t"])
    except (OSError, ValueError, KeyError):
        return 1.0
    open_, held, ran = {}, 0.0, 0.0
    last = {}
    for e in events:
        oid, i = e.get("order"), e.get("id")
        if not oid or e.get("event") not in ("taken", "started", "ended") or not i:
            continue
        mine, t = open_.setdefault(oid, {}), e["t"]
        if mine:
            n = seats.count.load(list(mine.values()))
            held, ran = held + n * (t - last[oid]), ran + (t - last[oid] if n else 0)
        last[oid] = t
        if e["event"] == "taken":
            mine[i] = dict(e["entry"])
        elif e["event"] == "started" and i in mine:
            mine[i]["agent"] = e.get("agent")
        elif e["event"] == "ended":
            mine.pop(i, None)
    return max(1.0, held / ran) if ran >= HOUR else 1.0


# ---------------------------------------------------------------- the watcher's turn

def turn(config, st, land, base, most, now):
    """What the places are now, from the state `st` (places.json), which keeps what this goes by: `target`, `moved` (when it last moved), `cost`
    (figures, read once in places.move_minutes) and `takes`. land: places.reading's answer, or None. -> (places, the
    target, why in words)."""
    gap = config.places["move_minutes"] * 60
    have = st["places"] if type(st.get("places")) is int else base
    have = max(base, min(most, have))
    cost = st.get("cost") if isinstance(st.get("cost"), dict) else None
    if cost is None or not 0 <= now - (cost.get("t") or 0) < gap:
        cost = dict(figures(config, now), t=now)
        st["takes"] = round(an_order_takes(config, now), 2)
    st["cost"] = cost
    if land is None:
        want, why = base, "no weekly reading: the baselines"
    elif land["age"] >= SILENT:                               # a meter nothing writes any more is no slow week
        want, why = have, "the week's meter has said nothing for %d min: as many as before" % (land["age"] // 60)
        cost = dict(cost, stay=True)
    elif cost.get("cost"):
        n = wanted(land["used"], land["ceiling"] or 0, land["hours_left"], cost["cost"])
        want = int(min(most, n))
        why = "the week has %.2f points an hour left to use, and a place costs %.3f" % (max(0.0, (land["ceiling"] or 0) - land["used"]) / max(
            land["hours_left"], 0.01), cost["cost"])
    elif cost.get("stay"):
        want, why = have, cost["why"] + ": as many as before"
    else:
        late = behind(land)
        want = max(base, min(most, have + (1 if late else -1)))
        why = "an estimate, as %s: the week is %s its pace line" % (cost["why"], "behind" if late else "not behind")
    want, due = max(base, min(most, want)), not st.get("moved") or not 0 <= now - st["moved"] < gap
    st["estimating"] = land is not None and not cost.get("cost") and not cost.get("stay")
    new = move(have, want, base, most, due) if not st["estimating"] else want if due else have
    if new != have:
        st["moved"] = now
    return new, want, why
