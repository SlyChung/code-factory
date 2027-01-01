"""The base measures and the ledger, for a design session to try a new measure before it is built (v15, K8).

  GET /api/ledger?from=YYYY-MM-DD&to=YYYY-MM-DD    the ledger's rows, unweighted, by minute
  GET /api/base?from=YYYY-MM-DD&to=YYYY-MM-DD      base_days, one row per day per measure

and a daily CSV of both, <tools_dir>/monitor/export/ledger-<day>.csv and base-<day>.csv, inside the factory folder
(v17.9: wakeups-<day>.csv; v19.2, A5: orders-<day>.csv, each order's cost that day and what no order took),
where a design session reads them through the MCP server's file tools. Counts and names only, as the tables hold.

v19.2 (A8): the ledger's rows the ledger fault wrote, once `factory ledger repair --apply` has marked them, stay in
/api/ledger and ledger-<day>.csv with `marked` 1, and are left out of every figure (base, wakeups, orders); a day that
holds one says `incomplete` 1 on each of its base-<day>.csv rows.
"""
import csv
import datetime
import os
from urllib.parse import parse_qs

import history_store

BASE_COLS = ("day", "measure", "n", "backfilled", "incomplete")


def _range(query, tz):
    q = parse_qs(query or "")
    out = []
    for k in ("from", "to"):
        v = q.get(k, [None])[0]
        out.append(None if v is None else datetime.date.fromisoformat(v))
    return out


def _num(n):
    return int(n) if isinstance(n, float) and n.is_integer() else n


def base_doc(store, query):
    try:
        frm, to = _range(query, None)
    except ValueError:
        return 400, {"error": "from and to are YYYY-MM-DD"}
    rows = store.base_rows(None if frm is None else frm.isoformat(), None if to is None else to.isoformat())
    return 200, {"rows": [{"day": d, "measure": m, "n": _num(n), "backfilled": bool(b)} for d, m, n, b in rows]}


def _bounds(frm, to, tz):
    lo = None if frm is None else datetime.datetime(frm.year, frm.month, frm.day, tzinfo=tz).timestamp()
    if to is None:
        return lo, None
    try:                                          # v21.7: to the next midnight; a clock change's day is 23 or 25 hours
        end = to + datetime.timedelta(days=1)
        return lo, datetime.datetime(end.year, end.month, end.day, tzinfo=tz).timestamp()
    except OverflowError:                         # the calendar's last day
        return lo, datetime.datetime(to.year, to.month, to.day, tzinfo=tz).timestamp() + 86400


def ledger_doc(store, query, tz):
    try:
        frm, to = _range(query, tz)
    except ValueError:
        return 400, {"error": "from and to are YYYY-MM-DD"}
    lo, hi = _bounds(frm, to, tz)
    return 200, {"columns": list(history_store.HistoryStore.LEDGER_COLS), "rows": store.ledger_rows(lo, hi, marked=True)}


WAKE_COLS = ("day", "agent", "wakeups", "nothing", "nothing_weighted", "day_weighted", "share")


def wake_rows(store, ledger, day, lo, hi, tz):
    """v17.9 (K3): the day's wake-ups per agent: how many, how many did nothing, what those cost (weighted tokens), the
    agent's day, and the share. An agent with calls in an hour that recorded no tokens (v17.8: undercounted) has its
    counts and no cost."""
    if not hasattr(store, "wakeups"):
        return []
    import efficiency
    blind = efficiency.tokenless(ledger)
    under = {r["agent"] for r in ledger if id(r) in blind}
    spent = {}
    for r in ledger:
        spent[r["agent"]] = spent.get(r["agent"], 0) + (r.get("w") or 0)
    out = []
    for w in store.wakeups(tz, lo, hi):
        if w["agent"] in under:
            out.append([day, w["agent"], w["wakeups"], w["nothing"], "", "", ""])
            continue
        total = spent.get(w["agent"], 0)
        out.append([day, w["agent"], w["wakeups"], w["nothing"], w["nothing_w"], total,
                    round(w["nothing_w"] / total, 4) if total else ""])
    return out


ORDER_COLS = ("day", "order", "agent", "type", "model", "sessions", "start_sizes", "picked", "ended", "how",
              "sessions_on_record", "calls", "input", "output", "cache_read", "cache_write", "subagents", "effort")


