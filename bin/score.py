#!/usr/bin/env python3
"""score.py -- v21.2 (K1): which order goes next. Every work order that can be picked now has one total, worked out
when read and never stored; the highest is picked first. Standard library only.

What is scored: a work order that is open, waits on nothing unresolved and whose repository is free of its agent's
own orders (places.pickable). A denied order back on its list is not scored: it is worked first, as in v21.

What an order needs: the unfinished orders it waits on, followed all the way down through `after` and through order
links, a withdrawn order's replacement taken in its place (board._resolved). An order that waits on an unanswered
question or an unfinished run request, itself or through anything it needs (or on a withdrawn order with no
replacement, or on a loop), is freed by no work order and counts for nothing while that stands.

The parts, added together (board.score_* settings; the defaults in brackets):
  kind, exactly one     finishes a chain (15): nothing unfinished waits on it, and it comes after at least one order
                        continues a chain (10): something unfinished waits on it, and it comes after one
                        a single order (5): nothing waits on it, and it comes after none
                        starts a chain (0): something waits on it, and it comes after none
  idle agent (20)       for each idle room that holds an order this one frees at once
  frees (3)             for each work order that needs this one and no other
  frees later (1)       for each work order that needs exactly two, this one and one other
An idle agent: a room with no work order in work and none it could pick now. Ties go to the planner's rank, then the
lower number. board.score = false turns it all off, and the kit orders and refuses as v21 did.
"""
KINDS = ("finishes", "continues", "single", "starts")
KIND_WORDS = {"finishes": "finishes a chain", "continues": "continues a chain", "single": "a single order",
              "starts": "starts a chain"}
SETTINGS = {"idle": "score_idle_agent", "finishes": "score_finishes", "continues": "score_continues",
            "single": "score_single", "starts": "score_starts", "now": "score_frees_now",
            "later": "score_frees_later"}
DEFAULTS = {"idle": 20, "finishes": 15, "continues": 10, "single": 5, "starts": 0, "now": 3, "later": 1}
MANY = None                     # a needs set past two orders: it is no order's to free at once or a step later
CLOSED = ("done", "withdrawn")
FREEABLE = ("new", "held", "open")    # an order a finished one can free: not in work, not stuck, not ended


def on(config):
    """Whether the score decides (board.score, true by default). Off: v21's order and refusals, line for line."""
    return (config is not None and isinstance(getattr(config, "agents", None), dict)
            and bool((getattr(config, "board", None) or {}).get("score", True)))


def points(config):
    b = getattr(config, "board", None) or {}
    return {k: b.get(name, DEFAULTS[k]) for k, name in SETTINGS.items()}


def denied_back(o):
    return ((o.get("rulings") or [{}])[-1]).get("verdict") == "deny" or came_back(o)


def came_back(o):
    """v2.0.0 (part 3, K2): an order its merge sent back to its room (bin/merging.py), and not reported since: first on its list, as one denied."""
    m = o.get("merge") or {}
    return bool(m.get("back") or m.get("kind") == "scan") and (o.get("report") or {}).get("at", 0) <= m.get("at", 0) and "commit" not in m


def _target(rec, nid):
    """An order a wait names, a withdrawn one's replacement followed: its id, or None (withdrawn with no replacement,
    a replacement loop, or no such order)."""
    seen = set()
    while nid not in seen:
        seen.add(nid)
        o = rec.orders.get(nid)
        if o is None:
            return None
        if o.get("status") == "withdrawn":
            if not o.get("replaced_by"):
                return None
            nid = o["replaced_by"]
            continue
        return nid
    return None


def _edges(rec, o):
    """-> (the unfinished orders o waits on directly, by id; whether it waits on something no work order resolves)."""
    import board
    out, blocked = [], False
    for kind, nid in board._waits(o):
        if kind != "order":
            if not board._resolved(rec, kind, nid):
                blocked = True
            continue
        t = _target(rec, nid)
        if t is None:
            blocked = blocked or not board._resolved(rec, kind, nid)        # a change of version given up holds up nothing
        elif rec.orders[t].get("status") != "done":
            out.append(t)
    return out, blocked


def needs(rec):
    """{order id: (needs, agents, blocked)} for every order not done or withdrawn: the unfinished orders it needs
    (a frozenset of up to two, or MANY), the agents those belong to (all of them), and whether it waits, itself or
    through what it needs, on something no work order resolves. Worked out without recursion: chains are long."""
    info, state = {}, {}
    live = sorted(oid for oid, o in rec.orders.items() if o.get("status") not in CLOSED)
    for start in live:
        if start in info:
            continue
        stack = [start]
        while stack:
            n = stack[-1]
            if n in info:
                stack.pop()
                continue
            edges, blocked = _edges(rec, rec.orders[n])
            if state.get(n) is None:
                state[n] = "open"
                todo = [t for t in edges if t not in info and state.get(t) is None]
                if todo:
                    stack.extend(todo)
                    continue
            got, agents = set(), set()
            for t in edges:
                if t not in info:                 # still open below us: a loop, which nothing resolves
                    blocked = True
                    continue
                tn, ta, tb = info[t]
                agents.add(rec.orders[t].get("agent"))
                agents |= ta
                blocked = blocked or tb
                if got is MANY or tn is MANY:
                    got = MANY
                else:
                    got |= {t} | tn
                    if len(got) > 2:
                        got = MANY
            info[n] = (MANY if got is MANY else frozenset(got), frozenset(agents - {None}), blocked)
            state[n] = "done"
            stack.pop()
    return info


