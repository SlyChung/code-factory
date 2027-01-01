"""supply.py -- v2.0.0 (part 4, K5): how many places the factory has, from what a place costs.

    places = the burn still wanted / what one place costs in an hour

The burn wanted is the points of the week left to the pace's ceiling, over the hours left to its reset. The cost is measured: the token ledger
(the monitor's history database) says what was used, the capacity record (bin/placelog.py) how many places ran, and the week's own meter how
many points a token was worth over the last seven days. The meter moves in whole points; a week of them is no guess, and the ledger moves with
every call. The cost holds all the factory used while
a subagent ran, so the agents that hold no place are paid for too; what they use in a quiet stretch makes no place dearer.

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
PAUSE = 600.0                 # no row for less than this is a pause between two calls
STAYS = 6                     # the readings that say whether a jump of the meter's stays
LONG = 86400.0                # ... and with none this long it is no ledger: the monitor is off, and the factory estimates
SILENT = 3600                 # a ledger with no row this long, while subagents run, is not read


def wanted(used, ceiling, hours_left, cost):
    """The places the week still has room for, before the bounds."""
    return max(0.0, ceiling - used) / max(hours_left, 0.01) / cost


def move(have, want, base, most, since):
    """The places now: `have`, or one nearer to `want`, the answer before its bounds: one place from a bound, an answer past it is more than one
    away. since: whether the last move is places.move_minutes ago."""
    have = max(base, min(most, have))
    if not since or abs(want - have) <= 1:
        return have
    return max(base, min(most, have + (1 if want > have else -1)))


def behind(land):
    """Whether the week runs behind its pace line; with no line (gate.pace off), behind an even week's."""
    line = land.get("line")
    if line is None:
        line = (land.get("ceiling") or 0) * max(0.0, 1 - land["hours_left"] / 168.0)
    return not land.get("holding") and land["used"] < line


# ---------------------------------------------------------------- what is measured

