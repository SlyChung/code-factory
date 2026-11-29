"""figures_tools.py -- v18.7 (K3): the factory's figures as small tools. Standard library only; nothing written.

Each tool answers one narrow question from <tools_dir>/monitor/figures.json, which the collector writes each poll from
its own sources (monitor/collector/figures.py): the same figures the dashboard shows, taken at the same moment. An
answer is at most MAX_ROWS rows and MAX_BYTES bytes; past that it is cut, says so, and names the filter that narrows
it. Every answer says when its figures were taken; figures older than STALE seconds say the monitor is down, with the
time of the last ones. Counts, names and times only.
"""
import datetime
import json
import os
import time

MAX_ROWS = 50
MAX_BYTES = 4096
STALE = 180            # seconds: the collector writes every poll (30 s by default)
STATUS_BYTES = 2048    # status is under 2 KB
DOWN = ("offline",)    # an agent the dashboard shows as not running

DESCRIPTIONS = {
    "status": "Call this first. Where the factory stands, in under 2 KB: the release, the usage gate and the week's "
              "use, who is up, the orders under way and whom each waits on, run requests waiting on the owner, the "
              "oldest stuck thing.",
    "usage": "What was spent: weighted tokens grouped by agent, worker, day, model, activity, phase or release "
             "(group_by), and the week's use against its plan.",
    "efficiency": "What the spending bought: tokens per task and per proven requirement, rework and overhead shares, "
                  "mistakes, wake-ups that did nothing, start-up cost; by agent, phase or release (group_by), each with "
                  "its change from the one before.",
    "agents": "Each agent's state and since when, last activity, model, context in use, compactions and fresh "
              "starts. Filter by agent.",
    "mail_flow": "Who wrote to whom and how often, what waits unread, replies owed. Filter by mailbox.",
    "tasks": "The board's tasks: counts by state, and each one's state, goal, what it waits for and what holds it. "
             "Filter by state or goal.",
    "orders": "Work orders: counts by stage, and each one's task, stage, trade and whom it waits on. Filter by stage or "
              "trade.",
    "runs": "Run requests: counts by state and kind, and each one's task, sender and verdict. Filter by state.",
    "times": "How long things take, as a count, a median, a ninth decile and the oldest still open, in hours: a letter "
             "to its first read, a letter to its reply, a request to its run, an order in each stage, a question to "
             "its ruling (kind), each also by agent or goal (group_by); or one task's hours by what it waited on "
             "(task).",
}


# ---------------------------------------------------------------- the answer's shape

def _iso(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).isoformat(timespec="seconds")


def _size(obj):
    return len(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))


def answer(doc, rows, narrow, extra=None, limit=MAX_BYTES, now=None):
    """{taken, [monitor_down], rows, [cut]}: rows cut to MAX_ROWS and to limit bytes; the cut says of how many, how
    many shown, and which filter narrows it."""
    out = {"taken": _iso(doc["taken"])}
    now = time.time() if now is None else now
    if now - doc["taken"] > STALE:
        out["monitor"] = "down: these are the last figures, taken %s" % out["taken"]
    out.update(extra or {})
    shown = list(rows[:MAX_ROWS])
    while shown and _size(dict(out, rows=shown, cut={"of": len(rows), "shown": len(shown), "narrow": narrow})) > limit:
        shown.pop()
    out["rows"] = shown
    if len(shown) < len(rows):
        out["cut"] = {"of": len(rows), "shown": len(shown), "narrow": narrow}
    return out


def counts(rows, key):
    out = {}
    for r in rows:
        out[r.get(key)] = out.get(r.get(key), 0) + 1
    return dict(sorted(out.items(), key=lambda kv: (-kv[1], str(kv[0]))))


def _get(doc, *path):
    for p in path:
        doc = (doc or {}).get(p) if isinstance(doc, dict) else None
    return doc


# ---------------------------------------------------------------- the tools

def status(doc, now=None):
    snap = doc.get("snapshot") or {}
    eff = doc.get("efficiency") or {}
    board = doc.get("board") or {}
    health = doc.get("health") or {}
    current = [r["release"] for r in eff.get("releases") or [] if r.get("current")]
    usage = snap.get("usage") or {}
    agents = snap.get("agents") or []
    gate = doc.get("gate") or {}
    extra = {
        "release": current[0] if current else None,
        "gate": {"shut": gate.get("shut"), "used_pct": usage.get("used_pct"), "target_pct": usage.get("target_pct"),
                 "resets": usage.get("reset_at")},
        "up": sorted(a["id"] for a in agents if a.get("state") not in DOWN and a.get("kind") in ("core", "trade")),
        "down": sorted(a["id"] for a in agents if a.get("state") in DOWN and a.get("kind") in ("core", "trade")),
        "waiting_on_owner": {"requests": _get(board, "queue_counts", "waiting"),
                             "held": _get(board, "queue_counts", "held")},
    }
    stuck = sorted(health.get("stuck") or [], key=lambda s: s.get("since") or "")
    if stuck:
        extra["oldest_stuck"] = {k: stuck[0].get(k) for k in ("agent", "since", "pokes")}
    rows = [{"order": o.get("order") or o.get("number"), "task": o.get("task"), "stage": o.get("stage"),
             "waits_on": o.get("waits_on")} for o in _orders(doc) if o.get("stage") not in ("code done", "withdrawn")]
    return answer(doc, rows, "orders(stage=..., trade=...)", extra, limit=STATUS_BYTES, now=now)


