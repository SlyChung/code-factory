#!/usr/bin/env python3
"""v19.2 (K9): the orchestrator wrote orders, and the kit no longer handed it work. v19.3 (K1, K10): the orchestrator
retired. Its job list (a claimed task first, then a working goal's open tasks by rank), its start for that list or a
letter, its tell when the list changed and its stop when idle are gone with it; the planner's are test_v19_3_planner.py.
Kept: `next_open_task` stays gone, and `factory board jobs` lists the work-order job for the agent that writes orders,
now the planner.

    python3 -m unittest discover -s bin/tests -p 'test_v19_2_orchestrator.py'
"""
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_3_planner as P  # noqa: E402

NOW = P.NOW
BIN = os.path.dirname(HERE)


class NextOpenTask(unittest.TestCase):
    def test_next_open_task_is_gone_and_nothing_calls_it(self):
        import floor
        self.assertFalse(hasattr(floor, "next_open_task"))
        for name in os.listdir(BIN):
            if name.endswith(".py"):
                with open(os.path.join(BIN, name), encoding="utf-8") as h:
                    self.assertIsNone(re.search(r"\bnext_open_task\b", h.read()), name)


class BoardJobs(P.Planner):
    def test_board_jobs_lists_it_for_the_planner(self):
        # v19.3 (K1): retargeted from the orchestrator: a task with no orders yet is a line on the planner's list
        self.phase_open()
        self.task("p1-t5-builders")
        import board
        lines = []
        board.run(["jobs", "planner"], self.config(), "planner", NOW, out=lines.append)
        self.assertEqual([l for l in lines if "p1-t5-builders" in l and "nears opening with no work orders" in l],
                         [l for l in lines if "p1-t5-builders" in l])
        self.assertTrue([l for l in lines if "p1-t5-builders" in l], lines)


for _name in [n for n in dir(P.Planner) if n.startswith("test")]:    # the planner's own tests run in their file
    setattr(BoardJobs, _name, None)


if __name__ == "__main__":
    unittest.main()
