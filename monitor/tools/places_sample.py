#!/usr/bin/env python3
"""v21.7: the Places screen's sample document, from bin/placelog.py itself over an invented factory: the board of the
layout the owner agreed. Six trades and eight extra places at 14:10; one order in work, one lent to the inspector, four
that could be filled, one behind the first; a day of lines behind it, and a fortnight before that. SYNTHETIC: every name,
number and time is invented.

    python3 tools/places_sample.py --write     writes samples/fleet-monitor-places/sample-places.json

The dev server (tools/serve_sample.py) serves it at /api/places, and the page's tests read it.
"""
import datetime
import json
import os
import shutil
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
for _p in (os.path.join(KIT, "bin"), os.path.join(KIT, "hooks")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
PATH = os.path.join(os.path.dirname(HERE), "samples", "fleet-monitor-places", "sample-places.json")
TZ = datetime.timezone(datetime.timedelta(hours=-5))
NOW = datetime.datetime(2026, 12, 22, 14, 10, 32, tzinfo=TZ).timestamp()
MIN, HOUR = 60.0, 3600.0
TRADES = ("weavers", "dyers", "spinners", "fullers", "carders", "finishers")
REPOS = {41: "shuttle_lib", 42: "warp_lib", 43: "reed_lib", 44: "heddle_lib", 45: "beam_lib", 46: "treadle_lib",
         47: "shuttle_lib"}
# working, lent, could be filled, free: an hour each, from 15:00 the day before
DAY = [(3, 1, 0, 2), (3, 0, 0, 3), (2, 1, 0, 3)] * 5 + [(2, 1, 0, 3), (1, 0, 0, 5)] + [(0, 0, 0, 6)] * 3 + [
    (2, 1, 0, 3), (2, 1, 1, 5), (1, 1, 4, 8), (1, 1, 4, 8)]


def config(root):
    return types.SimpleNamespace(
        root=root, vault_dir=root, timezone="EST5EDT", layout={"tools_dir": "tools"},
        board={"extra_places_max": 8, "inspector_rulings": 4}, agents=dict(
            {t: {"type": "trade"} for t in TRADES}, inspector={"type": "inspector"}),
        gate={"meter_file": "tools/usage/meter.json", "threshold": 87, "owner_reserve": 0},
        at_root=lambda p: os.path.join(root, p))


def record():
    import board
    rec = board.Record()

    def order(n, status, since, **more):
        rec.tasks["p1-t18%02d-builders" % n] = {"id": "p1-t18%02d-builders" % n, "front": {"component": REPOS[n], "rank": str(n)}}
        rec.orders["wo%d" % n] = dict({"id": "wo%d" % n, "task": "p1-t18%02d-builders" % n, "agent": "weavers", "kind": "one",
                                         "status": status, "since": since, "after": [], "links": [], "covers": []}, **more)
    order(41, "picked", NOW - 10 * MIN)
    order(42, "reported", NOW - 12 * MIN, report={"at": NOW - 12 * MIN})
    for n, ready in ((43, 77), (44, 77), (45, 76), (46, 74), (47, 60)):
        order(n, "open", NOW - ready * MIN)
    return rec


def lines():
    """A fortnight of capacity lines, ten minutes apart, the last day's the layout's; the oldest two days are before the
    record: not measured."""
    out, start = [], datetime.datetime(2026, 12, 21, 15, tzinfo=TZ).timestamp()
    for n in range(-11 * 144, 24 * 6):
        t = start + n * 600
        if t > NOW:
            break
        w, l, c, f = DAY[n // 6] if n >= 0 else DAY[(n // 6) % 16]
        hold = start + 15.65 * HOUR <= t < start + 20.45 * HOUR
        out.append({"t": t, "places": {"working": w, "lent": l, "could": c, "free": f, "own": 6, "extra": w + l + c + f - 6},
                    "held": {"weavers": {"working": w, "lent": l}}, "ruling": l, "holding": hold,
                    "max": 8 if t >= start + 21.8 * HOUR else 3, "target": 8 if t >= start + 21.8 * HOUR else 0})
    return out


def happenings():
    out = []
    for n, wait in enumerate((9, 11, 13, 15, 22, 34)):
        t = NOW - (20 - 2 * n) * HOUR
        for event, at in (("told", t), ("picked", t + wait * MIN)):
            out.append({"t": at, "event": event, "order": "wo%d" % (20 + n), "agent": "weavers", "repo": "loom_lib"})
    return out


def document():
    import placelog
    import places
    root = tempfile.mkdtemp(prefix="places-sample-")
    try:
        conf = config(root)
        rec = record()
        folder = os.path.dirname(places.capacity_path(conf))
        os.makedirs(os.path.join(root, "tools", "fleet"))
        os.makedirs(folder)
        week = {"used_percentage": 1.0, "resets_at": NOW + 6 * 86400, "observed_at": NOW - 60}
        os.makedirs(os.path.join(root, "tools", "usage"))
        with open(conf.at_root(conf.gate["meter_file"]), "w") as h:
            json.dump(dict(week, limits={"seven_day": week}), h)
        ready = {"weavers": ["wo%d" % n for n in (43, 44, 45, 46)]}
        land = {"landing": 1.0, "ceiling": 87, "used": 1.0, "line": 14.0, "holding": False}
        with open(places.state_path(conf), "w") as h:
            json.dump({"places": 8, "target": 8, "max": 8, "t": NOW - 20, "landing": land,
                       "fillable": {"n": 4, "orders": ready, "last": NOW - 20, "seconds": 34 * MIN}}, h)
        held = {"wo41": {"agent": "weavers", "repo": REPOS[41], "place": "own", "picked": NOW - 10 * MIN},
                "wo42": {"agent": "weavers", "repo": REPOS[42], "place": "extra", "picked": NOW - 70 * MIN,
                           "reported": NOW - 12 * MIN, "ruling": NOW - 6 * MIN}}
        with open(placelog.state_path(conf), "w") as h:
            json.dump({"t": NOW - 20, "since": NOW - 12 * 86400, "held": held, "ready": ready,
                       "could": {i: 34 * MIN for i in ready["weavers"]}}, h)
        for path, rows in ((places.capacity_path(conf), lines()), (placelog.events_path(conf), happenings()),
                           (places.record_path(conf), [{"t": NOW - (48 - 2 * n) * MIN, "was": n, "places": n + 1}
                                                       for n in range(8)])):
            with open(path, "w") as h:
                h.writelines(json.dumps(r) + "\n" for r in rows)
        doc = placelog.view(conf, rec, NOW)
        doc.update(now_iso=placelog.iso(NOW, TZ), ranges=placelog.history(conf, NOW, TZ),
                   offsets=placelog.offsets(NOW - 400 * 86400, NOW, TZ))
        return doc
    finally:
        shutil.rmtree(root)


def text():
    return json.dumps(document(), indent=1, ensure_ascii=False, sort_keys=True) + "\n"


if __name__ == "__main__":
    if sys.argv[1:] != ["--write"]:
        sys.exit(__doc__)
    with open(PATH, "w", encoding="utf-8") as out:
        out.write(text())
    print("wrote %s" % PATH)
