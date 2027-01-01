"""v21.2 (K1, K3): the dashboard and the export say which order goes next and why an agent is idle.

  - the export's new columns, empty on a line written before v21.2 (not measured, never zero)
  - Efficiency's hours carry the room-hours in each idle class, None for an hour of v21 lines
  - Lanes' places carry the reports waiting, the reports queued and each idle room's reason
  - the work document gives each ready order its score, and names each report waiting past the verdict wait

    python3 -m unittest discover -s tests -p 'test_v21_2_measure.py'     (in monitor/)
"""
import csv
import datetime
import json
import os
import sys
import tempfile
import types
import unittest

from _collector_support import REPO

import base_export
from test_v19_2_order_costs import UTC, T0

sys.path.insert(0, os.path.join(os.path.dirname(REPO), "bin", "tests"))
sys.path.insert(0, os.path.join(os.path.dirname(REPO), "bin"))

NEW = ("rooms_working", "rooms_verdict", "rooms_can_pick", "rooms_behind", "rooms_question", "rooms_no_work",
       "queued", "longest_wait_minutes", "ready_finishes", "ready_continues", "ready_single", "ready_starts",
       "ready_idle")


def v21_line(t):
    return {"t": t, "allowed": 3, "in_use": 1, "working": ["builders"], "idle_with_work": [], "idle_without": [],
            "waiting": 1}


def v21_2_line(t):
    return dict(v21_line(t), rooms={"builders": "working", "readers": "behind", "masons": "behind",
                                     "smiths": "question"},
                lent=2, queued=1, longest_wait=12.5, ready={"finishes": 1, "continues": 0, "single": 2, "starts": 3},
                ready_idle=1)


class TheExport(unittest.TestCase):
    def test_the_new_columns_and_an_old_line_read_as_not_measured(self):
        d = tempfile.mkdtemp(prefix="fm-v21-2-")
        path = os.path.join(d, "capacity.jsonl")
        day = datetime.datetime.fromtimestamp(T0, UTC).date()
        lo = datetime.datetime(day.year, day.month, day.day, tzinfo=UTC).timestamp()
        with open(path, "w") as h:
            h.write(json.dumps(v21_line(lo + 60)) + "\n")
            h.write(json.dumps(v21_2_line(lo + 700)) + "\n")
        self.assertEqual(base_export.CAPACITY_COLS[9:9 + len(NEW)], NEW)   # after v21's own; later releases add after these
        rows = base_export.capacity_rows(path, lo, lo + 86400, UTC)
        cols = base_export.CAPACITY_COLS
        old, new = (dict(zip(cols, r)) for r in rows)
        self.assertEqual({k: old[k] for k in NEW}, dict.fromkeys(NEW, ""), "not measured, never zero")
        self.assertEqual([new[k] for k in NEW], [1, 0, 0, 2, 1, 0, 1, 12.5, 1, 0, 2, 3, 1])

        class Store:
            def ledger_rows(self, lo, hi, marked=False):
                return []

            def base_rows(self, a, b):
                return []
        out = os.path.join(d, "export")
        base_export.write_csv(Store(), out, day.isoformat(), UTC, capacity=path)
        with open(os.path.join(out, "capacity-%s.csv" % day.isoformat())) as h:
            got = list(csv.reader(h))
        self.assertEqual(tuple(got[0]), cols)
        self.assertEqual(got[1][cols.index("rooms_verdict")], "")
        self.assertEqual(got[2][cols.index("queued")], "1")