def figures(config, now):
    """-> {"cost": points a place costs in an hour, "place_hours", "points", "days"}, or {"why": why it is not measured, "stay": whether the places
    stay as they are meanwhile rather than be estimated, "failed": whether the database is there and cannot be read}."""
    import placelog
    import places
    first = now - WEEK
    lines = places.read_lines(places.capacity_path(config), first - WEEK)
    # a week of its own: from the first line that says its places (an older kit's counted orders), within the two weeks read
    since = min((l["t"] for l in lines if "borrowed" in (l.get("places") or {})), default=now)
    days = (now - since) / 86400.0
    if days < 7:
        return {"why": "it has %s of its own figures yet, and a cost takes a week of them" % (
            "none" if days < 1 else "%d day%s" % (days, "" if int(days) == 1 else "s")), "stay": False}
    tokens, newest, marked = _ledger(config, first)
    meter = _meter(config, first) if tokens is not None else None
    if meter is None:
        there = os.path.isfile(_path(config))
        return {"why": "the token ledger cannot be read (%s)" % (newest if tokens is None else "the week's readings"), "stay": there, "failed": there}
    if now - newest >= LONG:
        return {"why": "the token ledger has held nothing new for a day", "stay": False}
    lines += placelog.stops(placelog.read_events(config, first - WEEK))
    ran = placelog.totals(lines, [(now - HOUR, now)], now)
    if ran[-1]["own"] + ran[-1]["borrowed"] > 0 and now - newest >= SILENT:
        return {"why": "the token ledger has said nothing for %d min while subagents ran" % ((now - newest) // 60), "stay": True}
    spans = placelog.spans(lines, now)
    holes = unread(tokens, marked, now, spans)
    points, spent = worth(meter, tokens, holes)
    if points < POINTS_MIN or not spent:
        return {"why": "the week's meter moved %d point%s in seven days, too few to say what a token is worth" % (points, "" if int(points) == 1 else "s"),
                "stay": False}
    got = used = 0.0
    tokens_of = _spent(tokens)
    for line, a, b in reversed(spans):                  # the newest first, and the tokens of the time that was measured alone
        for a, b in between(max(a, first), b, holes) if _places(line) else ():
            got += (b - a) / HOUR * _places(line)
            used += tokens_of(a, b)
        if got >= RECENT:
            break
    if got < 1:
        return {"why": "no place ran an hour in seven days", "stay": False}
    if used <= 0:
        return {"why": "the token ledger holds nothing for the hours the places ran", "stay": False}
    return {"cost": points / spent * used / got, "place_hours": round(got, 1), "points": round(points, 1), "days": 7}


def unread(tokens, marked, now, ran=()):
    """The spans the ledger says nothing true of, in time order: before its oldest row and after its newest, where it has no row for SILENT, or for less
    while the places ran an hour between them, and the minutes whose rows are marked as wrong. No cost is read over them: a collector that was down
    measured nothing. ran: the spans the capacity record says [(line, from, to)]."""
    starts = [a for _, a, _ in ran]

    def silent(a, b):
        if b - a >= SILENT or b - a < PAUSE:
            return b - a >= SILENT
        these = ran[max(0, bisect.bisect_right(starts, a) - 1):bisect.bisect_left(starts, b)]
        return sum(_places(line) * max(0, min(b, y) - max(a, x)) for line, x, y in these) >= HOUR
    times = sorted({t for t, _ in tokens})
    if not times:
        return [(0.0, now)]
    got = [(0.0, times[0])] + [(a + 60, b) for a, b in zip(times, times[1:]) if silent(a + 60, b)] + [(times[-1] + 60, now)]
    out = []
    for a, b in sorted(got + [(m, m + 60) for m in marked]):
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(b, out[-1][1]))
        elif b > a:
            out.append((a, b))
    return out


def _places(line):
    return sum(line["places"].get(k) or 0 for k in ("own", "borrowed"))


def between(a, b, holes):
    """The parts of a span that no hole covers: [(from, to)], in time order."""
    out = []
    for x, y in holes[bisect.bisect_right([h[1] for h in holes], a):]:
        if x >= b:
            break
        if x > a:
            out.append((a, x))
        a = y
    return out + [(a, b)] if a < b else out


def climb(samples):
    """-> [(t, the points used since the first, resets_at)], of the true readings alone. The week's meter only rises, and every session writes the
    figure of its own last response: one under the newest is old, and so is one of a week before. A fall of RESET_DROP that the readings after it stay
    at is a reset in the middle of the week, unless they come back to where it was; a rise of RESET_DROP that they do not stay at is a figure from before it. Where they do stay, and the one
    before stood minutes ago, it was that one that was old: no week moves so far in so short a time."""
    import places
    drop, out, top, was, points = places.RESET_DROP, [], None, None, 0.0

    def stays(n, holds):
        after = [s[1] for s in samples[n:n + STAYS] if abs(s[2] - samples[n][2]) < HOUR]
        return 2 * sum(map(holds, after)) > len(after)
    for n, (t, x, week) in enumerate(samples):
        if top is None or week - out[-1][2] >= HOUR:
            was = None
        elif out[-1][2] - week >= HOUR:
            continue
        elif x < top:
            if not (top - x >= drop and stays(n, lambda y: top - y >= drop)):
                continue
            was = top
        elif x - top < drop:
            points += x - top
        elif not stays(n, lambda y: y > x - drop):
            continue
        elif was is not None and x > was - drop:              # no reset: one old session alone wrote for a while
            points, was = points + max(0, x - was), None
        elif t - out[-1][0] >= SILENT:
            points += x - top
        top = x
        out.append((t, points, week))
    return out


def worth(samples, tokens, holes=()):
    """-> (the points the week's meter moved, the tokens spent meanwhile), over the stretches of readings with no hole of the ledger's between two of
    them, each in one week."""
    ends, parts = [b for _, b in holes], []
    for s in climb(samples):
        last = parts[-1][-1] if parts else None
        n = bisect.bisect_right(ends, last[0]) if last else 0
        if last is None or s[2] - last[2] >= HOUR or n < len(holes) and holes[n][0] < s[0]:
            parts.append([])
        parts[-1].append(s)
    spent = _spent(tokens)
    return sum(p[-1][1] - p[0][1] for p in parts), sum(spent(p[0][0], p[-1][0]) for p in parts)


def _spent(tokens):
    """-> f(a, b): the tokens of the minutes from a to b."""
    times, sums = [t for t, _ in tokens], [0.0]
    for _, w in tokens:
        sums.append(sums[-1] + w)
    return lambda a, b: sums[bisect.bisect_left(times, b)] - sums[bisect.bisect_left(times, a)]


def _path(config):
    import fleetfresh
    return fleetfresh.history_db(config)


def _open(config):
    path = _path(config)
    if not os.path.isfile(path):
        raise sqlite3.Error("no history database")
    return sqlite3.connect("file:%s?mode=ro" % path, uri=True, timeout=5)


def _ledger(config, since):
    """-> ([(the minute's time, weighted tokens)] in time order, the newest row's time, the minutes marked as wrong), or (None, why, None).
    A row of calls alone is none: what they used did not arrive."""
    sys.path[:0] = [p for p in (os.path.join(KIT, "monitor", "collector"),) if p not in sys.path]
    try:
        import efficiency
        import history_store
        efficiency.CACHE_LIFETIME.update(config.monitor.get("cache_lifetime") or {})
        con = _open(config)
        try:
            rows = con.execute("SELECT minute, sub != '', model, weighted_only, SUM(input), SUM(output), SUM(cache_read), SUM(cache_write), SUM(w) FROM ledger "
                               "WHERE minute >= ? AND marked = 0 AND %s GROUP BY minute, sub != '', model, weighted_only ORDER BY minute"
                               % history_store._HAS_TOKENS, (int(since // 60),)).fetchall()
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
    """The week's meter as the monitor read it: [(t, points used, resets_at)], oldest first; None: it cannot be read."""
    try:
        con = _open(config)
        try:
            return con.execute("SELECT t, used_pct, resets_at FROM usage_samples WHERE t >= ? ORDER BY t", (since,)).fetchall()
        finally:
            con.close()
    except (sqlite3.Error, OSError):
        return None


def an_order_takes(config, now):
    """The places an order holds while a subagent of its room's runs (not the inspection's, which rules it), the mean over seven days: 1.0 until
    there is something to go by."""
    import seats
    try:
        events = sorted(seats.count.lines(seats.count.log_path(config), now - WEEK), key=lambda e: e["t"])
    except (OSError, ValueError, KeyError):
        return 1.0
    live, last, held, ran = {}, {}, 0.0, 0.0
    for e in events:
        t, one = e["t"], live.get(e.get("id"))
        if e.get("event") == "taken" and isinstance(e.get("entry"), dict):
            one = dict(e["entry"])
            if (config.agents.get(one.get("stem")) or {}).get("type") != "room":
                continue
        elif one is None or e.get("event") not in ("started", "ended"):
            continue
        for oid in {one.get("order"), e.get("order") or one.get("order")} - {None}:       # a late start says its order only then (count.replay)
            mine = [r for r in live.values() if r.get("order") == oid]
            if mine:
                held, ran = held + seats.count.load(mine) * (t - last[oid]), ran + t - last[oid]
            last[oid] = t
        if e["event"] == "ended":
            live.pop(e["id"])
        else:
            one.update({k: e[k] for k in ("agent", "order", "parent") if k in e})
            live[e["id"]] = one
    return max(1.0, held / ran) if ran >= HOUR else 1.0


def in_use(config, rec, now=None):
    """The places held, asked for or kept for an agent now, as the pick reckons them (places.share): an order in work has one between its subagents
    too, and the inspection its own while reports wait."""
    import places
    import seats
    runs, line, _ = seats.counted(config)
    if rec is None:
        return seats.count.load(runs) + sum(c.get("n") or 1 for c in line)
    return sum(places.share(config, rec, 0, now)["wants"].values())


# ---------------------------------------------------------------- the watcher's turn

def turn(config, st, land, base, most, now, rec=None):
    """What the places are now, from the state `st` (places.json), which keeps what this goes by: `target`, `moved` (when it last moved), `cost`
    (figures, read once in places.move_minutes), `answer` (the target before its bounds) and `takes`. land: places.reading's answer, or None. -> (places, the
    target, why in words)."""
    gap = config.places["move_minutes"] * 60
    have = st["places"] if type(st.get("places")) is int else base
    have = max(base, min(most, have))
    cost = st.get("cost") if isinstance(st.get("cost"), dict) else None
    if cost is None or not 0 <= now - (cost.get("t") or 0) < gap:
        last, cost = cost or {}, dict(figures(config, now), t=now)
        if cost.get("failed"):                                # locked for a moment: as many as before; for a day, it is no ledger
            cost["since"] = last.get("since") or now
            cost["stay"] = 0 <= now - cost["since"] < LONG
        st["takes"] = round(an_order_takes(config, now), 2)
    st["cost"] = cost
    if land is None:                                          # down by one each time too (the brief): one reading missed is no spent week
        want, why = base - 1, "no weekly reading: down to the baselines"
    elif land["age"] >= SILENT:                               # a meter nothing writes any more is no slow week
        want, why = have, "the week's meter has said nothing for %d min: as many as before" % (land["age"] // 60)
        cost = dict(cost, stay=True)
    elif cost.get("cost"):
        n = wanted(land["used"], land["ceiling"] or 0, land["hours_left"], cost["cost"])
        want = int(n)
        why = "the week has %.2f points an hour left to use, and a place costs %.3f" % (max(0.0, (land["ceiling"] or 0) - land["used"]) / max(
            land["hours_left"], 0.01), cost["cost"])
    elif cost.get("stay"):
        want, why = have, cost["why"] + ": as many as before"
    else:
        late, full = behind(land), in_use(config, rec, now) >= have
        want = max(base, min(most, have + (1 if late and full else 0 if late else -1)))
        why = "an estimate, as %s: the week is %s its pace line%s" % (cost["why"], "behind" if late else "not behind", "" if full or not late else
                                                                      ", and there is no work for more places")
    answer, want, due = want, max(base, min(most, want)), not st.get("moved") or not 0 <= now - st["moved"] < gap
    st["estimating"] = land is not None and not cost.get("cost") and not cost.get("stay")
    new = move(have, answer, base, most, due) if not st["estimating"] else want if due else have
    st["answer"] = answer                                     # places.next_step says the next move by it
    if new != have:
        st["moved"] = now
    return new, want, why
