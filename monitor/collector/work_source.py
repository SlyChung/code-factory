"""v19.5 (K1): the board's record as one document of work, GET /api/work, the same figures for every screen and every
data tool (the figures file carries it whole, monitor/collector/figures.py).

From the record (bin/board.py) and nothing else of the vault: phases, goals and tasks with their worked-out state;
work orders with their status, agent, links and what holds each; the unplanned board (bin/unplanned.py); each agent's
job list as the kit ranks it (board.jobs); the week's run requests, answers and verdicts. Beside it, read by the
source: the resolution doc's open entries (bin/resolutions.py), the change orders the vault applied (its git log), and
each order's cost with its subagents' (the history store's order rows, v19.4). A screen works out nothing this does.

What holds an order (`hold`), first unresolved link first:
  you      a question put to the owner                 run      a run request (the owner's to run or deny)
  vault    a question put to the vault                 other    a question put to another agent
  order    another order not done (named, with its status and agent)
  stuck    stuck, the owner's (with what was tried)    unnamed  held on nothing it can name
  None     nothing holds it
"Held on you" counts you and run; "held on others" counts vault, other, order and unnamed.

A finished phase's orders are counts, not rows, so a year of orders stays under MAX_BYTES. Counts, names, ids, times and
the board's own short texts (a question as asked, why an order is stuck, what a gap misses) only: never a letter's body.
Standard library only.
"""
import bisect
import datetime
import json
import os
import re
import subprocess
import sys
import threading
import time

import factory_site as site
import kept

KIT = site.KIT
for _part in ("hooks", "bin"):
    _p = os.path.join(KIT, _part)
    if _p not in sys.path:
        sys.path.insert(0, _p)
import names as naming  # noqa: E402

MAX_BYTES = 1024 * 1024            # the document's limit (the brief's "the monitor's limit"): a year of orders under it
CACHE_SECONDS = 10.0
TEXT_MAX = 240                     # a question as asked, why stuck, what a gap misses: cut past this many characters
HOLD_RANK = ("you", "run", "stuck", "vault", "other", "order", "unnamed")
ON_YOU, ON_OTHERS = ("you", "run"), ("vault", "other", "order", "unnamed")
WALL_AGE = ON_YOU + ("stuck",)      # what keeps its wall-clock age through a halt: it waits on the owner (H-12, M-5)
# a task's work orders (met: an all-met task's check order, v19.3); mail, issue, question, gap, merge are not
WORK_KINDS = ("tests", "code", "one", "met", None)
PROVES = ("code", "one", None)                    # a done order of these kinds proves what it covers; tests does not
WEEK = 7 * 86400.0
TOKEN_WEIGHTS = {"input": 1, "output": 5, "cache_read": 0.1, "cache_write_5m": 1.25,
                 "cache_write_1h": 2}     # monitor.token_weights' defaults (v19.6, K4: a cache write's by its lifetime)
MODEL_WEIGHTS = {"opus": 5, "fable": 5, "sonnet": 3, "haiku": 1, "default": 3}
CHANGE_ORDERS_MAX = 200


def _cut(text):
    t = " ".join(str(text or "").split())
    return t if len(t) <= TEXT_MAX else t[:TEXT_MAX - 1] + "…"


def _n(nid):
    kind = naming.kind_of(nid)
    return naming.number_in(kind, nid) if kind in naming.KINDS else 10 ** 9


def _day_start(day, tz=None):
    """the start of a day (YYYY-MM-DD) in the factory's time zone (the review of #47, data 8), UTC with none"""
    try:
        return datetime.datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=tz or datetime.timezone.utc).timestamp()
    except (TypeError, ValueError):
        return None


def _opened_at(p, signed):
    """the second review of #47 (data 1): when a phase opened. The log's sign line gives the hour; with none, the start
    of the day the kit wrote, which is a UTC day (board.sign) in any factory's zone."""
    at = signed.get(p.get("id"))
    day = p.get("opened")
    if at is not None and day and datetime.datetime.fromtimestamp(at, datetime.timezone.utc).strftime("%Y-%m-%d") == day:
        return at
    return _day_start(day)


_phase_key = naming.phase_key


def _link_target(text):
    return str(text or "").strip().strip("[]")


# ---------------------------------------------------------------- what holds an order

def halts(now):
    """V20 (H5): the halted spans an order's age leaves out (halt_source.held_since: a record that cannot be read from
    its file's own time, as the kit's clocks); [] without a halt record or when it cannot be read."""
    import halt_source
    try:
        return halt_source.held_since(getattr(site.SITE, "halt", None), now) if getattr(site.SITE, "halt", None) else []
    except Exception:
        return []


def hold_of(rec, o, now, owners, vault, halts=()):
    """What holds an order. Its age is the time held that was not halted (V20, H5: no order goes past its limit
    because of a halt), but what waits on the owner (WALL_AGE: his question, a run request, a stuck order, which the
    Board lists under "Needs you") keeps its wall-clock age: the owner was not halted (H-12 of the halt review, and
    M-5 of package 19 for the stuck order)."""
    import board
    import halt_source

    def age(since, kind=None):
        if not since:
            return None
        return halt_source.waited(halts, since, now) if halts and kind not in WALL_AGE else now - since
    if o.get("status") == "stuck":
        since = o.get("since")
        return {"kind": "stuck", "why": _cut(o.get("stuck")), "by": o.get("stuck_by"), "since": since,
                "age": age(since, "stuck")}
    if o.get("status") not in ("held", "new"):
        return None
    for kind, nid in board.unresolved(rec, o):
        if kind == "question":
            q = rec.questions.get(nid) or {}
            to = q.get("to")
            since = q.get("at") or o.get("since")
            who = "you" if to in owners else "vault" if to == vault else "other"
            return {"kind": who, "question": nid, "to": to,
                    "text": _cut(q.get("asked")), "letter": q.get("letter"), "since": since,
                    "age": age(since, who)}
        if kind == "run":
            since = o.get("since")
            return {"kind": "run", "run": nid, "since": since, "age": age(since, "run")}
        if kind == "order":
            other = rec.orders.get(nid) or {}
            since = o.get("since")
            return {"kind": "order", "order": nid, "status": other.get("status"), "agent": other.get("agent"),
                    "since": since, "age": age(since)}
    if o.get("status") == "held":
        since = o.get("since")
        return {"kind": "unnamed", "since": since, "age": age(since)}
    return None


def _worst(holds):
    """The most pressing of [(order id, hold)]: you, run, stuck, vault, other, order, unnamed; the oldest first."""
    found = [(HOLD_RANK.index(h["kind"]), -(h.get("age") or 0), oid, h) for oid, h in holds if h]
    if not found:
        return None
    _, _, oid, h = min(found)
    return dict(h, order=h.get("order") if h["kind"] == "order" else oid, held=oid)


# ---------------------------------------------------------------- costs

def cost_of(row, token_weights, model_weights):
    """An order's cost from its history row: its own session's part, then each subagent run's, weighted (efficiency's
    weights); None without a row."""
    if not row:
        return None
    import efficiency
    tw, mw = token_weights or TOKEN_WEIGHTS, model_weights or MODEL_WEIGHTS
    kinds = efficiency.KINDS

    def part(name, model, src, start, sub=""):
        tokens = sum(src.get(k) or 0 for k in kinds)
        return {"name": name, "model": model, "tokens": tokens, "start_size": start,
                "weighted": efficiency.weigh(dict({k: src.get(k) or 0 for k in kinds}, model=model, sub=sub), tw, mw)}
    parts = [part(row.get("agent"), row.get("model"), row, (row.get("start_sizes") or [None])[0])]
    parts += [part(s.get("name"), s.get("model"), s, s.get("start_size"), sub=s.get("name") or "subagent")
              for s in row.get("subagents") or []]
    return {"weighted": sum(p["weighted"] for p in parts), "tokens": sum(p["tokens"] for p in parts), "parts": parts,
            "picked": row.get("picked"), "ended": row.get("ended"), "how": row.get("how")}


# ---------------------------------------------------------------- the document

def _requirements(item):
    import board
    return board.requirements(item)


def _met(r):
    return any(str(l).strip().startswith("met::") for l in r.get("lines") or [])


def _chain(orders):
    """A task's orders in order: each after the ones it comes after, by number otherwise."""
    ids = {o["id"] for o in orders}
    left = sorted(orders, key=lambda o: _n(o["id"]))
    out, placed = [], set()
    while left:
        for o in left:
            if all(a in placed or a not in ids for a in o.get("after") or []):
                out.append(o)
                placed.add(o["id"])
                left.remove(o)
                break
        else:                       # a loop the record refuses, read anyway: by number
            out += left
            break
    return [o["id"] for o in out]


