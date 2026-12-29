#!/usr/bin/env python3
"""v19.3 (K10): the planner's part of `factory apply kit v19.3` on a running factory, and the gaps it leaves.

The orchestrator wrote a task's work orders when the task opened; the planner writes them when the task nears opening
(floor.order_jobs). A running factory has tasks the orchestrator never reached. At the install:

- every task of an open phase that has no work orders (not done or proposed done, not a chore of the vault's or the
  owner's) becomes one `order` gap (a task with no work orders), filed by the kit, holding the task. The task stays on the planner's list
  (floor.order_jobs reads past the kit's own gaps) and the gap closes, naming the orders, once they are written
  (close_filled, each planner pass);
- each phase not yet open with no goals becomes the planner's first job (`phase@<n>`); a phase with goals is planned;
- the orchestrator's waiting letters are listed in the plan. Its folder and mailbox stay; the kit sends it nothing and
  never starts it again (its table is read as retired, factory_config.RETIRED_TYPES).

Goals, tasks and orders keep their numbers, states and statuses: the install files gaps and nothing else on the board.
"""
import json
import os

import board
import names as naming  # noqa: E402  (hooks/, on the path from vaultnotes)

LEVEL = "order"                 # unplanned.LEVELS: a task with no work orders, the planner's
MISSING = ("no work orders: planned before v19.3, when the orchestrator wrote a task's orders as it opened; the "
           "planner writes them now")


def _orders_by_task(rec):
    out = {}
    for o in rec.orders.values():
        if o.get("task") and o.get("status") != "withdrawn":
            out.setdefault(o["task"], []).append(o["id"])
    return out


def kit_gap(g):
    """A gap the install filed, still open: it does not take its task off the planner's list."""
    return g.get("filed_by") == "kit" and g.get("level") == LEVEL and not g.get("closed")


def tasks_to_gap(rec):
    """The tasks of an open phase with no work orders and no gap of the kit's holding them, by rank."""
    import closing
    import floor
    by_task = _orders_by_task(rec)
    held = {h for g in rec.gaps.values() if kit_gap(g) for h in g.get("holds") or []}
    out = []
    for tid, t in rec.tasks.items():
        front = t.get("front") or {}
        if front.get("state") in ("done", "proposed done") or tid in by_task or tid in held:
            continue
        if front.get("component") in floor.NOT_A_TRADE and (front.get("type") != "chore" or floor.no_orders_for(t) or floor.run_asked(rec, tid)):
            continue
        if not floor.phase_open(rec, closing.of(rec).homes[tid]):
            continue
        out.append((board._rank(rec, tid), naming.sort_key(tid), tid))
    return [tid for *_, tid in sorted(out)]


def phase_of(rec, tid):
    import closing
    g = rec.goals.get(closing.of(rec).homes[tid]) or {}
    return str((g.get("front") or {}).get("phase") or "-")


def first_phases(rec):
    """The phases not yet open that no goal names: the planner's first jobs. A phase with goals is planned."""
    named = {str((g.get("front") or {}).get("phase") or "") for g in rec.goals.values()}
    return [p["number"] for p in sorted(rec.phases.values(), key=lambda p: (p.get("order") or 0, naming.phase_key(p["number"])))
            if not p.get("opened") and str(p["number"]) not in named]


def waiting_letters(config):
    """The letters still in the orchestrator's mailbox (not filed to handled/), oldest name first."""
    import floor
    box = os.path.join(config.correspondence, floor.legacy_orchestrator(config))
    try:
        return sorted(n for n in os.listdir(box) if n.endswith(".md") and os.path.isfile(os.path.join(box, n)))
    except OSError:
        return []


def found_in(config, rec):
    """What the install will do on a record not yet written (the plan, before a conversion in the same install)."""
    return {"gaps": tasks_to_gap(rec), "phases": first_phases(rec), "letters": waiting_letters(config),
            "opening": opening(rec)}


def opening(rec):
    """The review of #45 (spec 7): the planned goals K9 opens at the first pass (those that waited for the retired
    readiness review): the plan names them."""
    import unplanned
    return [gid for gid in sorted(rec.goals, key=naming.sort_key) if rec.goals[gid]["front"].get("state") in (None, "planned")
            and unplanned.opens(rec, gid)]


