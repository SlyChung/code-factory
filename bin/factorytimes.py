"""factorytimes.py -- v18.7 (K3.1): how long things take, from the kit's own records. Standard library only; read-only.

Each kind is a count, a median and a ninth decile of the finished spans, and the oldest still open, in hours:

  order in <stage>        the floor's log (<tools_dir>/floor/floor.jsonl): an order's issue, moves and placings
  letter to first read    the read hook's record (<tools_dir>/watch/reads.jsonl) against the letter's Date line
                          (its file's time when the line has no clock)
  letter to its reply     a letter's time to the first letter whose `In reply to:` names it; one asking for a reply
                          that nothing answers yet is open (the review of #40)
  request to its run      the run numbers (first sight, <tools_dir>/fleet/run-numbers.jsonl) against the verdict's When
  question to its ruling  the vault's provisional decisions: made, then answered (v18.5, K2)

Each kind also by agent (the trade, the reader, the one who replied, who filed the request, who ruled) and by goal (an
order's or a request's task's goal on the board, a ruling's question's), each group summing to its kind (the review of
#40, item 2); and, for each task the floor has a line for, its hours by what it waited on (v18.5's timeline,
bin/tasktime.py). The collector takes these at the moment it takes its other figures (monitor/collector/figures.py). Counts and times only.
"""
import datetime
import json
import os
import re
import time

HOUR = 3600.0
SERIES_DAYS = 92          # the review of #40, item 2 (K3.2): hourly rows kept in the figures file, about 13 weeks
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


def stats_of(kind, items, now):
    """stats of items [{start, end}]: end None is still open, measured to now."""
    done = [max(0.0, (i["end"] - i["start"]) / HOUR) for i in items if i["end"] is not None]
    still = [max(0.0, (now - i["start"]) / HOUR) for i in items if i["end"] is None]
    return stats(kind, done, still)


def order_items(log):
    """[{kind, start, end, agent (the trade), task}]: each stay of an order in a stage; the stage it is at now is open
    (end None) unless it is code done or withdrawn."""
    at, trade, task, out = {}, {}, {}, []
    for e in sorted((e for e in log if isinstance(e.get("t"), (int, float))), key=lambda e: e["t"]):
        order, kind = e.get("order"), e.get("kind")
        if not order:
            continue
        if kind == "issue":
            at[order] = ("issued", e["t"])
            trade[order], task[order] = e.get("trade"), e.get("task")
        elif kind in ("move", "place"):
            if order in at:
                stage, since = at[order]
                out.append({"kind": "order in %s" % stage, "start": since, "end": e["t"], "agent": trade.get(order),
                            "task": task.get(order)})
            at[order] = (e.get("to") or e.get("stage"), e["t"])
    for order, (stage, since) in at.items():
        if stage not in ("code done", "withdrawn"):
            out.append({"kind": "order in %s" % stage, "start": since, "end": None, "agent": trade.get(order),
                        "task": task.get(order)})
    return out


def _by_kind(items, now):
    kinds = {}
    for i in items:
        kinds.setdefault(i["kind"], []).append(i)
    return kinds


def order_stages(log, now):
    """[stats per stage]: how long orders stayed in each stage; the stage each order is at now is still open."""
    kinds = _by_kind(order_items(log), now)
    order = sorted(kinds, key=lambda k: (k != "order in issued", k))
    return [stats_of(k, kinds[k], now) for k in order]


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


def read_items(reads, mail_root, boxes):
    """[{kind, start, end, agent}]: a letter's time to its first read by the agent whose mailbox holds it."""
    out = []
    for r in reads:
        read_at, box = _stamp(r.get("first_read")), boxes.get(r.get("agent"), r.get("agent"))
        name = r.get("letter") or ""
        if read_at is None or not box or "/" in name:
            continue
        for folder in (os.path.join(mail_root, box), os.path.join(mail_root, box, "handled")):
            sent = _letter_time(os.path.join(folder, name))
            if sent is not None:
                out.append({"kind": "letter to first read", "start": min(sent, read_at), "end": read_at,
                            "agent": r.get("agent")})
                break
    return out


def letter_reads(reads, mail_root, boxes):
    """stats: a letter's Date line to its first read by the agent whose mailbox holds it. boxes: {agent: mailbox}."""
    return stats_of("letter to first read", read_items(reads, mail_root, boxes), 0)


FIELD_RE = re.compile(r"^\*\*(From|In reply to|Asking for):\*\*\s*(.*?)\s*$", re.M)


