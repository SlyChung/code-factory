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
import re
import time
import zoneinfo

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
             "(group_by), and the week's use against its plan; incomplete_hours names the hours whose use was lost "
             "(a ledger fault's rows, marked and left out).",
    "efficiency": "What the spending bought: tokens per task and per proven requirement, rework and overhead shares, "
                  "mistakes, wake-ups that did nothing, start-up cost; by agent, phase or release (group_by), each with "
                  "its change from the one before; or by order: each order's tokens, its sessions' start sizes, and "
                  "each subagent run on it (name, model, start size, its own tokens).",
    "agents": "Each agent's state and since when, last activity, model, context in use, compactions and fresh "
              "starts. Filter by agent.",
    "mail_flow": "Who wrote to whom and how often, what waits unread, replies owed. Filter by mailbox.",
    "tasks": "The board's tasks: counts by state, and each one's state, goal, what it waits for and what holds it. "
             "Filter by state or goal.",
    "orders": "Work orders from the board's record: counts by status, and each one's task, status, agent and what "
              "holds it (you: a question to the owner; run: a run request; vault, other: a question to the vault or "
              "another agent; order: another order; stuck; unnamed), with how long. Filter by status, agent or held.",
    "gaps": "The unplanned board's gaps: each one's level (scope, goal, task, order), phase, kind, what is missing, what "
            "it holds up, who has it (owner, vault, planner) and how long. Filter by level or holder.",
    "phases": "Each phase, oldest first: its state (finished, open, planned, planning), the four planning steps (scope, "
              "goals, tasks, tasks with orders), its counts, gaps found in build per requirement, verdicts denied.",
    "order_cost": "One order's cost: its own session's part and each subagent run's, in tokens and weighted tokens, "
                  "with start sizes, when picked and how it ended.",
    "resolution": "The resolution doc's open entries: gaps the vault settled itself and provisional decisions, each "
                  "waiting for a design session to confirm.",
    "runs": "Run requests: counts by state and kind, and each one's task, sender and verdict. Filter by state.",
    "times": "How long things take, as a count, a median, a ninth decile and the oldest still open, in hours: a letter "
             "to its first read, a letter to its reply, a request to its run, an order in each stage, a question to "
             "its ruling (kind), each also by agent or goal (group_by); or one task's hours by what it waited on "
             "(task).",
    "series": "One figure over time, as columns: its total in each hour, day or week (bucket) of a period you name "
              "(period: 48h, 30d, 13w, or 2026-11-01..2026-11-20; the last 13 weeks are kept), in the factory's zone, "
              "split by one of its groups when asked (by). figure: usage (weighted tokens, by agent, worker, model "
              "or activity), letters (by sender or mailbox), reads, replies (by agent), orders (entering a stage; by "
              "stage, trade or goal), requests, runs, rulings (by agent or goal), tasks (done; by goal). At most 400 "
              "points and 8 KB; past that the smaller groups are summed as other. For usage, incomplete names the "
              "buckets holding an hour whose use was lost: a low value there is not a quiet time.",
}


# ---------------------------------------------------------------- the answer's shape

def _iso(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).isoformat(timespec="seconds")


def _size(obj):
    return len(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))


def _carried(doc, out, sources):
    """The review of #40, item 9: a slow source is taken less often; when one this answer reads was taken before the
    rest, as_of says when."""
    at = [t for t in ((doc.get("as_of") or {}).get(s) for s in sources) if isinstance(t, (int, float))]
    if at and min(at) < doc["taken"] - 1:
        out["as_of"] = _iso(min(at))


def answer(doc, rows, narrow, extra=None, limit=MAX_BYTES, now=None, sources=()):
    """{taken, [monitor_down], [as_of], rows, [cut]}: rows cut to MAX_ROWS and to limit bytes; the cut says of how
    many, how many shown, and which filter narrows it."""
    out = {"taken": _iso(doc["taken"])}
    now = time.time() if now is None else now
    if now - doc["taken"] > STALE:
        out["monitor"] = "down: these are the last figures, taken %s" % out["taken"]
    _carried(doc, out, sources)
    out.update(extra or {})
    shown = list(rows[:MAX_ROWS])
    while shown and _size(dict(out, rows=shown, cut={"of": len(rows), "shown": len(shown), "narrow": narrow})) > limit:
        shown.pop()
    out["rows"] = shown
    if len(shown) < len(rows):
        out["cut"] = {"of": len(rows), "shown": len(shown), "narrow": narrow}
    return out