def work(rec, log, now, owners=("owner",), vault=None, agents=None, costs=None, held_limit_hours=24,
         token_weights=None, model_weights=None, resolution=None, change_orders=None, upgrades=None, costs_since=None, housekeeping=None,
         planner_jobs=None, tz=None, ledger_week=None, passes=None, week_unavailable=None, halts=(), config=None,
         verdict_wait_minutes=30):
    """The document. rec: board.Record; log: its entries; agents: [{name, type, model, doing}] (the roster, with what
    the snapshot says of each), or None for the agents the orders name; costs: the history store's order rows, or None
    (no store); resolution: (open lines, closed lines) or None; change_orders: change_order_rows(), or None; upgrades:
    [{version, day}]; planner_jobs: the tasks on the planner's list (floor.order_jobs), worked out when None;
    ledger_week: week_figures() from the store's ledger (v19.6, K4), None without a store; passes: the store's
    order_passes() for the denied orders; halts: the halted spans an order's age leaves out (V20, H5); config: the
    factory's, for each ready order's score (v21.2, K1); verdict_wait_minutes: a report waiting longer is a red item on
    Health (v21.2, K3)."""
    import board
    import closing
    import projectversion
    import score
    import spaces
    import unplanned
    import work_lists
    standing = closing.of(rec)          # v22.3 (K8): the two lists, and the goal each task is worked under now
    scores = score.table(config, rec) if score.on(config) else {}
    owners = set(owners or ())
    log = list(log or [])
    by_cost = {r.get("order"): r for r in costs or []}

    goal_of = standing.homes
    phase_of_goal = {gid: str((g.get("front") or {}).get("phase") or "") for gid, g in rec.goals.items()}

    def task_phase(tid):
        return phase_of_goal.get(goal_of.get(tid) or "", "")

    def order_phase(o):
        return task_phase(o.get("task")) if o.get("task") in rec.tasks else ""

    # phases: the record's, and any a goal names
    numbers = {str(p.get("number")) for p in rec.phases.values() if p.get("number") is not None}
    numbers |= {n for n in phase_of_goal.values() if n}
    record_of = {str(p.get("number")): p for p in rec.phases.values()}

    holds = {oid: hold_of(rec, o, now, owners, vault, halts) for oid, o in rec.orders.items()}
    yours = {oid for oid, h in holds.items() if h and h["kind"] in ON_YOU}
    work_orders = {oid: o for oid, o in rec.orders.items() if o.get("status") != "withdrawn"
                   and o.get("kind") in WORK_KINDS and o.get("task") in rec.tasks}
    by_task = {}
    for o in work_orders.values():
        by_task.setdefault(o["task"], []).append(o)
    every_task = {}                     # those and the withdrawn ones, whose tokens were spent all the same
    for o in rec.orders.values():
        if o.get("kind") in WORK_KINDS and o.get("task") in rec.tasks:
            every_task.setdefault(o["task"], []).append(o)
    built = work_lists.building(log, now, halts)
    weighted = {oid: cost_of(r, token_weights, model_weights)["weighted"] for oid, r in by_cost.items()}

    def proven(tid, r):
        state = board.task_state(rec, tid) or (rec.tasks[tid].get("front") or {}).get("state")
        if _met(r) or state == "done":
            return True
        if board.specreqs.is_removed(r):        # v2.0.0 (K4): the spec dropped it: its tests are retired, or it had none
            return closing.finished(rec, tid, r)
        return any(o["status"] == "done" and o.get("kind") in PROVES and r["id"] in (o.get("covers") or [])
                   and _n(o["id"]) > r.get("past", -1)          # v2.0.0 (K4): the spec changed it since
                   for o in by_task.get(tid, []))

    def counts_of(orders):
        c = {"orders": len(orders), "held_on_you": 0, "held_on_others": 0, "stuck": 0}
        for o in orders:
            h = holds.get(o["id"])
            if h and h["kind"] == "stuck":
                c["stuck"] += 1
            elif h and h["kind"] in ON_YOU:
                c["held_on_you"] += 1
            elif h and h["kind"] in ON_OTHERS:
                c["held_on_others"] += 1
        return c

    # planner's list: tasks nearing opening with no orders
    if planner_jobs is None:
        try:
            import floor
            planner_jobs = [j["task"] for j in floor.order_jobs(rec, config)]
        except Exception:
            planner_jobs = []
    try:                                # the planner's own job list from the record, as floor ranks it (the second review
        import floor                    # of #47, data 3; v21.11, K3: with the questions put to it); its spec jobs read git
        planner_list = [{"order": "sorting" if j["kind"] == "sorting" else "phase " + j["phase"] if j["kind"] in ("phase", "list") else j.get("question") or
                         j.get("order") or j.get("task"), "job_id": j["id"], "status": j["kind"], "job": True, "hold": None,
                         "task": "" if j["kind"] in ("list", "sorting") else ", ".join(j.get("goals") or []) if j["kind"] == "phase"
                         else j.get("orders") or j.get("task"),
                         **({"what": _cut(j["what"])} if j["kind"] in ("list", "sorting") else         # v22.3
                            {"what": "a change of version not made: put right what it names and ask again"} if j.get("version") else {})}
                        for j in floor.record_jobs(rec, getattr(config, "planner", None), config=config)]
    except Exception:
        planner_list = []
    signed = {}                         # the second review of #47 (data 1): the hour each phase was signed open
    for e in log or []:
        if e.get("what") == "sign open" and e.get("kind") == "phase" and e.get("t"):
            signed[e.get("id")] = e["t"]
    open_gaps = [g for g in rec.gaps.values() if not g.get("closed")]
    gapped = {}
    for g in sorted(open_gaps, key=lambda g: _n(g["id"])):
        for h in g.get("holds") or []:
            gapped.setdefault(h, g["id"])

    def no_orders(tid, t):
        front = t.get("front") or {}
        if by_task.get(tid) or front.get("state") in ("done", "proposed done"):
            return None
        import floor
        if floor.all_met(t):
            return {"when": "never", "why": "every requirement is already true in the code" + (
                "" if all(_met(r) for r in _requirements(t)) else ", or dropped by the spec")}
        if tid in planner_jobs:
            return {"when": "now", "why": "on the planner's list"}
        held = config is not None and spaces.holds(config, front, naming.owner(tid), tid)
        if held:
            return {"when": "waits", "why": held.split(" waits: ", 1)[-1]}
        phase = task_phase(tid)
        p = record_of.get(phase)
        if p is not None and not (p.get("opened") and not p.get("closed")):
            return {"when": "phase", "why": "when phase %s opens" % phase}
        if tid in gapped:
            return {"when": "gap", "why": "%s holds it" % gapped[tid]}
        waits = [_link_target(w) for w in front.get("waits_for") or [] if not str(w).startswith("setup:")]
        if waits:
            return {"when": "waits", "why": "when the last orders of %s are picked" % ", ".join(waits)}
        if floor.no_orders_for(t, rec):
            return {"when": "chore", "why": "the %s's chore: no work orders are written for it" % front["component"]}
        return {"when": "later", "why": "not on the planner's list yet"}       # the review of #47 (data 6)

    tasks_out = []
    for tid, t in sorted(rec.tasks.items(), key=lambda kv: (naming.sort_key(goal_of.get(kv[0])), board._rank(rec, kv[0]), naming.sort_key(kv[0]))):
        mine = by_task.get(tid, [])
        reqs = _requirements(t)
        tasks_out.append({
            "id": tid, "goal": goal_of.get(tid), "phase": task_phase(tid), "title": board._title(t),
            "state": (t.get("left") or {}).get("how") or board.task_state(rec, tid) or (t.get("front") or {}).get("state"),
            "list": standing.kind(tid), "carried": len(t.get("carried") or []),               # v22.3 (K8)
            "rank": board._rank(rec, tid) if board._rank(rec, tid) < 10 ** 9 else None,
            "component": (t.get("front") or {}).get("component"), "orders": _chain(mine),
            "hold": _worst([(o["id"], holds.get(o["id"])) for o in mine]), "no_orders": no_orders(tid, t),
            "requirements": len(reqs), "proven": sum(1 for r in reqs if proven(tid, r)),
            "agents": sorted({o.get("agent") for o in mine if o.get("agent")})})

    goals_out, asked = [], {}                 # asked: {goal: every requirement worked for it, the punch list's too}
    for gid, g in sorted(rec.goals.items(), key=lambda kv: (_phase_key(phase_of_goal[kv[0]]), kv[0])):
        tids = [t["id"] for t in tasks_out if t["goal"] == gid]
        orders = [o for tid in tids for o in by_task.get(tid, [])]
        bar = {}
        for o in orders:
            bar[o["status"]] = bar.get(o["status"], 0) + 1
        state = board.goal_state(rec, gid) or (g.get("front") or {}).get("state")
        greqs = _requirements(g)
        # a punch list that grows moves no percentage; what was picked as goal work stays in it, whatever its task is now
        in_count = [(t, r) for t in tids for r in _requirements(rec.tasks[t]) if not rec.tasks[t].get("left") and (
            work_lists.counted(standing, t) or any(
            o.get("list") == "must" and r["id"] in (o.get("covers") or []) for o in by_task.get(t, [])))]
        asked[gid] = len(greqs) + sum(len(_requirements(rec.tasks[t])) for t in tids if not rec.tasks[t].get("left"))
        gproven = sum(1 for _ in greqs) if state == "accomplished" else 0
        goals_out.append({"id": gid, "title": board._title(g), "phase": phase_of_goal[gid], "state": state,
                          "tasks": tids, "counts": dict(counts_of(orders), tasks=len(tids)), "bar": bar,
                          "lists": work_lists.of_goal(standing, phase_of_goal[gid], tids, orders, yours),
                          "requirements": len(greqs) + len(in_count),
                          "proven": gproven + sum(1 for t, r in in_count if proven(t, r))})

    added, planned = unplanned._added(log), closing.planned_goals(rec)
    phases_out = []
    for n in sorted(numbers, key=_phase_key):
        p = record_of.get(n)
        gs = [g for g in goals_out if g["phase"] == n]
        ts = [t for t in tasks_out if t["phase"] == n]
        orders = [o for t in ts for o in by_task.get(t["id"], [])]
        mine_gaps = [g for g in rec.gaps.values() if str(g.get("phase")) == n]
        scope_gaps = sorted((g for g in mine_gaps if not g.get("closed") and g.get("level") == "scope"),
                            key=lambda g: _n(g["id"]))
        scope = {"defined": bool(gs) and not scope_gaps,
                 "who": unplanned.holder(scope_gaps[0], added)[0] if scope_gaps else (None if gs else "owner")}
        steps = {"scope": scope, "goals": len(gs),
                 "tasks": {"done": sum(1 for g in gs if g["id"] in planned or g["state"] == "accomplished" or (    # v22.3: what is carried in is no plan
                     g["tasks"] and g["state"] not in (None, "planned"))), "of": len(gs)},      # v2.0.0 (part 6): one signed off in an older factory has no tasks
                 "ordered": {"done": sum(1 for t in ts if t["orders"] or (t["no_orders"] or {}).get("when") == "never"
                                         or t["state"] in ("done",) + closing.WAYS), "of": len(ts)}}
        if p is not None:
            state = "finished" if p.get("closed") else "open" if p.get("opened") else "finished" if gs and all(
                g["state"] == "accomplished" for g in gs) else None                 # signed off in an older factory, which never closed the phase
        else:
            gstates = {g["state"] for g in gs}
            state = ("finished" if gs and gstates == {"accomplished"} else
                     "open" if gstates & {"working", "ready for review"} else None)
        if state is None:
            holding = [g for g in mine_gaps if not g.get("closed") and g.get("level") in ("scope", "goal", "task")]
            state = "planned" if scope["defined"] and steps["tasks"]["done"] == steps["tasks"]["of"] and not holding \
                else "planning"
        opened_at = _opened_at(p, signed) if p else None
        build = [g for g in mine_gaps if opened_at is not None and (g.get("opened") or 0) >= opened_at]
        reqs, every = sum(g["requirements"] for g in gs), sum(asked[g["id"]] for g in gs)
        every += sum(c.get("requirements") or 0 for tid, t in rec.tasks.items() if task_phase(tid) != n
                     for c in t.get("carried") or [] if str(c.get("phase")) == n)        # what its close carried on was asked of it
        rulings = [r for o in rec.orders.values() if order_phase(o) == n for r in o.get("rulings") or []]
        conf = sum(1 for r in rulings if r.get("verdict") == "confirm")
        den = sum(1 for r in rulings if r.get("verdict") == "deny")
        open_by = {"owner": 0, "vault": 0, "planner": 0}
        for g in mine_gaps:
            if not g.get("closed"):
                open_by[unplanned.holder(g, added)[0]] += 1
        phases_out.append({
            "id": (p or {}).get("id") or "p%s" % n, "number": n, "state": state,
            "opened": (p or {}).get("opened"), "closed": (p or {}).get("closed"),
            # v21.11 (K9): the day the last of its goals was accomplished, for a phase the record has no closing of
            "accomplished": max((str(rec.goals[g["id"]]["front"].get("accomplished") or "") for g in gs), default="")
            or None if state == "finished" else None,
            "goals": [g["id"] for g in gs], "steps": steps,
            "counts": dict(counts_of(orders), goals=len(gs), tasks=len(ts)),
            "lists": work_lists.of_phase(standing, n, [t["id"] for t in ts], orders,
                                         [o for t in ts for o in every_task.get(t["id"], [])], weighted, built, now, yours, config),
            "requirements": reqs, "proven": sum(g["proven"] for g in gs),
            "gaps": {"found_build": len(build), "found_planning": len(mine_gaps) - len(build),
                     "build_per_requirement": (len(build) / every) if every else None, "open": open_by,
                     "resolved_by_vault": sum(1 for g in mine_gaps if g.get("closed") and g.get("settled_by") == vault),
                     "to_owner": sum(1 for g in mine_gaps if g.get("escalated")),
                     "by_kind": _by_kind(mine_gaps, opened_at)},
            "verdicts": {"confirmed": conf, "denied": den, "denied_share": (den / (conf + den)) if conf + den else None},
            "oldest_on_you": max((holds[o["id"]]["age"] or 0 for o in orders if holds.get(o["id"])
                                  and holds[o["id"]]["kind"] in ON_YOU), default=None)})
    start = getattr(config, "version", None) or "0.0.0"      # v2.0.0 (part 1, K7): the project's version, and each phase's
    has, will = projectversion.of_phases(rec), projectversion.coming(
        rec, start, [p["number"] for p in phases_out if p["state"] != "finished"])
    for p in phases_out:
        p["version"], p["will_make"] = has.get(p["number"]), will.get(p["number"])
    open_phase = next((p["number"] for p in phases_out if p["state"] == "open"), None)
    finished = {p["number"] for p in phases_out if p["state"] == "finished"}

    orders_out = []
    for oid, o in sorted(rec.orders.items(), key=lambda kv: _n(kv[0])):
        if order_phase(o) in finished and o.get("status") in ("done", "withdrawn"):
            continue                       # a finished phase's orders are its counts
        orders_out.append({
            "id": oid, "task": o.get("task"), "goal": goal_of.get(o.get("task")), "phase": order_phase(o) or None,
            "agent": o.get("agent"), "status": o.get("status"), "since": o.get("since"), "kind": o.get("kind"),
            "subject": board.subject(o), "after": list(o.get("after") or []), "linked": board.linked(rec, o),
            "covers": list(o.get("covers") or []), "hold": holds.get(oid), "replaces": o.get("replaces"),
            "replaced_by": o.get("replaced_by"), "denials": sum(1 for r in o.get("rulings") or []
                                                                if r.get("verdict") == "deny"),
            "score": score.words(scores[oid]) if oid in scores else None,          # v21.2 (K1)
            "cost": _with_points(cost_of(by_cost.get(oid), token_weights, model_weights), oid, ledger_week)})

    names = [a for a in agents] if agents is not None else [
        {"name": n, "type": None, "model": None, "doing": None}
        for n in sorted({o.get("agent") for o in rec.orders.values() if o.get("agent")})]
    agents_out = []
    for a in names:
        if a.get("type") == "planner":         # the review of #47 (data 5): the planner's list is its jobs, as the kit
            agents_out.append(dict(a, jobs=planner_list))                       # reads them from the record
            continue
        jobs = board.jobs(rec, a["name"], rules=a.get("type") == "inspector", config=config)
        agents_out.append(dict(a, jobs=[dict(j, hold=holds.get(j["order"])) for j in jobs]))

    since = now - WEEK
    week = {"runs": sum(1 for e in log if e.get("what") in ("run", "refile") and (e.get("t") or 0) >= since),
            "answered": sum(1 for q in rec.questions.values() if (q.get("answered_at") or 0) >= since
                            and q.get("answered_by") != "kit"),      # the review of #47 (10g): the kit's own lifts
            "confirmed": sum(1 for o in rec.orders.values() for r in o.get("rulings") or []
                             if r.get("verdict") == "confirm" and (r.get("at") or 0) >= since),
            "denied": sum(1 for o in rec.orders.values() for r in o.get("rulings") or []
                          if r.get("verdict") == "deny" and (r.get("at") or 0) >= since)}

    limit = held_limit_hours * 3600
    summary = {"past_limit": {"you": [], "others": []}, "stuck": [],
               "late_verdicts": sorted((o["id"] for o in rec.orders.values() if o.get("status") == "reported"   # v21.2
                                        and now - (o.get("since") or now) > verdict_wait_minutes * 60), key=_n),
               "verdict_wait": verdict_wait_minutes * 60}
    for oid in sorted(holds, key=_n):
        h = holds[oid]
        if not h:
            continue
        if h["kind"] == "stuck":
            summary["stuck"].append(oid)
        elif (h.get("age") or 0) > limit:
            summary["past_limit"]["you" if h["kind"] in ON_YOU else "others"].append(oid)

    return {"now": now, "version": projectversion.newest(rec, start), "open_phase": open_phase, "phases": phases_out, "goals": goals_out, "tasks": tasks_out,
            "orders": orders_out, "agents": agents_out, "week": week, "summary": summary,
            "held_limit_hours": held_limit_hours,
            "unplanned": unplanned_doc(rec, log, now, tasks_out, open_phase, phases_out),
            "resolution": {"open": list((resolution or ([], []))[0]), "closed": len((resolution or ([], []))[1]),
                           "read": resolution is not None},
            "change_orders": [dict(c, day=_utc_day(c["t"], tz) if c.get("t") else None)    # the second review of #47
                              for c in change_orders or []], "upgrades": list(upgrades or []),  # (data 5a): its day
            "costs": {"counted": bool(costs), "since": costs_since, "costliest": costliest(costs, token_weights,
                                                                                         model_weights, rec)},
            "design": design_doc(rec, log, now, owners, vault, change_orders, tz),
            "spend": spend_doc(rec, costs, now, week, costs_since, token_weights, model_weights, figures=ledger_week,
                               passes=passes, unavailable=week_unavailable, tz=tz, upgrades=upgrades),
            "health": health_doc(rec, holds, now, held_limit_hours, housekeeping, tz),
            "confirmed": confirmed_list(rec)}


