"""seats.py -- v2.0.0 (part 4, K3 and K4): the places the running subagents hold, for the kit's own side of the count.

hooks/place_count/count.py counts them and refuses one past the limit; this reads what it keeps, for the pick (bin/places.py), and does the
watcher's part each turn: it frees the places nobody holds any more, tells an agent in line that a place is free for it, and says how the orders
rank. Standard library only.
"""
import os
import sys
import time

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [p for p in (os.path.join(KIT, "hooks", "place_count"),) if p not in sys.path]
import count  # noqa: E402

FREE_LINE = "A place is free for %s: start its subagent now. It is kept for you for %d minutes."


def running(config):
    """The subagents that run, or [] where the count cannot be read: the hook then lends nothing, and Health says so (turn)."""
    try:
        return count.read(config)["running"]
    except (count.Unreadable, OSError):
        return []


def waiting(config):
    """Who stands in line for a place."""
    try:
        return count.read(config)["waiting"]
    except (count.Unreadable, OSError):
        return []


def turn(config, now):
    """The watcher's look at the count: what has ended is freed. -> why it cannot be read, or None."""
    try:
        with count.locked(config):
            state = count.read(config)
            events = count.sweep(config, state, now)
            if events or state.get("read_back"):
                count.write(config, state, events, now)
        return None
    except (count.Unreadable, OSError) as problem:
        return str(problem)


def ranks(config, rec):
    """{order: [0 goal work or 1 punch list, less its score]}: how the hook orders those that wait for a place."""
    import closing
    import places
    import score
    table = score.table(config, rec) if score.on(config) else {}
    return {o["id"]: [closing.tier(rec, o), -((table.get(o["id"]) or {}).get("total") or 0)] for o in rec.orders.values()
            if places.is_work(o) and o.get("status") in ("open", "picked", "reported")}


def in_front(config, now=None):
    """The claims a place is free for now, the first in line first: [claim]."""
    now = time.time() if now is None else now
    st = count.watched(config, now)
    if st is None or st.get("holding"):
        return []
    try:
        state = count.read(config)
    except (count.Unreadable, OSError):
        return []
    free = st["places"] - count.load(state["running"])
    return sorted(state["waiting"], key=lambda c: count.rank(c, state["running"], config))[:max(0, free)]


def said(config, claim, now):
    """The agent was told of this claim's place: it is kept places.claim_minutes from now."""
    with count.locked(config):
        state = count.read(config)
        for c in state["waiting"]:
            if (c["stem"], c.get("order"), c["since"]) == (claim["stem"], claim.get("order"), claim["since"]):
                c["told"] = now
                count.write(config, state, [{"event": "told", "stem": c["stem"], "order": c.get("order")}], now)


def tells(config, now, send, may):
    """Each agent whose place is free is told once, when its turn is over (may). -> [(stem, what)]."""
    out, done = [], set()
    for c in in_front(config, now):
        stem = c["stem"]
        if c.get("told") or stem in done or stem not in config.agents:
            continue
        why = may(stem)
        if why:
            out.append((stem, "not told of its free place, %s" % why))
            continue
        done.add(stem)
        got = send(stem, FREE_LINE % (c.get("order") or "what you asked for", config.places["claim_minutes"]))
        import theloop
        if theloop.went_in(got):
            said(config, c, now)
            out.append((stem, "told a place is free for %s" % (c.get("order") or "a subagent")))
        else:
            out.append((stem, "not told of its free place, the line did not go in (%s)" % theloop.not_in(got)))
    return out