def order_rows(store, lo, hi, tz):
    """v19.2 (A5): the day's main-session tokens by order, and one no-order row per agent (order empty): together,
    the day's ledger for its main sessions. Sessions and start sizes space-separated, times ISO, how as recorded.
    v19.4 (K6): the order's subagent runs, space-separated, each name:model:tokens:start size (their tokens are theirs,
    not in the row's). v19.6 (K3): the effort, last, beside the columns a reader of v19.5's export knows."""
    if not hasattr(store, "order_day_rows"):
        return []

    def when(t):
        return "" if t is None else datetime.datetime.fromtimestamp(t, tz).isoformat(timespec="seconds")

    out = []
    for r in store.order_day_rows(tz, lo, hi):
        out.append([r["day"], r["order"], r["agent"], r["type"] or "", r["model"], " ".join(r["sessions"]),
                    " ".join("" if x is None else str(x) for x in r["start_sizes"]), when(r["picked"]), when(r["ended"]),
                    r["how"] or "", "" if r["sessions_on_record"] is None else int(r["sessions_on_record"]),
                    r["calls"], r["input"], r["output"], r["cache_read"], r["cache_write"],
                    " ".join("%s:%s:%s:%s" % (s["name"], s["model"], s["tokens"], "" if s["start_size"] is None
                                              else s["start_size"]) for s in r.get("subagents") or ()),
                    r.get("effort") or ""])                     # v19.6 (K3): the level its last session began at
    return out


CAPACITY_COLS = ("t", "allowed", "in_use", "working", "idle_with_work", "idle_without", "waiting", "agents_working",
                 "agents_idle_with_work",
                 # v21.2 (K3): rooms by class, the reports queued, the longest wait, the ready orders by
                 # kind and those carrying idle-agent points; empty on a line written before v21.2 (not measured)
                 "rooms_working", "rooms_verdict", "rooms_can_pick", "rooms_behind", "rooms_question",
                 "rooms_no_work", "queued", "longest_wait_minutes", "ready_finishes", "ready_continues",
                 "ready_single", "ready_starts", "ready_idle",
                 "fillable", "fillable_minutes",     # v21.5 (K3): places a room could fill, and how long; empty before
                 # v2.0.0 (part 4): the places by state (bin/placelog.py), who stands in line, the most there may be, the target and the
                 # reading they came from; a line from before counted orders, and its places are empty here
                 "places_own", "places_borrowed", "places_kept", "places_free", "in_line", "most", "target", "week_used", "week_landing", "pace_hold")
ROOM_CLASSES = ("working", "verdict", "can pick", "behind", "question", "no work")     # bin/places.py's, in order
READY_KINDS = ("finishes", "continues", "single", "starts")


def measured(r):
    """v21.2 (K3): a capacity line's new figures, in CAPACITY_COLS' order; each "" on a line without them."""
    rooms = r.get("rooms") if isinstance(r.get("rooms"), dict) else None
    ready = r.get("ready") if isinstance(r.get("ready"), dict) else None
    out = [("" if rooms is None else sum(1 for c in rooms.values() if c == k)) for k in ROOM_CLASSES]
    out += [r.get(k, "") if r.get(k) is not None else "" for k in ("queued", "longest_wait")]
    out += [("" if ready is None else ready.get(k, 0)) for k in READY_KINDS]
    out += [r.get(k, "") if r.get(k) is not None else "" for k in ("ready_idle", "fillable", "fillable_minutes")]
    places = r.get("places") if isinstance(r.get("places"), dict) and "borrowed" in r["places"] else {}
    out += ["" if places.get(k) is None else places[k] for k in ("own", "borrowed", "kept", "free")]
    out += ["" if r.get(k) is None else r[k] for k in ("in_line", "max", "target", "week_used", "week_landing")]
    out += ["" if r.get("holding") is None else int(r["holding"])]
    return out


RECORD_DAYS = 366             # v21.7: the most days one request of the places' record serves: a row an hour of each


def places_doc(config, query, tz):
    """v21.7: GET /api/places-record?from=YYYY-MM-DD&to=YYYY-MM-DD: each subagent's start and end, each refusal, and the
    place-hours by the hour, the factory's, each room's and the inspector's; the last fortnight with no `from`."""
    import placelog
    import places
    try:
        frm, to = _range(query, tz)
        to = to or datetime.datetime.now(tz).date()
        frm = frm or to - datetime.timedelta(days=13)
        lo, hi = _bounds(frm, to, tz)
    except (ValueError, OverflowError, OSError):
        return 400, {"error": "from and to are YYYY-MM-DD"}
    if not 0 <= (to - frm).days < RECORD_DAYS:
        return 400, {"error": "from comes before to, and at most %d days at once" % RECORD_DAYS}
    lines = places.read_lines(places.capacity_path(config), lo - placelog.LINES_BACK)
    events = placelog.read_events(config, lo - placelog.LINES_BACK)
    return 200, {"events": {"columns": list(placelog.EVENT_COLS),
                            "rows": placelog.event_rows(placelog.count_events(config, lo - 86400), lo, hi, tz)},
                 "hours": {"columns": list(placelog.HOUR_COLS), "rows": placelog.hour_rows(lines + placelog.stops(events), lo, hi, tz)}}