CAPACITY_DAYS = 14        # v21 (K5): Efficiency's places allowed against places used
IDLE_CLASSES = ("can pick", "behind", "question", "no work")    # v21.2 (K3): the idle classes Efficiency draws
SUBAGENT_DAYS = 14        # v19.6 (K2): Efficiency's per-day rows for each subagent type

WAIT_ROWS = ("you", "run", "vault", "other", "order", "unnamed", "stuck")


def confirmed_list(rec):
    """v19.5 (K7): every order confirmed, a finished phase's too: done, with its last confirm ruling's time, oldest first.
    Health counts them by day; History counts those in its range."""
    out = []
    for oid, o in rec.orders.items():
        confirms = [r for r in o.get("rulings") or [] if r.get("verdict") == "confirm" and r.get("at")]
        if o.get("status") == "done" and confirms:
            out.append({"order": oid, "at": confirms[-1]["at"]})
    return sorted(out, key=lambda c: (c["at"], _n(c["order"])))


def health_doc(rec, holds, now, held_limit_hours, housekeeping, tz=None):
    """v19.5 (K6): what Health draws from the record. waiting: every held or stuck order by how long it has waited, in
    rows by what it waits on (WAIT_ROWS), the longest first in each; usual: the middle wait; limit: held_limit_hours.
    confirmed_days: orders confirmed each day for fourteen days (an order done by the inspector's confirm, on the day of
    its last confirm), with the middle day. housekeeping: each repository's last run (bin/housekeep.py's record) against
    housekeeping.every_days, and what it returned in counts; read False when there is no record (before v19.4).
    summary: the top line, the stuck orders and the orders held past the limit on the owner and on anyone else."""
    waiting = [{"order": oid, "row": h["kind"], "age": h.get("age"), "held": h.get("held") or oid}
               for oid, h in holds.items() if h and h.get("kind") in WAIT_ROWS]
    waiting.sort(key=lambda w: (WAIT_ROWS.index(w["row"]), -(w["age"] or 0), _n(w["order"])))
    days = _days(now, DESIGN_DAYS, tz)
    count = dict.fromkeys(days, 0)
    for c in confirmed_list(rec):
        d = _utc_day(c["at"], tz)
        if d in count:
            count[d] += 1
    hk = {"read": housekeeping is not None and not housekeeping.get("absent"),
          "every_days": (housekeeping or {}).get("every_days"), "rows": []}
    every = (hk["every_days"] or 0) * 86400.0
    for repo, r in sorted(((housekeeping or {}).get("runs") or {}).items()):
        got = r.get("returned") or {}
        age = now - r["started"] if r.get("started") else None
        hk["rows"].append({"repository": repo, "room": r.get("room"), "started": r.get("started"), "age": age,
                           "outcome": r.get("outcome"), "late": bool(every and age is not None and age > every),
                           "returned": {"fixed": len(got.get("fixed") or []), "behaviour": len(got.get("behaviour") or []),
                                        "security": len(got.get("security") or []), "gaps": list(got.get("gaps") or [])}
                           if r.get("returned") else None})
    limit = held_limit_hours * 3600
    past = [w for w in waiting if w["row"] != "stuck" and (w["age"] or 0) > limit]
    summary = {"stuck": sum(w["row"] == "stuck" for w in waiting), "you": sum(w["row"] in ON_YOU for w in past),
               "others": sum(w["row"] not in ON_YOU for w in past)}     # the review of #47 (1): a run request is his
    return {"summary": summary, "waiting": waiting, "usual": _median([w["age"] for w in waiting if w["age"] is not None]),
            "limit": held_limit_hours * 3600, "confirmed_days": [{"day": d, "n": count[d]} for d in days],
            "confirmed_median": _median(list(count.values())), "housekeeping": hk}


