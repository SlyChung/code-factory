"""seats.py -- v2.0.0 (part 4, K3 and K4): the places the running subagents hold, for the kit's own side of the count.

hooks/place_count/count.py counts them and refuses one past the limit; this reads what it keeps, for the pick (bin/places.py), and does the
watcher's part each turn: it frees the places nobody holds any more, tells an agent in line that a place is free for it, and says how the orders
rank. Standard library only.
"""
import os
import sys
import time

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [p for p in (os.path.join(KIT, "hooks", "place_count"), os.path.join(KIT, "hooks")) if p not in sys.path]
import count  # noqa: E402
import names as naming  # noqa: E402

TIDY_LINE = "A place is free for your housekeeping: run factory housekeep start now. It is kept for you for %d minutes."
FREE_LINE = "A place is free for %s: start its subagent now. It is kept for you for %d minutes."


def counted(config):
    """-> (the subagents that run, who stands in line, why neither can be told: None where they can)."""
    try:
        state = count.read(config)
        return state["running"], state["waiting"], None
    except (count.Unreadable, OSError) as problem:
        return [], [], str(problem)


def live(config, now, silent=False):
    """The agents with a subagent that runs by the count, each looked at again as the sweep would (count.sweep): the watcher's turn, which frees
    one that is over, may not have come by. silent: one that has only said nothing for long is among them."""
    runs = counted(config)[0]
    known = {r.get("agent") for r in runs}

    def over(r):
        why = count.gone(r, now, config.places["silent_minutes"])
        agent = why == "never started" and count.started_as(r, known)
        if agent:                                 # it started, and its SubagentStart was not heard
            why = count.gone(dict(r, agent=agent), now, config.places["silent_minutes"])
        return why and not (silent and why.startswith("silent"))
    return {r["stem"] for r in runs if not over(r)}


def running(config):
    """The subagents that run, or [] where the count cannot be read: the hook then lends nothing, and Health says so (turn)."""
    return counted(config)[0]


def waiting(config):
    """Who stands in line for a place."""
    return counted(config)[1]


def by_number(rec):
    """{wo27: the order}: the count knows an order by its number alone, as a description names it."""
    return {naming.short(i): o for i, o in rec.orders.items()}


def answered(config, c, orders):
    """Whether a claim's order needs its agent's subagent no more: its own is neither open nor picked, one the inspector rules is ruled. Another
    agent's order that a room's subagent only names (a scout's "see how wo12 stores it") says nothing of it."""
    o = orders.get(c.get("order"))
    own = o is not None and o.get("agent") == c["stem"] and o.get("kind") != "met"      # a `met` check is the inspector's to rule, in its own name
    if o is None or not own and (config.agents.get(c["stem"]) or {}).get("type") != "inspector":
        return False
    return o.get("status") not in (("open", "picked") if own else ("reported",))


def turn(config, now, rec=None):
    """The watcher's look at the count: what has ended is freed, and a claim nobody needs dropped. -> why it cannot be read, or None."""
    import housekeep
    import placelog
    import places
    last = places.read_state(config).get("t")     # whether the watcher stood still until this turn: a halt, a shut gate, or it was down
    log = placelog.read_state(config)
    gap = isinstance(last, (int, float)) and places.stopped(last, now)
    stood = max(log.get("stopped_at") or 0 if log.get("stopped") else 0, last if gap else 0)
    try:
        with count.locked(config):
            state = count.read(config)
            for c in state["waiting"] if stood else ():       # it could not take the place up: one told before the stop is told again
                if (c.get("told") or 0) <= stood:
                    c.pop("told", None)
            gone = [c for c in state["waiting"] if c["stem"] not in config.agents]        # retired while it stood in line
            state["waiting"] = [c for c in state["waiting"] if c not in gone]
            events = count.sweep(config, state, now) + [
                {"event": "dropped", "stem": c["stem"], "order": c.get("order"), "why": "its agent is retired"} for c in gone]
            orders = by_number(rec) if rec is not None and state["waiting"] else {}
            seen = False
            busy = {o.get("agent") for o in orders.values() if o.get("status") in housekeep.LIVE}
            for c in list(state["waiting"]) if orders else ():
                if c.get("tidy"):
                    if c["stem"] in busy:         # housekeeping is for a list with nothing open
                        state["waiting"].remove(c)
                        seen = True
                elif not answered(config, c, orders):
                    seen, c["live"] = seen or not c.get("live"), True
                elif c.get("live"):               # its order moved on since; one asked for a finished order from the start is told as any
                    state["waiting"].remove(c)
                    events.append({"event": "dropped", "stem": c["stem"], "order": c.get("order"), "why": "its order needs none now"})
            if events or seen or stood or state.get("read_back"):
                count.write(config, state, events, now)
        return None
    except (count.Unreadable, OSError) as problem:
        return str(problem)