def ready(rec):
    """The work orders that can be picked now, by agent: places.pickable less a denied order back on its list."""
    import places
    agents = sorted({o.get("agent") for o in rec.orders.values() if o.get("status") == "open" and o.get("agent")})
    return {a: [o for o in places.pickable(rec, a) if not denied_back(o)] for a in agents}


def idle_agents(config, rec):
    """The rooms with no work order in work and none they could pick now: a denial back on the list is work it can
    pick, though it is not scored (review 1 of the v21.2 pull request), as places.room_classes reads it."""
    import places
    return sorted(t for t in places.rooms(config) if not places.in_work(rec, t) and not places.may_pick(config, rec, t))


def table(config, rec, in_work=False):
    """{order id: score} for every ready work order across the factory. A score: {total, kind, idle, now, later,
    parts: [(words, points)]}. Kept on the record for the read it was built for. in_work (v2.0.0, part 4): the orders picked and
    reported too, by what finishing them frees: which of their subagents goes first."""
    pts = points(config)
    key = (in_work, tuple(sorted(pts.items())), tuple(sorted((s, (a or {}).get("type")) for s, a in config.agents.items())))
    kept = getattr(rec, "_score_table", None)
    if kept is not None and key in kept:
        return kept[key]
    import time
    import board
    import closing
    import places
    by, at = ready(rec), time.time()
    for o in rec.orders.values() if in_work else ():
        if o.get("status") in ("picked", "reported") and o.get("agent") and places.is_work(o):
            by.setdefault(o["agent"], []).append(o)
    idle = set(idle_agents(config, rec))
    info = needs(rec)
    now, later, woken, after_it = {}, {}, {}, set()
    for oid, (got, _, blocked) in info.items():
        o = rec.orders[oid]
        for kind, nid in board._waits(o):
            if kind == "order":
                t = _target(rec, nid)
                if t is not None:
                    after_it.add(t)                       # something unfinished waits on t
        if blocked or got is MANY or not got or o.get("status") not in FREEABLE or not places.is_work(o):
            continue
        if len(got) == 1:
            (x,) = got
            now[x] = now.get(x, 0) + 1
            if o.get("agent") in idle and not closing.waits(config, rec, dict(o, status="open"), at):   # v22.3: or it wakes no one
                woken.setdefault(x, set()).add(o["agent"])
        else:
            for x in got:
                later[x] = later.get(x, 0) + 1
    out = {}
    for agent, orders in by.items():
        for o in orders:
            oid = o["id"]
            before = any(k == "order" for k, _ in board._waits(o))
            waited = oid in after_it
            kind = ("continues" if waited else "finishes") if before else ("starts" if waited else "single")
            n_idle, n_now, n_later = len(woken.get(oid) or ()), now.get(oid, 0), later.get(oid, 0)
            parts = [(KIND_WORDS[kind], pts[kind])]
            if n_idle:
                parts.append(("idle agent%s" % ("" if n_idle == 1 else "s"), n_idle * pts["idle"]))
            if n_now:
                parts.append(("frees", n_now * pts["now"]))
            if n_later:
                parts.append(("frees later", n_later * pts["later"]))
            out[oid] = {"total": sum(p for _, p in parts), "kind": kind, "idle": n_idle, "now": n_now,
                        "later": n_later, "parts": parts}
    try:
        rec._score_table = dict(kept or {})
        rec._score_table[key] = out
    except AttributeError:
        pass
    return out


def words(s):
    """"score 26: idle agent 20, frees 6": the total and its parts that carry points; the kind when none does."""
    shown = [(w, p) for w, p in s["parts"] if p] or s["parts"][:1]
    return "score %d: %s" % (s["total"], ", ".join("%s %d" % (w, p) for w, p in shown))


def sort_key(rec, oid, scores):
    import board
    o = rec.orders.get(oid) or {}
    return (-(scores.get(oid) or {}).get("total", 0), board._rank(rec, o.get("task")), board.order_number(oid) or 0)


def higher(config, rec, stem, oid, now=None):
    """The ready order on stem's own list that scores higher than oid, the highest first, or None. None too when the
    score is off or oid is not scored (a denied order back, an order outside the count)."""
    if not on(config):
        return None
    scores = table(config, rec)
    mine = scores.get(oid)
    if mine is None:
        return None
    import closing
    best, tier = None, closing.tier(rec, rec.orders[oid])         # v22.3 (K2): the score compares orders of one list
    for o in ready(rec).get(stem) or []:
        s = scores.get(o["id"])
        if closing.tier(rec, o) != tier or closing.waits(config, rec, o, now):        # ... that may be picked now
            continue
        if o["id"] != oid and s is not None and s["total"] > mine["total"]:
            if best is None or sort_key(rec, o["id"], scores) < sort_key(rec, best, scores):
                best = o["id"]
    return best


def refusal(config, rec, stem, oid, now=None):
    """One line: why stem's pick of oid waits for a higher order of its own, naming both totals; or None."""
    top = higher(config, rec, stem, oid, now)
    if top is None:
        return None
    scores = table(config, rec)
    return "%s comes first, %s; %s has %s" % (top, words(scores[top]), oid, words(scores[oid]))
