"""The base measures and the ledger, for a design session to try a new measure before it is built (v15, K8).

  GET /api/ledger?from=YYYY-MM-DD&to=YYYY-MM-DD    the ledger's rows, unweighted, by minute
  GET /api/base?from=YYYY-MM-DD&to=YYYY-MM-DD      base_days, one row per day per measure

and a daily CSV of both, <tools_dir>/monitor/export/ledger-<day>.csv and base-<day>.csv, inside the factory folder,
where a design session reads them through the mailroom's file tools. Counts and names only, as the tables hold.
"""
import csv
import datetime
import os
from urllib.parse import parse_qs

import history_store

BASE_COLS = ("day", "measure", "n", "backfilled")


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
    hi = None if to is None else datetime.datetime(to.year, to.month, to.day, tzinfo=tz).timestamp() + 86400
    return lo, hi


def ledger_doc(store, query, tz):
    try:
        frm, to = _range(query, tz)
    except ValueError:
        return 400, {"error": "from and to are YYYY-MM-DD"}
    lo, hi = _bounds(frm, to, tz)
    return 200, {"columns": list(history_store.HistoryStore.LEDGER_COLS), "rows": store.ledger_rows(lo, hi)}


def write_csv(store, out_dir, day, tz):
    """The day's two CSV files (rewritten whole: a later pass that day replaces them)."""
    os.makedirs(out_dir, exist_ok=True)
    d = datetime.date.fromisoformat(day)
    lo, hi = _bounds(d, d, tz)
    cols = history_store.HistoryStore.LEDGER_COLS
    for name, header, rows in (("ledger", cols, [[r[c] for c in cols] for r in store.ledger_rows(lo, hi)]),
                               ("base", BASE_COLS, [[a, b, _num(c), int(bool(e))] for a, b, c, e in store.base_rows(day, day)])):
        path = os.path.join(out_dir, "%s-%s.csv" % (name, day))
        with open(path + ".tmp", "w", newline="", encoding="utf-8") as h:
            w = csv.writer(h)
            w.writerow(header)
            w.writerows(rows)
        os.replace(path + ".tmp", path)
