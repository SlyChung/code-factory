#!/usr/bin/env python3
"""v18.2 (K4): stalls, and what Health counts. An order whose stage has not moved in floor.stall_hours gets one poke to
whoever it waits on, once per window; the second window puts it on Health's stuck list. Health counts, per day: the
letters the pass acted on, the letters it left for the orchestrator, and the orders stalled.

    python3 -m unittest discover -s bin/tests -p 'test_v18_2_stalls.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v18_2_floor_pass as F  # noqa: E402

NOW = F.NOW
HOUR = 3600


class Stalls(F.Floor):
    def tests_out(self):
        n = self.issue()
        self.work_order(n)
        self.floor_pass()
        self.poked = []
        return n

    def to(self, stem):
        return [p for p in self.poked if p[0] == stem]

    def health(self, now):
        import floor
        return floor.health(self.config(), now)

    def test_one_poke_per_window_to_whoever_it_waits_on(self):
        n = self.tests_out()
        self.floor_pass(now=NOW + 23 * HOUR)
        self.assertEqual(self.to("builders"), [], "not yet a window")
        self.floor_pass(now=NOW + 25 * HOUR)
        self.assertEqual(len(self.to("builders")), 1, self.poked)
        self.assertIn(n, self.to("builders")[0][1])
        self.floor_pass(now=NOW + 26 * HOUR)
        self.assertEqual(len(self.to("builders")), 1, "once per window")
        self.floor_pass(now=NOW + 49 * HOUR)
        self.assertEqual(len(self.to("builders")), 2, "the next window, one more")

    def test_a_move_starts_the_wait_again(self):
        n = self.tests_out()
        self.done(n, "tests", "abc1234")
        self.floor_pass(now=NOW + 20 * HOUR)
        self.poked = []
        self.floor_pass(now=NOW + 30 * HOUR)
        self.assertEqual(self.to("inspector"), [], "with the inspector for 10 hours only")
        self.floor_pass(now=NOW + 45 * HOUR)
        self.assertEqual(len(self.to("inspector")), 1, self.poked)

    def test_an_order_rejected_twice_waits_on_the_orchestrator(self):
        n = self.issue()
        self.at_inspector(n)
        self.verdict("tests rejected", "abc1234", slug="tests-rejected-1")
        self.floor_pass()
        self.done(n, "tests", "abc9999", slug="done-tests-2")
        self.floor_pass()
        self.verdict("tests rejected", "abc9999", slug="tests-rejected-2")
        self.floor_pass()
        self.assertEqual(self.order(n)["waits_on"], "orchestrator")
        self.poked = []
        self.floor_pass(now=NOW + 25 * HOUR)
        self.assertEqual([p[0] for p in self.poked], ["orchestrator"])

    def test_a_finished_order_is_never_stalled(self):
        n = self.tests_out()
        self.done(n, "tests", "abc1234")
        self.floor_pass()
        self.verdict("tests accepted", "abc1234")
        self.floor_pass()
        self.done(n, "code", "def5678", slug="done-code")
        self.floor_pass()
        self.poked = []
        self.floor_pass(now=NOW + 100 * HOUR)
        self.assertEqual(self.poked, [])

    def test_the_second_window_puts_it_on_health_s_stuck_list(self):
        n = self.tests_out()
        self.floor_pass(now=NOW + 25 * HOUR)
        self.assertEqual(self.health(NOW + 25 * HOUR)["stuck"], [])
        self.floor_pass(now=NOW + 49 * HOUR)
        stuck = self.health(NOW + 49 * HOUR)["stuck"]
        self.assertEqual([(s["order"], s["task"], s["stage"], s["waits_on"]) for s in stuck],
                         [(n, "p1-t2-builders", "tests out", "builders")])
        self.assertEqual(stuck[0]["since"], "2027-01-15T08:00:00+00:00")

    def test_the_three_counts_from_a_sample_day(self):
        n = self.tests_out()
        self.done(n, "tests", "abc1234")                                                   # acted on
        self.put("orchestrator", "2027-01-15-builders-t2-which-branch.md",
                 [("From", "builders"), ("Asking for", "a decision"), ("Task", "p1-t2-builders")], "Which branch?\n")  # left
        self.verdict("tests accepted", "abc1234", task="p1-t9-builders")                            # left: fails closed
        self.floor_pass()
        self.floor_pass()                                                                  # nothing counted twice
        other = self.issue()
        self.work_order(other)
        self.floor_pass(now=NOW + HOUR)
        self.floor_pass(now=NOW + 26 * HOUR)                                               # both stall, the next day
        days = {d["d"]: d for d in self.health(NOW + 26 * HOUR)["days"]}
        self.assertEqual({k: days["2027-01-15"][k] for k in ("acted", "left", "stalled")}, {"acted": 1, "left": 2, "stalled": 0})
        self.assertEqual({k: days["2027-01-16"][k] for k in ("acted", "left", "stalled")}, {"acted": 0, "left": 0, "stalled": 2})


for _name in dir(F.Floor):          # the stage tests run once, in their own file
    if _name.startswith("test_"):
        setattr(Stalls, _name, None)


if __name__ == "__main__":
    unittest.main()
