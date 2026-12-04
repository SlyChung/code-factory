#!/usr/bin/env python3
"""v19.2 (K9): the orchestrator writes orders, and the kit no longer hands it work. Its job list is the tasks it has to
write orders for: a claimed task with no order first (a grounding to resume), then the open tasks of a working goal by
rank, a chore of the vault's or the owner's and a task whose wait is not met left out; a task with an order is off it.
The kit starts it for that list or for a letter, tells it in one line, once, when the list changes while it is up and
idle, and never claims a task for it. `next_open_task` is gone.

    python3 -m unittest discover -s bin/tests -p 'test_v19_2_orchestrator.py'
"""
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v18_2_on_demand as OD  # noqa: E402

NOW, MIN = OD.NOW, OD.MIN
BIN = os.path.dirname(HERE)


class Orchestrator(OD.OnDemand):
    def jobs(self):
        import floor
        return floor.orchestrator_jobs(self.config())

    def test_its_list_resumes_first_then_open_tasks_by_rank(self):
        self.task_note("clock-t1", state="claimed", rank=5)
        self.task_note("clock-t3", rank=1)
        self.task_note("clock-t4", rank=9)
        self.goal("clock-g2", "planned")
        self.task_note("clock-t9", goal="clock-g2", rank=1)
        self.assertEqual(self.jobs(), ["clock-t1", "clock-t3", "clock-t2", "clock-t4"])

    def test_started_for_its_list_and_no_task_is_claimed(self):
        self.orch()
        self.assertEqual(len(self.started), 1)
        self.assertIn("factory board jobs orchestrator", self.started[0][1])
        self.assertEqual(self.task_state("clock-t2"), "open", "the kit claims nothing")

    def test_nothing_on_its_list_and_no_letter_it_is_not_started(self):
        self.task_note("clock-t2", state="done")
        self.orch()
        self.assertEqual(self.started, [])

    def test_up_and_idle_it_is_told_once_when_its_list_changes(self):
        self.up.add("orchestrator")
        self.idle_for(30)
        self.orch()
        self.assertEqual(len(self.handed), 1)
        self.assertIn("factory board jobs orchestrator", self.handed[0][1])
        self.assertNotIn("clock-t2 is yours", self.handed[0][1])
        self.idle_for(30, now=NOW + MIN)
        self.orch(now=NOW + MIN)
        self.assertEqual(len(self.handed), 1, "once for the same list")
        self.task_note("clock-t3", rank=1)
        self.idle_for(30, now=NOW + 2 * MIN)
        self.orch(now=NOW + 2 * MIN)
        self.assertEqual(len(self.handed), 2, "again when a task joins it")
        self.assertEqual(self.task_state("clock-t2"), "open")

    def test_stopped_when_idle_with_its_inbox_and_list_empty(self):
        self.task_note("clock-t2", state="done")
        self.up.add("orchestrator")
        self.idle_for(30)
        self.orch()
        self.assertEqual(self.stopped, ["orchestrator"])

    def test_next_open_task_is_gone_and_nothing_calls_it(self):
        import floor
        self.assertFalse(hasattr(floor, "next_open_task"))
        for name in os.listdir(BIN):
            if name.endswith(".py"):
                with open(os.path.join(BIN, name), encoding="utf-8") as h:
                    self.assertIsNone(re.search(r"\bnext_open_task\b", h.read()), name)

    def test_board_jobs_lists_it_for_the_orchestrator(self):
        import board
        path = os.path.join(self.vault, "Board", "Goals", "clock-g1.md")
        with open(path) as h:
            text = h.read()
        with open(path, "w") as h:
            h.write(text.replace("# clock-g1\n", "# clock-g1 · the clock\n"))
        self.git("commit", "-q", "-am", "the goal's title")
        board.convert(self.vault, now=NOW)
        lines = []
        board.run(["jobs", "orchestrator"], self.config(), "orchestrator", NOW, out=lines.append)
        self.assertEqual(len(lines), 1, lines)
        self.assertIn("clock-t2", lines[0])
        self.assertIn("no orders yet", lines[0])


for _name in dir(OD.OnDemand):                    # v18.2's own tests run in their own file
    if _name.startswith("test_"):
        setattr(Orchestrator, _name, None)


if __name__ == "__main__":
    unittest.main()
