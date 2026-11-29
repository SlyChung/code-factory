"""factorytimes.py -- v18.7 (K3.1): how long things take, from the kit's own records. Standard library only; read-only.

Each kind is a count, a median and a ninth decile of the finished spans, and the oldest still open, in hours:

  order in <stage>        the floor's log (<tools_dir>/floor/floor.jsonl): an order's issue, moves and placings
  letter to first read    the read hook's record (<tools_dir>/watch/reads.jsonl) against the letter's Date line
                          (its file's time when the line has no clock)
  request to its run      the run numbers (first sight, <tools_dir>/fleet/run-numbers.jsonl) against the verdict's When
  question to its ruling  the vault's provisional decisions: made, then answered (v18.5, K2)

and, for each task the floor has a line for, its hours by what it waited on (v18.5's timeline, bin/tasktime.py). The
collector takes these at the moment it takes its other figures (monitor/collector/figures.py). Counts and times only.
"""
import datetime
import json
import os
import re
import time

HOUR = 3600.0
DATE_RE = re.compile(r"^\*\*Date:\*\*\s*(\d{4}-\d\d-\d\d)(?:[ T](\d\d:\d\d)(?::\d\d)?)?\s*([+-]\d\d:?\d\d|Z)?", re.M)


def _quantile(values, q):
    v = sorted(values)
    if not v:
        return None
    return round(v[min(len(v) - 1, max(0, int(round(q * (len(v) - 1)))))], 2)


def stats(kind, done, still_open):
    """{kind, count, median, p90, open, oldest_open}: done and still_open are durations in hours."""
    return {"kind": kind, "count": len(done), "median": _quantile(done, 0.5), "p90": _quantile(done, 0.9),
            "open": len(still_open), "oldest_open": round(max(still_open), 2) if still_open else None}


def _read_lines(path):
    out = []
    try:
        with open(path, encoding="utf-8", errors="replace") as h:
            for line in h:
                try:
                    got = json.loads(line)
                except ValueError:
                    continue
                if isinstance(got, dict):
                    out.append(got)
    except OSError:
        pass
    return out


def order_stages(log, now):
    """[stats per stage]: how long orders stayed in each stage; the stage each order is at now is still open."""
    at = {}             # order -> (stage, since)
    done, still = {}, {}
    for e in sorted((e for e in log if isinstance(e.get("t"), (int, float))), key=lambda e: e["t"]):
        order, kind = e.get("order"), e.get("kind")
        if not order:
            continue
        if kind == "issue":
            at[order] = ("issued", e["t"])
        elif kind in ("move", "place"):
            if order in at:
                stage, since = at[order]
                done.setdefault(stage, []).append((e["t"] - since) / HOUR)
            at[order] = (e.get("to") or e.get("stage"), e["t"])
    for order, (stage, since) in at.items():
        if stage not in ("code done", "withdrawn"):
            still.setdefault(stage, []).append((now - since) / HOUR)
    stages = sorted(set(done) | set(still), key=lambda s: (s != "issued", s))
    return [stats("order in %s" % s, done.get(s, []), still.get(s, [])) for s in stages]


def _letter_time(path):
    """The letter's Date line as a timestamp (its zone, else UTC); else its file's time."""
    try:
        with open(path, encoding="utf-8", errors="replace") as h:
            head = h.read(2048)
    except OSError:
        return None
    m = DATE_RE.search(head)
    if m and m.group(2):         # the review of #40: a date with no clock is no time of day; the file's time is
        day, clock, zone = m.group(1), m.group(2), m.group(3) or "+00:00"
        zone = "+00:00" if zone == "Z" else (zone if ":" in zone else zone[:3] + ":" + zone[3:])
        try:
            return datetime.datetime.fromisoformat("%sT%s%s" % (day, clock, zone)).timestamp()
        except ValueError:
            pass
    try:
        return os.path.getmtime(path)
    except OSError:
        return None


def _stamp(text):
    try:
        return datetime.datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc).timestamp()
    except (TypeError, ValueError):
        return None


def letter_reads(reads, mail_root, boxes):
    """stats: a letter's Date line to its first read by the agent whose mailbox holds it. boxes: {agent: mailbox}."""
    done = []
    for r in reads:
        read_at, box = _stamp(r.get("first_read")), boxes.get(r.get("agent"), r.get("agent"))
        name = r.get("letter") or ""
        if read_at is None or not box or "/" in name:
            continue
        for folder in (os.path.join(mail_root, box), os.path.join(mail_root, box, "handled")):
            sent = _letter_time(os.path.join(folder, name))
            if sent is not None:
                done.append(max(0.0, (read_at - sent) / HOUR))
                break
    return stats("letter to first read", done, [])


def request_runs(numbers, verdicts, now):
    """stats: a request's first sight to its verdict's When; one with no verdict yet is still open."""
    done, still = [], []
    for r in numbers:
        seen = r.get("seen")
        if not isinstance(seen, (int, float)):
            continue
        ran = verdicts.get(r.get("id"))
        (done.append((ran - seen) / HOUR) if ran is not None else still.append((now - seen) / HOUR))
    return stats("request to its run", done, still)


def rulings_from(decisions, now):
    """stats: a provisional decision's `made` to its `answered`; one not answered yet is still open."""
    import provisional
    done, still = [], []
    for d in decisions.values():
        made = provisional.when(d.get("made"))
        if made is None:
            continue
        answered = provisional.when(d.get("answered"))
        (done.append((answered - made) / HOUR) if answered is not None else still.append((now - made) / HOUR))
    return stats("question to its ruling", done, still)


def collect(config, now=None):
    """{spans: [stats], tasks: {task: {span, hours, done}}}, from the records on disk."""
    import floor
    import runnumbers
    import fleetruns
    now = time.time() if now is None else now
    log = _read_lines(floor.log_path(config))
    spans = order_stages(log, now)
    tools = config.at_root(config.layout["tools_dir"])
    reads = _read_lines(os.path.join(tools, "watch", "reads.jsonl"))
    spans.append(letter_reads(reads, config.correspondence, {s: config.mailbox(s) for s in config.agents}))
    numbers = runnumbers.read(config)
    handled = os.path.join(fleetruns.queue(config), config.layout["handled"])
    verdicts = {}
    for r in numbers:
        when = runnumbers._when(os.path.join(handled, "%s.verdict.md" % r.get("id")))
        if when is not None:
            verdicts[r["id"]] = when
    spans.append(request_runs(numbers, verdicts, now))
    try:
        import provisional
        decisions = provisional.read(config.vault_dir).get("decisions") or {}
    except Exception:
        decisions = {}
    spans.append(rulings_from(decisions, now))
    tasks = {}
    try:
        import tasktime
        names = sorted({e.get("task") for e in log if e.get("kind") == "task" and e.get("task")})
        if names:
            each, _ = tasktime.at(floor.folder(config), names, now)
            tasks = {t: {"span": got["span"], "hours": got["hours"], "done": got.get("done")}
                     for t, got in each.items() if got}
    except Exception:
        tasks = {}
    return {"spans": spans, "tasks": tasks}