MAX_POINTS = 400        # the review of #40, item 2 (K3.2): a series' points (buckets times its columns, total included)
SERIES_BYTES = 8192
BUCKETS = ("hour", "day", "week")
DEFAULT_PERIOD = {"hour": "48h", "day": "30d", "week": "13w"}
PERIOD_RE = re.compile(r"^(\d{1,4})([hdw])$")
RANGE_RE = re.compile(r"^(\d{4}-\d\d-\d\d)\.\.(\d{4}-\d\d-\d\d)$")
SERIES = {"usage": "weighted tokens", "letters": "count", "reads": "count", "replies": "count", "orders": "count",
          "requests": "count", "runs": "count", "rulings": "count", "tasks": "count"}


def _hourly_of(doc, figure):
    if figure == "usage":
        return doc.get("usage_hourly")
    return ((doc.get("times") or {}).get("hourly") or {}).get(figure)


def _label(hour, bucket, tz):
    local = datetime.datetime.fromtimestamp(hour * 3600, tz)
    if bucket == "hour":
        return local.strftime("%Y-%m-%dT%H")
    day = local.date()
    if bucket == "week":
        day = day - datetime.timedelta(days=day.weekday())
    return day.isoformat()


def _span(period, bucket, taken, tz):
    """(first hour, last hour) the period covers, in epoch hours."""
    period = (period or DEFAULT_PERIOD[bucket]).strip()
    m, r = PERIOD_RE.match(period), RANGE_RE.match(period)
    if m:
        n = int(m.group(1)) * {"h": 1, "d": 24, "w": 168}[m.group(2)]
        last = int(taken // 3600)
        return last - n, last
    if r:
        try:
            a, b = (datetime.date.fromisoformat(x) for x in r.groups())
        except ValueError:
            a = b = None
        if a and b and a <= b:
            start = datetime.datetime(a.year, a.month, a.day, tzinfo=tz).timestamp()
            end = datetime.datetime(b.year, b.month, b.day, tzinfo=tz) + datetime.timedelta(days=1)
            return int(start // 3600), int(end.timestamp() // 3600) - 1
    raise ValueError("period is a number and h, d or w (48h, 30d, 13w), or two days: 2026-11-01..2026-11-20")


def series(doc, figure="usage", bucket="day", period=None, by=None, now=None):
    if figure not in SERIES:
        raise ValueError("figure is one of %s" % ", ".join(SERIES))
    if bucket not in BUCKETS:
        raise ValueError("bucket is one of hour, day, week")
    got = _hourly_of(doc, figure) or {"by": [], "keys": [], "rows": []}
    groups = [b for b in got.get("by") or []]
    if by is not None and by not in groups:
        raise ValueError("%s groups by %s" % (figure, ", ".join(groups) or "nothing here"))
    zone = (doc.get("times") or {}).get("tz") or "UTC"
    try:
        tz = zoneinfo.ZoneInfo(zone)
    except Exception:
        tz, zone = datetime.timezone.utc, "UTC"
    first, last = _span(period, bucket, doc["taken"], tz)
    labels, where = [], {}
    for h in range(first, last + 1):
        lab = _label(h, bucket, tz)
        if lab not in where:
            where[lab] = len(labels)
            labels.append(lab)
            if len(labels) > MAX_POINTS:
                break
    if len(labels) > MAX_POINTS or (by is not None and 2 * len(labels) > MAX_POINTS):
        raise ValueError("%s by %s over %s is more than %d points: ask for a shorter period or a larger bucket"
                         % (figure, bucket, period or DEFAULT_PERIOD[bucket], MAX_POINTS))
    digits = 1 if SERIES[figure] != "count" else None
    total = [0] * len(labels)
    cols = {}
    at = groups.index(by) if by is not None else None
    keys = got.get("keys") or []
    for h, k, v in got.get("rows") or []:
        if not first <= h <= last:
            continue
        i = where[_label(h, bucket, tz)]
        total[i] += v
        if at is not None:
            name = str(keys[k][at]) if k < len(keys) and keys[k][at] is not None else "none"
            cols.setdefault(name, [0] * len(labels))[i] += v

    def tidy(values):
        return [round(x, digits) if digits is not None else x for x in values]
    out = {"taken": _iso(doc["taken"])}
    if (time.time() if now is None else now) - doc["taken"] > STALE:
        out["monitor"] = "down: these are the last figures, taken %s" % out["taken"]
    _carried(doc, out, ("usage_hourly",) if figure == "usage" else ("times",))
    out.update({"figure": figure, "unit": SERIES[figure], "bucket": bucket, "tz": zone, "from": labels[0],
                "to": labels[-1], "t": labels, "total": tidy(total)})
    if figure == "usage":       # v19.2 (A8): the buckets holding an hour the ledger fault wrote, its rows left out
        gaps = {_label(h, bucket, tz) for h in got.get("incomplete") or () if first <= h <= last}
        if gaps:
            out["incomplete"] = [lab for lab in labels if lab in gaps]
    if at is None:
        return out
    order = sorted(cols, key=lambda c: -sum(cols[c]))
    shown = {}
    for i, c in enumerate(order):
        rest = order[i + 1:]
        trial = dict(shown, **{c: tidy(cols[c])})
        if rest:
            trial["other"] = tidy([sum(cols[r][j] for r in rest) for j in range(len(labels))])
        if len(labels) * (1 + len(trial)) > MAX_POINTS or \
                _size(dict(out, columns=trial, cut={"of": len(order), "shown": len(trial), "narrow": "period"})) > SERIES_BYTES:
            break
        shown[c] = tidy(cols[c])
    rest = order[len(shown):]
    if rest:
        shown["other"] = tidy([sum(cols[r][j] for r in rest) for j in range(len(labels))])
        out["cut"] = {"of": len(order), "shown": len(shown) - 1,
                      "narrow": "a shorter period or a larger bucket; the smaller groups are summed as other"}
    out["columns"] = shown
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
    return answer(doc, rows, "orders(stage=..., trade=...)", extra, limit=STATUS_BYTES, now=now,
                  sources=("snapshot", "efficiency", "board", "health"))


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
        rows = [dict({"day": d["day"], "weighted": round(sum((d.get("by") or {}).values()), 1), "by": d.get("by")},
                     **({"incomplete": True} if d.get("incomplete") else {}))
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
    extra = {"week": {"used_pct": u.get("used_pct"), "target_pct": u.get("target_pct"), "week_start": u.get("week_start"),
                      "resets": u.get("reset_at")}}
    gaps = incomplete_spans(doc)
    if gaps:
        extra["incomplete_hours"] = gaps
    return answer(doc, rows, "usage(group_by=...)", extra, now=now, sources=("efficiency", "snapshot"))


def incomplete_spans(doc):
    """v19.2 (A8): the hours holding a row the ledger fault wrote (marked by `factory ledger repair`, left out of every
    figure), as [[first hour, last hour]] runs, labelled in the factory's zone: their true use is lost."""
    hours = sorted((doc.get("usage_hourly") or {}).get("incomplete") or ())
    try:
        tz = zoneinfo.ZoneInfo((doc.get("times") or {}).get("tz") or "UTC")
    except Exception:
        tz = datetime.timezone.utc
    runs = []
    for h in hours:
        if runs and runs[-1][1] == h - 1:
            runs[-1][1] = h
        else:
            runs.append([h, h])
    return [[_label(a, "hour", tz), _label(b, "hour", tz)] for a, b in runs]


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
    elif group_by == "order":
        # v19.4 (K6): each order's cost, its sessions' start sizes, and each subagent run on it, its own tokens apart
        rows = [{k: o.get(k) for k in ("order", "agent", "type", "model", "sessions", "start_sizes", "picked", "ended",
                                       "how", "calls", "input", "output", "cache_read", "cache_write", "subagents")}
                for o in eff.get("orders") or []]
    else:
        raise ValueError("group_by is one of agent, order, phase, release")
    head = eff.get("headline") or {}
    return answer(doc, rows, "efficiency(group_by=...)", {"this_week": head.get("this"), "change": head.get("change")},
                  now=now, sources=("efficiency",))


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
    return answer(doc, rows, "agents(agent=...)", now=now, sources=("snapshot", "efficiency"))


def mail_flow(doc, mailbox=None, now=None):
    snap = doc.get("snapshot") or {}
    edges = [e for e in snap.get("mail_edges") or [] if not mailbox or mailbox in (e.get("from"), e.get("to"))]
    rows = [{k: e.get(k) for k in ("from", "to", "count", "unread", "owed", "oldest_unread")} for e in edges]
    rows.sort(key=lambda r: (-(r["unread"] or 0), -(r["count"] or 0)))
    waiting = {}
    for e in edges:
        waiting[e.get("to")] = waiting.get(e.get("to"), 0) + (e.get("unread") or 0)
    return answer(doc, rows, "mail_flow(mailbox=...)", {"unread_by_mailbox": {k: v for k, v in waiting.items() if v},
                                                        "replies_owed": sum(e.get("owed") or 0 for e in edges)},
                  now=now, sources=("snapshot",))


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
                                                             "summary": board.get("summary")},
                  now=now, sources=("board",))


def _orders(doc):
    out = []
    for t in (doc.get("board") or {}).get("tasks") or []:
        for o in t.get("orders") or []:
            if isinstance(o, dict):
                out.append(dict(o, task=o.get("task") or t.get("id")))
    return out


def _work(doc):
    """The work document; None when it is missing or was not built (its reason is _work_error's)."""
    w = doc.get("work") or None
    return None if w is None or "error" in w else w


def _work_error(doc):
    """{"work": why} when the work document was not built or is not in the figures (the review of #47, 10d): a tool
    with no rows says why, rather than reading as an empty factory."""
    w = doc.get("work")
    if w is None:
        return {"work": "no work document in the figures (a monitor before v19.5, or the source failed)"}
    return {"work": w["error"]} if "error" in w else {}


def _grouped(parts):
    """An order's parts with each subagent's runs on one model folded into one part with runs (the review of #47,
    10f): the session's own part first, then the subagents', largest first; an order of many runs still fits."""
    if not parts:
        return parts
    out, by = [dict(parts[0])], {}
    for p in parts[1:]:
        g = by.get((p.get("name"), p.get("model")))
        if g is None:
            g = by[(p.get("name"), p.get("model"))] = {"name": p.get("name"), "model": p.get("model"), "runs": 0,
                                                       "tokens": 0, "weighted": 0.0, "start_sizes": []}
        g["runs"] += 1
        g["tokens"] += p.get("tokens") or 0
        g["weighted"] += p.get("weighted") or 0
        if p.get("start_size") is not None:
            g["start_sizes"].append(p["start_size"])
    for g in by.values():
        g["weighted"] = round(g["weighted"], 1)
        sizes = sorted(g.pop("start_sizes"))
        g["start_size"] = sizes[len(sizes) // 2] if sizes else None      # the median, as the page shows
    groups = sorted(by.values(), key=lambda g: (-g["weighted"], g["name"] or ""))
    if len(groups) > PARTS_SHOWN:      # runs each named apart: the largest, then the rest as one part, so it fits
        rest = groups[PARTS_SHOWN - 1:]
        groups = groups[:PARTS_SHOWN - 1] + [{
            "name": "the other %d runs" % sum(g["runs"] for g in rest), "model": None,
            "runs": sum(g["runs"] for g in rest), "tokens": sum(g["tokens"] for g in rest),
            "weighted": round(sum(g["weighted"] for g in rest), 1), "start_size": None}]
    return out + groups


PARTS_SHOWN = 12        # an order's parts shown apart, its own session's besides (the review of #47, 10f)


def orders(doc, status=None, agent=None, held=None, stage=None, trade=None, now=None):
    """v19.5 (K1): from the work document (the record's orders, as the Board shows them); figures from before it,
    from the board's tasks by stage and trade."""
    work = _work(doc)
    if work is not None:
        found = work.get("orders") or []
        rows = []
        for o in found:
            h = o.get("hold") or {}
            if (status and o.get("status") != status) or (agent and o.get("agent") != agent) or \
                    (held and h.get("kind") != held):
                continue
            rows.append({"order": o.get("id"), "task": o.get("subject"), "status": o.get("status"),
                         "agent": o.get("agent"), "held": h.get("kind"), "on": h.get("question") or h.get("run")
                         or (h.get("order") if h.get("kind") == "order" else None), "to": h.get("to"),
                         "hours": round(h["age"] / 3600, 1) if h.get("age") is not None else None})
        return answer(doc, rows, "orders(status=..., agent=..., held=...)",
                      {"by_status": counts(found, "status"), "summary": work.get("summary")},
                      now=now, sources=("work",))
    found = _orders(doc)
    rows = [{"order": o.get("order") or o.get("number"), "task": o.get("task"), "stage": o.get("stage"),
             "trade": o.get("trade"), "waits_on": o.get("waits_on"), "held": (o.get("held") or {}).get("who")}
            for o in found if (not stage or o.get("stage") == stage) and (not trade or o.get("trade") == trade)]
    floor = (doc.get("health") or {}).get("floor") or {}
    return answer(doc, rows, "orders(stage=..., trade=...)", {"by_stage": counts(found, "stage"),
                                                              "stalled": len(floor.get("stuck") or []),
                                                              "held": len(floor.get("held") or [])},
                  now=now, sources=("board", "health"))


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
                                                  "queue": board.get("queue_counts")}, now=now, sources=("board",))


