#!/usr/bin/env python3
"""The review of #23 (item 4): GET /api/design gives no catch rate for a goal that hasn't opened. A planned goal whose
readiness review has found a gap and nothing built showed 100%; the rate means something only once a build can find gaps.

    python3 -m unittest discover -s tests -p 'test_design_planned.py'
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "collector"))
import board_source  # noqa: E402


def goal(gid, state, place, review, build):
    return {"id": gid, "phase": 1, "title": gid, "state": state, "place": place, "req_total": 4,
            "design": {"review": review, "build": build, "per_req": build / 4.0, "kinds": [], "review_kinds": []}}


class PlannedGoal(unittest.TestCase):
    def test_a_planned_goal_has_no_catch_rate_and_a_working_one_has(self):
        goals = [goal("p1-clock1", "accomplished", "accomplished", 1, 4), goal("p1-clock2", "working", "current", 2, 2),
                 goal("p1-clock3", "planned", "planned", 1, 0)]
        rows = {r["goal"]: r["catch_rate"] for r in board_source.design_doc(goals, {}, 0)["phases"]}
        self.assertEqual(rows, {"p1-clock1": 0.2, "p1-clock2": 0.5, "p1-clock3": None})


if __name__ == "__main__":
    unittest.main()