def _letters(mail_root):
    """(mailbox/name, path, head) of every letter in every mailbox and its handled/."""
    try:
        boxes = sorted(os.listdir(mail_root))
    except OSError:
        return
    for box in boxes:
        if box.startswith((".", "_")):
            continue
        for folder in (os.path.join(mail_root, box), os.path.join(mail_root, box, "handled")):
            try:
                names = sorted(os.listdir(folder))
            except OSError:
                continue
            for n in names:
                if not n.endswith(".md"):
                    continue
                path = os.path.join(folder, n)
                try:
                    with open(path, encoding="utf-8", errors="replace") as h:
                        head = h.read(2048)
                except OSError:
                    continue
                yield "%s/%s" % (box, n), path, head


def reply_items(mail_root, written=None):
    """[{kind, start, end, agent}]: a letter's time to the first letter that answers it (`In reply to:`), agent the one
    who replied; a letter asking for a reply that nothing answers yet is open (end None), agent the one it is to.
    written, a list, gains (time, sender, mailbox) for every letter."""
    letters, replies = {}, {}
    for key, path, head in _letters(mail_root):
        fields = dict(FIELD_RE.findall(head))
        when = _letter_time(path)
        if when is None:
            continue
        letters[key] = (when, fields, key.split("/", 1)[0])
        if written is not None:
            written.append((when, fields.get("From") or None, key.split("/", 1)[0]))
        to = fields.get("In reply to", "").strip("` ")
        if to:
            box, _, name = to.partition("/")
            replies.setdefault(name, []).append((when, fields.get("From") or None))
    out = []
    for key, (when, fields, box) in letters.items():
        answers = sorted(a for a in replies.get(key.split("/", 1)[1], []) if a[0] >= when - 60)
        if answers:
            out.append({"kind": "letter to its reply", "start": when, "end": answers[0][0], "agent": answers[0][1]})
        elif fields.get("Asking for", "").lower().startswith("a reply"):
            out.append({"kind": "letter to its reply", "start": when, "end": None, "agent": box})
    return out


def request_items(numbers, verdicts, fields=None):
    """[{kind, start, end, agent, task}]: a request's first sight to its verdict's When; open with no verdict yet.
    fields: {id: the request's front matter} for who filed it and for which task."""
    out = []
    for r in numbers:
        seen = r.get("seen")
        if not isinstance(seen, (int, float)):
            continue
        f = (fields or {}).get(r.get("id")) or {}
        out.append({"kind": "request to its run", "start": seen, "end": verdicts.get(r.get("id")),
                    "agent": f.get("from") or None, "task": f.get("task") or None})
    return out


def request_runs(numbers, verdicts, now):
    """stats: a request's first sight to its verdict's When; one with no verdict yet is still open."""
    return stats_of("request to its run", request_items(numbers, verdicts), now)


def ruling_items(decisions):
    """[{kind, start, end, agent, goal}]: a provisional decision's `made` to its `answered`; open until answered.
    agent: who answered it, else who is to confirm it; goal: its question's goal."""
    import provisional
    out = []
    for d in decisions.values():
        made = provisional.when(d.get("made"))
        if made is None:
            continue
        goals = d.get("goals") or []
        out.append({"kind": "question to its ruling", "start": made, "end": provisional.when(d.get("answered")),
                    "agent": d.get("answered_by") or d.get("confirm_by") or None,
                    "goal": goals[0] if goals else None})
    return out


def rulings_from(decisions, now):
    """stats: a provisional decision's `made` to its `answered`; one not answered yet is still open."""
    return stats_of("question to its ruling", ruling_items(decisions), now)


def _task_goals(config):
    """{task: goal} from the board's task notes (a carried task is its receiving goal's); {} when they cannot be read."""
    try:
        import board
        import floor
        import vaultnotes
        out = {}
        with vaultnotes.one_look(config.vault_dir):
            carried = floor.carried_now(config)
            for rel, _ in board.note_texts(config.vault_dir, "Tasks"):     # v19.1: from the record, once converted
                f = os.path.basename(rel)
                props = floor.task_props(config, f[:-3])
                goal = vaultnotes.board_id(props["goal"]) if props.get("goal") else None
                out[f[:-3]] = carried.get(f[:-3], goal)
        return out
    except Exception:
        return {}


