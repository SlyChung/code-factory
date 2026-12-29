#!/usr/bin/env python3
"""The review of #35 (item 4): an order has a way out that is not the owner's.

  return    an order the kit stopped (rejected twice) goes back to the kit at a stage the orchestrator chooses
            (`factory order place`); any other order at a stage stays the kit's
  withdraw  the orchestrator withdraws an order of its own, issued or stopped by the kit (`factory order withdraw`);
            a withdrawn order does not count toward "every order code done"
  issued    a number taken and not dispatched in floor.stall_hours is named on Health, and the orchestrator is told once
  left      the verdict the kit leaves on purpose (the second rejection) raises no finding
  letter    the kit's letter after a second rejection says what each command does

    python3 -m unittest discover -s bin/tests -p 'test_v18_2_way_out.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v18_2_task_state as TS  # noqa: E402

F = TS.F
NOW = F.NOW
HOUR = 3600


class WayOut(TS.TaskState):
    def floor(self):
        import floor
        return floor

    def issue(self, task="p1-t2-builders", trade="builders"):
        return self.floor().issue(self.config(), task, trade, now=NOW)     # on the test's clock

    def rejected_twice(self):
        n = self.claimed()
        self.done(n, "tests", "abc1234")
        self.floor_pass()
        self.verdict("tests rejected", "abc1234", slug="tests-rejected-1")
        self.floor_pass()
        self.done(n, "tests", "abc9999", slug="done-tests-2")
        self.floor_pass()
        second = self.verdict("tests rejected", "abc9999", slug="tests-rejected-2")
        self.floor_pass()
        return n, second

    def test_a_kit_stopped_order_goes_back_to_the_kit_at_a_stage_the_orchestrator_chooses(self):
        n, _ = self.rejected_twice()
        self.floor().place_order(self.config(), n, "tests out")
        o = self.order(n)
        self.assertEqual((o["stage"], o.get("kit_stopped"), o["waits_on"]), ("tests out", False, "builders"))
        self.done(n, "tests", "abc7777", slug="done-tests-3")
        self.floor_pass()
        self.assertEqual(self.order(n)["stage"], "tests with the inspector", "the kit holds it again")

    def test_an_order_at_a_stage_the_kit_holds_is_not_placed(self):
        n = self.claimed()
        with self.assertRaises(self.floor().Refused):
            self.floor().place_order(self.config(), n, "code out")

    def test_the_orchestrator_withdraws_an_issued_order_and_it_does_not_count(self):
        n = self.claimed()
        spare = self.issue()                                   # a number taken for a plan that changed
        self.floor().withdraw(self.config(), spare)
        self.assertEqual(self.order(spare)["stage"], "withdrawn")
        self.done(n, "tests", "abc1234")
        self.floor_pass()
        self.verdict("tests accepted", "abc1234")
        self.floor_pass()
        self.done(n, "code", "def5678", slug="done-code")
        self.floor_pass()
        self.assertEqual(self.props()[0]["state"], "proposed done", "the withdrawn order does not hold the task")

    def test_withdrawing_the_last_open_order_proposes_the_task_done(self):
        n = self.claimed()
        self.done(n, "tests", "abc1234")
        self.floor_pass()
        self.verdict("tests accepted", "abc1234")
        self.floor_pass()
        late = self.issue()
        self.done(n, "code", "def5678", slug="done-code")
        self.floor_pass()
        self.assertEqual(self.props()[0]["state"], "claimed", "one order still issued")
        self.floor().withdraw(self.config(), late, now=NOW + 60)
        self.floor_pass(now=NOW + 120)
        self.assertEqual(self.props()[0]["state"], "proposed done")

    def test_a_kit_stopped_order_can_be_withdrawn_and_any_other_cannot(self):
        n, _ = self.rejected_twice()
        self.floor().withdraw(self.config(), n)
        self.assertEqual(self.order(n)["stage"], "withdrawn")
        m = self.claimed_another()
        with self.assertRaises(self.floor().Refused):
            self.floor().withdraw(self.config(), m)               # tests out: the trade's, not withdrawn under it

    def claimed_another(self):
        m = self.issue()
        self.work_order(m)
        self.floor_pass()
        return m

    def test_a_number_never_dispatched_is_named_and_the_orchestrator_told_once(self):
        self.claimed()
        spare = self.issue()
        self.poked = []
        self.floor_pass(now=NOW + 23 * HOUR)
        self.assertFalse([f for f in self.floor().findings(self.config()) if spare in f["what"]])
        self.floor_pass(now=NOW + 25 * HOUR)
        self.assertTrue([f for f in self.floor().findings(self.config()) if spare in f["what"] and "issued" in f["what"]])
        told = [p for p in self.poked if p[0] == "orchestrator" and spare in p[1]]
        self.assertEqual(len(told), 1, self.poked)
        self.floor_pass(now=NOW + 50 * HOUR)
        self.assertEqual(len([p for p in self.poked if p[0] == "orchestrator" and spare in p[1]]), 1, "once")

    def test_the_verdict_left_on_purpose_raises_no_finding(self):
        n, second = self.rejected_twice()
        self.floor_pass()
        self.floor_pass()
        self.assertTrue(os.path.exists(second), "left for the orchestrator")
        self.assertFalse([f for f in self.floor().findings(self.config()) if os.path.basename(second) == f.get("letter")])

    def test_the_left_verdict_raises_no_finding_after_the_order_is_placed_back(self):
        # the re-review of #35 (D): placing the order back clears kit_stopped; the second rejection, still in the inbox
        # until the orchestrator files it, is still the one the kit left
        n, second = self.rejected_twice()
        self.floor().place_order(self.config(), n, "tests out")
        self.floor_pass()
        self.assertTrue(os.path.exists(second))
        self.assertFalse([f for f in self.floor().findings(self.config()) if os.path.basename(second) == f.get("letter")])

    def test_the_letter_says_what_each_command_does(self):
        self.rejected_twice()
        told = [x for x in self.box("orchestrator") if "rejected-twice" in x][0]
        text = " ".join(self.read("orchestrator", told).split())
        self.assertIn("`factory order place", text)
        self.assertIn("`factory order withdraw", text)


for _name in dir(TS.TaskState):
    if _name.startswith("test_"):
        setattr(WayOut, _name, None)


if __name__ == "__main__":
    unittest.main()