def subagent_health(definitions, starts, warn=None):
    """v19.6 (K2): what Health says of the subagent definitions. unmeasured: each definition (type/name) with no start
    recorded, by a run or by a probe; over: each whose last start is above agents.start_size_warn (None: no warning),
    with that start and whether a probe took it."""
    last = {}
    for s in starts:
        if s.get("start_size") is not None:
            last[s["name"]] = s
    over = [{"definition": "%s/%s" % (k, n), "start": last[n]["start_size"], "probe": bool(last[n]["probe"])}
            for k, n in definitions if n in last and warn is not None and last[n]["start_size"] > warn]
    return {"unmeasured": ["%s/%s" % (k, n) for k, n in definitions if n not in last], "over": over, "warn": warn}


MOVED_SHOWN_SECONDS = 86400.0      # a moved model stands on Health this long from the session that moved


def _lane(s, kind):
    """The first review of #49 (figures 2): the sessions one configured model runs: an agent's own, and the planner's
    by job kind (spec, phase and sorting jobs on spec_model, the rest on orders_model, floor.py). The second review of #49
    (figures 2): a planner session with no kit job is the owner's own (floor.py), on the planner's own model: its own
    lane, compared only with the owner's other sessions."""
    if kind == "planner":
        job = str(s.get("order") or "")
        return (s.get("agent"), "spec" if job.startswith(SPEC_JOBS) else "orders" if job else "owner")
    return (s.get("agent"), "")


def moved_models(sessions, types, now=None):
    """v19.6 (K3): an agent whose session reported another model than the session before it on the same configured
    model. The first review of #49 (figures 2): like is compared with like (each agent by its stem, the planner by job
    kind), names without regard to case, and a move stands MOVED_SHOWN_SECONDS from the session that moved, named at
    that session, never raised again. sessions: the store's session_models() (by when each began; one with no model
    reported yet is skipped); types: {agent: type}. -> [{type, agent, session, from, to, t}], one per lane that moved."""
    lanes = {}
    for s in sorted(sessions or [], key=lambda r: (r.get("t0") or 0, r.get("session") or "")):
        kind = types.get(s.get("agent"))
        if kind and s.get("model"):
            lanes.setdefault((kind,) + _lane(s, kind), []).append(s)
    out = []
    for key, runs in sorted(lanes.items()):
        moved = [i for i in range(1, len(runs)) if str(runs[i]["model"]).lower() != str(runs[i - 1]["model"]).lower()]
        if not moved:
            continue
        i = moved[-1]
        if now is not None and (runs[i].get("t0") or 0) < now - MOVED_SHOWN_SECONDS:
            continue
        out.append({"type": key[0], "agent": runs[i]["agent"], "session": runs[i]["session"],
                    "from": runs[i - 1]["model"], "to": runs[i]["model"], "t": runs[i].get("t0")})
    return out


def _median(xs):
    xs = sorted(xs)
    if not xs:
        return None
    m = len(xs) // 2
    return xs[m] if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2


def _rank(xs, q):
    """The nearest-rank q-th share of xs (q in 0..1): the least value q of them fall under or at."""
    import math
    xs = sorted(xs)
    return xs[max(0, math.ceil(q * len(xs)) - 1)] if xs else None


MARK_DAYS = 28                     # the confirmed orders drawn: the last four weeks, as the days chart


# v19.6 (K4): the Opus seats Efficiency shows apart, each a share of all the week's weighted tokens: the vault's own
# session, the planner's spec and phase jobs (orders named spec@ and phase@, their subagents too) and the
# test-inspector subagent
SEATS = (("vault", "the vault's own session"), ("spec", "the planner's spec and phase jobs"),
         ("test-inspector", "the test-inspector subagent"))
SPEC_JOBS = ("spec@", "phase@", "sorting@")          # v2.0.0 (part 6, K4): the sorting too


def order_at(timeline, ends, agent, minute):
    """v19.6 (K4): the order a ledger row of `agent` at epoch `minute` was spent on: the order its agent last had (the
    store's order_timeline: each main-session minute's, each subagent run's start), unless that order ended before
    the minute; None for no order."""
    pts = timeline.get(agent) or ()
    i = bisect.bisect_right(pts, (minute, "\uffff")) - 1
    if i < 0 or not pts[i][1]:
        return None
    oid = pts[i][1]
    end = ends.get(oid)
    return None if end is not None and minute * 60.0 > end else oid


def _seat(r, oid, vault):
    if r.get("sub") == "test-inspector":
        return "test-inspector"
    if vault and r.get("agent") == vault and not r.get("sub"):
        return "vault"
    if oid and oid.startswith(SPEC_JOBS):
        return "spec"
    return None


