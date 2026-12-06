#!/usr/bin/env python3
"""The fourth review of #45 (v19.3), through the watcher's own turn().

- Blocking 1: an all-met task's check order is written on the inspector's list, reported, with the inspector as its
  agent, so the loop never told the inspector of it (it told only of an order reported by another). It is now told,
  once, with the rule line; and a check order unruled for floor.stall_hours is named on Health, until it is ruled.

    python3 -m unittest discover -s bin/tests -p 'test_v19_3_review45_fourth.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_3_review45_third as T3  # noqa: E402

R = T3.R
NOW, MIN, HOUR = R.NOW, R.MIN, R.HOUR


class CheckOrderTold(T3.AllMet):
    def insp(self):
        return self.config().inspector

    def run_idle_inspector(self, until_min, step=10):
        insp = self.insp()
        for k in range(0, until_min, step):
            self.lane(insp, state="idle", last_call=NOW - 600)
            self.turn(NOW + k * MIN)

    def test_an_idle_inspector_is_told_of_the_check_order_once(self):
        self.phase_open()
        self.met_task("clock-t5")
        self.run_idle_inspector(120)
        oid = self.checks("clock-t5")[0]["id"]
        told = [t for t in self.typed_to(self.insp()) if oid in t]
        self.assertEqual(len(told), 1, self.typed_to(self.insp()))
        self.assertIn("to rule on", told[0])

    def test_once_it_confirms_the_task_is_done_and_the_goal_ready_for_review(self):
        self.phase_open()
        self.met_task("clock-t5")
        self.run_idle_inspector(30)
        oid = self.checks("clock-t5")[0]["id"]
        self.assertTrue([t for t in self.typed_to(self.insp()) if oid in t])
        r = self.run_board("rule", oid, "confirm", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + 40 * MIN)
        self.turn(NOW + 50 * MIN)
        self.assertEqual(self.worked("clock-t5"), "done")
        self.assertEqual(self.goal(), "ready for review")

    def health(self):
        """The check order's own line (the line for an agent told and still idle, the fifth review of #44, S4, may
        stand beside it: it names the same order once the inspector's session has sat idle board.stopped_minutes)."""
        import floor
        return [f["what"] for f in floor.findings(self.config()) if "the check order of" in f["what"]]

    def test_unruled_past_stall_hours_it_is_named_on_health_until_ruled(self):
        self.phase_open()
        self.met_task("clock-t5")
        stall = self.config().floor["stall_hours"]
        self.run_idle_inspector(int(stall * 60) - 60, step=60)
        oid = self.checks("clock-t5")[0]["id"]
        self.assertEqual([h for h in self.health() if oid in h], [], "not before floor.stall_hours")
        for k in range(int(stall * 60), int(stall * 60) + 121, 60):
            self.lane(self.insp(), state="idle", last_call=NOW - 600)
            self.turn(NOW + k * MIN)
        named = [h for h in self.health() if oid in h]
        self.assertEqual(len(named), 1, self.health())
        self.assertIn("clock-t5", named[0])
        r = self.run_board("rule", oid, "confirm", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + (stall + 3) * HOUR)
        self.assertEqual([h for h in self.health() if oid in h], [], "gone once ruled")


for _n in dir(T3.AllMet):
    if _n.startswith("test_") and _n not in CheckOrderTold.__dict__:
        setattr(CheckOrderTold, _n, None)

if __name__ == "__main__":
    unittest.main()
