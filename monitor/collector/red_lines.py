"""red_lines.py -- v21.4 (K3): every red line the Health page shows, from the same document, for a reader with no
browser: the watcher's status file (bin/statusfile.py). The page's own words and order are monitor/static/
health-logic.js's (signals); monitor/tests/test_red_lines.py holds the two to the same text on the same documents, so a
red line added to one is added to the other. What the halt raised (`held`) is not red, as on the page. Standard library
only.
"""
import datetime


def _free(items):
    return [x for x in items or [] if isinstance(x, dict) and not x.get("held")]


def _epoch(iso):
    try:
        return datetime.datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return None


def _hm(iso):
    s = str(iso or "")
    return s[11:16] if len(s) >= 16 else "—"


def _watch(w):
    alarm = w.get("alarm")
    if alarm and not alarm.get("held"):
        yield "alarm: %s" % alarm.get("line"), alarm.get("since")
    if w.get("alarm_cmd"):
        yield "watch: the alarm command failed: %s" % w["alarm_cmd"].get("error"), w["alarm_cmd"].get("at")
    if (w.get("watcher") or {}).get("late"):
        last = w["watcher"].get("last")
        yield "watch: no pass since %s; the watcher may be down" % _hm(last), last
    for s in _free(w.get("silent")):
        yield "%s: not answering since %s (session up)" % (s["agent"], _hm(s.get("since"))), s.get("since")
    for agent in w.get("down") or []:
        yield "%s: session down" % agent, None
    if w.get("ceiling"):
        yield ("watch: today's %s reports are written (the ceiling); what else got stuck is here only"
               % w["ceiling"].get("limit"), w["ceiling"].get("at"))
    for f in w.get("clock_faults") or []:
        s = str(f.get("stamp") or "")
        yield ("watch: %s: a silence stamped %s %s%s, later than now; the machine's clock or the watch log is wrong" % (
            f["agent"], s[:10], s[11:16], " " + s[19:] if len(s) > 19 else ""), f.get("stamp"))


def _meter(doc):
    day = str(doc.get("now") or "")[:10]
    for r in doc.get("not_counted") or []:
        who, at = "%s's %s" % (r["agent"], r["sub"]) if r.get("sub") else r["agent"], r.get("last_usage")
        when = "no usage recorded" if not at else "last usage " + (at[11:16] if at[:10] == day else at.replace("T", " "))
        yield "%s: not counted: %s tool calls in the last hour, no tokens · %s" % (who, r["calls"], when), at


def _stuck(doc):
    now = _epoch(doc.get("now"))
    for s in _free(doc.get("stuck")):
        since, waited = _epoch(s.get("since")) if s.get("since") else None, ""
        if now is not None and since is not None:
            h = int((now - since).total_seconds() // 3600)
            waited = " · waiting %s" % ("%d d" % (h // 24) if h >= 48 else "%d h" % h)
        yield "stuck: %s has not answered %s after %s pokes%s" % (s["agent"], s["letter"], s.get("pokes"), waited), s.get("since")


def _floor(f, now):
    board = f.get("board") or {}
    if board.get("unreadable"):
        yield "the board's record cannot be read: %s; the floor moves nothing" % board["unreadable"], None
    for o in _free(board.get("for_owner")):
        yield ("stuck: %s (%s): factory board free %s" % (o["order"], o.get("agent"), o["order"]) if o.get("why") == "stuck"
               else "%s: %s (%s)" % (o.get("why"), o["order"], o.get("agent"))), None
    for o in _free(f.get("stuck")):
        yield ("stalled: %s (%s) at %s since %s%s" % (
            o["order"], o.get("task"), o.get("stage"), str(o.get("since") or "")[5:10],
            ", waits on %s" % o["waits_on"] if o.get("waits_on") else ""), o.get("since"))
    for t in _free(f.get("idle_free")):
        began = _epoch(now)
        yield ("%s: idle %s h with a free order, %s" % (t["trade"], t["hours"], t.get("free")),
               None if began is None else (began - datetime.timedelta(hours=t["hours"])).isoformat())


def _issues(doc):
    box = doc.get("issues") or {}
    n, w = box.get("count") or 0, box.get("waiting") or 0
    d, wd = (box.get("oldest_days") or 0) if n else 0, (box.get("waiting_oldest_days") or 0) if w else 0
    if not ((n and d >= 5) or (w and wd >= 14)):
        return
    parts = ["%d new" % n] if n else []
    if w:
        parts.append("%d waiting on the kit" % w)
    parts.append("oldest %d d" % max(d, wd))
    now = _epoch(doc.get("now"))
    since = None if now is None else (now.date() - datetime.timedelta(days=max(d, wd))).isoformat()
    yield "issues: %s%s" % (" · ".join(parts),
                            " · the millwright is not running" if box.get("millwright") == "down" else ""), since


def items(doc):
    """[{kind, text, since}] of a Health document, in the page's order: since is when it began, an ISO time (a date for
    the issues mailbox), or None where the document does not say."""
    out = []

    def add(kind, pairs):
        out.extend({"kind": kind, "text": text, "since": since} for text, since in pairs)
    add("failing", (("%s: failing since %s, %s" % (f["source"], (
        "%s %s" % (str(f["since"])[:10], str(f["since"])[11:16]) if len(str(f.get("since") or "")) >= 16 else "—"),
        f.get("error")), f.get("since")) for f in doc.get("failing") or []))
    add("watch", _watch(doc.get("watch") or {}))
    floor = doc.get("floor") or {}
    add("loop", ((f.get("what"), f.get("since")) for f in _free(floor.get("findings")) if f.get("tone") == "red"))
    add("meter", _meter(doc))
    if doc.get("usage_check"):                    # v21.6 (K2)
        add("check", [(doc["usage_check"]["text"], doc["usage_check"].get("since"))])
    if (doc.get("tracker") or {}).get("tone") == "red":        # v2.0.0 (part 5, K1)
        add("tracker", [(doc["tracker"]["text"], doc["tracker"].get("since"))])
    add("permission", ((p["text"], p.get("since")) for p in doc.get("permissions") or [] if p.get("tone") == "red"))
    add("stuck", _stuck(doc))
    add("floor", _floor(floor, doc.get("now")))
    if (doc.get("mcp") or {}).get("tone") == "red":
        add("mcp", [(doc["mcp"]["text"], None)])
    add("issues", _issues(doc))
    return out