def week_figures(ledger, timeline, ends, samples, now, vault, token_weights, model_weights, marked=(), tz=None):
    """v19.6 (K4): the figures on all the week's tokens, from the ledger's rows (data decision 3, settled in v19.6:
    every row of the fleet, not the orders' only). week_tokens: the week's weighted tokens; by_model and opus_share:
    the shares by model (None and {} for a week with no work); seats: each Opus seat's weighted tokens, share and
    models, its weighted tokens on Opus (`opus`) and whether all the rest are its subagents' (`rest_subagents`);
    points: each order's estimated cost in points of the weekly limit, {order: {pct, shared}}: each rise of the meter
    between two readings of one week, shared by the weighted tokens of every row spent in it (an order's: its agent's
    rows while it had the order), `shared` the number of other orders that shared a rise with it;
    incomplete_days: the week's days holding a marked ledger row (`factory ledger repair`), incomplete, not quiet."""
    import efficiency
    lo = now - WEEK
    rows = sorted(((r["minute"], r, efficiency.weigh(r, token_weights, model_weights),
                    order_at(timeline, ends, r.get("agent"), r["minute"])) for r in ledger or ()),
                  key=lambda x: x[0])
    week_rows = [x for x in rows if lo <= x[0] * 60.0 < now]
    total = sum(w for _, _, w, _ in week_rows)
    by_model, seats = {}, {k: {"weighted": 0.0, "models": set(), "opus": 0.0, "rest_subagents": None} for k, _ in SEATS}
    for _, r, w, oid in week_rows:
        m = str(r.get("model") or "unknown").lower()
        by_model[m] = by_model.get(m, 0.0) + w
        seat = _seat(r, oid, vault)
        if seat:
            s = seats[seat]
            s["weighted"] += w
            if w:
                s["models"].add(m)
            if m == "opus":
                s["opus"] += w
            elif w:     # the second review of #49 (figures 1): whose the seat's tokens off Opus are, its subagents' or not
                theirs = bool(r.get("sub")) and seat != "test-inspector"     # that seat's rows are its own
                s["rest_subagents"] = theirs if s["rest_subagents"] is None else s["rest_subagents"] and theirs
    shares = {m: v / total for m, v in by_model.items()} if total else {}
    points, others, covered = {}, {}, {}
    minutes = [x[0] for x in rows]
    reads = sorted(samples or ())
    for (t0, u0, r0), (t1, u1, r1) in zip(reads, reads[1:]):
        if r0 != r1 or u1 is None or u0 is None or u1 < u0:
            continue        # a reset, a fall or a reading of another week moves nothing, and covers nothing
        part = rows[bisect.bisect_right(minutes, t0 / 60.0):bisect.bisect_right(minutes, t1 / 60.0)]
        part = [x for x in part if t0 < x[0] * 60.0 <= t1]
        for _, _, w, oid in part:   # the first review of #49 (figures 5): minutes between two readings of one week are
            if oid:                 # read, a reading that did not move too
                covered[oid] = covered.get(oid, 0.0) + w
        spent = sum(w for _, _, w, _ in part)
        if u1 == u0 or not spent:
            continue
        mine = {}
        for _, _, w, oid in part:
            if oid and w:
                mine[oid] = mine.get(oid, 0.0) + w
        for oid, w in mine.items():
            points[oid] = points.get(oid, 0.0) + (u1 - u0) * w / spent
            others.setdefault(oid, set()).update(o for o in mine if o != oid)
    whole = {}
    for _, _, w, oid in rows:
        if oid in points:
            whole[oid] = whole.get(oid, 0.0) + w
    days = sorted({_utc_day(m * 60.0, tz) for m in marked or () if lo <= m * 60.0 < now})
    return {"week_tokens": total, "by_model": shares, "opus_share": shares.get("opus", 0.0) if shares else None,
            "seats": [{"seat": k, "label": label, "weighted": seats[k]["weighted"],
                       "share": seats[k]["weighted"] / total if total else None, "models": sorted(seats[k]["models"]),
                       "opus": seats[k]["opus"], "rest_subagents": bool(seats[k]["rest_subagents"])}
                      for k, label in SEATS],
            "points": {o: {"pct": p, "shared": len(others.get(o, ())),                  # figures 5: not every
                           "partial": covered.get(o, 0.0) < whole.get(o, 0.0) - 1e-9}   # minute of it read
                       for o, p in points.items()},
            "incomplete_days": days}


def _with_points(cost, oid, ledger_week):
    """v19.6 (K4): an order's cost with its estimated points of the weekly limit, {pct, shared}, None when the meter
    gave none"""
    if cost is not None:
        cost["points"] = ((ledger_week or {}).get("points") or {}).get(oid)
    return cost


def first_denial(o):
    """v19.6 (K4): when an order was first denied (its first deny ruling's time), None if never"""
    return next((r.get("at") for r in (o or {}).get("rulings") or [] if r.get("verdict") == "deny" and r.get("at")),
                None)


def _subagents_from(upgrades):
    """the second review of #47 (data 5c): the day of the factory's first install: every release of three numbers records subagent
    runs (v2.0.0, K6)"""
    days = sorted(u.get("day") for u in upgrades or [] if u.get("day") and naming.version_key(str(u.get("version") or "").lstrip("v")))
    return days[0] if days else None


def spend_doc(rec, costs, now, week, since, token_weights, model_weights, figures=None, passes=None, unavailable=None,
               tz=None, upgrades=None):
    """v19.5 (K5): what the orders cost, from the history store's order rows (every row, a finished phase's too).
    confirmed: each order that ended done in the last four weeks, one mark by its weighted tokens, by when it ended, with the middle order
    and the 85th of 100, and the same by agent type. agents: this week (an order counts in the week it ended, or now
    while it is worked), each agent's own session beside its subagents', largest first, with the requirements its
    done orders cover. figures: the week's weighted tokens by model (shares adding to one), Opus's share, the week's
    share of verdicts denied, and the middle start size for each agent type's own session and each subagent."""
    rows = [r for r in costs or [] if r.get("order")]
    priced = [(r, cost_of(r, token_weights, model_weights)) for r in rows]
    # the review of #47 (data 9, 4): a mark is an order the inspector confirmed, at its confirm, and only a cost the
    # store counted whole (a row picked before the store counted is partial)
    confirms = {c["order"]: c["at"] for c in confirmed_list(rec)}
    done = sorted(((r, c, confirms[r["order"]]) for r, c in priced
                   if r["order"] in confirms and r.get("sessions_on_record") is not False
                   and confirms[r["order"]] >= now - MARK_DAYS * 86400.0), key=lambda rca: (rca[2], _n(rca[0]["order"])))
    marks = [{"order": r["order"], "agent": r.get("agent"), "type": r.get("type"), "weighted": c["weighted"],
              "parts": len(c["parts"]), "ended": at} for r, c, at in done]
    by_type = {}
    for m in marks:
        by_type.setdefault(m["type"] or "unknown", []).append(m["weighted"])
    def ended(r, c):
        """the review of #47 (data 2): an order the cost record never saw end (a merge's `checked`, a mail order closed
        by the kit, an answer) ended at its last move in the record. One picked now is worked now, whatever its row
        says: a denial sends it back to picked with no pick line, so its row keeps the denial as its end."""
        o = rec.orders.get(r["order"]) or {}
        if o.get("status") == "picked":        # the second review of #47 (data 2): denied and worked on since
            return now
        return c["ended"] or o.get("since") or r.get("picked") or 0
    in_week = [(r, c) for r, c in priced if ended(r, c) >= now - WEEK]
    agents = {}
    for r, c in in_week:
        a = agents.setdefault(r.get("agent"), {"agent": r.get("agent"), "type": r.get("type"), "own": 0.0,
                                               "subagents": 0.0, "subagent_runs": 0, "orders": 0, "requirements": 0})
        a["own"] += c["parts"][0]["weighted"]
        a["subagents"] += sum(p["weighted"] for p in c["parts"][1:])
        a["subagent_runs"] += len(c["parts"]) - 1
        a["orders"] += 1
        if r["order"] in confirms:      # the second review of #47 (data 5b): confirmed, not only reported done
            a["requirements"] += len((rec.orders.get(r["order"]) or {}).get("covers") or [])
    for a in agents.values():
        total = a["own"] + a["subagents"]
        a["per_requirement"] = total / a["requirements"] if a["requirements"] else None
    # v19.6 (K4): the shares by model are of all the week's tokens (data decision 3), the ledger's, as each Opus seat's
    fig = figures or {"week_tokens": 0, "by_model": {}, "opus_share": None, "seats": [], "points": {},
                      "incomplete_days": []}
    points = fig["points"]
    for m in marks:
        m["points"] = points.get(m["order"])
    import work_lists
    by_list = work_lists.by_week(rec, [(r["order"], ended(r, c), c["weighted"]) for r, c in priced], tz)
    kinds = {}
    for r, c in in_week:
        k = (rec.orders.get(r["order"]) or {}).get("kind")
        if k in ("tests", "code"):
            d = kinds.setdefault(k, {"orders": 0, "weighted": 0.0, "each": [], "points": None, "partial": False})
            d["orders"] += 1
            d["weighted"] += c["weighted"]
            d["each"].append(c["weighted"])
            if r["order"] in points:
                d["points"] = (d["points"] or 0.0) + points[r["order"]]["pct"]
                # the second review of #49 (figures 4): a kind holding a partial order's points is partial too
                d["partial"] = d["partial"] or bool(points[r["order"]].get("partial"))
    kinds = {k: {"orders": d["orders"], "weighted": d["weighted"], "median": _median(d["each"]), "points": d["points"],
                 "partial": d["partial"]} for k, d in sorted(kinds.items())}
    denied_passes = []
    for r, c in in_week:
        o = rec.orders.get(r["order"]) or {}
        p = (passes or {}).get(r["order"])
        if first_denial(o) is None or not p:
            continue
        first, second = (cost_of(p[k], token_weights, model_weights) for k in ("first", "second"))
        denied_passes.append({"order": r["order"], "agent": r.get("agent"), "type": r.get("type"),
                              "denied_at": first_denial(o), "first": first["weighted"], "second": second["weighted"]})
    starts = {}
    for r, c in priced:
        t = starts.setdefault(r.get("type") or "unknown", {"own": [], "subagents": {}})
        if c["parts"][0]["start_size"] is not None:
            t["own"].append(c["parts"][0]["start_size"])
        for p in c["parts"][1:]:
            if p["start_size"] is not None:
                t["subagents"].setdefault(p["name"], []).append(p["start_size"])
    judged = week["confirmed"] + week["denied"]
    runs = [(len(c["parts"]) - 1, at) for r, c, at in done]
    took = requirement_days(rec, rows, confirms, now)
    sub_from = _subagents_from(upgrades)
    return {"counted": bool(rows), "since": since, "since_day": _utc_day(since, tz) if since else None,
            "subagents_from": sub_from, "subagents_from_t": _day_start(sub_from, tz) if sub_from else None,
            "subagents": any(r.get("subagents") for r in rows),     # the review of #47 (data 4): from v19.4 only
            "confirmed": {"days": MARK_DAYS, "marks": marks, "median": _median([m["weighted"] for m in marks]),
                          "p85": _rank([m["weighted"] for m in marks], 0.85),
                          "by_type": {t: {"orders": len(v), "median": _median(v), "p85": _rank(v, 0.85)}
                                      for t, v in sorted(by_type.items())}},
            "agents": sorted(agents.values(), key=lambda a: (-(a["own"] + a["subagents"]), a["agent"] or "")),
            "lists": by_list,                                      # v22.3 (K8): each list's share of the tokens, by week
            "figures": {"by_model": fig["by_model"], "opus_share": fig["opus_share"], "week_tokens": fig["week_tokens"],
                        "seats": fig["seats"], "kinds": kinds, "denied_passes": denied_passes,
                        "incomplete_days": fig["incomplete_days"], "unavailable": None if figures else unavailable,
                        "denied": {"denied": week["denied"], "of": judged,
                                   "share": week["denied"] / judged if judged else None},
                        "requirement_days": _week_and_all(took, now), "subagents_each": _week_and_all(runs, now),
                        "start_sizes": {t: {"own": _median(v["own"]),
                                            "subagents": {n: _median(x) for n, x in sorted(v["subagents"].items())}}
                                        for t, v in sorted(starts.items())}}}