class TheWorkDocument(unittest.TestCase):
    def source(self, d, now, lines):
        import places
        import factory_config
        import work_source

        class Config:
            board, places = {}, dict(factory_config.DEFAULTS["places"], most=2)
            baseline = factory_config.Config.baseline
            gate = {"threshold": 87, "meter_file": os.path.join(d, "meter.json")}
            agents = {"builders": {"type": "room"}, "readers": {"type": "room"}}
            vault_dir = d
            layout = {"tools_dir": d}              # v22.3: the wait of a report leaves a halt out

            def at_root(self, p):
                return os.path.join(d, p)
        old = places._folder
        places._folder = lambda config: d
        self.addCleanup(lambda: setattr(places, "_folder", old))
        with open(os.path.join(d, "places.json"), "w") as h:
            json.dump({"places": 1, "own": {}, "t": now, "landing": {"landing": 50.0, "ceiling": 87}}, h)
        with open(os.path.join(d, "capacity.jsonl"), "w") as h:
            for line in lines:
                h.write(json.dumps(line) + "\n")
        src = work_source.WorkSource.__new__(work_source.WorkSource)
        src.config = Config()
        return src

    def test_idle_classes_by_the_hour_and_an_hour_of_v21_lines_not_measured(self):
        d = tempfile.mkdtemp(prefix="fm-v21-2w-")
        now = 1800000000.0
        src = self.source(d, now, [v21_line(now - 7200), v21_2_line(now - 100), dict(v21_2_line(now - 50), rooms={
            "builders": "working", "readers": "no work", "masons": "behind", "smiths": "question"})])
        import board
        rec = board.Record()
        view, cap = src.places(rec, now)
        self.assertIsNone(cap["hours"][0]["classes"], "a v21 hour: not measured")
        self.assertEqual(cap["hours"][1]["classes"], {"can pick": 0.0, "behind": 1.5, "question": 1.0,
                                                      "no work": 0.5})
        self.assertEqual(cap["classes"], ["can pick", "behind", "question", "no work"])
        for k in ("waiting", "queued", "longest_wait", "idle"):
            self.assertIn(k, view)

    def test_an_hour_s_classes_are_by_time_and_not_by_the_number_of_lines(self):
        """v21.7: a line is written at every change, the target's too: ten in ten minutes weigh no more than those."""
        d = tempfile.mkdtemp(prefix="fm-v21-7w-")
        lo = 1800000000.0
        at = lambda m, cls: dict(v21_2_line(lo + 60 * m), rooms={"builders": cls})      # noqa: E731
        lines = [at(m, "no work") for m in range(0, 50, 5)] + [at(50 + m, "can pick") for m in range(10)]
        import board
        _, cap = self.source(d, lo + 7200, lines).places(board.Record(), lo + 7200)
        got = cap["hours"][0]["classes"]
        self.assertAlmostEqual(got["no work"], 50 / 60, places=2)
        self.assertAlmostEqual(got["can pick"], 10 / 60, places=2)

    def test_no_time_of_a_halt_is_time_in_a_class(self):
        d = tempfile.mkdtemp(prefix="fm-v21-7h-")
        lo = 1800000000.0
        at = lambda m, cls: dict(v21_2_line(lo + 60 * m), rooms={"builders": cls})      # noqa: E731
        with open(os.path.join(d, "place-events.jsonl"), "w") as h:
            h.write(json.dumps({"t": lo + 6 * 60, "event": "stopped", "why": "halt"}) + "\n")
        import board
        _, cap = self.source(d, lo + 7200, [at(5, "no work"), at(56, "can pick")]).places(board.Record(), lo + 7200)
        got = cap["hours"][0]["classes"]
        self.assertEqual((got["no work"], got["can pick"]), (0.2, 0.8), "1 minute before it, 4 after it")

    def test_lanes_say_each_idle_room_s_reason(self):
        d = tempfile.mkdtemp(prefix="fm-v21-2l-")
        now = 1800000000.0
        src = self.source(d, now, [])
        import test_v21_2_score as S
        W = S.W
        b = S.Board()
        b.o(W(1), "builders", "picked")
        b.o(W(2), "readers", "held", after=[W(1)])
        b.o(W(3), "builders", "reported", repo="r9", since=now - 600)
        view, _ = src.places(b.rec, now)
        self.assertEqual(view["idle"], {"readers": "idle, held behind another agent's order"})
        self.assertEqual((view["waiting"], view["longest_wait"]), (1, 10.0))

    def test_each_ready_order_s_score_and_the_late_verdicts(self):
        import factory_config
        import work_source
        import test_v21_2_score as S
        W = S.W
        rec, cfg = S.ten_cases()
        now = S.NOW + 3600
        rec.orders[W(5)].update(status="reported", since=now - 45 * 60)
        doc = work_source.work(rec, [], now, config=cfg, verdict_wait_minutes=30)
        by = {o["id"]: o for o in doc["orders"]}
        self.assertEqual(by[W(12)]["score"], "score 26: idle agent 20, frees 6")
        self.assertIsNone(by[W(111)]["score"], "a held order has none")
        self.assertEqual(doc["summary"]["late_verdicts"], [W(5)])
        jobs = [a for a in doc["agents"] if a["name"] == "builders"][0]["jobs"]
        self.assertEqual(jobs[0]["order"], W(11))
        off = work_source.work(rec, [], now)
        self.assertIsNone({o["id"]: o for o in off["orders"]}[W(12)]["score"], "no config: no score, as v21")


if __name__ == "__main__":
    unittest.main()
