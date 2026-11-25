"""runstats.py -- v18.4 (K11, A4): the numbers that say whether fewer trips worked. Read only, counts and times only.

Per ISO week (of the day a request was first seen) and per goal (its batch's goal; `fix` apart): requests filed; how
many ran clean, failed, were denied; how many were refused at filing (the write fence's note, by its own day); the hours
waited, from first seen to the verdict; the owner's sittings (his own verdicts, a new sitting after SITTING_GAP of
none) and requests per sitting; runs by standing approval and by rerun window. Per template (A4): its runs, its
suspensions, and the requests refused by A3, by which boundary. Never a request's name, task, sender or purpose.
"""
import datetime
import json
import os
import re
import zoneinfo

SITTING_GAP = 30 * 60            # seconds without a verdict of the owner's that end a sitting (one edit undoes)
REFUSED = os.path.join("watch", "runs-refused.jsonl")
GOAL_RE = re.compile(r"^(.*)-(open|close)$")


def _lines(path):
    out = []
    try:
        with open(path, encoding="utf-8") as h:
            for line in h:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if isinstance(e, dict):
                    out.append(e)
    except OSError:
        pass
    return out


def _t(stamp):
    try:
        return datetime.datetime.fromisoformat(str(stamp).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def kind_of(verdict):
    """clean, failed or denied, from a verdict's first line; None for one that is neither (withdrawn, not run)."""
    first = (verdict or "").split("\n")[0]
    if re.match(r"ran, exit 0$", first):
        return "clean"
    if first.startswith("denied"):
        return "denied"
    if first.startswith("ran, exit") or first.startswith("not run: its check") or first.startswith("expectation not met"):
        return "failed"                       # v18.5 (K3): exit 0 without its expectation is a failure
    return None


def numbers(config):
    import fleetruns
    import runnumbers
    import standing
    try:
        tz = zoneinfo.ZoneInfo(config.timezone)
    except (zoneinfo.ZoneInfoNotFoundError, ValueError):
        tz = datetime.timezone.utc

    def week(t):
        y, w, _ = datetime.datetime.fromtimestamp(t, tz).isocalendar()
        return "%d-W%02d" % (y, w)

    blank = lambda: {"filed": 0, "clean": 0, "failed": 0, "denied": 0, "refused": 0, "hours_waited": 0.0,  # noqa: E731
                     "standing": 0, "rerun": 0, "sittings": 0, "per_sitting": None, "_owner": []}
    weeks, goals = {}, {}
    hdir = os.path.join(fleetruns.queue(config), config.layout["handled"])
    for e in runnumbers.read(config):
        seen = _t(e.get("seen"))
        if seen is None:
            continue
        batch = e.get("batch") or "fix"
        m = GOAL_RE.match(batch)
        goal = m.group(1) if m else "fix"
        rows = (weeks.setdefault(week(seen), blank()), goals.setdefault(goal, blank()))
        for r in rows:
            r["filed"] += 1
        v = standing.verdict_of(os.path.join(hdir, str(e.get("id")) + ".verdict.md"))
        verdict, by = v.get("verdict", ""), v.get("by", "")
        if not verdict:
            continue
        when = None
        try:
            with open(os.path.join(hdir, str(e.get("id")) + ".verdict.md"), encoding="utf-8") as h:
                got = re.search(r"^\*\*When:\*\*\s*(\S+)", h.read(), re.M)
            when = _t(got.group(1)) if got else None
        except OSError:
            pass
        kind = kind_of(verdict)
        for r in rows:
            if kind:
                r[kind] += 1
            if by.startswith("standing approval"):
                r["standing"] += 1
            elif by.startswith("rerun window"):
                r["rerun"] += 1
            elif by == config.owner_mailbox and when is not None:
                r["_owner"].append(when)
            if when is not None and when >= seen:
                r["hours_waited"] += (when - seen) / 3600.0
    for row in list(weeks.values()) + list(goals.values()):
        times = sorted(row.pop("_owner"))
        row["sittings"] = sum(1 for i, t in enumerate(times) if i == 0 or t - times[i - 1] > SITTING_GAP)
        row["per_sitting"] = round(len(times) / row["sittings"], 1) if row["sittings"] else None
        row["hours_waited"] = round(row["hours_waited"], 1)
    templates = {}
    refused_log = _lines(config.at_root(os.path.join(config.layout["tools_dir"], REFUSED)))
    for e in refused_log:
        if isinstance(e.get("t"), (int, float)):
            weeks.setdefault(week(e["t"]), blank())["refused"] += 1
            weeks[week(e["t"])].pop("_owner", None)
        if e.get("template"):
            t = templates.setdefault(e["template"], {"runs": 0, "suspensions": 0, "refused": {}})
            t["refused"][e.get("boundary") or "other"] = t["refused"].get(e.get("boundary") or "other", 0) + 1
    for e in _lines(standing.ran_log(config)):
        if not e.get("template"):
            continue
        t = templates.setdefault(e["template"], {"runs": 0, "suspensions": 0, "refused": {}})
        t["runs"] += 1
        t["suspensions"] += 1 if e.get("suspended") else 0
    return {"weeks": weeks, "goals": goals, "templates": templates}