def refused(config, rec, stem, runs, line, goal_only=False):
    """The subagents of this agent's that stand in line past what it holds (refusals)."""
    return sum(refusals(config, rec, stem, runs, line, goal_only).values())


def refusals(config, rec, stem, runs, line, goal_only=False):
    """{the order's number, or None: how many of its subagents stand in line past what it holds}: an order picked with nothing running has a place in its room's
    load already (places.load). goal_only: must-finish work's (closing.demand)."""
    import closing
    import places
    busy, orders, total = {r.get("order") for r in runs if r["stem"] == stem}, by_number(rec), {}
    for c in line:
        o = orders.get(c.get("order"))
        if c["stem"] != stem or goal_only and (o is None or closing.tier(rec, o)):
            continue
        idle = o is not None and o.get("agent") == stem and o.get("status") == "picked" and c["order"] not in busy and stem not in places.inspectors(config)
        total[c.get("order")] = total.get(c.get("order"), 0) + max(0, (c.get("n") or 1) - idle)
    return total


def no_place(config, stem, now):
    """Why a room's housekeeper would be refused now, and the room stands in line for it, and is told; or None: the place is kept for it from
    now, as one it was told of. A count that cannot be read leaves it to the hook."""
    new = {"stem": stem, "agent": None, "parent": None, "helper": False, "order": None, "since": now}
    try:
        with count.locked(config):
            state = count.read(config)
            why = count.may_start(config, state, stem, new, count.watched(config, now))
            if why and why[1]:
                mine = [c for c in state["waiting"] if c["stem"] == stem]
                for c in mine:
                    c.pop("told", None)           # another has the place it was told of: it is told again
                if not any(c.get("order") is None for c in mine):
                    state["waiting"].append({"stem": stem, "order": None, "since": now, "n": 1, "tidy": True})
            elif why is None:
                claim = next((c for c in state["waiting"] if c["stem"] == stem and c.get("order") is None), None)
                if claim is None:
                    claim = {"stem": stem, "order": None, "since": now, "n": 1, "tidy": True}
                    state["waiting"].append(claim)
                claim["told"] = now
            count.write(config, state, [], now)
    except (count.Unreadable, OSError):
        return None
    return why and why[0]


def give_up(config, stem):
    """The place found for a room's housekeeping is anybody's: the run did not open."""
    try:
        with count.locked(config):
            state = count.read(config)
            state["waiting"] = [c for c in state["waiting"] if c["stem"] != stem or not c.get("tidy")]
            count.write(config, state)
    except (count.Unreadable, OSError):
        pass                                      # kept places.claim_minutes, then the watcher drops it


