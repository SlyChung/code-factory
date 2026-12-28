#!/usr/bin/env python3
"""v2.0.0 (part 1, K1): a chore of the owner's whose run an agent must ask for is on the planner's list, which gives it to
that agent; one with nothing to ask for stays the owner's, named on Health.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_catch_up.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "monitor", "collector"))
import test_v19_3_planner as P  # noqa: E402

NOW = P.NOW


class AnOwnersChore(P.Planner):
    def setUp(self):
        super().setUp()
        self.phase_open()

    def chore(self, tid, run, component="owner"):
        self.board.add_task(self.vault, tid, "clock-g1", "a chore", "planner", NOW - 3600, component=component, kind="chore")
        self.rid = self.board.add_requirement(self.vault, tid, "The clock is installed", "planner", NOW - 3600, run_owner=run)

    def listed(self):
        return [j["task"] for j in self.jobs() if j["kind"] == "orders"]

    def test_one_whose_run_an_agent_asks_for_is_the_planner_s_to_give_out(self):
        self.chore("clock-t6", run=True)
        self.assertIn("clock-t6", self.listed())
        self.board.add_order(self.vault, "clock-t6", "builders", NOW, "planner", covers=[self.rid])
        self.assertNotIn("clock-t6", self.listed(), "the agent has it")

    def test_one_with_no_run_to_ask_for_stays_the_owner_s(self):
        self.chore("clock-t6", run=False)
        self.chore("clock-t7", run=True, component="vault")
        self.assertEqual([t for t in self.listed() if t in ("clock-t6", "clock-t7")], [])

    def test_one_whose_run_is_already_met_is_not_listed(self):
        self.chore("clock-t6", run=True)
        self.board.met(self.vault, self.rid, "the clock's first start, exit 0", "planner", NOW)
        self.assertNotIn("clock-t6", self.listed())

    def test_the_install_files_its_gap_as_any_task_s(self):
        import plannerinstall
        self.chore("clock-t6", run=True)
        self.chore("clock-t7", run=False)
        got = plannerinstall.tasks_to_gap(self.board.load(self.vault))
        self.assertIn("clock-t6", got)
        self.assertNotIn("clock-t7", got)

    def test_health_says_whose_step_is_next(self):
        import floor
        self.chore("clock-t6", run=True)
        self.chore("clock-t7", run=False)
        got = {c["task"]: c for c in floor.owner_chores_at(self.vault)}
        self.assertTrue(got["clock-t6"]["asked"], "an agent asks him for the run first")
        self.assertFalse(got["clock-t7"]["asked"], "his now")


if __name__ == "__main__":
    unittest.main()
