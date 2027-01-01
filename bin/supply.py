"""supply.py -- v2.0.0 (part 4, K5): how many places the factory has, from what a place costs.

    places = the burn still wanted / what one place costs in an hour

The burn wanted is the points of the week left to the pace's ceiling, over the hours left to its reset. The cost is measured: the token ledger
(the monitor's history database) says what was used, the capacity record (bin/placelog.py) how many places ran, and the week's own meter how
many points a token was worth over the last seven days. The meter moves in whole points; a week of them is no guess, and the ledger moves with
every call. The cost holds all the factory used, so the agents that hold no place are paid for too.

The number moves by one, at most every places.move_minutes, and only when the answer is more than one away; never under the baselines, never
over places.most. A factory without a week of its own figures estimates: one place more each time while the week runs behind its pace line, one
less while it does not, and none while those it has are not all in use. While the ledger is silent with subagents running, the number
stays as it is. Standard library only.
"""
import bisect
import os
import sqlite3
import sys

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOUR, WEEK = 3600.0, 7 * 86400.0
RECENT = 48.0                 # the place-hours the cost is read over, the newest
POINTS_MIN = 5.0              # a week that moved less says nothing of what a token is worth
LONG = 86400.0                # ... and with none this long it is no ledger: the monitor is off, and the factory estimates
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
    first = now - WEEK
    hours = [(now - HOUR * (n + 1), now - HOUR * n) for n in range(168)][::-1]
    lines = places.read_lines(places.capacity_path(config), first - WEEK)
    # a week of its own: from the first line that says its places (an older kit's counted orders), within the two weeks read
    since = min((l["t"] for l in lines if "borrowed" in (l.get("places") or {})), default=now)
    days = (now - since) / 86400.0
    if days < 7:
        return {"why": "it has %s of its own figures yet, and a cost takes a week of them" % (
            "none" if days < 1 else "%d day%s" % (days, "" if int(days) == 1 else "s")), "stay": False}
    ran = placelog.totals(lines + placelog.stops(placelog.read_events(config, first - WEEK)), hours, now)
    tokens, newest, marked = _ledger(config, first)
    if tokens is None:
        return {"why": "the token ledger cannot be read (%s)" % newest, "stay": False}
    if now - newest >= LONG:
        return {"why": "the token ledger has held nothing new for a day", "stay": False}
    if ran[-1]["own"] + ran[-1]["borrowed"] > 0 and now - newest >= SILENT:
        return {"why": "the token ledger has said nothing for %d min while subagents ran" % ((now - newest) // 60), "stay": True}
    points, spent = worth(_meter(config, first), tokens, marked)
    if points < POINTS_MIN or not spent:
        return {"why": "the week's meter moved %d point%s in seven days, too few to say what a token is worth" % (points, "" if int(points) == 1 else "s"),
                "stay": False}
    by_hour = {}
    for t, w in tokens:
        n = int((t - first) // HOUR)
        by_hour[n] = by_hour.get(n, 0.0) + w
    got = used = 0.0
    for n in range(167, -1, -1):                              # the newest first; an hour counts for as much of it as was measured
        got += (ran[n]["own"] + ran[n]["borrowed"]) / HOUR
        used += by_hour.get(n, 0.0) * min(1.0, ran[n]["measured"] / HOUR)
        if got >= RECENT:
            break
    if got < 1:
        return {"why": "no place ran an hour in seven days", "stay": False}
    if used <= 0:
        return {"why": "the token ledger holds nothing for the hours the places ran", "stay": False}
    return {"cost": points / spent * used / got, "place_hours": round(got, 1), "points": round(points, 1), "days": 7}


def worth(samples, tokens, marked=()):
    """-> (the points the week's meter moved, the tokens spent meanwhile), over the stretches of readings the ledger covers: from its oldest row on,
    each in one week, and none over a minute whose rows are marked as wrong. In a stretch the meter moved from its first figure to its highest: two
    sessions' old figures in turn move nothing; a reset in the middle of the week starts it again."""
    import places
    marked, begins, parts = sorted(marked), min((t for t, _ in tokens), default=0.0), []
    for s in samples:
        if s[0] < begins - HOUR:
            continue
        last = parts[-1][-1] if parts else None
        n = bisect.bisect_right(marked, last[0] - 60) if last else 0
        if last is None or abs(last[2] - s[2]) >= HOUR or n < len(marked) and marked[n] < s[0]:
            parts.append([])
        parts[-1].append(s)
    times, sums = [t for t, _ in tokens], [0.0]
    for _, w in tokens:
        sums.append(sums[-1] + w)
    points = spent = 0.0
    for part in parts:
        at = min(range(len(part)), key=lambda i: part[i][1])
        before = max((x[1] for x in part[:at]), default=part[at][1])
        if not at or part[at][1] >= places.RESET_DROP or before - part[at][1] < places.RESET_DROP:
            points += max(x[1] for x in part) - part[0][1]
        else:
            points += before - part[0][1] + max(x[1] for x in part[at:]) - part[at][1]
        spent += sums[bisect.bisect_right(times, part[-1][0])] - sums[bisect.bisect_left(times, part[0][0])]
    return points, spent


def _open(config):
    import fleetfresh
    path = fleetfresh.history_db(config)
    if not os.path.isfile(path):
        raise sqlite3.Error("no history database")
    return sqlite3.connect("file:%s?mode=ro" % path, uri=True, timeout=5)


def _ledger(config, since):
    """-> ([(the minute's time, weighted tokens)] in time order, the newest row's time, the minutes marked as wrong), or (None, why, None)."""
    sys.path[:0] = [p for p in (os.path.join(KIT, "monitor", "collector"),) if p not in sys.path]
    try:
        import efficiency
        efficiency.CACHE_LIFETIME.update(config.monitor.get("cache_lifetime") or {})
        con = _open(config)
        try:
            rows = con.execute("SELECT minute, sub != '', model, weighted_only, SUM(input), SUM(output), SUM(cache_read), SUM(cache_write), SUM(w) FROM ledger "
                               "WHERE minute >= ? AND marked = 0 GROUP BY minute, sub != '', model, weighted_only ORDER BY minute", (int(since // 60),)).fetchall()
            marked = [m * 60.0 for m, in con.execute("SELECT DISTINCT minute FROM ledger WHERE minute >= ? AND marked != 0", (int(since // 60),))]
        finally:
            con.close()
    except (sqlite3.Error, OSError, ImportError) as e:
        return None, e, None
    kinds, models, out = config.monitor["token_weights"], config.monitor["model_weights"], []
    for minute, sub, model, only, i, o, cr, cw, w in rows:
        out.append((minute * 60.0, efficiency.weigh({"sub": "s" if sub else "", "model": model, "weighted_only": only, "input": i, "output": o,
                                                     "cache_read": cr, "cache_write": cw, "w": w}, kinds, models)))
    return out, max((t for t, _ in out), default=0.0), marked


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
    """The places an order holds while a subagent of its room's runs (not the inspection's, which rules it), the mean over seven days: 1.0 until
    there is something to go by."""
    import seats
    try:
        events = sorted(seats.count.lines(seats.count.log_path(config), now - WEEK), key=lambda e: e["t"])
    except (OSError, ValueError, KeyError):
        return 1.0
    open_, held, ran = {}, 0.0, 0.0
    last = {}
    for e in events:
        oid, i = e.get("order"), e.get("id")
        if not oid or (config.agents.get(e.get("stem")) or {}).get("type") != "room" or e.get("event") not in ("taken", "started", "ended") or not i:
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


def in_use(config, rec):
    """The places held or asked for now: an order in work counts as one between its subagents too."""
    import places
    import seats
    runs, line, _ = seats.counted(config)
    held = seats.count.load(runs) if rec is None else sum(places.load(config, rec, s, runs) for s in places.rooms(config) + places.inspectors(config))
    return held + sum(c.get("n") or 1 for c in line)


# ---------------------------------------------------------------- the watcher's turn

def turn(config, st, land, base, most, now, rec=None):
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
        late, full = behind(land), in_use(config, rec) >= have
        want = max(base, min(most, have + (1 if late and full else 0 if late else -1)))
        why = "an estimate, as %s: the week is %s its pace line%s" % (cost["why"], "behind" if late else "not behind", "" if full or not late else
                                                                      ", and there is no work for more places")
    want, due = max(base, min(most, want)), not st.get("moved") or not 0 <= now - st["moved"] < gap
    st["estimating"] = land is not None and not cost.get("cost") and not cost.get("stay")
    new = move(have, want, base, most, due) if not st["estimating"] else want if due else have
    if new != have:
        st["moved"] = now
    return new, want, why
