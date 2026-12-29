#!/usr/bin/env python3
"""v19 (K2): loose ends across the v18 point releases, each on the kit's own code.

  one loop, one order   the floor pass decides holds before it pokes a stall: an order held this pass draws no stall
                        poke in the same pass (v18.5's holds came after v18.2's stall pass)

    python3 -m unittest discover -s bin/tests -p 'test_v19_loose_ends.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v18_5_held_orders as HO  # noqa: E402

NOW = HO.NOW
HOUR = HO.HOUR


class OneOrder(HO.HeldOrders):
    def test_a_hold_found_this_pass_comes_before_the_stall_poke(self):
        n = self.first_order_out()
        self.with_holds(waiting=[HO.run_request(n)], now=NOW + 25 * HOUR)   # stalled a day, and held as of now
        self.assertEqual(self.order(n)["held"]["on"], "owner")
        self.assertEqual(self.to("builders"), [], "held on the owner: its trade is not poked about the stall")


class IdleAfterEveryUp(HO.HeldOrders):
    """The review of #41, item 2: a trade is counted idle with free work only once its session has called since the
    later of the kit's placing and the watcher's own start, which `factory up` makes afresh each time."""

    def test_a_second_up_days_after_the_install(self):
        import json
        import floor
        import fleetwatch
        n = self.first_order_out()
        config = self.config()
        up = NOW + 3 * 24 * HOUR
        path = fleetwatch.log_path(config, fleetwatch.LOOP_STARTED)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            json.dump({"t": up}, h)
        lanes = {"builders": {"state": "idle", "last_call": up - 600, "context_tokens": 1, "subs_running": 0}}
        floor.idle_pass(config, up + 300, lanes=lanes)
        self.assertNotIn("builders", floor.read(config).get("idle_free") or {}, "its session is starting again")
        lanes["builders"]["last_call"] = up + 60
        floor.idle_pass(config, up + 600, lanes=lanes)
        self.assertEqual(floor.read(config)["idle_free"]["builders"]["free"], n, "called since the up: counted")


class OneReading(unittest.TestCase):
    """The Board reads an order's number as the floor does (floor.order_key): `WO<N>`, `wo<N>`, its full name and a bare `N` in
    a task note are the record's order."""

    def test_the_board_s_stages_match_the_note_s_spelling_to_the_record(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "monitor", "collector"))
        import board_source
        d = board_source.Derive.__new__(board_source.Derive)
        n = 7
        d.floor = {"wo%d" % n: {"task": "p1-t2-builders", "stage": "tests out", "waits_on": "builders"},
                   "wo%d" % (n + 1): {"task": "p1-t2-builders", "stage": "code out", "waits_on": "builders"}}
        got = d.stages({"id": "p1-t2-builders", "orders": [str(n), "WO%d" % (n + 1)]})
        self.assertEqual([(g["order"], g["stage"]) for g in got], [(str(n), "tests out"), ("WO%d" % (n + 1), "code out")],
                         "one order each, in the note's spelling, with the record's stage")


class OwnState(unittest.TestCase):
    """The watcher's and the fresh pass's test factories keep the monitor's history inside their own folder: a test that
    wrote it to the user's ~/.local/state left lanes there that every later run's passes read (found by v19's suites
    run as an ordinary user)."""

    def test_the_history_is_the_test_s_own(self):
        import test_fleetwatch as W
        import test_fleetfresh as FR
        for module in (W, FR):
            with self.subTest(module=module.__name__):
                case = (module.Watch if module is W else module.Fresh)("setUp")
                case.setUp()
                self.addCleanup(case.doCleanups)
                import fleetfresh
                self.assertTrue(fleetfresh.history_db(case.config()).startswith(case.root + os.sep),
                                fleetfresh.history_db(case.config()))


for _name in [n for n in dir(HO.HeldOrders) if n.startswith("test_")]:
    setattr(OneOrder, _name, None)
    setattr(IdleAfterEveryUp, _name, None)


if __name__ == "__main__":
    unittest.main()
