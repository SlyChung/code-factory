"""compactions.py -- v17.9 (K1, K2): every compaction counted, and marked. Standard library only.

hooks/compact_record/record.py, a PostCompact hook in every agent's settings, appends one line per compaction to
<tools_dir>/watch/compactions.jsonl: {t, agent, type, trigger (manual | auto), inbox, running}, the two counts taken
then. This module reads it and marks each compaction:

  idle      the session had been idle IDLE_SECONDS or more (the history's state segments)
  between   between jobs: no letter waiting in its inbox and no request of its running (the hook's counts)
  mid       mid-job: anything else

with the context before and after it where the plugin's readings, kept by the history, have them. A fresh start
(bin/fleetfresh.py, fresh.jsonl) is not a compaction; Health shows the two side by side.
"""
import datetime
import json

IDLE_SECONDS = 50 * 60            # a compaction after this long idle is "idle" (the brief's default, one edit undoes)
TRIGGERS = ("manual", "auto")
MARKS = ("idle", "between", "mid")


def read(path):
    """The record's lines, oldest first; a line that is not a compaction is skipped. [] when there is none."""
    out = []
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            for raw in handle:
                try:
                    e = json.loads(raw)
                except ValueError:
                    continue
                if (isinstance(e, dict) and isinstance(e.get("t"), (int, float)) and isinstance(e.get("agent"), str)
                        and e.get("trigger") in TRIGGERS):
                    out.append(e)
    except OSError:
        pass
    return out


def read_fresh(path):
    """The fresh pass's record, fresh.jsonl: [{t, agent, outcome}]."""
    out = []
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            for raw in handle:
                try:
                    e = json.loads(raw)
                except ValueError:
                    continue
                if isinstance(e, dict) and isinstance(e.get("t"), (int, float)) and isinstance(e.get("agent"), str):
                    out.append(e)
    except OSError:
        pass
    return out


def _count(e, key):
    v = e.get(key)
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else None


def mark(e, state):
    """idle, between or mid for one compaction; state: (state, since) of its session just before it, or None."""
    if state and state[0] in ("idle", "offline") and e["t"] - state[1] >= IDLE_SECONDS:
        return "idle"
    if _count(e, "inbox") == 0 and _count(e, "running") == 0:
        return "between"
    return "mid"


def marked(store, records):
    """Each compaction with its mark, and its context before and after where the history has a reading."""
    out = []
    for e in records:
        state = store.state_at(e["agent"], e["t"] - 1) if store is not None else None
        before, after = store.context_around(e["agent"], e["t"]) if store is not None else (None, None)
        out.append(dict(e, mark=mark(e, state), before=before, after=after))
    return out


def days(store, records, fresh, tz, now, keep=7):
    """Health's list: [{day, agent, idle, between, mid, fresh, mid_at: [{at, before, after}]}] for the last `keep`
    days, newest day first, agents in name order. An agent with fresh starts and no compaction is listed too."""
    lo = now - keep * 86400.0
    rows = {}

    def row(day, agent):
        return rows.setdefault((day, agent), {"day": day, "agent": agent, "idle": 0, "between": 0, "mid": 0,
                                              "fresh": 0, "mid_at": []})
    for e in marked(store, [r for r in records if r["t"] >= lo]):
        when = datetime.datetime.fromtimestamp(e["t"], tz)
        r = row(when.date().isoformat(), e["agent"])
        r[e["mark"]] += 1
        if e["mark"] == "mid":
            r["mid_at"].append({"at": when.strftime("%H:%M"), "before": e["before"], "after": e["after"]})
    for f in fresh:
        if f["t"] >= lo and f.get("outcome") == "restarted":
            row(datetime.datetime.fromtimestamp(f["t"], tz).date().isoformat(), f["agent"])["fresh"] += 1
    return sorted(sorted(rows.values(), key=lambda r: r["agent"]), key=lambda r: r["day"], reverse=True)


def counts(records, fresh, frm=None, to=None):
    """Efficiency's: {agent: {"compactions": n, "fresh": n}} over [frm, to)."""
    lo = frm if frm is not None else float("-inf")
    hi = to if to is not None else float("inf")
    out = {}
    for e in records:
        if lo <= e["t"] < hi:
            out.setdefault(e["agent"], {"compactions": 0, "fresh": 0})["compactions"] += 1
    for f in fresh:
        if lo <= f["t"] < hi and f.get("outcome") == "restarted":
            out.setdefault(f["agent"], {"compactions": 0, "fresh": 0})["fresh"] += 1
    return out


def idle_settings(files):
    """K2: each agent's idle compaction as its settings render it: [{agent, enabled, min_tokens}] (None: not set, so
    Claude Code's own default), unreadable: True for a settings file the collector cannot read."""
    out = []
    for stem in sorted(files):
        row = {"agent": stem, "enabled": None, "min_tokens": None}
        try:
            with open(files[stem], encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            row["unreadable"] = True
            out.append(row)
            continue
        if isinstance(data, dict):
            if isinstance(data.get("idleCompaction"), bool):
                row["enabled"] = data["idleCompaction"]
            value = (data.get("env") or {}).get("CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS") if isinstance(data.get("env"), dict) else None
            if isinstance(value, str) and value.isdigit():
                row["min_tokens"] = int(value)
        out.append(row)
    return out
