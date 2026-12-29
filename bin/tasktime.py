"""tasktime.py -- v18.5 (K7): a task's time, by what it waited on. Standard library only.

Read from the floor's log (<tools_dir>/floor/floor.jsonl): each change of a task's state (a `task` line, from v18.5,
a hold with whom it waits on: `on`), each order's issue and moves. Every hour of a task's span, from its first `open`
line to its `done` line (or now), falls in one bucket, so the buckets sum to the span:

  held       on the owner, else a design session, else another agent (`on`)
  trade      an order of the task waits on its trade (issued, tests out, tests returned, code out)
  inspector  an order's tests are with the inspector, or the task is proposed done
  waiting    the task is open or planned: nobody has started it
  grounding  the orchestrator's: claimed with no order out (grounding, and between orders)

A task whose `open` line is not in the record (opened before v18.5) counts from its first line there, and says so:
`unknown_before` is that time. Counts and times only.
"""
import functools
import json
import os
import sys

sys.path[:0] = [p for p in (os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hooks"),) if p not in sys.path]
import names as naming  # noqa: E402

BUCKETS = ("waiting", "grounding", "trade", "inspector", "design", "owner", "agent")
HOUR = 3600.0
INSPECTOR_STAGES = ("tests with the inspector",)
QUIET_STAGES = ("code done", "withdrawn")


def read(path):
    out = []
    try:
        with open(path, encoding="utf-8", errors="replace") as h:
            for line in h:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if isinstance(e, dict) and isinstance(e.get("t"), (int, float)):
                    out.append(e)
    except OSError:
        pass
    return out


_short = functools.lru_cache(maxsize=1 << 16)(naming.short)         # asked of every line of the log for each task of the board


def events(record, task):
    """The task's own lines and its orders', in time order, under any name it had (v2.0.0: its number is what it is)."""
    task = _short(task)
    orders = {e.get("order") for e in record if e.get("kind") == "issue" and _short(e.get("task")) == task}
    mine = [e for e in record if (e.get("kind") == "task" and _short(e.get("task")) == task)
            or (e.get("kind") in ("issue", "move", "place") and e.get("order") in orders)
            or (e.get("kind") in ("start", "hand") and _short(e.get("for")) == task)]
    return sorted(enumerate(mine), key=lambda p: (p[1]["t"], p[0]))


def bucket(state, on, stages):
    if state == "held":
        on = on or []
        return "owner" if "owner" in on else "design" if "design" in on else "agent"
    if any(s not in INSPECTOR_STAGES and s not in QUIET_STAGES for s in stages.values()):
        return "trade"
    if any(s in INSPECTOR_STAGES for s in stages.values()) or state == "proposed done":
        return "inspector"
    if state in (None, "open", "planned"):
        return "waiting"
    return "grounding"


def of_task(record, task, now):
    """-> {span, hours: {bucket: h}, done, unknown_before} or None when the record has no line of the task."""
    evs = [e for _, e in events(record, task)]
    if not evs:
        return None
    opened = next((e["t"] for e in evs if e.get("kind") == "task" and e.get("state") == "open"), None)
    start = opened if opened is not None else evs[0]["t"]
    done = next((e["t"] for e in evs if e.get("kind") == "task" and e.get("state") == "done" and e["t"] >= start), None)
    end = done if done is not None else now
    hours = dict.fromkeys(BUCKETS, 0.0)
    state, on, stages = None, None, {}
    at = start
    for e in evs + [{"t": end, "kind": "end"}]:
        t = min(max(e["t"], start), end)
        if t > at:
            hours[bucket(state, on, stages)] += (t - at) / HOUR
            at = t
        k = e.get("kind")
        if k == "task":
            state, on = e.get("state"), e.get("on")
        elif k in ("start", "hand") and state in (None, "open", "planned"):
            state = "claimed"
        elif k == "issue":
            stages[e["order"]] = "issued"
        elif k == "move":
            stages[e["order"]] = e.get("to")
        elif k == "place":
            stages[e["order"]] = e.get("stage")
    return {"span": round((end - start) / HOUR, 2), "hours": {b: round(v, 2) for b, v in hours.items()},
            "done": done is not None, "unknown_before": None if opened is not None else start}


def of_goal(record, tasks, now):
    """-> {tasks: counted, unknown: with no line, hours: summed, partial: counted from before the record}."""
    out = {"tasks": 0, "unknown": 0, "partial": 0, "hours": dict.fromkeys(BUCKETS, 0.0)}
    for t in tasks:
        got = of_task(record, t, now)
        if got is None:
            out["unknown"] += 1
            continue
        out["tasks"] += 1
        out["partial"] += 1 if got["unknown_before"] is not None else 0
        for b, h in got["hours"].items():
            out["hours"][b] = round(out["hours"][b] + h, 2)
    return out


LABEL = {"waiting": "waiting to start", "grounding": "grounding", "trade": "with the trade",
         "inspector": "with the inspector", "design": "held on a design session", "owner": "held on the owner",
         "agent": "held on another agent"}


def line(got, when):
    """One line of a task's (or a goal's) hours, the buckets that hold any; when(t) renders a time."""
    parts = ["%s %g h" % (LABEL[b], got["hours"][b]) for b in BUCKETS if got["hours"].get(b)]
    text = " · ".join(parts) or "no time yet"
    if got.get("unknown_before") is not None:
        text += " (not recorded before %s)" % when(got["unknown_before"])
    return text


def at(floor_dir, tasks, now):
    """For the collector: {task: of_task} for the tasks named, read from <floor_dir>/floor.jsonl."""
    record = read(os.path.join(floor_dir, "floor.jsonl"))
    return {t: of_task(record, t, now) for t in tasks}, of_goal(record, tasks, now)