def usage(doc, group_by="agent", now=None):
    eff = doc.get("efficiency") or {}
    snap = doc.get("snapshot") or {}
    if group_by == "agent":
        rows = [{"agent": a["agent"], "model": a.get("model"), "weighted": a.get("weighted")} for a in eff.get("agents") or []]
    elif group_by == "model":
        by = {}
        for a in eff.get("agents") or []:
            by[a.get("model")] = by.get(a.get("model"), 0) + (a.get("weighted") or 0)
        rows = [{"model": m, "weighted": round(w, 1)} for m, w in sorted(by.items(), key=lambda kv: -kv[1])]
    elif group_by == "day":
        rows = [{"day": d["day"], "weighted": round(sum((d.get("by") or {}).values()), 1), "by": d.get("by")}
                for d in reversed(eff.get("days") or [])]
    elif group_by == "activity":
        rows = []
        for act, agents in (eff.get("activity_by_agent") or {}).items():
            total = sum((v.get("weighted") or 0) if isinstance(v, dict) else (v or 0) for v in agents.values())
            rows.append({"activity": act, "weighted": round(total, 1)})
        rows.sort(key=lambda r: -r["weighted"])
    elif group_by == "worker":       # the review of #40, item 2: each agent's workers, and the agent's own share
        rows = []
        for a in eff.get("agents") or []:
            subs = a.get("subs") or []
            for s in subs:
                rows.append({"agent": a["agent"], "worker": s.get("sub"), "weighted": s.get("weighted")})
            own = (a.get("weighted") or 0) - sum(s.get("weighted") or 0 for s in subs)
            if own or not subs:
                rows.append({"agent": a["agent"], "worker": None, "weighted": round(own, 1)})
        rows.sort(key=lambda r: -(r["weighted"] or 0))
    elif group_by == "release":
        rows = [{"release": r["release"], "weighted": r.get("weighted"), "current": r.get("current")}
                for r in reversed(eff.get("releases") or [])]
    elif group_by == "phase":
        rows = [{"goal": p["goal"], "phase": p.get("phase"), "per_task": p.get("per_task"), "per_req": p.get("per_req")}
                for p in eff.get("phases") or []]
    else:
        raise ValueError("group_by is one of agent, worker, day, model, activity, phase, release")
    u = snap.get("usage") or {}
    return answer(doc, rows, "usage(group_by=...)", {"week": {"used_pct": u.get("used_pct"), "target_pct": u.get(
        "target_pct"), "week_start": u.get("week_start"), "resets": u.get("reset_at")}}, now=now)


def efficiency(doc, group_by="agent", now=None):
    eff = doc.get("efficiency") or {}
    if group_by == "agent":
        start = {s["agent"]: s.get("per_start") for s in eff.get("startup") or []}
        rows = [{"agent": a["agent"], "per_task": a.get("per_task"), "per_req": a.get("per_req"),
                 "rework_share": a.get("rework_share"), "overhead_share": a.get("overhead_share"),
                 "mistakes": a.get("mistakes"), "wakeups": a.get("wakeups"), "per_start": start.get(a["agent"])}
                for a in eff.get("agents") or []]
    elif group_by == "release":
        rows = [{"release": r["release"], "per_task": r.get("per_task"), "per_req": r.get("per_req"),
                 "rework_share": r.get("rework_share"), "overhead_share": r.get("overhead_share"),
                 "nothing_share": r.get("nothing_share"), "change": r.get("change")}
                for r in reversed(eff.get("releases") or [])]
    elif group_by == "phase":
        rows = [{k: p.get(k) for k in ("goal", "phase", "per_task", "per_req", "proven", "requirements", "gaps_per_req")}
                for p in eff.get("phases") or []]
    else:
        raise ValueError("group_by is one of agent, phase, release")
    head = eff.get("headline") or {}
    return answer(doc, rows, "efficiency(group_by=...)", {"this_week": head.get("this"), "change": head.get("change")},
                  now=now)


def agents(doc, agent=None, now=None):
    snap = doc.get("snapshot") or {}
    eff = {a["agent"]: a for a in (doc.get("efficiency") or {}).get("agents") or []}
    rows = []
    for a in snap.get("agents") or []:
        if agent and a.get("id") != agent:
            continue
        e = eff.get(a.get("id")) or {}
        rows.append({"agent": a.get("id"), "kind": a.get("kind"), "state": a.get("state"), "since": a.get("state_since"),
                     "last": a.get("last_update"), "model": a.get("model"), "context_pct": a.get("context_pct"),
                     "task": (a.get("task") or {}).get("title"), "compactions": e.get("compactions"),
                     "fresh": e.get("fresh")})
    return answer(doc, rows, "agents(agent=...)", now=now)


