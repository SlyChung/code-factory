"""v21 (K5): several orders in work, shown and measured.

  - a subagent's run goes to the order its description names, when its parent has several picked; with no name, to
    the first picked, as a main session's tokens go
  - the daily export carries the capacity record's lines (capacity-<day>.csv)
  - the work document carries the places now (for Lanes) and the capacity record by the hour (for Efficiency)

    python3 -m unittest discover -s tests -p 'test_v21_capacity.py'     (in monitor/)
"""
import csv
import datetime
import json
import os
import sys
import tempfile
import unittest

from _collector_support import REPO

import base_export
import names
from test_v19_2_order_costs import UTC, WHO, T0, board
from test_v19_4_subagent_costs import Subagents


class ToTheOrderItNames(Subagents):
    def two_picked(self):
        self.hello(0, "s-1")
        self.context(5, "s-1", 100, 10, ctx=21000)
        a, b = self.order(10), self.order(11)
        self.pick(20, a)
        self.pick(21, b)
        return a, b

    def run_sub(self, t, wire, name, task=None):
        extra = {"task": task} if task else {}
        self.send(t, event="subagent_start", session="s-1", subagent=wire, name=name, **extra)
        self.sub_context(t + 1, "s-1", wire, 500, 50)
        self.sub_call(t + 2, "s-1", wire)
        self.sub_context(t + 3, "s-1", wire, 900, 80)
        self.sub_stop(t + 4, "s-1", wire)

    def test_a_subagent_named_for_the_second_order_is_on_its_row(self):
        a, b = self.two_picked()
        self.run_sub(30, "w0", "test-maker", task="%s: tests for the parser" % b)
        self.run_sub(40, "w1", "scout")
        board.report_done(self.vault, a, "abc1234", {"t2-r1": "test_one"}, WHO, T0 + 50)
        board.report_done(self.vault, b, "abc1235", {"t2-r1": "test_one"}, WHO, T0 + 51)
        rows = self.rows()
        self.assertEqual([s["name"] for s in rows[b]["subagents"]], ["test-maker"])
        self.assertEqual([s["name"] for s in rows[a]["subagents"]], ["scout"], "named none: the first picked")

    def test_a_number_inside_another_is_not_a_name(self):
        a, b = self.two_picked()
        longer = "p1-t2-wo%d0-work" % names.number_in("orders", b)
        self.assertEqual(self.costs.order_of(WHO, "%s: something" % longer), a)
        self.assertEqual(self.costs.order_of(WHO, "brief for %s." % b), b)


class TheExport(unittest.TestCase):
    def test_the_capacity_lines_of_the_day(self):
        d = tempfile.mkdtemp(prefix="fm-v21-")
        path = os.path.join(d, "capacity.jsonl")
        day = datetime.datetime.fromtimestamp(T0, UTC).date()
        lo = datetime.datetime(day.year, day.month, day.day, tzinfo=UTC).timestamp()
        with open(path, "w") as h:
            for t, allowed, used, working, idle in ((lo + 60, 3, 0, [], ["builders"]), (lo + 700, 3, 2, ["builders"], []),
                                                    (lo + 86400 + 5, 1, 1, [], [])):
                h.write(json.dumps({"t": t, "allowed": allowed, "in_use": used, "working": working,
                                    "idle_with_work": idle, "idle_without": ["readers"], "waiting": 1}) + "\n")
        rows = base_export.capacity_rows(path, lo, lo + 86400, UTC)
        self.assertEqual([r[1:7] for r in rows], [[3, 0, 0, 1, 1, 1], [3, 2, 1, 0, 1, 1]])
        self.assertEqual(rows[0][8], "builders")
        with open(path + "-2", "w") as h:
            h.write(json.dumps({"t": lo + 60, "allowed": 3}) + "\n")
        self.assertEqual(base_export.capacity_rows(path + "-2", lo, lo + 86400, UTC)[0][1:3], [3, ""], "not counted is not 0")

        class Store:
            def ledger_rows(self, lo, hi, marked=False):
                return []

            def base_rows(self, a, b):
                return []
        out = os.path.join(d, "export")
        base_export.write_csv(Store(), out, day.isoformat(), UTC, capacity=path)
        with open(os.path.join(out, "capacity-%s.csv" % day.isoformat())) as h:
            got = list(csv.reader(h))
        self.assertEqual(tuple(got[0]), base_export.CAPACITY_COLS)
        self.assertEqual(len(got), 3)


class TheWorkDocument(unittest.TestCase):
    def test_places_and_capacity_by_the_hour(self):
        sys.path.insert(0, os.path.join(os.path.dirname(REPO), "bin", "tests"))
        import factory_config
        import work_source
        d = tempfile.mkdtemp(prefix="fm-v21w-")

        class Config:
            board, places = {}, dict(factory_config.DEFAULTS["places"], most=2)
            baseline = factory_config.Config.baseline
            gate = {"threshold": 87, "meter_file": os.path.join(d, "meter.json")}
            agents = {"builders": {"type": "room"}}
            vault_dir, layout = d, {"tools_dir": d}

            def at_root(self, p):
                return os.path.join(d, p)
        import places
        old = places._folder
        places._folder = lambda config: d
        self.addCleanup(lambda: setattr(places, "_folder", old))
        now = 1800000000.0
        with open(os.path.join(d, "places.json"), "w") as h:
            json.dump({"places": 1, "own": {}, "t": now, "landing": {"landing": 50.0, "ceiling": 87}}, h)
        with open(os.path.join(d, "capacity.jsonl"), "w") as h:
            h.write(json.dumps({"t": now - 9 * 3600, "allowed": 1, "in_use": 1, "places": {"working": 1}, "working": [], "idle_with_work": []}) + "\n")     # v21.7's
            for t, a, u in ((now - 7200, 1, 0), (now - 7000, 2, 1), (now - 100, 1, 1)):
                h.write(json.dumps({"t": t, "allowed": a, "in_use": u, "places": {"borrowed": 0}, "working": [], "idle_with_work": []}) + "\n")
            h.write(json.dumps({"t": now + 3600, "allowed": 2, "counted": False, "working": [], "idle_with_work": []}) + "\n")       # v2.0.0 (part 4): not counted
        src = work_source.WorkSource.__new__(work_source.WorkSource)
        src.config = Config()
        rec = type("Rec", (), {"orders": {}, "tasks": {}, "goals": {}, "phases": {}})()
        view, cap = src.places(rec, now)
        self.assertEqual((view["max"], view["places"], view["landing"]["landing"]), (2, 1, 50.0))
        self.assertEqual([(h["allowed"], h["in_use"]) for h in cap["hours"]], [(None, None), (2, 1), (1, 1), (2, None)])


if __name__ == "__main__":
    unittest.main()