def requirement_days(rec, rows, confirms, now):
    """v2.0.0 (part 4, K7): [(days, when done)] for each requirement done in the last four weeks: from the first pick of the orders that cover
    it to the last of their confirms; an order that names none has its task's, and
    one written before the spec changed the requirement counts for its old text alone; each task that has it has its own days. One with an order still open, or with a pick not on record, is left out."""
    import board
    picked = {r["order"]: r.get("picked") for r in rows}
    past = {(tid, r["id"]): r["past"] for tid, task in rec.tasks.items() for r in board.requirements(task) if "past" in r}
    covered = {}
    for o in rec.orders.values():
        if o.get("status") != "withdrawn":
            for req in board.coverable(rec, o) if o.get("kind") in ("tests", "code", "one", None) else o.get("covers") or []:
                key = (o.get("task"), req)            # a requirement changed when its task was done is a new task's
                if _n(o["id"]) > past.get(key, -1):
                    covered.setdefault(key, []).append(o["id"])
    out = []
    for ids in covered.values():
        if all(i in confirms and picked.get(i) for i in ids) and any(rec.orders[i].get("kind") != "tests" for i in ids):     # its tests alone build nothing
            at = max(confirms[i] for i in ids)
            if at >= now - MARK_DAYS * 86400.0:
                out.append(((at - min(picked[i] for i in ids)) / 86400.0, at))
    return sorted(out, key=lambda x: x[1])


def _week_and_all(pairs, now):
    """[(value, when)] of the last four weeks -> this week's count, middle and most, and the middle of all four to hold it against."""
    week = [v for v, at in pairs if at >= now - WEEK]
    return {"count": len(week), "median": _median(week), "most": max(week, default=None), "of": len(pairs), "usual": _median([v for v, _ in pairs])}


DESIGN_DAYS = 14


def _utc_day(t, tz=None):
    """the day of t in the factory's time zone (the review of #47, data 8: Health's mail panel counts by it), UTC with
    none"""
    return datetime.datetime.fromtimestamp(t, tz or datetime.timezone.utc).strftime("%Y-%m-%d")


def _days(now, n, tz=None):
    """the last n days to now's, oldest first; by noon of each, so a day of 23 or 25 hours is still one day"""
    noon = _day_start(_utc_day(now, tz), tz) + 43200
    return [_utc_day(noon - (n - 1 - i) * 86400.0, tz) for i in range(n)]


def design_doc(rec, log, now, owners, vault, change_orders, tz=None):
    """v19.5 (K4): the Design screen's figures. open_series: the gaps open at each of the last fourteen days' end
    (today's at now); marks: each change order applied in those days, with the gaps it closed and opened; by_level:
    the open gaps by level and by who has them; questions: each open question, the oldest first, with the orders it
    still holds and who has it."""
    import board
    import unplanned
    days = [_day_start(d, tz) for d in _days(now, DESIGN_DAYS, tz)]
    series = []
    for start in days:
        at = min(_day_start(_utc_day(start + 129600.0, tz), tz), now)      # the next day's start (a day may be 23 h)
        series.append({"day": _utc_day(start, tz), "open": sum(
            1 for g in rec.gaps.values() if (g.get("opened") or 0) <= at and not ((g.get("closed") or 0) and g["closed"] <= at))})
    marks = [{"day": _utc_day(c["t"], tz), "name": os.path.basename(c.get("name") or ""), "closed": c.get("closed", 0),
              "opened": c.get("opened", 0)}
             for c in sorted(change_orders or [], key=lambda c: c.get("t") or 0) if (c.get("t") or 0) >= days[0]]
    added = unplanned._added(log)
    by_level = {lv: {"owner": 0, "vault": 0, "planner": 0} for lv in ("scope", "goal", "task", "order")}
    for g in rec.gaps.values():
        if not g.get("closed") and g.get("level") in by_level:
            by_level[g["level"]][unplanned.holder(g, added)[0]] += 1
    holding = {}
    for oid, o in rec.orders.items():
        if o.get("status") in ("done", "withdrawn"):
            continue
        for k, i in board.unresolved(rec, o):
            if k == "question":
                holding.setdefault(i, []).append(oid)
    questions = []
    for qid, q in rec.questions.items():
        if q.get("answer") is not None:
            continue
        to = q.get("to")
        holder = "you" if to in owners else "vault" if vault and to == vault else "other"
        questions.append({"id": qid, "to": to, "by": q.get("by"), "holder": holder, "text": _cut(q.get("asked")),
                          "since": q.get("at"), "age": (now - q["at"]) if q.get("at") else None,
                          "holds": sorted(holding.get(qid, []), key=_n), "letter": q.get("letter")})
    questions.sort(key=lambda r: (r["since"] or now, _n(r["id"])))
    return {"open_series": series, "marks": marks, "by_level": by_level, "questions": questions}


def _by_kind(gaps, opened_at):
    import vaultnotes
    out = {k: {"planning": 0, "build": 0} for k in vaultnotes.GAP_KINDS}
    for g in gaps:
        k = g.get("kind") if g.get("kind") in out else "other"
        out[k]["build" if opened_at is not None and (g.get("opened") or 0) >= opened_at else "planning"] += 1
    return out


def unplanned_doc(rec, log, now, tasks_out, open_phase, phases_out):
    import unplanned
    rows = unplanned.view(rec, log)
    where_of = {}
    for t in rec.tasks.values():
        where_of[t["id"]] = [_link_target(b) for b in (t.get("front") or {}).get("builds") or []]
    for g in rec.goals.values():
        where_of[g["id"]] = [_link_target(s) for s in (g.get("front") or {}).get("spec") or []]

    def row(r):
        g = rec.gaps.get(r["gap"]) or {}
        return {"gap": r["gap"], "rule": r["rule"], "level": r["level"], "phase": r["phase"], "kind": r["kind"],
                "missing": _cut(r["missing"]), "holds": r["holds"], "who": r["who"], "since": r["since"],
                "age": now - r["since"] if r["since"] else None,
                "where": [w for h in r["holds"] for w in where_of.get(h, [])], "why": g.get("escalated_why")}
    out = [row(r) for r in rows]
    live = {p["number"] for p in phases_out if p["state"] != "finished"}
    planner_tasks = [{"task": t["id"], "phase": t["phase"], "goal": t["goal"], "title": t["title"],
                      "when": t["no_orders"]["when"], "why": t["no_orders"]["why"],
                      "found": {"gaps": sum(1 for g in rec.gaps.values() if not g.get("closed")
                                            and t["id"] in (g.get("holds") or [])),
                                "already_true": sum(1 for r in _requirements(rec.tasks[t["id"]]) if _met(r))}}
                     for t in sorted(tasks_out, key=lambda t: (_phase_key(t["phase"]), t["goal"] or "",
                                                               t["rank"] if t["rank"] is not None else 10 ** 9))
                     if t["no_orders"] and t["no_orders"]["when"] not in ("never", "chore") and t["phase"] in live]
    found = None
    if open_phase is not None:
        ts = [t for t in tasks_out if t["phase"] == open_phase]
        tids = {t["id"] for t in ts}
        found = {"phase": open_phase,
                 "already_true": sum(1 for t in ts for r in _requirements(rec.tasks[t["id"]]) if _met(r)),
                 "untestable": sum(1 for g in rec.gaps.values() if str(g.get("phase")) == open_phase
                                   and g.get("kind") == "untestable"),
                 "split": sum(1 for t in ts if len(t["agents"]) > 1),
                 "replaced": sum(1 for o in rec.orders.values() if o.get("replaces") and o.get("task") in tids)}
    with_you = [r for r in out if r["who"] == "owner"]
    with_vault = [r for r in out if r["who"] == "vault"]
    planner_gaps = [r for r in out if r["who"] == "planner"]
    return {"with_you": with_you, "with_vault": with_vault, "planner": {"gaps": planner_gaps, "tasks": planner_tasks},
            "counts": {"with_you": len(with_you), "with_vault": len(with_vault), "planner_gaps": len(planner_gaps),
                       "tasks_without_orders": len(planner_tasks)},
            "found": found}