def ranks(config, rec):
    """{order, by its number: [0 goal work or 1 punch list, 0 denied and back in work or 1, less its score]}: how the hook orders those that
    wait for a place."""
    import closing
    import places
    import score
    table = score.table(config, rec, in_work=True) if score.on(config) else {}
    return {naming.short(o["id"]): [closing.tier(rec, o), 0 if o["status"] != "reported" and score.denied_back(o) else 1, -((table.get(o["id"]) or {}).get("total") or 0)] for o in rec.orders.values()
            if o.get("status") in ("open", "picked", "reported")}


def in_front(config, now=None):
    """The claims a place is free for now, the first in line first: [claim]."""
    now = time.time() if now is None else now
    st = count.watched(config, now)
    if st is not None and st.get("holding"):
        return []
    try:
        state = count.read(config)
    except (count.Unreadable, OSError):
        return []
    line = [(k, c) for k, c in count.in_line(state["waiting"], state["running"], config, st) if count.keeps(c, config, now)]
    if st is None or st.get("faulted"):           # none is lent (count.may_start): each has its own baseline's, and those only
        line = [c for k, c in line if k[1] == 0][:max(0, config.places["most"] - count.load(state["running"]))]
    else:
        line = count.gets(st["places"] - count.load(state["running"]), count.reserved(config, st, state["running"], state["waiting"]), line)
    return [c for i, c in enumerate(line) if not any(c is b for b in line[:i])]


def said(config, claim, now, told=True):
    """The agent is told of this claim's place, which is kept places.claim_minutes from now; or the line did not go in, and it was not."""
    with count.locked(config):
        state = count.read(config)
        for c in state["waiting"]:
            if (c["stem"], c.get("order"), c["since"]) == (claim["stem"], claim.get("order"), claim["since"]):
                if told:
                    c["told"] = now
                else:
                    c.pop("told", None)
                count.write(config, state, [{"event": "told", "stem": c["stem"], "order": c.get("order")}] if told else [], now)


def reachable(config, now, may):
    """Since when each agent in line cannot be told of a place (`busy`), on its claims. -> {stem: why it cannot}."""
    why = {s: may(s) for s in sorted({c["stem"] for c in count.read(config)["waiting"]}) if s in config.agents}      # slow: never under the lock
    with count.locked(config):
        state = count.read(config)
        changed = False
        for c in state["waiting"]:
            if c["stem"] not in why:
                continue                          # in line since
            if bool(why.get(c["stem"])) != bool(c.get("busy")):
                changed = True
                if why.get(c["stem"]):
                    c["busy"] = now
                else:
                    c.pop("busy", None)
        if changed:
            count.write(config, state, [], now)
    return why


def tells(config, now, send, may):
    """Each agent whose place is free is told once, when its turn is over (may). -> [(stem, what)]."""
    out, done = [], set()
    if not waiting(config):
        return out
    try:
        cannot = reachable(config, now, may)
    except (count.Unreadable, OSError) as problem:
        return [("*", "nobody told of a free place, the count cannot be written: %s" % problem)]
    for c in in_front(config, now):
        stem = c["stem"]
        if c.get("told") or stem in done or stem not in config.agents:
            continue
        why = cannot.get(stem)
        if why:
            out.append((stem, "not told of its free place, %s" % why))
            continue
        done.add(stem)
        try:
            said(config, c, now)                  # on record first: a line typed and not kept would be typed again each turn
        except (count.Unreadable, OSError) as problem:
            out.append((stem, "not told of its free place, the count cannot be written: %s" % problem))
            continue
        minutes = config.places["claim_minutes"]
        got = send(stem, TIDY_LINE % minutes if c.get("tidy") else FREE_LINE % (c.get("order") or "what you asked for", minutes))
        import theloop
        if theloop.went_in(got):
            out.append((stem, "told a place is free for %s" % (c.get("order") or "a subagent")))
        else:
            try:
                said(config, c, now, told=False)
            except (count.Unreadable, OSError):
                pass                              # it is kept as told, and its claim ends in places.claim_minutes
            out.append((stem, "not told of its free place, the line did not go in (%s)" % theloop.not_in(got)))
    return out