def hourly(events, by, since=None, digits=None):
    """{by, keys, rows}: events [(time, value, {key: value})] summed by the hour (epoch hours) and the values of by;
    rows [[hour, key index, sum]], keys [[value of each of by]]. Events before since are left out."""
    sums, index = {}, {}
    for t, v, group in events:
        if not isinstance(t, (int, float)) or (since is not None and t < since):
            continue
        key = tuple(group.get(b) for b in by)
        k = index.setdefault(key, len(index))
        h = int(t // HOUR)
        sums[(h, k)] = sums.get((h, k), 0) + v
    rows = [[h, k, round(v, digits) if digits is not None else v] for (h, k), v in sorted(sums.items())]
    return {"by": list(by), "keys": [list(k) for k in sorted(index, key=index.get)], "rows": rows}


def series_of(items, written, log, goals, since):
    """{figure: hourly rows} of the kit's own records: letters written, first reads, replies, orders entering a stage,
    requests seen, runs (verdicts), rulings, tasks done."""
    def done(kind):
        return [i for i in items if i["kind"] == kind and i["end"] is not None]
    ag = lambda i: {"agent": i.get("agent"), "goal": i.get("goal")}  # noqa: E731
    return {
        "letters": hourly([(t, 1, {"sender": who, "mailbox": box}) for t, who, box in written], ("sender", "mailbox"),
                          since),
        "reads": hourly([(i["end"], 1, {"agent": i.get("agent")}) for i in done("letter to first read")], ("agent",),
                        since),
        "replies": hourly([(i["end"], 1, {"agent": i.get("agent")}) for i in done("letter to its reply")], ("agent",),
                          since),
        "orders": hourly([(i["start"], 1, {"stage": i["kind"][len("order in "):], "trade": i.get("agent"),
                                           "goal": i.get("goal")}) for i in items if i["kind"].startswith("order in ")],
                         ("stage", "trade", "goal"), since),
        "requests": hourly([(i["start"], 1, ag(i)) for i in items if i["kind"] == "request to its run"],
                           ("agent", "goal"), since),
        "runs": hourly([(i["end"], 1, ag(i)) for i in done("request to its run")], ("agent", "goal"), since),
        "rulings": hourly([(i["end"], 1, ag(i)) for i in done("question to its ruling")], ("agent", "goal"), since),
        "tasks": hourly([(e.get("t"), 1, {"goal": goals.get(e.get("task"))}) for e in log
                         if e.get("kind") == "task" and e.get("state") == "done"], ("goal",), since),
    }


def groups_of(items, now, key):
    """[stats + {key}] per (kind, key value), each kind's in order of its count; a missing value is None."""
    by = {}
    for i in items:
        by.setdefault((i["kind"], i.get(key)), []).append(i)
    rows = [dict(stats_of(kind, got, now), **{key: value}) for (kind, value), got in by.items()]
    return sorted(rows, key=lambda r: (r["kind"], -r["count"] - r["open"], str(r[key])))


def collect(config, now=None):
    """{spans: [stats], groups: {agent: [...], goal: [...]}, tasks: {task: {span, hours, done}}}, from the records on
    disk. Each group's counts sum to its kind's."""
    import floor
    import runnumbers
    import fleetruns
    now = time.time() if now is None else now
    import board
    now_called = board.names_now(config.vault_dir).now         # v2.0.0 (K2): a line keeps the name its task had when it was written
    log = [dict(e, task=now_called(e["task"])) if e.get("task") else e for e in _read_lines(floor.log_path(config))]
    items = order_items(log)
    tools = config.at_root(config.layout["tools_dir"])
    reads = _read_lines(os.path.join(tools, "watch", "reads.jsonl"))
    items += read_items(reads, config.correspondence, {s: config.mailbox(s) for s in config.agents})
    written = []
    items += reply_items(config.correspondence, written)
    numbers = runnumbers.read(config)
    handled = os.path.join(fleetruns.queue(config), config.layout["handled"])
    verdicts, fields = {}, {}
    for r in numbers:
        when = runnumbers._when(os.path.join(handled, "%s.verdict.md" % r.get("id")))
        if when is not None:
            verdicts[r["id"]] = when
    try:
        for rid, path in fleetruns.request_files(config):
            fields[rid] = fleetruns.header_fields(path)
    except Exception:
        fields = {}
    items += request_items(numbers, verdicts, fields)
    try:
        import provisional
        decisions = provisional.read(config.vault_dir).get("decisions") or {}
    except Exception:
        decisions = {}
    items += ruling_items(decisions)
    goals = _task_goals(config)
    for i in items:
        if i.get("task"):
            i["task"] = now_called(i["task"])
        if "goal" not in i:
            i["goal"] = goals.get(i.get("task"))
    kinds = _by_kind(items, now)
    stages = sorted((k for k in kinds if k.startswith("order in ")), key=lambda k: (k != "order in issued", k))
    order = stages + ["letter to first read", "letter to its reply", "request to its run", "question to its ruling"]
    spans = [stats_of(k, kinds.get(k, []), now) for k in order]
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
    return {"spans": spans, "groups": {"agent": groups_of(items, now, "agent"), "goal": groups_of(items, now, "goal")},
            "tasks": tasks, "tz": config.timezone, "series_days": SERIES_DAYS,
            "hourly": series_of(items, written, log, goals, now - SERIES_DAYS * 86400.0)}