def apply(config, now, dry=False):
    """File the gaps and set the first jobs (dry: work them out only). -> {gaps, phases, letters}."""
    import floor
    found = {"gaps": [], "phases": [], "letters": waiting_letters(config), "opening": []}
    if not board.exists(config.vault_dir):
        return found
    with board.locked(config.vault_dir):
        rec = board.load(config.vault_dir)
        found["gaps"], found["phases"], found["opening"] = tasks_to_gap(rec), first_phases(rec), opening(rec)
        if dry:
            return found
        items = []
        for tid in found["gaps"]:
            gid = board._next(rec, "gaps", tid, also=[i["id"] for _, i in items])
            items.append(("gaps", {"id": gid, "phase": phase_of(rec, tid), "level": LEVEL, "missing": MISSING,
                                   "holds": [tid], "closed": None, "filed_by": "kit"}))
        if items:
            board._save_many(config.vault_dir, rec, items, "kit", now, "the v19.3 install",
                             {"gaps": [i["id"] for _, i in items]})
    if found["phases"]:
        with floor.Locked(config) as data:
            st = data.setdefault("planner", {})
            st["first"] = sorted(set(st.get("first") or []) | set(found["phases"]), key=naming.phase_key)
    return found


def plan_lines(config, found, settings=True):
    """settings: the retired settings' lines too (V20's plan says them once, with the others, and passes False)."""
    out = []
    if found["gaps"]:
        out.append("planner: %d task%s of an open phase with no work orders become%s an `order` gap the planner "
                   "fills: %s" % (len(found["gaps"]), "" if len(found["gaps"]) == 1 else "s",
                                  "s" if len(found["gaps"]) == 1 else "", ", ".join(found["gaps"])))
    else:
        out.append("planner: no task of an open phase is without work orders")
    if found["phases"]:
        out.append("planner: its first job%s: phase %s, not yet open, with no goals" % (
            "" if len(found["phases"]) == 1 else "s", ", phase ".join(found["phases"])))
    if found.get("opening"):              # the review of #45 (spec 7): the readiness review retires
        out.append("planned goal%s that open%s at the first pass (K9: planned, nothing holds %s; the readiness review "
                   "retires): %s" % ("" if len(found["opening"]) == 1 else "s", "s" if len(found["opening"]) == 1 else "",
                                     "it" if len(found["opening"]) == 1 else "them", ", ".join(found["opening"])))
    for line in getattr(config, "retired_lines", []) if settings else []:   # the review of #45 (planner 9)
        out.append("ignored: " + line)
    import floor
    stem = floor.legacy_orchestrator(config)
    if found["letters"]:
        out.append("the orchestrator retires: its folder and mailbox stay, it is not started again, and %d letter%s "
                   "wait%s in %s/ for no reader:" % (len(found["letters"]), "" if len(found["letters"]) == 1 else "s",
                                                     "s" if len(found["letters"]) == 1 else "", stem))
        out += ["  " + n for n in found["letters"]]
    else:
        out.append("the orchestrator retires: its folder and mailbox stay, it is not started again; no letter waits")
    return out


def close_filled(config, now):
    """Each gap of the install's whose task now has work orders, closed, naming them. -> the gaps closed."""
    import floor
    if not board.exists(config.vault_dir):
        return []
    with board.locked(config.vault_dir):
        rec = board.load(config.vault_dir)
        by_task = _orders_by_task(rec)
        items = []
        for g in sorted(rec.gaps.values(), key=lambda g: naming.sort_key(g["id"])):
            holds = g.get("holds") or []
            if kit_gap(g) and holds and all(by_task.get(t) for t in holds):
                orders = sorted({o for t in holds for o in by_task[t]}, key=floor.order_key)
                items.append(("gaps", dict(json.loads(json.dumps(g)), closed=now,
                                           closed_by="board change: orders " + ", ".join(orders))))
        if items:
            board._save_many(config.vault_dir, rec, items, "kit", now, "gap close",
                             {"gaps": [i["id"] for _, i in items], "closed": now})
    return [i["id"] for _, i in items]
