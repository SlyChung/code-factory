#!/usr/bin/env python3
"""v18.5 addendum (K12): the number that says whether it worked. Per trade, per day: the hours it sat idle while it had
a free order, and the holds filed in an order's first hour against those filed later. Health shows one line for a
trade idle more than floor.stall_hours with a free order.

    python3 -m unittest discover -s bin/tests -p 'test_v18_5_idle_free.py'
"""
import datetime
import json
import os
import sys
import tempfile
import shutil
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v18_5_held_orders as HO  # noqa: E402

NOW = HO.NOW
H = 3600.0
W1, W2, W3 = ("wo%d" % n for n in (1, 2, 3))     # built, never written out (the deny-list)
UTC = datetime.timezone.utc


class Figures(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, os.path.join(os.path.dirname(HERE)))
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        t0 = datetime.datetime(2026, 11, 25, 8, 0, tzinfo=UTC).timestamp()
        self.t0 = t0
        entries = [
            {"kind": "move", "order": W1, "from": "issued", "to": "tests out", "t": t0},
            {"kind": "issue", "order": W1, "task": "p1-t2-builders", "trade": "builders", "t": t0 - 60},
            {"kind": "held", "order": W1, "on": "owner", "t": t0 + 0.5 * H},          # in its first hour
            {"kind": "move", "order": W2, "from": "issued", "to": "tests out", "t": t0},
            {"kind": "issue", "order": W2, "task": "p1-t3-builders", "trade": "builders", "t": t0 - 60},
            {"kind": "held", "order": W2, "on": "agent", "t": t0 + 3 * H},            # later
            {"kind": "idle_free", "trade": "builders", "from": t0 + 1 * H, "to": t0 + 3.5 * H, "t": t0 + 3.5 * H},
            {"kind": "idle_free", "trade": "readers", "from": t0 + 1 * H, "to": t0 + 2 * H, "t": t0 + 2 * H},
        ]
        with open(os.path.join(self.d, "floor.jsonl"), "w") as h:
            for e in entries:
                h.write(json.dumps(e) + "\n")
        with open(os.path.join(self.d, "orders.json"), "w") as h:
            json.dump({"orders": {}, "idle_free": {"builders": {"since": t0 + 5 * H, "free": W3}}}, h)

    def test_each_figure_from_a_sample_record(self):
        import floor
        got = floor.trade_numbers_at(self.d, UTC, self.t0 + 6 * H)
        self.assertEqual(got["builders"]["2026-11-25"], {"idle_free_hours": 3.5, "holds_first_hour": 1, "holds_later": 1})
        self.assertEqual(got["readers"]["2026-11-25"], {"idle_free_hours": 1.0, "holds_first_hour": 0, "holds_later": 0})

    def test_the_health_line(self):
        import floor
        got = floor.health_at(self.d, 24, UTC, self.t0 + 6 * H)
        self.assertEqual(got["idle_free"], [])
        got = floor.health_at(self.d, 24, UTC, self.t0 + 30 * H)
        self.assertEqual(got["idle_free"], [{"trade": "builders", "free": W3, "hours": 25}])


class TodayOnHealth(Figures):
    def test_today_s_figures_per_trade(self):
        import floor
        got = floor.health_at(self.d, 24, UTC, self.t0 + 6 * H)
        self.assertEqual(got["trades_today"]["builders"], {"idle_free_hours": 3.5, "holds_first_hour": 1, "holds_later": 1})


class ThePass(HO.HeldOrders):
    def lanes(self, state, last):
        return {"builders": {"state": state, "last_call": last, "context_tokens": 1, "subs_running": 0}}

    def test_idle_with_a_free_order_is_timed_and_logged(self):
        import floor
        n = self.first_order_out()
        floor.idle_pass(self.config(), NOW + H, lanes=self.lanes("idle", NOW))
        self.assertEqual(floor.read(self.config())["idle_free"]["builders"]["free"], n)
        floor.idle_pass(self.config(), NOW + 3 * H, lanes=self.lanes("working", NOW + 3 * H))
        self.assertNotIn("builders", floor.read(self.config()).get("idle_free") or {})
        with open(floor.log_path(self.config())) as h:
            got = [json.loads(l) for l in h if '"idle_free"' in l]
        # v19 (K1): from the first pass that saw it idle after a call; the floor pass inside first_order_out saw no
        # lane at all, a session starting, which is no longer counted
        self.assertEqual([(e["trade"], e["from"], e["to"]) for e in got], [("builders", NOW + H, NOW + 3 * H)],
                         "from the first pass that saw it")

    def test_no_free_order_no_time(self):
        import floor
        n = self.first_order_out()
        self.with_holds(waiting=[HO.run_request(n)], now=NOW + H)
        floor.idle_pass(self.config(), NOW + 2 * H, lanes=self.lanes("idle", NOW))
        self.assertNotIn("builders", floor.read(self.config()).get("idle_free") or {})


for _name in [n for n in dir(HO.HeldOrders) if n.startswith("test_")]:
    setattr(ThePass, _name, None)
del _name


if __name__ == "__main__":
    unittest.main()
