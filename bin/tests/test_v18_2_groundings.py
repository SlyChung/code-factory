#!/usr/bin/env python3
"""The re-review of #35 (B, C): one grounding at a time must not stop the floor.

  A grounding is under way only for a task that is claimed, in a working goal, with no order filed. A held task waits
  on someone else: it blocks nothing, and is a grounding to resume once its hold lifts. Tasks to resume are handed in
  turn to a running session as open tasks are, resumes first, by a line that says so. A claimed or held task with no
  order in a goal that is not working is left, and counted on Health. The grounding clock runs from a hand as it does
  from a start.

    python3 -m unittest discover -s bin/tests -p 'test_v18_2_groundings.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v18_2_on_demand as OD  # noqa: E402

NOW = OD.NOW
MIN = 60
HOUR = 3600


class Groundings(OD.OnDemand):
    def floor(self):
        import floor
        return floor

    def set_state(self, tid, state, goal="clock-g1"):
        path = os.path.join(self.vault, "Board", "Tasks", goal, tid + ".md") if tid != "clock-t2" else self.note
        with open(path) as h:
            text = h.read()
        import re
        with open(path, "w") as h:
            h.write(re.sub(r"(?m)^state: .*$", "state: " + state, text, count=1))
        self.git("commit", "-q", "-am", "%s %s" % (tid, state))

    def dispatch(self, task, now):
        n = self.floor().issue(self.config(), task, "builders", now=now)
        self.work_order(n, task=task)
        self.floor_pass(now=now)
        return n

    def hands(self, task):
        return [line for _, line in self.handed if task in line]

    def test_two_tasks_to_resume_are_handed_in_turn_then_the_open_task(self):
        self.task_note("clock-t1", state="claimed", rank=5)
        self.task_note("clock-t3", state="claimed", rank=6)
        self.orch()
        self.assertIn("clock-t1", self.started[0][1])
        self.dispatch("clock-t1", NOW + MIN)
        self.idle_for(30, now=NOW + HOUR)
        self.orch(now=NOW + HOUR)
        self.assertEqual(len(self.hands("clock-t3")), 1, self.handed)
        self.assertIn("resum", self.hands("clock-t3")[0], "the line says it is resumed")
        self.assertNotIn("marked it claimed", self.hands("clock-t3")[0])
        self.assertEqual(self.task_state("clock-t2"), "open", "resumes first")
        self.dispatch("clock-t3", NOW + HOUR + MIN)
        self.idle_for(30, now=NOW + 6 * HOUR)
        self.orch(now=NOW + 6 * HOUR)
        self.assertEqual(len(self.hands("clock-t2")), 1, self.handed)
        self.assertEqual(self.task_state("clock-t2"), "claimed")

    def test_a_task_held_on_a_question_blocks_nothing(self):
        self.task_note("clock-t3", rank=3)
        self.orch()
        self.assertIn("clock-t2", self.started[0][1])
        self.set_state("clock-t2", "held")                       # grounding is when questions get asked
        self.idle_for(30, now=NOW + HOUR)
        self.orch(now=NOW + HOUR)
        self.assertEqual(len(self.hands("clock-t3")), 1, self.handed)
        self.set_state("clock-t2", "claimed")                    # its hold lifts: a grounding to resume
        self.dispatch("clock-t3", NOW + HOUR + MIN)
        self.idle_for(30, now=NOW + 6 * HOUR)
        self.orch(now=NOW + 6 * HOUR)
        self.assertEqual(len(self.hands("clock-t2")), 1, self.handed)
        self.assertIn("resum", self.hands("clock-t2")[0])

    def test_a_held_task_with_no_order_in_a_goal_not_working_is_left_and_counted(self):
        self.goal("clock-g0", "accomplished")
        self.task_note("clock-t7", goal="clock-g0", state="held", rank=1)
        self.orch()
        self.assertEqual(len(self.started), 1)
        self.assertIn("clock-t2", self.started[0][1], "the working goal's open task, not the held one elsewhere")
        self.assertTrue([f for f in self.floor().findings(self.config())
                         if "not working" in f["what"] and "clock-t7" in f["what"]], self.floor().findings(self.config()))

    def test_the_grounding_clock_runs_from_the_hand(self):
        self.task_note("clock-t3", rank=3)
        self.orch()
        self.dispatch("clock-t2", NOW + MIN)                     # the first task's work: acted on since the start
        self.idle_for(30, now=NOW + HOUR)
        self.orch(now=NOW + HOUR)
        self.assertEqual(len(self.hands("clock-t3")), 1, self.handed)
        self.lanes["orchestrator"]["last_call"] = NOW + HOUR      # nothing done after the hand
        self.orch(now=NOW + 2 * HOUR + 30 * MIN)
        self.assertEqual(self.alarms, [], "not yet floor.grounding_hours from the hand")
        self.orch(now=NOW + 3 * HOUR + MIN)
        self.assertEqual(self.alarms, [("orchestrator", NOW + HOUR)], "from the hand, once")
        self.orch(now=NOW + 72 * HOUR)
        self.assertEqual(len(self.alarms), 1)


class HandLine(Groundings):
    """The third review of #35: the line handed to a running session says the task is handed, not that the kit
    started the session."""

    def test_a_hand_says_it_is_handed(self):
        self.task_note("clock-t3", rank=3)
        self.orch()
        self.dispatch("clock-t2", NOW + MIN)
        self.idle_for(30, now=NOW + HOUR)
        self.orch(now=NOW + HOUR)
        line = self.hands("clock-t3")[0]
        self.assertTrue(line.startswith("The kit hands you clock-t3"), line)
        self.assertNotIn("started you", line)

    def test_a_resume_handed_says_so_too(self):
        self.task_note("clock-t1", state="claimed", rank=5)
        self.task_note("clock-t3", state="claimed", rank=6)
        self.orch()
        self.dispatch("clock-t1", NOW + MIN)
        self.idle_for(30, now=NOW + HOUR)
        self.orch(now=NOW + HOUR)
        line = self.hands("clock-t3")[0]
        self.assertTrue(line.startswith("The kit hands you clock-t3 to resume"), line)
        self.assertNotIn("started you", line)


for _name in dir(Groundings):
    if _name.startswith("test_") and _name not in HandLine.__dict__:
        setattr(HandLine, _name, None)


for _name in dir(OD.OnDemand):
    if _name.startswith("test_"):
        setattr(Groundings, _name, None)


if __name__ == "__main__":
    unittest.main()