def times(doc, kind=None, task=None, group_by=None, now=None):
    got = doc.get("times") or {}
    if task:
        one = (got.get("tasks") or {}).get(task)
        return answer(doc, [dict(one, task=task)] if one else [], "times(kind=...)", now=now, sources=("times",))
    if group_by is not None:
        if group_by not in ("agent", "goal"):
            raise ValueError("group_by is one of agent, goal")
        rows = [dict(r) for r in (got.get("groups") or {}).get(group_by) or [] if not kind or r.get("kind") == kind]
        return answer(doc, rows, "times(kind=..., group_by=%s)" % group_by, now=now, sources=("times",))
    rows = [dict(r) for r in got.get("spans") or [] if not kind or r.get("kind") == kind]
    return answer(doc, rows, "times(kind=...) or times(task=...)", {"kinds": sorted({r.get("kind") for r in
                                                                                       got.get("spans") or []})},
                  now=now, sources=("times",))


def gaps(doc, level=None, holder=None, now=None):
    u = (_work(doc) or {}).get("unplanned") or {}
    found = (u.get("with_you") or []) + (u.get("with_vault") or []) + ((u.get("planner") or {}).get("gaps") or [])
    rows = [{"gap": g.get("gap"), "level": g.get("level"), "phase": g.get("phase"), "kind": g.get("kind"),
             "missing": g.get("missing"), "holds": g.get("holds"), "who": g.get("who"),
             "hours": round(g["age"] / 3600, 1) if g.get("age") is not None else None}
            for g in found if (not level or g.get("level") == level) and (not holder or g.get("who") == holder)]
    return answer(doc, rows, "gaps(level=..., holder=...)", dict({"counts": u.get("counts"), "found": u.get("found")},
                                                                 **_work_error(doc)), now=now, sources=("work",))


