#!/usr/bin/env python3
"""The second review of #44 (F2): a task done before the conversion keeps its state (K8), on the first factory's shape.

v19.0's floor left a finished order at stage `code done`, and v19.1's conversion maps that stage to `reported`; v19.2's
worked-out state would then turn the done task to `proposed done`, and the order would sit on the inspector's list.
At the v19.2 install each order of a task recorded done that sits at reported or picked goes to done (as `done
accepted` did, board.orders_done), each one named in the install's plan, and the worked-out states the install leaves
(board.derive, dry) are printed in the plan before anything is written. Then a turn of the watcher changes nothing.

Found on the way: an order in its tests phase that is reported (the inspector has its tests) leaves its task claimed,
never proposed done.

    python3 -m unittest discover -s bin/tests -p 'test_v19_2_review44_install.py'
"""
import json
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import catchup as C  # noqa: E402
import watched as Wd  # noqa: E402

C.real_kit_path()
import board  # noqa: E402

WALK = ["v18.%d" % n for n in range(1, 8)] + ["v19", "v19.0", "v19.1"]


class DoneBeforeTheConversion(C.Running):
    POINTS = WALK
    TARGET = "v19.2"

    def kit_path(self):
        C.real_kit_path()

    def setUp(self):
        super().setUp()
        self.wo = "wo41"
        os.makedirs(self.P("_tools/floor"), exist_ok=True)
        with open(self.P("_tools/floor/orders.json"), "w") as h:     # what v19.0's floor left: finished, at code done
            json.dump({"orders": {self.wo: {"number": self.wo, "task": "p1-t7-builders", "trade": "builders",
                                            "stage": "code done", "commits": {"tests": "abc1234", "code": "def5678"},
                                            "issued_at": self.T0 - 9 * C.DAY, "moved_at": self.T0 - 8 * C.DAY,
                                            "rejections": 0, "verdicts": [], "waits_on": []}},
                       "next": 42}, h)

    def watcher_turn(self):
        import fleetwatch
        import floor
        import factory_config
        fake = os.path.join(self.tmp, "watchbin")
        os.makedirs(fake, exist_ok=True)
        with open(os.path.join(fake, "tmux"), "w") as h:
            h.write(Wd.FAKE_TMUX)
        os.chmod(os.path.join(fake, "tmux"), 0o755)
        saved = {k: os.environ.get(k) for k in ("PATH", "FAKE_TMUX_LOG", "FAKE_TMUX_UP")}
        old = (floor.session_start, fleetwatch.gate_is_shut)
        os.environ.update(PATH=fake + os.pathsep + os.environ.get("PATH", ""), FAKE_TMUX_LOG=os.path.join(fake, "log"),
                          FAKE_TMUX_UP=os.path.join(fake, "up"))
        floor.session_start = lambda *a, **kw: None        # v19.3 (K1): a planner's start passes its model= too
        fleetwatch.gate_is_shut = lambda config, now=None: False
        try:
            return dict(fleetwatch.turn(factory_config.load(self.toml), time.time()))
        finally:
            floor.session_start, fleetwatch.gate_is_shut = old
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_a_task_done_before_the_conversion_stays_done_and_its_order_is_not_the_inspector_s(self):
        out = self.install()
        rec = board.load(self.P("vault"))
        self.assertEqual(rec.orders[self.wo]["status"], "done")
        self.assertEqual(rec.tasks["p1-t7-builders"]["front"]["state"], "done")
        self.assertIn("%s (p1-t7-builders, reported): done, its task was done before the conversion" % self.wo, out)
        self.assertIn("worked-out states the install leaves", out)
        end = out.find("window open until")
        self.assertLess(out.index("worked-out states the install leaves"), end if end >= 0 else out.index("installed v19.2"),
                        "in the plan, before anything is written")
        self.watcher_turn()
        rec = board.load(self.P("vault"))
        self.assertEqual(rec.tasks["p1-t7-builders"]["front"]["state"], "done", "the watcher's turn keeps it")
        self.assertNotIn(self.wo, [j["order"] for j in board.jobs(rec, "inspector", rules=True)])
        self.assertEqual([o["id"] for o in rec.orders.values() if o.get("kind") == "built"], [],
                         "no built order for a task done before the loop began")

    def test_a_task_whose_tests_are_with_the_inspector_stays_claimed(self):
        out = self.install()
        self.assertNotIn("p1-t22-builders claimed -> proposed done", out)
        self.watcher_turn()
        rec = board.load(self.P("vault"))
        self.assertEqual([o["status"] for o in board.task_orders(rec, "p1-t22-builders")], ["reported"])
        self.assertEqual(rec.tasks["p1-t22-builders"]["front"]["state"], "claimed")


if __name__ == "__main__":
    unittest.main()
