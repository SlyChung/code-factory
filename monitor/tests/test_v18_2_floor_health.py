"""v18.2 (K4): Health shows the floor. From <tools_dir>/floor/ (the kit's record, its log and its findings), read at each
request: the orders two floor.stall_hours windows or more at one stage (the stuck list), and per day the letters the
pass acted on, the letters it left for the orchestrator, and the orders stalled. Names and times only.
"""
import copy
import json
import os
import unittest

import _collector_support  # noqa: F401  (puts collector/ on the path)

import factory_site
from test_health_source import Base, NOON

HOUR = 3600


class FloorHealth(Base):
    def setUp(self):
        super().setUp()
        self.floor = os.path.join(self.tmp, "_tools", "floor")
        before = factory_site.SITE
        self.addCleanup(factory_site.use, before)
        site = copy.copy(before)
        site.floor = self.floor
        site.stall_hours = 24
        factory_site.use(site)

    def write(self, name, value):
        os.makedirs(self.floor, exist_ok=True)
        with open(os.path.join(self.floor, name), "w") as h:
            if name.endswith(".jsonl"):
                h.write("".join(json.dumps(e) + "\n" for e in value))
            else:
                json.dump(value, h)

    def doc(self):
        src = self.source()
        src.compute()
        return src.document()[1]["floor"]

    def order(self, task, stage, waits_on, hours_ago):
        return {"task": task, "stage": stage, "waits_on": waits_on, "moved_at": NOON - hours_ago * HOUR, "trade": "builders"}

    def test_an_order_two_windows_at_one_stage_is_stuck(self):
        self.write("orders.json", {"orders": {
            "wo-%d" % 1: self.order("clock-t2", "tests out", "builders", 50),
            "wo-%d" % 2: self.order("clock-t3", "tests with the inspector", "inspector", 30),   # one window: a poke only
            "wo-%d" % 3: self.order("clock-t4", "code done", None, 90)}})                        # done: never stuck
        got = self.doc()["stuck"]
        self.assertEqual([(s["order"], s["task"], s["stage"], s["waits_on"]) for s in got],
                         [("wo-%d" % 1, "clock-t2", "tests out", "builders")])
        self.assertEqual(got[0]["since"], "2026-10-10T10:00:00-04:00")

    def test_the_three_daily_counts(self):
        self.write("floor.jsonl", [
            {"kind": "acted", "letter": "a.md", "t": NOON - 25 * HOUR},
            {"kind": "left", "letter": "b.md", "t": NOON - 25 * HOUR},
            {"kind": "left", "letter": "c.md", "t": NOON - 24 * HOUR},
            {"kind": "move", "order": "wo-%d" % 1, "t": NOON - 24 * HOUR},
            {"kind": "stall", "order": "wo-%d" % 1, "t": NOON}])
        self.assertEqual(self.doc()["days"], [{"d": "2026-10-11", "acted": 1, "left": 2, "stalled": 0},
                                              {"d": "2026-10-12", "acted": 0, "left": 0, "stalled": 1}])

    def test_the_findings_show(self):
        self.write("findings.json", [{"t": NOON - HOUR, "letter": "2026-10-12-inspector-clock-t9-tests-accepted.md",
                                      "what": "tests accepted names no order of clock-t9 with the inspector"}])
        self.assertEqual([f["letter"] for f in self.doc()["findings"]], ["2026-10-12-inspector-clock-t9-tests-accepted.md"])

    def test_no_floor_no_lines(self):
        self.assertEqual(self.doc(), {"stuck": [], "held": [], "idle_free": [], "trades_today": {}, "waiting": [], "days": [],
                                      "findings": [], "board": None})   # waiting: the review of #41; board: v19.1


if __name__ == "__main__":
    unittest.main()
