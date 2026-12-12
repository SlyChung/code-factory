"""runnotice.py -- v18.4 (K10): a notice when the run-request queue needs the owner.

runs.notice_cmd, a command the owner sets in factory.toml (a list, run without a shell, at most 20 seconds), is run once
when the number of requests waiting reaches runs.notice_waiting, and once for each request that has waited longer than
runs.notice_hours (a waiting request holds its task). Once per crossing, never per pass: the waiting count must fall
below the threshold before it is told again, and a request is told of once. What the command is given is one line of
counts, never a request's name, task, sender or purpose. v18.5 (K4): once for each session newly waiting at a permission
prompt, with the count of those waiting and of today's refusals, never an agent's name. Unset, nothing is run and nothing is recorded; the Board shows
the same crossing on a badge either way (monitor/collector/board_source.py).

The record is <tools_dir>/watch/notice.json, the owner's, where no agent writes.
"""
import halt
import json
import os

NOTICE = os.path.join("watch", "notice.json")


def record_path(config):
    return config.at_root(os.path.join(config.layout["tools_dir"], NOTICE))


def waiting(config, now):
    """-> (the requests waiting, those of them waiting longer than runs.notice_hours, as ids). The console's reading:
    a request it cannot parse is not counted (it is denied with its fix), one being run is not waiting."""
    import fleetruns
    out, long = [], []
    for e in fleetruns.entries(config):
        if e["running"] or e["problem"] is not None:
            continue
        out.append(e["id"])
        try:
            if halt.elapsed(config, os.lstat(e["path"]).st_mtime, now) > config.runs["notice_hours"] * 3600:
                long.append(e["id"])
        except OSError:
            continue
    return out, long


def due(config, now):
    """-> {waiting, over, hours, threshold, due} for the Board's badge: due when the waiting reach the threshold or any
    request has waited past the hours."""
    w, long = waiting(config, now)
    return {"waiting": len(w), "over": len(long), "hours": config.runs["notice_hours"],
            "threshold": config.runs["notice_waiting"], "due": len(w) >= config.runs["notice_waiting"] or bool(long)}


def notice_pass(config, now, run=None):
    """The watcher's: run the owner's notice at each crossing. -> [("notice", outcome)]."""
    cmd = config.runs.get("notice_cmd")
    if not cmd:
        return []
    if run is None:
        import fleetwatch
        run = fleetwatch.run_alarm_cmd
    path = record_path(config)
    try:
        with open(path, encoding="utf-8") as handle:
            record = json.load(handle)
        if not isinstance(record, dict):
            raise ValueError
    except (OSError, ValueError):
        record = {}
    told_waiting = bool(record.get("waiting"))
    told_long = set(record.get("long") or [])
    w, long = waiting(config, now)
    out, lines = [], []
    hours = config.runs["notice_hours"]
    if len(w) >= config.runs["notice_waiting"]:
        if not told_waiting:
            lines.append("run requests: %d waiting" % len(w))
        told_waiting = True
    else:
        told_waiting = False
    new = [i for i in long if i not in told_long]
    if new:
        lines.append("run requests: %d waiting over %s h, %d waiting in all" % (len(new), ("%g" % hours), len(w)))
    told_long = (told_long | set(new)) & set(w)
    import permstops                          # v18.5 (K4): a session newly waiting at a permission prompt, once a prompt
    perms = permstops.counts(config, now)
    told_prompts = set(record.get("prompts") or [])
    prompts = {"%s@%s" % (a, t) for a, t in perms["prompts"].items()}
    if prompts - told_prompts:
        lines.append(permstops.notice_line(perms))
    told_prompts = prompts
    for line in lines:
        failed = run(list(cmd), line)
        out.append(("notice", line + ("" if not failed else "; the command: %s" % failed)))
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump({"waiting": told_waiting, "long": sorted(told_long), "prompts": sorted(told_prompts)}, handle)
    os.replace(tmp, path)
    return out
