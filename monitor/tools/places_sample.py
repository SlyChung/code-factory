#!/usr/bin/env python3
"""v21.7: the Places screen's sample document, from bin/placelog.py itself over an invented factory. Six rooms and the inspection at
14:10, ten places: four subagents of the weavers' on two orders, one of them a helper its parent waits for, the dyers' one, the
inspector's two, and one order in line. A day of lines behind it, and a fortnight before that. SYNTHETIC: every name, number and
time is invented.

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
ROOMS = ("weavers", "dyers", "spinners", "fullers", "carders", "finishers")
REPOS = {41: "shuttle_lib", 42: "warp_lib", 43: "reed_lib", 44: "heddle_lib", 45: "beam_lib", 46: "treadle_lib",
         47: "shuttle_lib"}
# own, borrowed, kept, free: an hour each, from 15:00 the day before
DAY = [(4, 2, 0, 2), (3, 0, 0, 5), (4, 1, 0, 3)] * 5 + [(2, 1, 0, 5), (1, 0, 0, 7)] + [(0, 0, 0, 8)] * 3 + [
    (3, 1, 0, 4), (4, 1, 1, 3), (5, 3, 1, 1), (4, 2, 1, 3)]


def config(root):
    import factory_config
    conf = types.SimpleNamespace(
        root=root, vault_dir=root, timezone="EST5EDT", layout={"tools_dir": "tools"},
        board={}, places=dict(factory_config.DEFAULTS["places"], most=12), agents=dict(
            {t: {"type": "room"} for t in ROOMS}, inspector={"type": "inspector"}),
        gate={"meter_file": "tools/usage/meter.json", "threshold": 87, "owner_reserve": 0},
        at_root=lambda p: os.path.join(root, p))
    conf.baseline = lambda stem: factory_config.Config.baseline(conf, stem)
    return conf


def record():
    import board
    rec = board.Record()

    def order(n, status, since, agent="weavers", **more):
        rec.tasks["p1-t18%02d-builders" % n] = {"id": "p1-t18%02d-builders" % n, "front": {"component": REPOS[n], "rank": str(n)}}
        rec.orders["wo%d" % n] = dict({"id": "wo%d" % n, "task": "p1-t18%02d-builders" % n, "agent": agent, "kind": "one",
                                         "status": status, "since": since, "after": [], "links": [], "covers": []}, **more)
    order(41, "picked", NOW - 40 * MIN)
    order(42, "reported", NOW - 12 * MIN, report={"at": NOW - 12 * MIN})
    order(43, "picked", NOW - 25 * MIN)
    order(44, "picked", NOW - 9 * MIN, "dyers")
    order(45, "picked", NOW - 3 * MIN, "spinners")
    order(46, "open", NOW - 74 * MIN, "dyers")
    return rec


def count():
    """What the hook has: who runs, who waits, and the log of the day."""
    def run(n, stem, order, kind, ago, parent=None):
        return {"id": "s%d" % n, "stem": stem, "agent": "a%d" % n, "parent": parent, "order": "wo%d" % order, "type": kind, "since": NOW - ago * MIN}
    running = [run(1, "weavers", 41, "builder", 22), run(2, "weavers", 41, "scout", 4, "a1"), run(3, "weavers", 43, "builder", 14),
               run(4, "weavers", 43, "reviewer", 2), run(5, "dyers", 44, "builder", 8), run(6, "inspector", 42, "order-inspector", 6),
               run(7, "inspector", 42, "code-checker", 3)]
    waiting = [{"stem": "dyers", "order": "wo44", "since": NOW - 5 * MIN, "told": None, "tier": 0, "score": -5}]
    log = []
    for n in range(12):
        t = NOW - (20 - n) * HOUR
        log.append({"t": t, "event": "started", "id": "d%d" % n, "agent": "b%d" % n, "stem": "weavers", "order": "wo41"})
        log.append({"t": t + 30 * MIN, "event": "ended", "id": "d%d" % n, "agent": "b%d" % n, "stem": "weavers", "order": "wo41"})
    for n in range(3):
        log.append({"t": NOW - (3 - n) * HOUR, "event": "refused", "stem": "dyers", "order": "wo44", "type": "builder", "why": "no place"})
    return {"running": running, "waiting": waiting, "ended": []}, sorted(log, key=lambda e: e["t"])


def lines():
    """A fortnight of capacity lines, ten minutes apart, the last day's the layout's; the oldest two days are before the
    record: not measured."""
    out, start = [], datetime.datetime(2026, 12, 21, 15, tzinfo=TZ).timestamp()
    for n in range(-11 * 144, 24 * 6):
        t = start + n * 600
        if t > NOW:
            break
        w, b, k, f = DAY[n // 6] if n >= 0 else DAY[(n // 6) % 16]
        hold = start + 15.65 * HOUR <= t < start + 20.45 * HOUR
        raised = t >= start + 21.8 * HOUR
        out.append({"t": t, "places": {"own": w, "borrowed": b, "kept": k, "free": f}, "held": {"weavers": {"own": w, "borrowed": b}},
                    "holding": hold, "max": 12 if raised else 8, "target": 10 if raised else 8})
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
        land = {"landing": 67.0, "ceiling": 87, "used": 1.0, "line": 14.0, "holding": False}
        state, log = count()
        with open(places.state_path(conf), "w") as h:
            json.dump({"places": 10, "own": {}, "target": 10, "max": 12, "t": NOW - 20, "landing": land, "settings": conf.places,
                       "cost": {"cost": 0.058, "t": NOW - 20}, "takes": 1.4, "moved": NOW - 40 * MIN,
                       "why": "the week has 0.60 points an hour left to use, and a place costs 0.058"}, h)
        with open(placelog.state_path(conf), "w") as h:
            json.dump({"t": NOW - 20, "since": NOW - 12 * 86400}, h)
        with open(placelog.seats.count.state_path(conf), "w") as h:
            json.dump(state, h)
        for path, rows in ((places.capacity_path(conf), lines()), (placelog.seats.count.log_path(conf), log),
                           (places.record_path(conf), [{"t": NOW - (48 - 2 * n) * MIN, "was": 8 + n, "places": 9 + n} for n in range(2)])):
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