def place_files(capacity, lo, hi, tz):
    """v21.7: the day's two files of the places' record, from the capacity record and the count's log beside it."""
    try:
        import placelog
        import places
    except ImportError:                          # no kit beside the collector: the files it had before
        return ()
    beside = os.path.dirname(capacity)
    events = placelog.clean(places.read_lines(os.path.join(beside, "place-events.jsonl"), lo - placelog.LINES_BACK))
    count = placelog.count_rows(places.read_lines(os.path.join(beside, "subagents.jsonl"), lo - 86400))
    lines = places.read_lines(capacity, lo - placelog.LINES_BACK)
    return (("place-events", placelog.EVENT_COLS, placelog.event_rows(count, lo, hi, tz)),
            ("place-hours", placelog.HOUR_COLS, placelog.hour_rows(lines + placelog.stops(events), lo, hi, tz)))


def capacity_rows(path, lo, hi, tz):
    """v21 (K5): the capacity record's lines of the day (<tools_dir>/floor/capacity.jsonl, the watcher's): places
    allowed and in use, how many agents had an order in work, were idle with work on their list or idle with none, the
    reports waiting; the agents named, space-separated. A day with places allowed and none used says so."""
    import json
    out = []
    try:
        with open(path, encoding="utf-8") as h:
            for raw in h:
                try:
                    r = json.loads(raw)
                except ValueError:
                    continue
                if not isinstance(r, dict) or not lo <= (r.get("t") or 0) < hi:
                    continue
                out.append([datetime.datetime.fromtimestamp(r["t"], tz).isoformat(timespec="seconds"),
                            r.get("allowed", 0), r.get("in_use", ""), len(r.get("working") or []),
                            len(r.get("idle_with_work") or []), len(r.get("idle_without") or []), r.get("waiting", 0),
                            " ".join(r.get("working") or []), " ".join(r.get("idle_with_work") or [])] + measured(r))
    except OSError:
        pass
    return out


def write_csv(store, out_dir, day, tz, capacity=None, floor=False):
    """The day's CSV files (rewritten whole: a later pass that day replaces them); v17.9 (K3): wakeups; v19.2 (A5):
    orders; v21 (K5): capacity, from the capacity record at `capacity` when given; v21.7: with it, place-events and
    place-hours; floor: those three alone, from the floor's records, which are never trimmed (the store's rows are)."""
    os.makedirs(out_dir, exist_ok=True)
    d = datetime.date.fromisoformat(day)
    lo, hi = _bounds(d, d, tz)
    files = () if floor else store_files(store, day, lo, hi, tz)
    if capacity:
        files += (("capacity", CAPACITY_COLS, capacity_rows(capacity, lo, hi, tz)),) + place_files(capacity, lo, hi, tz)
    if floor and any(name != "place-hours" and rows_of(os.path.join(out_dir, "%s-%s.csv" % (name, day))) > len(rows)
                     for name, _, rows in files):
        return                                    # a finished day only gains lines: its record was moved aside since
    for name, header, rows in files:
        path = os.path.join(out_dir, "%s-%s.csv" % (name, day))
        with open(path + ".tmp", "w", newline="", encoding="utf-8") as h:
            w = csv.writer(h)
            w.writerow(header)
            w.writerows(rows)
        os.replace(path + ".tmp", path)


def rows_of(path):
    """The rows of a file written before, its header left out; -1 with none."""
    try:
        with open(path, newline="", encoding="utf-8") as h:
            return sum(1 for _ in csv.reader(h)) - 1
    except (OSError, ValueError, csv.Error):
        return -1


def store_files(store, day, lo, hi, tz):
    """The day's files from the history store: ((name, header, rows), ...)."""
    cols = history_store.HistoryStore.LEDGER_COLS
    every = store.ledger_rows(lo, hi, marked=True)
    ledger = [r for r in every if not r.get("marked")]
    gap = int(any(r.get("marked") for r in every))
    return (("ledger", cols, [[r.get(c, 0) for c in cols] for r in every]),
            ("base", BASE_COLS, [[a, b, _num(c), int(bool(e)), gap] for a, b, c, e in store.base_rows(day, day)]),
            ("wakeups", WAKE_COLS, wake_rows(store, ledger, day, lo, hi, tz)),
            ("orders", ORDER_COLS, order_rows(store, lo, hi, tz)))