def order_base(rel):
    """A change order's name, wherever its letter has been moved. v2.0.0 (part 5, K4): documents delivered are all
    `document.md`, so one of these goes by its package's name."""
    path, base = os.path.split(rel)
    return os.path.basename(path) + ".md" if base == "document.md" and os.path.basename(path) else base


def change_order_rows(applied, gaps):
    """applied: [{name, commit, t, from}] oldest first (the vault's commits carrying `Change-order:`); gaps: the
    record's. -> each with the gaps it closed (closed by it) and opened (filed after it, before the next)."""
    out = []
    for i, c in enumerate(applied):
        nxt = applied[i + 1]["t"] if i + 1 < len(applied) else None
        base = order_base(c["name"] or "")
        closed = sum(1 for g in gaps.values() if g.get("closed_by") and order_base(
            str(g["closed_by"]).replace("change order ", "")) == base)
        opened = sum(1 for g in gaps.values() if (g.get("opened") or 0) >= c["t"]
                     and (nxt is None or (g.get("opened") or 0) < nxt))
        out.append(dict(c, closed=closed, opened=opened, name=base if (c["name"] or "").endswith("/document.md") else c["name"]))
    return out


def applied_change_orders(vault):
    """[{name, commit, t, from}] from the vault's git log, oldest first, the last CHANGE_ORDERS_MAX."""
    r = subprocess.run(["git", "-C", vault, "log", "-n", str(CHANGE_ORDERS_MAX), "--format=%x1e%H%x1f%ct%x1f%B",
                        "-F", "--grep", "Change-order: ", "HEAD", "--not", "--glob=refs/factory/befor[e]"], capture_output=True, text=True)
    if r.returncode != 0:
        return []
    out = []
    for chunk in r.stdout.split("\x1e")[1:]:
        parts = chunk.split("\x1f")
        if len(parts) < 3:
            continue
        name = sender = None
        for line in parts[2].splitlines():
            key, _, value = line.partition(": ")
            said = re.match(r"^From (\S+); applied whole", line)     # the review of #47 (data 7): changeorder.message
            if key == "Change-order":
                name = value.strip()
            elif key == "From":
                sender = value.strip()
            elif said and said.group(1) != "its":
                sender = said.group(1)
        if name:
            out.append({"name": name, "commit": parts[0][:12], "t": float(parts[1]), "from": sender})
    return sorted(out, key=lambda c: c["t"])


def costliest(costs, token_weights, model_weights, rec, n=50):
    """The review of #47 (10e): the costliest orders of every cost row, a finished phase's too (the document's orders
    leave those out), without their parts: what order_cost lists with no order named."""
    out = []
    for r in costs or []:
        c = cost_of(r, token_weights, model_weights) if r.get("order") else None
        if c:
            o = rec.orders.get(r["order"]) or {}
            out.append({"order": r["order"], "agent": r.get("agent"), "status": o.get("status"),
                        "weighted": c["weighted"], "parts": len(c["parts"])})
    return sorted(out, key=lambda x: (-(x["weighted"] or 0), _n(x["order"])))[:n]


def fold(doc):
    """Over MAX_BYTES, the parts that grow are left out in turn (the review of #47, 10c): done orders, then the tasks
    of finished phases (their phase keeps its counts), then confirms older than a year; folded says which."""
    size = len(json.dumps(doc).encode())
    if size <= MAX_BYTES:
        return doc
    left = []
    finished = {p["number"] for p in doc.get("phases") or [] if p.get("state") == "finished"}
    year = (doc.get("confirmed") or [{}])[-1].get("at", 0) - 365 * 86400.0 if doc.get("confirmed") else 0
    for what, step in (("done orders", lambda d: d.update(orders=[o for o in d["orders"]
                                                                 if o["status"] not in ("done", "withdrawn")])),
                       ("tasks of finished phases", lambda d: d.update(tasks=[t for t in d["tasks"]
                                                                              if t.get("phase") not in finished])),
                       ("confirms over a year old", lambda d: d.update(confirmed=[c for c in d.get("confirmed") or []
                                                                                  if c["at"] >= year]))):
        step(doc)
        left.append(what)
        if len(json.dumps(doc).encode()) <= MAX_BYTES:
            break
    doc["folded"] = "%s left out: the document was %d bytes, over %d" % (", ".join(left), size, MAX_BYTES)
    return doc


# ---------------------------------------------------------------- the source

