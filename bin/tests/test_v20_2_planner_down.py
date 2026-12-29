#!/usr/bin/env python3
"""The first-day faults brief (K8): a planner session that went down with nothing filed is started again after
floor.planner_restart_minutes (15), floor.planner_restarts (3) times at most, then Health and one letter to the owner.
The two-hour wait (floor.grounding_hours) stays for a session that ended up, having filed nothing.

    python3 -m unittest discover -s bin/tests -p 'test_v20_2_planner_down.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_3_review45_planner as R  # noqa: E402

NOW, MIN, HOUR = R.NOW, R.MIN, R.HOUR


class Down(R.Review):
    def owner_letters(self, word):
        config = self.config()
        box = os.path.join(config.correspondence, config.owner_mailbox)
        return [n for n in sorted(os.listdir(box)) if n.endswith(".md") and word in n] if os.path.isdir(box) else []

    def test_down_with_nothing_filed_it_is_started_again_after_15_minutes_three_times_then_named(self):
        self.phase_open()
        self.task("p1-t5-builders")
        self.turn(NOW)
        self.assertEqual(len(self.planner_starts()), 1)
        t = NOW
        for n in (2, 3, 4):
            self.turn(t + 3 * MIN)                        # its session is gone, nothing filed
            self.turn(t + 3 * MIN + 14 * MIN)
            self.assertEqual(len(self.planner_starts()), n - 1, "not before 15 minutes")
            self.turn(t + 3 * MIN + 15 * MIN)
            self.assertEqual(len(self.planner_starts()), n, "started again after 15 minutes (try %d)" % (n - 1))
            t += 18 * MIN
        self.turn(t + 3 * MIN)                            # down a fourth time: three restarts are spent
        for k in range(4, 5 * 60, 10):
            self.turn(t + k * MIN)
        self.assertEqual(len(self.planner_starts()), 4, "three restarts at most")
        got = [f for f in self.found("planner down") if "3 times" in f["what"]]
        self.assertEqual(len(got), 1, self.found("planner down"))
        self.assertEqual(len(self.owner_letters("planner-down")), 1)

    def test_ended_up_with_nothing_filed_it_still_waits_two_hours(self):
        self.phase_open()
        self.task("p1-t5-builders")
        self.turn(NOW)
        self.up.add("planner")
        self.idle(NOW + 2 * MIN)
        self.lane("planner", state="idle", last_call=NOW + 2 * MIN)
        self.turn(NOW + 3 * MIN)                          # stopped at its idle, nothing filed
        self.up.discard("planner")
        for k in range(4, 2 * 60, 5):
            self.turn(NOW + k * MIN)
        self.assertEqual(len(self.planner_starts()), 1, "it waits floor.grounding_hours")
        self.turn(NOW + 3 * MIN + 2 * HOUR + MIN)
        self.assertEqual(len(self.planner_starts()), 2)


if __name__ == "__main__":
    unittest.main()
