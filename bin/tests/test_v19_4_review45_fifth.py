#!/usr/bin/env python3
"""v19.4, the fifth review of #45 (package 10), after #45 merged: its small items ride on this branch.

  1. Two Health lines gave the owner opposite advice: the goal held behind a spec job said "factory up planner gives
     it a session", while the planner-down line beside it says such a session does not take the job.
  4. `met_pass` failing on every pass was silent: no check order was written and nothing reached Health. It now has a
     finding after floor.stall_hours, as the worked-out states have.

    python3 -m unittest discover -s bin/tests -p 'test_v19_4_review45_fifth.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_3_review45_third as T3  # noqa: E402

R = T3.R
NOW, MIN, HOUR = R.NOW, R.MIN, R.HOUR


class OneAdvice(R.Review):
    """1. The openings-held line names the job and where to read it, and no command that would not take the job."""
    ready_goal = T3.HoldOpenings.ready_goal

    def test_the_openings_held_line_does_not_send_the_owner_to_factory_up(self):
        import floor
        self.ready_goal()
        self.spec_commit("page-a", NOW)
        for k in range(10, 30 * 60, 30):
            self.turn(NOW + k * MIN)
        got = [f["what"] for f in floor.findings(self.config()) if "p1-clock9" in f["what"]]
        self.assertEqual(len(got), 1, floor.findings(self.config()))
        self.assertIn("factory board jobs", got[0])
        self.assertNotIn("factory up", got[0])


class MetPassTold(T3.AllMet):
    """4. A met pass the vault refuses every time is named on Health after floor.stall_hours, and goes once it runs."""
    def refusing(self):
        import floor
        old = floor.met_pass
        self.addCleanup(setattr, floor, "met_pass", old)

        def refuses(config, now):
            raise OSError("the vault refused")
        floor.met_pass = refuses
        return old

    def named(self):
        import floor
        return [f["what"] for f in floor.findings(self.config()) if "check orders" in f["what"]]

    def test_a_met_pass_refused_for_stall_hours_is_named_then_goes(self):
        import floor
        old = self.refusing()
        floor.floor_pass(self.config(), NOW)
        self.assertEqual(self.named(), [], "not before floor.stall_hours")
        floor.floor_pass(self.config(), NOW + 25 * HOUR)
        got = self.named()
        self.assertEqual(len(got), 1, floor.findings(self.config()))
        self.assertIn("the vault refused", got[0])
        self.assertIn("25 h", got[0])
        floor.met_pass = old
        floor.floor_pass(self.config(), NOW + 26 * HOUR)
        floor.floor_pass(self.config(), NOW + 27 * HOUR)
        self.assertEqual(self.named(), [], "the pass ran: the finding goes")


for _n in dir(T3.AllMet):
    if _n.startswith("test_") and _n not in MetPassTold.__dict__:
        setattr(MetPassTold, _n, None)


if __name__ == "__main__":
    unittest.main()