class WorkSource:
    """config: the factory's settings; store: the history store (order rows), or None; agents: a function -> the
    snapshot's agents ({name, type, model, doing}); upgrades: a function -> [{version, day}]."""

    def __init__(self, config, store=None, agents=lambda: None, upgrades=lambda: [], clock=time.time,
                 cache_seconds=CACHE_SECONDS, tz=None, wait=None):
        self.config, self.store, self.agents, self.upgrades, self.clock = config, store, agents, upgrades, clock
        self.tz = tz                    # the factory's time zone, as Health's mail panel reads it (review of #47, 8)
        self.cache_seconds = cache_seconds
        self.lock = threading.Lock()
        # v21 (K8): built on a thread of its own; a request waits at most `wait` seconds (None: until it is built)
        self._kept = kept.Kept(lambda: self.build()[1], cache_seconds, wait=wait, clock=clock, name="work")

    def housekeeping(self):
        """v19.5 (K6): bin/housekeep.py's record, <tools_dir>/housekeeping/runs.json, read as it is: no lock taken and
        nothing made (the monitor writes nothing). -> {runs, every_days}, or {absent} with no record (before v19.4)."""
        every = int(((getattr(self.config, "housekeeping", None) or {}).get("every_days", 7)))
        try:
            path = self.config.at_root(os.path.join(self.config.layout["tools_dir"], "housekeeping", "runs.json"))
            with open(path, encoding="utf-8") as h:
                runs = json.load(h)
        except (AttributeError, KeyError, OSError, ValueError):
            return {"absent": True, "every_days": every}
        return {"runs": runs if isinstance(runs, dict) else {}, "every_days": every}

    def pace(self):
        """v19.6 (K1): the weekly limit against its pace line, as the watcher reads it (bin/fleetwatch.py's pace_now,
        read only: the hold the watcher last kept is read, nothing is written). -> {used, line, ceiling, holding,
        resumes_at, words}, or None with no gate, no weekly reading or pace off."""
        try:
            import fleetwatch
            got = fleetwatch.pace_now(self.config, self.clock())
            words = fleetwatch.pace_words(self.config, got, self.clock())
        except Exception:
            return None
        if not words:
            return None
        try:                                 # v21.6 (K2): when the reading was taken, and by what
            import usagecheck
            read = usagecheck.read_words(self.config, self.clock())
        except Exception:
            read = None
        return dict({k: got[k] for k in ("used", "line", "ceiling", "holding", "resumes_at")}, words=words, read=read)

    def gate(self):
        """V20 (H5, ruling 9): the usage gate as the fence reads it (hooks/usage_gate's state, read only): shut unless
        its state is ok, so a meter that cannot be read is a shut gate. -> {shut, state, used, threshold, limit,
        resets_at}, or None for a factory with no gate in its settings."""
        g = getattr(self.config, "gate", None)
        if not g:
            return None
        try:
            where = os.path.join(KIT, "hooks", "usage_gate")
            if where not in sys.path:
                sys.path.insert(0, where)
            import usage_gate
            info = usage_gate.state(self.config.at_root(g["meter_file"]), g.get("threshold"), self.clock())
        except Exception:
            return {"shut": True, "state": "malformed", "used": None, "threshold": None, "limit": None, "resets_at": None}
        return {"shut": info["state"] != "ok", "state": info["state"], "used": info.get("used"),
                "threshold": info.get("threshold"), "limit": info.get("limit"), "resets_at": info.get("resets_at")}

    def subagents(self, now):
        """v19.6 (K2): `factory probe`'s rows read into the store (added once), then Health's subagents block (every
        definition the kit ships, against every recorded start) and Efficiency's subagent rows for SUBAGENT_DAYS days.
        -> (health block or None, days). None and [] when the store cannot say (no history, before v19.6). The second
        review of #49 (figures 5): self.days_unavailable says why there are no days when the store could not say."""
        store = self.store
        self.days_unavailable = None
        if store is None or not hasattr(store, "subagent_starts"):
            self.days_unavailable = "the monitor keeps no history store"
            return None, []
        try:
            path = self.config.at_root(os.path.join(self.config.layout["tools_dir"], "watch", "probes.jsonl"))
            rows = []
            with open(path, encoding="utf-8") as h:
                for line in h:
                    try:
                        got = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(got, dict) and got.get("probe") is True:
                        rows.append(got)
            store.add_probes(rows)
        except (AttributeError, KeyError, OSError):
            pass
        try:
            import fleetprobe
            health = subagent_health(fleetprobe.definitions(), store.subagent_starts(),
                                     getattr(self.config, "start_size_warn", None))
        except Exception:
            health = None
        try:
            days = store.subagent_days(self.tz or datetime.timezone.utc, now - SUBAGENT_DAYS * 86400.0)
        except Exception as e:      # not a quiet fortnight: said so, as the week's figures say it
            days = []
            self.days_unavailable = "the history store could not be read (%s)" % (str(e) or type(e).__name__)
        return health, days

    def models(self):
        """v19.6 (K3): Health's moved-model lines (moved_models), or None when the store cannot say."""
        store = self.store
        if store is None or not hasattr(store, "session_models"):
            return None
        try:
            types = {stem: a.get("type") for stem, a in (getattr(self.config, "agents", None) or {}).items()}
            return moved_models(store.session_models(), types, self.clock())
        except Exception:
            return None

    def build(self):
        import board
        now = self.clock()
        vault = getattr(self.config, "vault_dir", None)
        if not vault or not board.exists(vault):
            return now, (503, {"error": "no board record (a vault not converted to v19.1's record)"})
        try:
            with board._shared(vault):      # the review of #47 (10a): the record and its log, one moment
                rec = board.load(vault)
                log = board.log_entries(vault)
        except (board.Unreadable, OSError, ValueError) as e:
            return now, (503, {"error": "the board's record cannot be read: %s" % e})
        rows, since = None, None
        if self.store is not None and hasattr(self.store, "order_rows"):
            try:
                rows = self.store.order_rows()
                since = (self.store.orders_since() if hasattr(self.store, "orders_since")    # review of #47 (data 4)
                         else min((r["picked"] for r in rows if r.get("picked")), default=None))
            except Exception:
                rows = None
        try:
            import resolutions
            res = resolutions.entries(self.config)
        except Exception:
            res = None
        try:                                # the review of #47 (10b): one item this reading does not expect is a 503
            doc = self._work(rec, log, now, vault, rows, since, res)
        except Exception as e:
            return now, (503, {"error": "the work document could not be built: %s: %s" % (type(e).__name__, e)})
        doc["health"]["pace"] = self.pace()
        doc["health"]["gate"] = self.gate()          # V20 (H5, ruling 9): the second reason nothing moves
        doc["health"]["models"] = self.models()
        doc["health"]["subagents"], doc["spend"]["subagent_days"] = self.subagents(now)
        doc["spend"]["subagent_days_unavailable"] = self.days_unavailable
        doc["spend"]["subagent_today"] = datetime.datetime.fromtimestamp(
            now, self.tz or datetime.timezone.utc).strftime("%Y-%m-%d")
        doc["places"], doc["capacity"] = self.places(rec, now)
        doc["spend"]["figures"]["near_cap"] = self.near_cap(now)
        doc["now"] = datetime.datetime.fromtimestamp(now, datetime.timezone.utc).isoformat(timespec="seconds")
        return now, (200, fold(doc))

    def near_cap(self, now):
        """v2.0.0 (part 4, K7): {room: the seconds of the last week it was near its context's cap and took no new order}; None unread."""
        try:
            import theloop
            return theloop.near_cap(self.config, now - WEEK, now)
        except Exception:
            return None

    def places(self, rec, now):
        """v21 (K5): the places now (places.lanes_view: allowed, in use, the landing that set them, each agent's
        orders in work), for Lanes; and the capacity record over the last CAPACITY_DAYS, by the hour (the most allowed
        and the most used in each hour, and how often agents sat idle with work on their list), for Efficiency."""
        try:
            import placelog
            import places
            view = places.lanes_view(self.config, rec, now, follow=True)
            lines = places.read_lines(places.capacity_path(self.config), since=now - CAPACITY_DAYS * 86400)
            events = placelog.read_events(self.config, now - CAPACITY_DAYS * 86400)
        except Exception:
            return None, None
        hours = {}
        for l in lines:
            h = int(l.get("t") or 0) // 3600 * 3600
            b = hours.setdefault(h, {"t": h, "allowed": None, "in_use": None, "idle_with_work": 0, "working": 0, "n": 0,
                                     "classes": None, "measured": 0})
            # a line from before v2.0.0 counted second orders, in places past the baselines: no figure of these
            if l.get("counted") is False or "borrowed" in (l.get("places") or {}):
                b["allowed"] = max(b["allowed"] or 0, l.get("allowed") or 0)
            if "borrowed" in (l.get("places") or {}) and l.get("in_use") is not None:           # v2.0.0 (part 4): left out where the subagents could not be counted, never drawn as 0
                b["in_use"] = max(b["in_use"] or 0, l["in_use"])
            b["working"] = max(b["working"], len(l.get("working") or []))
            b["idle_with_work"] = max(b["idle_with_work"], len(l.get("idle_with_work") or []))
            b["n"] += 1
        # v21.2 (K3): room-hours in each class, each line for as long as it stands (v21.7: placelog.spans, which ends one
        # at a halt or a shut gate); a v21 line has none
        for l, start, end in placelog.spans(lines + placelog.stops(events), now, part="rooms"):
            for h in range(int(start) // 3600 * 3600, int(end) + 1, 3600):
                stood, b = min(end, h + 3600) - max(start, h), hours.get(h)
                if b is None or stood <= 0:
                    continue
                b["measured"] += stood
                c = b["classes"] = b["classes"] or dict.fromkeys(IDLE_CLASSES, 0.0)
                for cls in l["rooms"].values():
                    if cls in c:
                        c[cls] += stood
        for b in hours.values():                         # the mean count over the hour's measured time: room-hours
            if b["classes"] is not None:
                b["classes"] = {k: round(v / b["measured"], 2) for k, v in b["classes"].items()}
            del b["measured"]
        return view, {"hours": [hours[h] for h in sorted(hours)], "days": CAPACITY_DAYS,
                      "classes": list(IDLE_CLASSES)}

    def week(self, rec, rows, now, vault, tw, mw):
        """v19.6 (K4): (week_figures(), passes) from the store, or (None, None) without one: the ledger from a day
        before the week (an order begun then is priced whole), the order timeline, the meter's readings and the
        marked minutes over the same span, and a denied order's two passes."""
        store = self.store
        self.week_unavailable = None            # the first review of #49 (figures 3): why, when there are no figures
        if store is None or not hasattr(store, "ledger_rows"):
            self.week_unavailable = "the monitor keeps no history store"
            return None, None
        frm = now - WEEK - 86400.0
        ends = {r["order"]: r.get("ended") for r in rows or () if r.get("order")}
        try:
            fig = week_figures(store.ledger_rows(frm, now), store.order_timeline(frm - 86400.0, now), ends,
                               [x for x in store.meter_samples() if x[0] >= frm], now, vault, tw, mw,
                               marked=store.marked_minutes(), tz=self.tz)
            cuts = {oid: first_denial(o) for oid, o in rec.orders.items()
                    if first_denial(o) is not None and (o.get("since") or 0) >= now - 2 * WEEK}
            return fig, store.order_passes(cuts) if cuts else {}
        except Exception as e:      # a store that cannot answer leaves the figures out, never the document, and says so
            self.week_unavailable = "the history store could not be read (%s)" % (str(e) or type(e).__name__)
            return None, None

    def _followed(self, now):
        """v2.0.0 (part 2, K1): the settings the watcher goes by now, the spaces added or moved since the monitor's start too."""
        try:
            import placelog
            import places
            st = places.read_state(self.config)
            return places.as_watched(self.config, st, now, still=placelog.stopped(self.config, st, placelog.read_state(self.config), now))
        except Exception:
            return self.config

    def _work(self, rec, log, now, vault, rows, since, res):
        mon = getattr(self.config, "monitor", None) or {}
        fig, passes = self.week(rec, rows, now, getattr(self.config, "vault_stem", None),
                                mon.get("token_weights") or TOKEN_WEIGHTS, mon.get("model_weights") or MODEL_WEIGHTS)
        return work(rec, log, now, owners=("owner", getattr(self.config, "owner_mailbox", "owner")),
                   vault=getattr(self.config, "vault_stem", None), agents=self.agents(), costs=rows,
                   held_limit_hours=(getattr(self.config, "board", None) or {}).get("held_limit_hours", 24),
                   token_weights=mon.get("token_weights"), model_weights=mon.get("model_weights"), resolution=res,
                   change_orders=change_order_rows(applied_change_orders(vault), rec.gaps),
                   upgrades=self.upgrades(), costs_since=since, housekeeping=self.housekeeping(), tz=self.tz,
                   ledger_week=fig, passes=passes, week_unavailable=getattr(self, "week_unavailable", None),
                   halts=halts(now), config=self._followed(now),
                   verdict_wait_minutes=(getattr(self.config, "board", None) or {}).get("verdict_wait_minutes", 30))

    def doc(self):
        """-> (status, body): the last build's, with its age when it is older than the cache (v21, K8); before the first
        build, a 503 that says how long the read has run."""
        got, info = self._kept.get()
        if got is None:
            return kept.pending(info, "the board", self.clock)
        code, doc = got
        if code == 200 and info["age"] is not None and info["age"] > self.cache_seconds:
            doc = kept.stamp(doc, info, self.clock)
        return code, doc

    def poll(self):
        """v21 (K8): the collector's board thread keeps the document young, so a request finds it built."""
        self._kept.poll()