def phases(doc, now=None):
    work = _work(doc) or {}
    rows = [{"phase": p.get("number"), "state": p.get("state"), "opened": p.get("opened"), "closed": p.get("closed"),
             "steps": p.get("steps"), "counts": p.get("counts"), "requirements": p.get("requirements"),
             "proven": p.get("proven"), "gaps": {k: v for k, v in (p.get("gaps") or {}).items() if k != "by_kind"},
             "denied_share": (p.get("verdicts") or {}).get("denied_share")} for p in work.get("phases") or []]
    return answer(doc, rows, "phases()", dict({"open_phase": work.get("open_phase")}, **_work_error(doc)), now=now,
                  sources=("work",))


def order_cost(doc, order=None, now=None):
    """One order's parts, each subagent's runs on a model as one part with runs; with no order named, every costed
    order, a finished phase's too (the work document's costliest list), costliest first, without its parts."""
    work = _work(doc) or {}
    costed = [o for o in work.get("orders") or [] if o.get("cost")]
    if order:
        rows = [dict(o["cost"], parts=_grouped(o["cost"].get("parts")), order=o.get("id"), agent=o.get("agent"),
                     status=o.get("status")) for o in costed if o.get("id") == order]
    elif (work.get("costs") or {}).get("costliest") is not None:
        rows = [dict(r) for r in work["costs"]["costliest"]]
    else:
        rows = [{"order": o.get("id"), "agent": o.get("agent"), "status": o.get("status"),
                 "weighted": o["cost"].get("weighted"), "parts": len(o["cost"].get("parts") or [])}
                for o in sorted(costed, key=lambda o: -(o["cost"].get("weighted") or 0))]
    return answer(doc, rows, "order_cost(order=...)", dict({"counted": (work.get("costs") or {}).get("counted")},
                                                           **_work_error(doc)), now=now, sources=("work",))


def resolution(doc, now=None):
    r = (_work(doc) or {}).get("resolution") or {}
    return answer(doc, [{"entry": e} for e in r.get("open") or []], "resolution()",
                  dict({"closed": r.get("closed"), "read": r.get("read")}, **_work_error(doc)), now=now,
                  sources=("work",))


TOOLS = {"status": status, "usage": usage, "efficiency": efficiency, "agents": agents, "mail_flow": mail_flow,
         "tasks": tasks, "orders": orders, "runs": runs, "times": times, "series": series, "gaps": gaps,
         "phases": phases, "order_cost": order_cost, "resolution": resolution}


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
