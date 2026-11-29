"""mcpcalls.py -- v18.7 (K1.5, K5): the record of the factory's MCP server's calls. Standard library only.

<tools_dir>/mcp/calls.jsonl, an owner file (the read hook refuses every agent): one line a call, {t, tool}, and for a
file tool {t, tool, root, path}; the server's start and stop, {t, event}. Nothing a call asked for or got back is kept.
The owner decides from a month of it whether the file tools stay (K5). Health reads it: up or down and since when, the
last call, calls today by tool.
"""
import datetime
import json
import os
import time

PATH = os.path.join("mcp", "calls.jsonl")          # under <tools_dir>


def path_of(config):
    return os.path.join(config.at_root(config.layout["tools_dir"]), PATH)


def _append(path, entry):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as h:
        h.write(json.dumps(entry, sort_keys=True) + "\n")


def record(path, tool, root=None, rel=None, now=None):
    """One call: the tool and the time; a file tool's root and path besides."""
    entry = {"t": round(time.time() if now is None else now, 3), "tool": tool}
    if root is not None:
        entry.update(root=root, path=rel or "")
    _append(path, entry)


def event(path, kind, now=None):
    """The server started or stopped."""
    _append(path, {"t": round(time.time() if now is None else now, 3), "event": kind})


def read(path):
    """The record's lines, in order; a line that is not one is passed over."""
    out = []
    try:
        with open(path, encoding="utf-8") as h:
            for line in h:
                try:
                    got = json.loads(line)
                except ValueError:
                    continue
                if isinstance(got, dict) and isinstance(got.get("t"), (int, float)):
                    out.append(got)
    except OSError:
        pass
    return out


def _when(t, tz, now):
    d = datetime.datetime.fromtimestamp(t, tz)
    today = datetime.datetime.fromtimestamp(now, tz).date()
    return d.strftime("%H:%M") if d.date() == today else d.strftime("%Y-%m-%d %H:%M")


def health_at(path, now, tz, up=None):
    """Health's line: {tone, text}, or None when the server has no record. Up (no tone) or down (amber) and since when,
    the last call, today's calls by tool. Counts and times only. up: whether the server answers now (the review of
    #40: `factory down` kills its session, which writes no stop); None reads it from the record's last event."""
    lines = read(path)
    if not lines:
        return None
    events = [l for l in lines if l.get("event") in ("start", "stop")]
    calls = [l for l in lines if isinstance(l.get("tool"), str)]
    recorded = bool(events) and events[-1]["event"] == "start"
    up = recorded if up is None else bool(up)
    parts = []
    if up and recorded:
        parts.append("up since %s" % _when(events[-1]["t"], tz, now))
    elif up:
        parts.append("up")
    elif events and not recorded:
        parts.append("down since %s" % _when(events[-1]["t"], tz, now))
    elif events or calls:
        parts.append("down (last seen %s)" % _when(max([e["t"] for e in events] + [c["t"] for c in calls]), tz, now))
    if calls:
        parts.append("last call %s" % _when(calls[-1]["t"], tz, now))
    today = datetime.datetime.fromtimestamp(now, tz).date()
    counts = {}
    for c in calls:
        if datetime.datetime.fromtimestamp(c["t"], tz).date() == today:
            counts[c["tool"]] = counts.get(c["tool"], 0) + 1
    if counts:
        parts.append("today %d call%s: %s" % (sum(counts.values()), "" if sum(counts.values()) == 1 else "s",
                                             ", ".join("%s %d" % kv for kv in sorted(counts.items(),
                                                                                     key=lambda kv: (-kv[1], kv[0])))))
    return {"tone": "" if up else "amber", "text": "the MCP server: " + " · ".join(parts)}
