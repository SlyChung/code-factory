"""v22.3 (K8): what the two lists of a phase (bin/closing.py) come to on every screen, worked out here and nowhere else.

An order's kind is the list its task was on at the order's first pick, kept on the order: `must` (goal work), `punch` (the
punch list), or `unrecorded` for one picked before its phase had lists, never guessed. An order nobody has picked yet
counts under the list its task is on now. A phase with no lists has none of this (None).

  of_goal     the goal's bar in its parts, which add up to it, and its punch-list tasks done and left
  of_phase    the same for the phase, with the list's limit; for each kind its orders, those finished, tokens, building time
              and denials; the list's size each day with what moved it; the time the list alone held the phase; the check
  by_week     each kind's share of the tokens spent on work orders, a week at a time

An order counts under the goal its task is worked under now, so a task carried to a later phase takes its orders along.
Standard library only.
"""
import datetime

KINDS = ("must", "punch", "unrecorded")
WAYS = ("done", "merged", "dropped", "moved", "carried", "must")       # how a task leaves the open list, `must`: made goal work
PICKED = ("picked", "reported", "confirmed", "done")
WORK = ("tests", "code", "one", "met", None)          # work_source.WORK_KINDS: the orders a task is built by
WEEKS = 12                        # the most weeks of shares sent


def kind_of(standing, o):
    if o.get("list"):
        return o["list"]
    kind = standing.kind(o.get("task"))
    if kind and (o.get("picked_at") or o.get("rulings") or o.get("status") in PICKED):
        return "unrecorded"
    return kind


def counted(standing, task):
    """Whether a task's requirements count in a percentage: all but a punch-list task's."""
    return standing.kind(task) != "punch"


def building(log, now, halts=()):
    """{order: the seconds it was picked}, from the log's own statuses, a halt's time left out."""
    import halt_source
    since, out = {}, {}

    def end(oid, t):
        began = since.pop(oid)
        out[oid] = out.get(oid, 0.0) + (halt_source.waited(halts, began, t) if halts else t - began)
    for e in log or []:
        status = (e.get("fields") or {}).get("status") if isinstance(e.get("fields"), dict) else None
        if e.get("kind") != "order" or not status or e.get("t") is None:
            continue
        oid = e.get("id")
        if status == "picked":
            since.setdefault(oid, e["t"])
        elif oid in since:
            end(oid, e["t"])
    for oid in list(since):
        end(oid, now)
    return out


def _split(standing, orders, yours):
    """yours: the orders held on the owner, whose part of a bar has its own colour."""
    out = {k: {"orders": 0, "done": 0, "held_on_you": 0, "bar": {}} for k in KINDS}
    for o in orders:
        d = out[kind_of(standing, o) or "must"]
        d["orders"] += 1
        d["done"] += o["status"] == "done"
        d["held_on_you"] += o["id"] in yours
        d["bar"][o["status"]] = d["bar"].get(o["status"], 0) + 1
    return out


def _tasks(standing, tasks):
    """The punch-list tasks among `tasks`: done, left (still open), and those that went another way."""
    out = {"done": 0, "left": 0, "merged": 0, "dropped": 0, "moved": 0}
    for t in tasks:
        if standing.kind(t) == "punch":
            how = (standing.rec.tasks[t].get("left") or {}).get("how")
            out[how or ("done" if standing.done(t) else "left")] += 1
    return out


def of_goal(standing, number, tasks, orders, yours=()):
    if number not in standing.on:
        return None
    return {"kinds": _split(standing, orders, yours), "punch": _tasks(standing, tasks)}


def of_phase(standing, number, tasks, orders, every, costs, built, now, yours=(), config=None):
    """orders: the phase's work orders as its bars count them; every: those and the withdrawn ones, whose tokens were spent
    all the same; costs: {order: weighted tokens}; built: building(); config: the factory's, for why its check waits."""
    if number not in standing.on:
        return None
    p = standing.phases[number]
    kinds = _split(standing, orders, yours)
    for k in KINDS:
        kinds[k].update(tokens=0.0, building=0.0, denials=0)
    for o in every:
        d = kinds[kind_of(standing, o) or "must"]
        d["tokens"] += costs.get(o["id"]) or 0
        d["building"] += built.get(o["id"]) or 0
        d["denials"] += sum(1 for r in o.get("rulings") or [] if r.get("verdict") == "deny")
    spans = p.get("held") or []
    check = p.get("check") or None
    late = None
    if config is not None and (check or {}).get("state") in (None, "waits"):
        import closing
        late = closing.check_waits(config, standing.rec, p, now)
    if check and check["state"] == "waits":          # one the owner gave more points
        check, late = None, late or "it goes on once the goals are met and no order of the phase is under way"
    return {"kinds": kinds, "punch": _tasks(standing, tasks), "limit": standing.limit(number),
            "days": [dict({"day": day, "open": d.get("open", 0), "added": len(d.get("added") or [])},
                          **{w: len(d.get(w) or []) for w in WAYS}) for day, d in sorted((p.get("days") or {}).items())],
            "held_seconds": sum((s.get("to") or now) - s["from"] for s in spans),
            "held_since": spans[-1]["from"] if spans and spans[-1].get("to") is None else None,
            "check": {"state": check["state"], "order": check.get("order"), "blocks": len(check.get("blocks") or []),
                      "left_out": len(check.get("left_out") or [])} if check
            else {"state": "waits", "why": late} if late else None}


def by_week(rec, spent, tz=None):
    """spent: [(order id, when it ended, weighted tokens)]. Weeks begin on Monday in the factory's zone, the oldest first,
    from the first with an order whose kind was recorded; an order's tokens count in the week it ended."""
    weeks = {}
    for oid, at, weighted in spent:
        o = rec.orders.get(oid) or {}
        if not weighted or not at or o.get("task") not in rec.tasks or o.get("kind") not in WORK:
            continue
        day = datetime.datetime.fromtimestamp(at, tz or datetime.timezone.utc).date()
        week = weeks.setdefault((day - datetime.timedelta(days=day.weekday())).isoformat(), dict.fromkeys(KINDS, 0.0))
        week[o.get("list") or "unrecorded"] += weighted
    out = []
    for week in sorted(weeks):
        w, total = weeks[week], sum(weeks[week].values())
        if out or w["must"] or w["punch"]:
            out.append({"week": week, "tokens": total, "shares": {k: w[k] / total for k in KINDS}})
    return out[-WEEKS:]
