#!/usr/bin/env python3
"""v19.5 (K8): a sample board record, in memory, with every case the dashboard draws: each "what holds it" (nothing, a
question with you, a run request, a question with the vault, a question with another agent, another order, stuck, held
on nothing it can name), each kind of phase (finished, open, planned, being planned, no scope), each holder of a gap
(the owner, the vault, the planner), a task with no orders on the planner's list and one waiting, an order replaced
after denials, and costs for an order with subagents. SYNTHETIC: invented names, numbers and times.

    record()          -> a board.Record
    log()             -> the record's log entries
    costs()           -> the history store's order rows (monitor/collector/history_store.py order_rows)
    NOW               the sample's moment (Fri 20 Nov 2026 12:00 UTC)

The tests (monitor/tests/test_v19_5_*.py) and the dev server (tools/serve_sample.py --work) read it; nothing writes it.
"""
import datetime
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
for _p in (os.path.join(KIT, "bin"), os.path.join(KIT, "hooks")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import board  # noqa: E402

NOW = 1795176000.0            # 2026-11-20T12:00:00Z
H, DAY = 3600.0, 86400.0
OWNER, VAULT, PLANNER = "owner", "keeper", "planner"


def _goal(gid, title, phase, state, accomplished=None, started=None, reqs=()):
    front = {"type": "goal", "id": gid, "phase": phase, "state": state, "after": [], "spec": ["[[%s]]" % title]}
    if accomplished:
        front["accomplished"] = accomplished
    if started:
        front["started"] = started
    return {"id": gid, "kind": "goal", "front": front, "body": [
        {"text": ["", "# %s · %s" % (gid, title), "", "## Requirements"]},
        {"requirements": [{"id": "%s-r%d" % (gid, i), "text": t, "lines": []} for i, t in enumerate(reqs, 1)]}]}


def _task(tid, goal, title, state, rank, component="store", waits=(), reqs=(), met=()):
    body = [{"text": ["", "# %s · %s" % (tid, title), "", "## Requirements"]},
            {"requirements": [{"id": "%s-r%d" % (tid, i), "text": t,
                               "lines": ["  met:: src/clock.py:12"] if i in met else []}
                              for i, t in enumerate(reqs, 1)]}]
    return {"id": tid, "kind": "task", "front": {
        "type": "task", "id": tid, "goal": "[[%s]]" % goal, "state": state, "rank": str(rank), "component": component,
        "waits_for": ["[[%s]]" % w for w in waits], "builds": ["[[The Store#^%s-section]]" % tid]}, "body": body}


def _order(oid, task, agent, status, since, kind="one", after=(), links=(), covers=(), **extra):
    return dict({"id": oid, "task": task, "agent": agent, "status": status, "since": since, "kind": kind,
                 "after": list(after), "links": [{"kind": k, "id": i} for k, i in links], "covers": list(covers)},
                **extra)


def record():
    rec = board.Record()
    rec.phases = {
        "phase-1": {"id": "phase-1", "number": "1", "order": 1.0, "opened": "2026-10-01", "closed": "2026-11-02"},
        "phase-2": {"id": "phase-2", "number": "2", "order": 2.0, "opened": "2026-11-09", "closed": None},
        "phase-3": {"id": "phase-3", "number": "3", "order": 3.0, "opened": None, "closed": None},
        "phase-4": {"id": "phase-4", "number": "4", "order": 4.0, "opened": None, "closed": None},
        "phase-5": {"id": "phase-5", "number": "5", "order": 5.0, "opened": None, "closed": None},
    }
    goals = [
        _goal("clock-g1", "The system runs off one clock", "1", "accomplished", accomplished="2026-11-02",
              started="2026-10-01", reqs=("No scheduled job remains outside the clock.",)),
        _goal("store-g2", "The store keeps every reading", "2", "working", started="2026-11-09",
              reqs=("A reading is kept once.",)),
        _goal("gauge-g3", "The gauges read the store", "2", "working", started="2026-11-12"),
        _goal("relay-g4", "The relay forwards readings", "3", "planned"),
        _goal("panel-g5", "The panel shows the relay", "4", "planned"),
    ]
    rec.goals = {g["id"]: g for g in goals}
    tasks = [
        _task("clock-t1", "clock-g1", "One tick for every job", "done", 1, reqs=("Every job runs on a tick.",
                                                                                  "A tick is never missed.")),
        _task("store-t1", "store-g2", "Write a reading once", "claimed", 1, reqs=("A reading is written once.",
                                                                                  "A second write is refused.")),
        _task("store-t2", "store-g2", "Read the clock", "held", 2, reqs=("The store reads the tick clock.",)),
        _task("store-t3", "store-g2", "Migrate the old readings", "held", 3, component="ops",
              reqs=("Old readings move once.", "The move can be undone.")),
        _task("store-t4", "store-g2", "Name the readings", "held", 4, reqs=("Each reading has a name.",)),
        _task("gauge-t1", "gauge-g3", "Read from the store", "held", 1, component="gauges",
              reqs=("A gauge reads the latest reading.",)),
        _task("gauge-t2", "gauge-g3", "Show a stale reading", "held", 2, component="gauges",
              reqs=("A reading older than a minute is shown stale.",)),
        _task("gauge-t3", "gauge-g3", "Gauge history", "open", 3, component="gauges", waits=("gauge-t1",),
              reqs=("A gauge shows an hour of readings.",)),
        _task("gauge-t4", "gauge-g3", "Gauge units", "open", 4, component="gauges",
              reqs=("Units come from the reading.", "A missing unit is shown as such."), met=(1,)),
        _task("gauge-t5", "gauge-g3", "Gauge colours", "held", 5, component="gauges",
              reqs=("A gauge past its limit is drawn red.",)),
        _task("relay-t1", "relay-g4", "Forward a reading", "open", 1, component="relay",
              reqs=("A reading is forwarded within a second.",)),
        _task("panel-t1", "panel-g5", "Draw the relay's readings", "open", 1, component="panel",
              reqs=("The panel shows each forwarded reading.",)),
    ]
    rec.tasks = {t["id"]: t for t in tasks}
    confirm = lambda t: {"verdict": "confirm", "by": "inspector", "at": t}                          # noqa: E731
    deny = lambda t, r: {"verdict": "deny", "by": "inspector", "at": t, "failed": [r]}             # noqa: E731
    orders = [
        _order("job-1", "clock-t1", "builders", "done", NOW - 20 * DAY, covers=("clock-t1-r1",),
               rulings=[confirm(NOW - 20 * DAY)]),
        _order("job-2", "clock-t1", "builders", "done", NOW - 19 * DAY, covers=("clock-t1-r2",),
               rulings=[deny(NOW - 21 * DAY, "clock-t1-r2"), confirm(NOW - 19 * DAY)]),
        _order("job-3", "store-t1", "builders", "done", NOW - 2 * DAY, kind="tests", covers=("store-t1-r1", "store-t1-r2"),
               rulings=[confirm(NOW - 2 * DAY)]),
        _order("job-4", "store-t1", "builders", "picked", NOW - 3 * H, kind="code", after=("job-3",),
               covers=("store-t1-r1", "store-t1-r2")),
        _order("job-5", "store-t2", "builders", "held", NOW - 5 * H, links=(("question", "q-1"),),
               covers=("store-t2-r1",)),
        _order("job-6", "store-t3", "ops", "held", NOW - 30 * H, links=(("run", "R-4"),), covers=("store-t3-r1",)),
        _order("job-7", "store-t3", "ops", "open", NOW - 1 * H, covers=("store-t3-r2",)),
        _order("job-8", "store-t4", "builders", "held", NOW - 2 * H, links=(("question", "q-2"),),
               covers=("store-t4-r1",)),
        _order("job-9", "gauge-t1", "gauges", "held", NOW - 6 * H, links=(("order", "job-4"),), covers=("gauge-t1-r1",)),
        _order("job-10", "gauge-t2", "gauges", "withdrawn", NOW - 26 * H, covers=("gauge-t2-r1",),
               stuck="denied twice (failed gauge-t2-r1): the stale mark is drawn after two minutes", stuck_by="denials",
               replaced_by="job-12", rulings=[deny(NOW - 40 * H, "gauge-t2-r1"), deny(NOW - 26 * H, "gauge-t2-r1")]),
        _order("job-12", "gauge-t2", "gauges", "stuck", NOW - 4 * H, covers=("gauge-t2-r1",), replaces="job-10",
               stuck="the stale clock cannot be faked in a test", stuck_by="form"),
        _order("job-11", "gauge-t5", "gauges", "held", NOW - 50 * H, links=(("question", "q-3"),),
               covers=("gauge-t5-r1",)),
        _order("job-13", "gauge-t5", "builders", "held", NOW - 1 * H, covers=("gauge-t5-r1",)),
        _order("job-14", None, "inspector", "picked", NOW - 1 * H, kind="merge", repo="/srv/store",
               commit="a" * 40),
    ]
    rec.orders = {o["id"]: o for o in orders}
    rec.questions = {
        "q-1": {"id": "q-1", "asked": "Which clock does the store read: the tick clock or the wall clock?",
                "by": "builders", "to": OWNER, "answer": None, "orders": ["job-5"], "at": NOW - 5 * H},
        "q-2": {"id": "q-2", "asked": "Is a reading's name unique per store or per gauge?", "by": "builders",
                "to": VAULT, "answer": None, "orders": ["job-8"], "at": NOW - 2 * H},
        "q-3": {"id": "q-3", "asked": "Which limit does a gauge read?", "by": "gauges", "to": "builders",
                "answer": None, "orders": ["job-11"], "at": NOW - 50 * H},
        "q-0": {"id": "q-0", "asked": "May the store drop a reading older than a year?", "by": "builders",
                "to": OWNER, "answer": "No.", "answered_by": OWNER, "answered_at": NOW - 2 * DAY, "orders": [],
                "at": NOW - 3 * DAY},
    }
    rec.runs = {"R-4": {"id": "R-4", "by": "ops", "result": None, "orders": ["job-6"]}}
    rec.gaps = {
        "gap-1": {"id": "gap-1", "phase": "2", "level": "task", "kind": "contradiction",
                  "missing": "store-t1 and store-t4 both name the reading's key", "holds": ["store-t4"],
                  "opened": NOW - 3 * DAY, "escalated": NOW - 2 * DAY, "closed": None,
                  "escalated_why": "two tasks cannot both own the key, and the format has no way back"},
        "gap-2": {"id": "gap-2", "phase": "2", "level": "goal", "kind": "silent",
                  "missing": "nothing says how long a gauge keeps its history", "holds": ["gauge-g3"],
                  "opened": NOW - 1 * DAY, "closed": None},
        "gap-3": {"id": "gap-3", "phase": "2", "level": "order", "kind": "untestable",
                  "missing": "gauge-t3-r1 cannot be tested as written: an hour of readings in a test",
                  "holds": ["gauge-t3"], "opened": NOW - 6 * H, "closed": None},
        "gap-4": {"id": "gap-4", "phase": "1", "level": "task", "kind": "interface",
                  "missing": "the tick's format between clock and store", "holds": ["clock-t1"],
                  "opened": NOW - 25 * DAY, "closed": NOW - 22 * DAY, "closed_by": "change order co-1.md",
                  "settled_by": VAULT},
        "gap-5": {"id": "gap-5", "phase": "1", "level": "goal", "kind": "silent",
                  "missing": "what a missed tick does", "holds": ["clock-g1"],
                  "opened": NOW - 52 * DAY, "closed": NOW - 50 * DAY, "closed_by": "change order co-0.md",
                  "settled_by": VAULT},
        "gap-6": {"id": "gap-6", "phase": "3", "level": "goal", "kind": "prerequisite",
                  "missing": "the relay needs the store's names first", "holds": ["relay-g4"],
                  "opened": NOW - 2 * DAY, "closed": None},
        "gap-7": {"id": "gap-7", "phase": "3", "level": "task", "kind": "ruling",
                  "missing": "forward within a second, or within a tick?", "holds": ["relay-t1"],
                  "opened": NOW - 1 * DAY, "escalated": NOW - 20 * H, "closed": None},
        "gap-8": {"id": "gap-8", "phase": "5", "level": "scope", "kind": "silent",
                  "missing": "phase 5 has no scope yet: what the factory builds after the panel",
                  "holds": [], "opened": NOW - 4 * DAY, "closed": None},
    }
    return rec


def lists_record():
    """v22.3 (K8): the same record with phase 2 on two lists: six tasks must finish (one the kit adds, as another waits on
    it); on the punch list one is done, one merged away and four are open, over the phase's limit of 3 (the goals still
    hold it). job-3 was picked before the lists."""
    rec = record()
    phase = rec.phases["phase-2"]
    phase.update(lists={"by": OWNER, "at": NOW - 2 * DAY}, limit=3, days={
        "2026-11-18": {"start": 3, "open": 3},
        "2026-11-19": {"added": ["store-t5", "store-t6", "gauge-t6"], "done": ["store-t5"], "merged": ["store-t6"], "open": 4}},
        listed=["gauge-t3", "gauge-t4", "gauge-t5", "gauge-t6"])
    rec.tasks.update({t["id"]: t for t in (
        _task("store-t5", "store-g2", "A clearer message", "done", 5, reqs=("The message names the reading.",)),
        _task("store-t6", "store-g2", "The message twice", "done", 6, reqs=("The message is shown once.",)),
        _task("gauge-t6", "gauge-g3", "Gauge labels", "claimed", 6, component="gauges", reqs=("A label fits its gauge.",)))})
    rec.tasks["store-t6"]["left"] = {"how": "merged", "to": "store-t5", "why": "one cause", "by": PLANNER, "at": NOW - DAY}
    must = {"store-t1": "store-g2-r1", "store-t2": "store-g2-r1", "store-t3": None, "store-t4": "store-g2-r1", "gauge-t1": None}
    for t, r in must.items():
        rec.tasks[t]["list"] = {"on": "must", "for": [r] if r else [], "because": None if r else "loses data", "by": PLANNER}
    rec.tasks["gauge-t1"]["front"]["waits_for"] = ["[[gauge-t2]]"]
    for t in ("gauge-t3", "gauge-t4", "gauge-t5", "store-t5", "store-t6", "gauge-t6"):
        rec.tasks[t]["list"] = {"on": "punch", "for": [], "because": None, "by": PLANNER}
    ruled = [{"verdict": "deny", "by": "inspector", "at": NOW - 30 * H, "failed": ["store-t5-r1"]},
             {"verdict": "confirm", "by": "inspector", "at": NOW - 25 * H}]
    rec.orders.update({o["id"]: o for o in (
        _order("job-15", "store-t5", "builders", "done", NOW - 25 * H, covers=("store-t5-r1",), rulings=ruled, list="punch",
               picked_at=NOW - 34 * H),
        _order("job-16", "gauge-t6", "gauges", "picked", NOW - 2 * H, covers=("gauge-t6-r1",), list="punch",
               picked_at=NOW - 2 * H))})
    rec.orders["job-3"]["picked_at"] = NOW - 3 * DAY
    for oid in ("job-4", "job-5", "job-6", "job-8", "job-9", "job-10", "job-12"):
        rec.orders[oid].update(list="must", picked_at=NOW - 2 * DAY)
    for oid in ("job-11", "job-13"):
        rec.orders[oid].update(list="punch", picked_at=NOW - 2 * DAY)
    return rec


def lists_log():
    """The moves of the orders whose building time the sample shows."""
    def moved(oid, *at):
        return [{"what": w, "kind": "order", "id": oid, "who": "kit", "t": NOW - h * H, "fields": {"status": s}} for w, s, h in at]
    return log() + sorted(
        moved("job-3", ("pick", "picked", 72), ("done", "reported", 50), ("rule confirm", "done", 48))
        + moved("job-4", ("pick", "picked", 3)) + moved("job-16", ("pick", "picked", 2))
        + moved("job-10", ("pick", "picked", 44), ("done", "reported", 41), ("rule deny", "picked", 40),
                ("done", "reported", 28), ("rule deny", "stuck", 26))
        + moved("job-15", ("pick", "picked", 34), ("done", "reported", 31), ("rule deny", "picked", 30),
                ("done", "reported", 27), ("rule confirm", "done", 25)), key=lambda e: e["t"])


def lists_costs():
    def row(order, agent, picked, o, ended=None):
        return {"order": order, "agent": agent, "type": "trade", "model": "Sonnet", "sessions": ["s-%s" % order],
                "start_sizes": [40000], "picked": picked, "ended": ended, "how": "done" if ended else None,
                "sessions_on_record": True, "calls": 30, "input": 1500, "output": o, "cache_read": 200000,
                "cache_write": 12000, "subagents": []}
    return costs() + [row("job-15", "builders", NOW - 34 * H, 5000, NOW - 25 * H), row("job-16", "gauges", NOW - 2 * H, 2000)]


def log():
    """The record's log: the run requests filed and the adds the gaps and orders came from."""
    return [{"what": "run", "kind": "order", "id": "job-6", "who": "ops", "t": NOW - 30 * H, "fields": {}},
            {"what": "run", "kind": "order", "id": "job-0", "who": "ops", "t": NOW - 9 * DAY, "fields": {}}]


def costs():
    """Order rows as the history store gives them (v19.4, K6): job-4 with three subagents, the rest without."""
    def row(order, agent, typ, model, picked, i, o, cr, cw, subagents=(), how="done", ended=None, starts=(40000,)):
        return {"order": order, "agent": agent, "type": typ, "model": model, "sessions": ["s-%s" % order],
                "start_sizes": list(starts), "picked": picked, "ended": ended, "how": how, "sessions_on_record": True,
                "calls": 40, "input": i, "output": o, "cache_read": cr, "cache_write": cw,
                "subagents": [dict(s, tokens=s["input"] + s["output"] + s["cache_read"] + s["cache_write"])
                              for s in subagents]}
    sub = lambda name, model, i, o, cr, cw, start: {"name": name, "model": model, "start_size": start, "calls": 9,   # noqa
                                                    "input": i, "output": o, "cache_read": cr, "cache_write": cw}
    return [
        row("job-1", "builders", "trade", "Sonnet", NOW - 21 * DAY, 2000, 9000, 400000, 30000, ended=NOW - 20 * DAY),
        row("job-2", "builders", "trade", "Sonnet", NOW - 22 * DAY, 3000, 14000, 900000, 50000, ended=NOW - 19 * DAY),
        row("job-3", "builders", "trade", "Sonnet", NOW - 3 * DAY, 1500, 8000, 300000, 20000, ended=NOW - 2 * DAY),
        row("job-4", "builders", "trade", "Sonnet", NOW - 3 * H, 1000, 6000, 250000, 15000, how=None, subagents=(
            sub("scout", "Haiku", 500, 2000, 60000, 8000, 21000),
            sub("scout", "Haiku", 400, 1500, 40000, 6000, 19000),
            sub("review", "Sonnet", 300, 2500, 50000, 7000, 30000))),
        row("job-14", "inspector", "inspector", "Opus", NOW - 1 * H, 400, 1200, 30000, 3000, how=None, starts=(25000,)),
        row("job-10", "gauges", "trade", "Sonnet", NOW - 44 * H, 1200, 7000, 280000, 18000, how="withdrawn",
            ended=NOW - 26 * H),
    ]


def passes():
    """v19.6 (K4): the denied order's two passes as the history store splits them at its first denial (job-10)."""
    def part(i, o, cr, cw):
        return {"agent": "gauges", "model": "Sonnet", "input": i, "output": o, "cache_read": cr, "cache_write": cw,
                "subagents": []}
    return {"job-10": {"first": part(700, 4000, 160000, 10000), "second": part(500, 3000, 120000, 8000)}}


def live():
    """v19.6: what the collector adds from the watcher and the store after the document (work_source.WorkSource.build):
    Health's pace, a moved model and the subagent definitions, and Efficiency's subagent days (invented counts)."""
    def day(n):
        return datetime.datetime.fromtimestamp(NOW - n * DAY, datetime.timezone.utc).strftime("%Y-%m-%d")
    return {"pace": {"used": 41.6, "line": 52.0, "ceiling": 87.0, "holding": False, "resumes_at": None,
                     "words": "running under the pace: 42 points of the week used, the line at 52, the ceiling 87"},
            "models": [{"type": "trade", "agent": "gauges", "session": "s-job-12", "from": "Sonnet", "to": "Opus",
                        "t": NOW - 4 * H}],
            "subagents": {"unmeasured": ["planner/diff-reader", "vault/mail-clerk"],
                          "over": [{"definition": "trade/review", "start": 30000, "probe": False}], "warn": 28000},
            "subagent_days": [{"day": day(1), "name": "scout", "runs": 3, "tokens": 98000, "served": 98000},
                              {"day": day(1), "name": "reader", "runs": 2, "tokens": 41000, "served": 0},
                              {"day": day(0), "name": "scout", "runs": 2, "tokens": 116500, "served": 116500},
                              {"day": day(0), "name": "review", "runs": 1, "tokens": 59800, "served": 59800}]}


AGENTS = [{"name": "builders", "type": "trade", "model": "Sonnet", "doing": "working"},
          {"name": "gauges", "type": "trade", "model": "Sonnet", "doing": "idle"},
          {"name": "ops", "type": "trade", "model": "Haiku", "doing": "waiting"},
          {"name": "inspector", "type": "inspector", "model": "Opus", "doing": "working"},
          {"name": "keeper", "type": "vault", "model": "Opus", "doing": "idle"},
          {"name": "planner", "type": "planner", "model": "Opus", "doing": "offline"}]
RESOLUTION = (["- gap-4 · settled by keeper · change order co-1.md · 2026-10-29 · [[The tick's format]] · provisional"],
              [])
CHANGE_ORDERS = [{"name": "Board/Changes/co-0.md", "commit": "c0ffee000000", "t": NOW - 50 * DAY, "from": "design"},
                 {"name": "Board/Changes/co-1.md", "commit": "c0ffee000001", "t": NOW - 22 * DAY, "from": "design"},
                 {"name": "Board/Changes/co-2.md", "commit": "c0ffee000002", "t": NOW - 4 * DAY, "from": "design"}]
UPGRADES = [{"version": "v19.4", "day": "2026-11-15"}]
HOUSEKEEPING = {"every_days": 7, "runs": {      # bin/housekeep.py's record: one late, one that returned a finding
    "crew/store": {"trade": "builders", "started": NOW - 9 * DAY, "head": "a" * 40, "deadline": NOW - 9 * DAY + 1200,
                   "outcome": "returned", "ended": NOW - 9 * DAY + 900,
                   "returned": {"fixed": ["a stale import"], "behaviour": [], "security": [], "gaps": []}},
    "crew/gauge": {"trade": "gauges", "started": NOW - 2 * DAY, "head": "b" * 40, "deadline": NOW - 2 * DAY + 1200,
                   "outcome": "returned", "ended": NOW - 2 * DAY + 600,
                   "returned": {"fixed": [], "behaviour": ["gauge.py:12 reads the wall clock"], "security": [],
                                "gaps": ["gap-9"]}},
    "crew/relay": {"trade": "ops", "started": NOW - 1 * DAY, "head": "c" * 40, "deadline": NOW - 1 * DAY + 1200,
                   "outcome": "stopped", "ended": NOW - 1 * DAY + 1300, "returned": None}}}
PATH = os.path.join(os.path.dirname(HERE), "samples", "fleet-monitor-work", "sample-work.json")


def week(work_source):
    """v19.6 (K4): the week as the history store gives it (invented counts): the ledger's rows, the order timeline, the
    meter's readings and one marked minute, made into the figures on all the week's tokens (work_source.week_figures)."""
    def m(hours):
        return int((NOW - hours * H) // 60)

    def row(hours, agent, model, i, o, cw, sub=""):
        return {"minute": m(hours), "agent": agent, "sub": sub, "model": model, "activity": "code", "task": "",
                "input": i, "output": o, "cache_read": 0, "cache_write": cw, "calls": 4, "starts": 0,
                "weighted_only": 0, "w": 0, "estimated": 0, "no_usage": 0, "marked": 0}
    ledger = [row(50, VAULT, "Opus", 20000, 3000, 8000), row(30, "planner", "Opus", 40000, 6000, 12000),
              row(2.5, "builders", "Sonnet", 60000, 9000, 20000), row(2.4, "builders", "Haiku", 30000, 2000, 6000, "scout"),
              row(1.5, "inspector", "Opus", 15000, 2000, 4000, "test-inspector"),
              row(1.4, "inspector", "Opus", 25000, 3000, 6000)]
    timeline = {"planner": [(m(31), "spec@" + "1a2b3c4d")], "builders": [(m(3), "job-4")],
                "inspector": [(m(2), "job-14")]}
    ends = {r["order"]: r["ended"] for r in costs()}
    samples = [(NOW - 3 * H, 40.0, NOW + 2 * DAY), (NOW - 2 * H, 41.0, NOW + 2 * DAY), (NOW - H, 41.6, NOW + 2 * DAY)]
    return work_source.week_figures(ledger, timeline, ends, samples, NOW, VAULT, work_source.TOKEN_WEIGHTS,
                                    work_source.MODEL_WEIGHTS, marked=[m(4 * 24)])


LISTS_PATH = os.path.join(os.path.dirname(PATH), "sample-work-lists.json")


def document(lists=False):
    """The work document of the sample, as GET /api/work serves it (collector/work_source.py)."""
    import datetime
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "collector"))
    import work_source
    rec = lists_record() if lists else record()
    doc = work_source.work(rec, lists_log() if lists else log(), NOW, owners=(OWNER,), vault=VAULT, agents=AGENTS,
                           costs=lists_costs() if lists else costs(),
                           resolution=RESOLUTION, change_orders=work_source.change_order_rows(CHANGE_ORDERS, rec.gaps),
                           upgrades=UPGRADES, costs_since=NOW - 22 * DAY, housekeeping=HOUSEKEEPING,
                           ledger_week=week(work_source), passes=passes())
    got = live()
    for k in ("pace", "models", "subagents"):
        doc["health"][k] = got[k]
    doc["spend"]["subagent_days"] = got["subagent_days"]
    doc["spend"]["subagent_today"] = datetime.datetime.fromtimestamp(NOW, datetime.timezone.utc).strftime("%Y-%m-%d")
    doc["now"] = datetime.datetime.fromtimestamp(NOW, datetime.timezone.utc).isoformat(timespec="seconds")
    return doc


def text(lists=False):
    import json
    return json.dumps(document(lists), indent=1, sort_keys=True) + "\n"


if __name__ == "__main__":
    if sys.argv[1:] == ["--write"]:
        os.makedirs(os.path.dirname(PATH), exist_ok=True)
        for path, lists in ((PATH, False), (LISTS_PATH, True)):
            with open(path, "w", encoding="utf-8") as h:
                h.write(text(lists))
            print("wrote", os.path.relpath(path, os.path.dirname(HERE)))
    else:
        rec = record()
        print("%d phases, %d goals, %d tasks, %d orders, %d gaps" % (len(rec.phases), len(rec.goals), len(rec.tasks),
                                                                     len(rec.orders), len(rec.gaps)))