def mail_flow(doc, mailbox=None, now=None):
    snap = doc.get("snapshot") or {}
    edges = [e for e in snap.get("mail_edges") or [] if not mailbox or mailbox in (e.get("from"), e.get("to"))]
    rows = [{k: e.get(k) for k in ("from", "to", "count", "unread", "owed", "oldest_unread")} for e in edges]
    rows.sort(key=lambda r: (-(r["unread"] or 0), -(r["count"] or 0)))
    waiting = {}
    for e in edges:
        waiting[e.get("to")] = waiting.get(e.get("to"), 0) + (e.get("unread") or 0)
    return answer(doc, rows, "mail_flow(mailbox=...)", {"unread_by_mailbox": {k: v for k, v in waiting.items() if v},
                                                        "replies_owed": sum(e.get("owed") or 0 for e in edges)}, now=now)


def tasks(doc, state=None, goal=None, now=None):
    board = doc.get("board") or {}
    found = board.get("tasks") or []
    goal_id = _get(board, "goal", "id")
    rows = []
    for t in found:
        if state and t.get("state") != state:
            continue
        if goal and goal != goal_id:
            continue
        rows.append({"task": t.get("id"), "title": t.get("title"), "state": t.get("state"), "goal": goal_id,
                     "rank": t.get("rank"), "waits_for": t.get("waits_for"), "holds": len(t.get("holds") or []),
                     "carried_from": t.get("carried_from")})
    return answer(doc, rows, "tasks(state=..., goal=...)", {"by_state": counts(found, "state"),
                                                             "summary": board.get("summary")}, now=now)


def _orders(doc):
    out = []
    for t in (doc.get("board") or {}).get("tasks") or []:
        for o in t.get("orders") or []:
            if isinstance(o, dict):
                out.append(dict(o, task=o.get("task") or t.get("id")))
    return out


def orders(doc, stage=None, trade=None, now=None):
    found = _orders(doc)
    rows = [{"order": o.get("order") or o.get("number"), "task": o.get("task"), "stage": o.get("stage"),
             "trade": o.get("trade"), "waits_on": o.get("waits_on"), "held": (o.get("held") or {}).get("who")}
            for o in found if (not stage or o.get("stage") == stage) and (not trade or o.get("trade") == trade)]
    floor = (doc.get("health") or {}).get("floor") or {}
    return answer(doc, rows, "orders(stage=..., trade=...)", {"by_stage": counts(found, "stage"),
                                                              "stalled": len(floor.get("stuck") or []),
                                                              "held": len(floor.get("held") or [])}, now=now)


def runs(doc, state=None, now=None):
    board = doc.get("board") or {}
    found = ([dict(r, state="waiting") for r in board.get("queue") or []] +
             [dict(r, state="handled") for r in board.get("handled") or []])
    for r in found:
        r["kind"] = "owner test" if r.get("owner_test") else "run"
    rows = [{"request": r.get("id"), "number": r.get("number"), "task": r.get("task"), "from": r.get("from"),
             "state": r["state"], "kind": r["kind"], "verdict": r.get("verdict"), "date": r.get("date")}
            for r in found if not state or r["state"] == state]
    return answer(doc, rows, "runs(state=...)", {"by_state": counts(found, "state"), "by_kind": counts(found, "kind"),
                                                  "queue": board.get("queue_counts")}, now=now)


def times(doc, kind=None, task=None, group_by=None, now=None):
    got = doc.get("times") or {}
    if task:
        one = (got.get("tasks") or {}).get(task)
        return answer(doc, [dict(one, task=task)] if one else [], "times(kind=...)", now=now)
    if group_by is not None:
        if group_by not in ("agent", "goal"):
            raise ValueError("group_by is one of agent, goal")
        rows = [dict(r) for r in (got.get("groups") or {}).get(group_by) or [] if not kind or r.get("kind") == kind]
        return answer(doc, rows, "times(kind=..., group_by=%s)" % group_by, now=now)
    rows = [dict(r) for r in got.get("spans") or [] if not kind or r.get("kind") == kind]
    return answer(doc, rows, "times(kind=...) or times(task=...)", {"kinds": sorted({r.get("kind") for r in
                                                                                       got.get("spans") or []})}, now=now)


TOOLS = {"status": status, "usage": usage, "efficiency": efficiency, "agents": agents, "mail_flow": mail_flow,
         "tasks": tasks, "orders": orders, "runs": runs, "times": times}


def answer_from(path, name, now=None, **filters):
    """The tool's answer from the figures file at path; when there is none, the monitor is down and nothing was taken."""
    try:
        with open(path, encoding="utf-8") as h:
            doc = json.load(h)
    except (OSError, ValueError):
        return {"monitor": "down: it has written no figures yet (%s)" % os.path.basename(path), "rows": []}
    if not isinstance(doc, dict) or not isinstance(doc.get("taken"), (int, float)):
        return {"monitor": "down: its figures cannot be read", "rows": []}
    return TOOLS[name](doc, now=now, **filters)
