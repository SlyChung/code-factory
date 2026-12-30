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
import names as naming  # noqa: E402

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
            {"requirements": [{"id": naming.requirement(tid, i), "text": t,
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
        "p1": {"id": "p1", "number": "1", "order": 1.0, "opened": "2026-10-01", "closed": "2026-11-02"},
        "p2": {"id": "p2", "number": "2", "order": 2.0, "opened": "2026-11-09", "closed": None},
        "p3": {"id": "p3", "number": "3", "order": 3.0, "opened": None, "closed": None},
        "p4": {"id": "p4", "number": "4", "order": 4.0, "opened": None, "closed": None},
        "p5": {"id": "p5", "number": "5", "order": 5.0, "opened": None, "closed": None},
    }
    rec.versions = {"0.1.0": {"id": "0.1.0", "phase": "1", "made": NOW - 18 * DAY, "by": OWNER, "repositories": []}}   # v2.0.0 (K7)
    goals = [
        _goal("p1-clock1", "The system runs off one clock", "1", "accomplished", accomplished="2026-11-02",
              started="2026-10-01", reqs=("No scheduled job remains outside the clock.",)),
        _goal("p1-store2", "The store keeps every reading", "2", "working", started="2026-11-09",
              reqs=("A reading is kept once.",)),
        _goal("p1-gauge3", "The gauges read the store", "2", "working", started="2026-11-12"),
        _goal("p1-relay4", "The relay forwards readings", "3", "planned"),
        _goal("p1-panel5", "The panel shows the relay", "4", "planned"),
    ]
    rec.goals = {g["id"]: g for g in goals}
    tasks = [
        _task("p1-t1-builders", "p1-clock1", "One tick for every job", "done", 1, reqs=("Every job runs on a tick.",
                                                                                  "A tick is never missed.")),
        _task("p1-t1501-builders", "p1-store2", "Write a reading once", "claimed", 1, reqs=("A reading is written once.",
                                                                                  "A second write is refused.")),
        _task("p1-t1502-builders", "p1-store2", "Read the clock", "held", 2, reqs=("The store reads the tick clock.",)),
        _task("p1-t1503-builders", "p1-store2", "Migrate the old readings", "held", 3, component="ops",
              reqs=("Old readings move once.", "The move can be undone.")),
        _task("p1-t1504-builders", "p1-store2", "Name the readings", "held", 4, reqs=("Each reading has a name.",)),
        _task("p1-t1301-builders", "p1-gauge3", "Read from the store", "held", 1, component="gauges",
              reqs=("A gauge reads the latest reading.",)),
        _task("p1-t1302-builders", "p1-gauge3", "Show a stale reading", "held", 2, component="gauges",
              reqs=("A reading older than a minute is shown stale.",)),
        _task("p1-t1303-builders", "p1-gauge3", "Gauge history", "open", 3, component="gauges", waits=("p1-t1301-builders",),
              reqs=("A gauge shows an hour of readings.",)),
        _task("p1-t1304-builders", "p1-gauge3", "Gauge units", "open", 4, component="gauges",
              reqs=("Units come from the reading.", "A missing unit is shown as such."), met=(1,)),
        _task("p1-t1305-builders", "p1-gauge3", "Gauge colours", "held", 5, component="gauges",
              reqs=("A gauge past its limit is drawn red.",)),
        _task("p1-t1601-builders", "p1-relay4", "Forward a reading", "open", 1, component="relay",
              reqs=("A reading is forwarded within a second.",)),
        _task("p1-t1901-builders", "p1-panel5", "Draw the relay's readings", "open", 1, component="panel",
              reqs=("The panel shows each forwarded reading.",)),
    ]
    rec.tasks = {t["id"]: t for t in tasks}
    confirm = lambda t: {"verdict": "confirm", "by": "inspector", "at": t}                          # noqa: E731
    deny = lambda t, r: {"verdict": "deny", "by": "inspector", "at": t, "failed": [r]}             # noqa: E731
    orders = [
        _order("p1-t1-wo1-store-the-piece", "p1-t1-builders", "builders", "done", NOW - 20 * DAY, covers=("t1-r1",),
               rulings=[confirm(NOW - 20 * DAY)]),
        _order("p1-t1-wo2-store-the-piece", "p1-t1-builders", "builders", "done", NOW - 19 * DAY, covers=("t1-r2",),
               rulings=[deny(NOW - 21 * DAY, "t1-r2"), confirm(NOW - 19 * DAY)]),
        _order("p1-t1501-wo3-store-the-piece-tests", "p1-t1501-builders", "builders", "done", NOW - 2 * DAY, kind="tests", covers=("t1501-r1", "t1501-r2"),
               rulings=[confirm(NOW - 2 * DAY)]),
        _order("p1-t1501-wo4-store-the-piece", "p1-t1501-builders", "builders", "picked", NOW - 3 * H, kind="code", after=("p1-t1501-wo3-store-the-piece-tests",),
               covers=("t1501-r1", "t1501-r2")),
        _order("p1-t1502-wo5-store-the-piece", "p1-t1502-builders", "builders", "held", NOW - 5 * H, links=(("question", "q1"),),
               covers=("t1502-r1",)),
        _order("p1-t1503-wo6-store-the-piece", "p1-t1503-builders", "ops", "held", NOW - 30 * H, links=(("run", "run4"),), covers=("t1503-r1",)),
        _order("p1-t1503-wo7-store-the-piece", "p1-t1503-builders", "ops", "open", NOW - 1 * H, covers=("t1503-r2",)),
        _order("p1-t1504-wo8-store-the-piece", "p1-t1504-builders", "builders", "held", NOW - 2 * H, links=(("question", "q2"),),
               covers=("t1504-r1",)),
        _order("p1-t1301-wo9-store-the-piece", "p1-t1301-builders", "gauges", "held", NOW - 6 * H, links=(("order", "p1-t1501-wo4-store-the-piece"),), covers=("t1301-r1",)),
        _order("p1-t1302-wo10-store-the-piece", "p1-t1302-builders", "gauges", "withdrawn", NOW - 26 * H, covers=("t1302-r1",),
               stuck="denied twice (failed t1302-r1): the stale mark is drawn after two minutes", stuck_by="denials",
               replaced_by="p1-t1302-wo12-store-the-piece", rulings=[deny(NOW - 40 * H, "t1302-r1"), deny(NOW - 26 * H, "t1302-r1")]),
        _order("p1-t1302-wo12-store-the-piece", "p1-t1302-builders", "gauges", "stuck", NOW - 4 * H, covers=("t1302-r1",), replaces="p1-t1302-wo10-store-the-piece",
               stuck="the stale clock cannot be faked in a test", stuck_by="form"),
        _order("p1-t1305-wo11-store-the-piece", "p1-t1305-builders", "gauges", "held", NOW - 50 * H, links=(("question", "q3"),),
               covers=("t1305-r1",)),
        _order("p1-t1305-wo13-store-the-piece", "p1-t1305-builders", "builders", "held", NOW - 1 * H, covers=("t1305-r1",)),
        _order("wo14-merge", None, "inspector", "picked", NOW - 1 * H, kind="merge", repo="/srv/store",
               commit="a" * 40),
    ]
    rec.orders = {o["id"]: o for o in orders}
    rec.questions = {
        "q1": {"id": "q1", "asked": "Which clock does the store read: the tick clock or the wall clock?",
                "by": "builders", "to": OWNER, "answer": None, "orders": ["p1-t1502-wo5-store-the-piece"], "at": NOW - 5 * H},
        "q2": {"id": "q2", "asked": "Is a reading's name unique per store or per gauge?", "by": "builders",
                "to": VAULT, "answer": None, "orders": ["p1-t1504-wo8-store-the-piece"], "at": NOW - 2 * H},
        "q3": {"id": "q3", "asked": "Which limit does a gauge read?", "by": "gauges", "to": "builders",
                "answer": None, "orders": ["p1-t1305-wo11-store-the-piece"], "at": NOW - 50 * H},
        "q0": {"id": "q0", "asked": "May the store drop a reading older than a year?", "by": "builders",
                "to": OWNER, "answer": "No.", "answered_by": OWNER, "answered_at": NOW - 2 * DAY, "orders": [],
                "at": NOW - 3 * DAY},
    }
    rec.runs = {"run4": {"id": "run4", "by": "ops", "result": None, "orders": ["p1-t1503-wo6-store-the-piece"]}}
    rec.gaps = {
        "gap1": {"id": "gap1", "phase": "2", "level": "task", "kind": "contradiction",
                  "missing": "p1-t1501-builders and p1-t1504-builders both name the reading's key", "holds": ["p1-t1504-builders"],
                  "opened": NOW - 3 * DAY, "escalated": NOW - 2 * DAY, "closed": None,
                  "escalated_why": "two tasks cannot both own the key, and the format has no way back"},
        "gap2": {"id": "gap2", "phase": "2", "level": "goal", "kind": "silent",
                  "missing": "nothing says how long a gauge keeps its history", "holds": ["p1-gauge3"],
                  "opened": NOW - 1 * DAY, "closed": None},
        "gap3": {"id": "gap3", "phase": "2", "level": "order", "kind": "untestable",
                  "missing": "t1303-r1 cannot be tested as written: an hour of readings in a test",
                  "holds": ["p1-t1303-builders"], "opened": NOW - 6 * H, "closed": None},
        "gap4": {"id": "gap4", "phase": "1", "level": "task", "kind": "interface",
                  "missing": "the tick's format between clock and store", "holds": ["p1-t1-builders"],
                  "opened": NOW - 25 * DAY, "closed": NOW - 22 * DAY, "closed_by": "change order co-1.md",
                  "settled_by": VAULT},
        "gap5": {"id": "gap5", "phase": "1", "level": "goal", "kind": "silent",
                  "missing": "what a missed tick does", "holds": ["p1-clock1"],
                  "opened": NOW - 52 * DAY, "closed": NOW - 50 * DAY, "closed_by": "change order co-0.md",
                  "settled_by": VAULT},
        "gap6": {"id": "gap6", "phase": "3", "level": "goal", "kind": "prerequisite",
                  "missing": "the relay needs the store's names first", "holds": ["p1-relay4"],
                  "opened": NOW - 2 * DAY, "closed": None},
        "gap7": {"id": "gap7", "phase": "3", "level": "task", "kind": "ruling",
                  "missing": "forward within a second, or within a tick?", "holds": ["p1-t1601-builders"],
                  "opened": NOW - 1 * DAY, "escalated": NOW - 20 * H, "closed": None},
        "gap8": {"id": "gap8", "phase": "5", "level": "scope", "kind": "silent",
                  "missing": "phase 5 has no scope yet: what the factory builds after the panel",
                  "holds": [], "opened": NOW - 4 * DAY, "closed": None},
    }
    return rec


def lists_record():
    """v22.3 (K8): the same record with phase 2 on two lists: six tasks must finish (one the kit adds, as another waits on
    it); on the punch list one is done, one merged away and four are open, over the phase's limit of 3 (the goals still
    hold it). p1-t1501-wo3-store-the-piece-tests was picked before the lists."""
    rec = record()
    phase = rec.phases["p2"]
    phase.update(lists={"by": OWNER, "at": NOW - 2 * DAY}, limit=3, days={
        "2026-11-18": {"start": 3, "open": 3},
        "2026-11-19": {"added": ["p1-t1505-builders", "p1-t1506-builders", "p1-t1306-builders"], "done": ["p1-t1505-builders"], "merged": ["p1-t1506-builders"], "open": 4}},
        listed=["p1-t1303-builders", "p1-t1304-builders", "p1-t1305-builders", "p1-t1306-builders"])
    rec.tasks.update({t["id"]: t for t in (
        _task("p1-t1505-builders", "p1-store2", "A clearer message", "done", 5, reqs=("The message names the reading.",)),
        _task("p1-t1506-builders", "p1-store2", "The message twice", "done", 6, reqs=("The message is shown once.",)),
        _task("p1-t1306-builders", "p1-gauge3", "Gauge labels", "claimed", 6, component="gauges", reqs=("A label fits its gauge.",)))})
    rec.tasks["p1-t1506-builders"]["left"] = {"how": "merged", "to": "p1-t1505-builders", "why": "one cause", "by": PLANNER, "at": NOW - DAY}
    must = {"p1-t1501-builders": "p1-store2-r1", "p1-t1502-builders": "p1-store2-r1", "p1-t1503-builders": None, "p1-t1504-builders": "p1-store2-r1", "p1-t1301-builders": None}
    for t, r in must.items():
        rec.tasks[t]["list"] = {"on": "must", "for": [r] if r else [], "because": None if r else "loses data", "by": PLANNER}
    rec.tasks["p1-t1301-builders"]["front"]["waits_for"] = ["[[p1-t1302-builders]]"]
    for t in ("p1-t1303-builders", "p1-t1304-builders", "p1-t1305-builders", "p1-t1505-builders", "p1-t1506-builders", "p1-t1306-builders"):
        rec.tasks[t]["list"] = {"on": "punch", "for": [], "because": None, "by": PLANNER}
    ruled = [{"verdict": "deny", "by": "inspector", "at": NOW - 30 * H, "failed": ["t1505-r1"]},
             {"verdict": "confirm", "by": "inspector", "at": NOW - 25 * H}]
    rec.orders.update({o["id"]: o for o in (
        _order("p1-t1505-wo15-store-the-piece", "p1-t1505-builders", "builders", "done", NOW - 25 * H, covers=("t1505-r1",), rulings=ruled, list="punch",
               picked_at=NOW - 34 * H),
        _order("p1-t1306-wo16-store-the-piece", "p1-t1306-builders", "gauges", "picked", NOW - 2 * H, covers=("t1306-r1",), list="punch",
               picked_at=NOW - 2 * H))})
    rec.orders["p1-t1501-wo3-store-the-piece-tests"]["picked_at"] = NOW - 3 * DAY
    for oid in ("p1-t1501-wo4-store-the-piece", "p1-t1502-wo5-store-the-piece", "p1-t1503-wo6-store-the-piece", "p1-t1504-wo8-store-the-piece", "p1-t1301-wo9-store-the-piece", "p1-t1302-wo10-store-the-piece", "p1-t1302-wo12-store-the-piece"):
        rec.orders[oid].update(list="must", picked_at=NOW - 2 * DAY)
    for oid in ("p1-t1305-wo11-store-the-piece", "p1-t1305-wo13-store-the-piece"):
        rec.orders[oid].update(list="punch", picked_at=NOW - 2 * DAY)
    return rec


def lists_log():
    """The moves of the orders whose building time the sample shows."""
    def moved(oid, *at):
        return [{"what": w, "kind": "order", "id": oid, "who": "kit", "t": NOW - h * H, "fields": {"status": s}} for w, s, h in at]
    return log() + sorted(
        moved("p1-t1501-wo3-store-the-piece-tests", ("pick", "picked", 72), ("done", "reported", 50), ("rule confirm", "done", 48))
        + moved("p1-t1501-wo4-store-the-piece", ("pick", "picked", 3)) + moved("p1-t1306-wo16-store-the-piece", ("pick", "picked", 2))
        + moved("p1-t1302-wo10-store-the-piece", ("pick", "picked", 44), ("done", "reported", 41), ("rule deny", "picked", 40),
                ("done", "reported", 28), ("rule deny", "stuck", 26))
        + moved("p1-t1505-wo15-store-the-piece", ("pick", "picked", 34), ("done", "reported", 31), ("rule deny", "picked", 30),
                ("done", "reported", 27), ("rule confirm", "done", 25)), key=lambda e: e["t"])


def lists_costs():
    def row(order, agent, picked, o, ended=None):
        return {"order": order, "agent": agent, "type": "trade", "model": "Sonnet", "sessions": ["s-%s" % order],
                "start_sizes": [40000], "picked": picked, "ended": ended, "how": "done" if ended else None,
                "sessions_on_record": True, "calls": 30, "input": 1500, "output": o, "cache_read": 200000,
                "cache_write": 12000, "subagents": []}
    return costs() + [row("p1-t1505-wo15-store-the-piece", "builders", NOW - 34 * H, 5000, NOW - 25 * H), row("p1-t1306-wo16-store-the-piece", "gauges", NOW - 2 * H, 2000)]


def log():
    """The record's log: the run requests filed and the adds the gaps and orders came from."""
    return [{"what": "run", "kind": "order", "id": "p1-t1503-wo6-store-the-piece", "who": "ops", "t": NOW - 30 * H, "fields": {}},
            {"what": "run", "kind": "order", "id": "wo0", "who": "ops", "t": NOW - 9 * DAY, "fields": {}}]


def costs():
    """Order rows as the history store gives them (v19.4, K6): p1-t1501-wo4-store-the-piece with three subagents, the rest without."""
    def row(order, agent, typ, model, picked, i, o, cr, cw, subagents=(), how="done", ended=None, starts=(40000,)):
        return {"order": order, "agent": agent, "type": typ, "model": model, "sessions": ["s-%s" % order],
                "start_sizes": list(starts), "picked": picked, "ended": ended, "how": how, "sessions_on_record": True,
                "calls": 40, "input": i, "output": o, "cache_read": cr, "cache_write": cw,
                "subagents": [dict(s, tokens=s["input"] + s["output"] + s["cache_read"] + s["cache_write"])
                              for s in subagents]}
    sub = lambda name, model, i, o, cr, cw, start: {"name": name, "model": model, "start_size": start, "calls": 9,   # noqa
                                                    "input": i, "output": o, "cache_read": cr, "cache_write": cw}
    return [
        row("p1-t1-wo1-store-the-piece", "builders", "trade", "Sonnet", NOW - 21 * DAY, 2000, 9000, 400000, 30000, ended=NOW - 20 * DAY),
        row("p1-t1-wo2-store-the-piece", "builders", "trade", "Sonnet", NOW - 22 * DAY, 3000, 14000, 900000, 50000, ended=NOW - 19 * DAY),
        row("p1-t1501-wo3-store-the-piece-tests", "builders", "trade", "Sonnet", NOW - 3 * DAY, 1500, 8000, 300000, 20000, ended=NOW - 2 * DAY),
        row("p1-t1501-wo4-store-the-piece", "builders", "trade", "Sonnet", NOW - 3 * H, 1000, 6000, 250000, 15000, how=None, subagents=(
            sub("scout", "Haiku", 500, 2000, 60000, 8000, 21000),
            sub("scout", "Haiku", 400, 1500, 40000, 6000, 19000),
            sub("review", "Sonnet", 300, 2500, 50000, 7000, 30000))),
        row("wo14-merge", "inspector", "inspector", "Opus", NOW - 1 * H, 400, 1200, 30000, 3000, how=None, starts=(25000,)),
        row("p1-t1302-wo10-store-the-piece", "gauges", "trade", "Sonnet", NOW - 44 * H, 1200, 7000, 280000, 18000, how="withdrawn",
            ended=NOW - 26 * H),
    ]


def passes():
    """v19.6 (K4): the denied order's two passes as the history store splits them at its first denial (p1-t1302-wo10-store-the-piece)."""
    def part(i, o, cr, cw):
        return {"agent": "gauges", "model": "Sonnet", "input": i, "output": o, "cache_read": cr, "cache_write": cw,
                "subagents": []}
    return {"p1-t1302-wo10-store-the-piece": {"first": part(700, 4000, 160000, 10000), "second": part(500, 3000, 120000, 8000)}}


def live():
    """v19.6: what the collector adds from the watcher and the store after the document (work_source.WorkSource.build):
    Health's pace, a moved model and the subagent definitions, and Efficiency's subagent days (invented counts)."""
    def day(n):
        return datetime.datetime.fromtimestamp(NOW - n * DAY, datetime.timezone.utc).strftime("%Y-%m-%d")
    return {"pace": {"used": 41.6, "line": 52.0, "ceiling": 87.0, "holding": False, "resumes_at": None,
                     "words": "running under the pace: 42 points of the week used, the line at 52, the ceiling 87"},
            "models": [{"type": "trade", "agent": "gauges", "session": "s-p1-t1302-wo12-store-the-piece", "from": "Sonnet", "to": "Opus",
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
RESOLUTION = (["- gap4 · settled by keeper · change order co-1.md · 2026-10-29 · [[The tick's format]] · provisional"],
              [])
CHANGE_ORDERS = [{"name": "Board/Changes/co-0.md", "commit": "c0ffee000000", "t": NOW - 50 * DAY, "from": "design"},
                 {"name": "Board/Changes/co-1.md", "commit": "c0ffee000001", "t": NOW - 22 * DAY, "from": "design"},
                 {"name": "Board/Changes/co-2.md", "commit": "c0ffee000002", "t": NOW - 4 * DAY, "from": "design"}]
UPGRADES = [{"version": "v2.0.0", "day": "2026-11-15"}]
HOUSEKEEPING = {"every_days": 7, "runs": {      # bin/housekeep.py's record: one late, one that returned a finding
    "crew/store": {"trade": "builders", "started": NOW - 9 * DAY, "head": "a" * 40, "deadline": NOW - 9 * DAY + 1200,
                   "outcome": "returned", "ended": NOW - 9 * DAY + 900,
                   "returned": {"fixed": ["a stale import"], "behaviour": [], "security": [], "gaps": []}},
    "crew/gauge": {"trade": "gauges", "started": NOW - 2 * DAY, "head": "b" * 40, "deadline": NOW - 2 * DAY + 1200,
                   "outcome": "returned", "ended": NOW - 2 * DAY + 600,
                   "returned": {"fixed": [], "behaviour": ["gauge.py:12 reads the wall clock"], "security": [],
                                "gaps": ["gap9"]}},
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
    timeline = {"planner": [(m(31), "spec@" + "1a2b3c4d")], "builders": [(m(3), "p1-t1501-wo4-store-the-piece")],
                "inspector": [(m(2), "wo14-merge")]}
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
