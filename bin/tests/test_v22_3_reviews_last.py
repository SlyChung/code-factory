#!/usr/bin/env python3
"""v22.3: what its ninth review and those after it found, a test each. Each failed on the code before its fix.

    python3 -m unittest discover -s bin/tests -p 'test_v22_3_reviews_last.py'
"""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "monitor", "collector"))
import phases as P  # noqa: E402
import test_v22_3_phase_check as C  # noqa: E402

NOW, MIN = P.NOW, P.MIN


class TheLists(P.Phases):
    def test_a_chore_s_first_order_covers_its_own_requirements_and_what_a_merge_gave_it(self):
        import theloop
        for t in ("shop-t60", "shop-t61"):
            self.cmd("owner", "add", "task", t, "shop-g1", "a page", "--component", "vault", "--chore")
            self.cmd("owner", "add", "requirement", t, "It is written.")
            self.cmd("owner", "set", t, "state=open")
        self.cmd("planner", "merge", "shop-t61", "--into", "shop-t60", "--why", "one cause")
        self.board.derive(self.vault, NOW)
        theloop.vault_orders(self.config(), self.rec(), NOW, NOW)
        got, = [o for o in self.rec().orders.values() if o.get("task") == "shop-t60"]
        self.assertEqual(got["covers"], [r["id"] for r in self.board.requirements(self.t("shop-t60"))])
        self.assertEqual(len(got["covers"]), 2)

    def test_a_task_whose_order_is_begun_and_back_on_its_list_stays(self):
        a, = self.punch(1)
        oid = self.work(a, "smiths")
        self.board.pick(self.vault, oid, "smiths", NOW)
        self.cmd("smiths", "ask", oid, "--to", "keeper", "--where", "store/till.py:9", "--default", "the first",
                 "--question", "Which of the two?")
        self.cmd("keeper", "answer", "q-1", "The first.")
        self.board.settle(self.vault, NOW)
        self.assertEqual(self.o(oid)["status"], "open")
        self.no("stays until the order ends", "planner", "drop", a, "--why", "not wanted")

    def test_the_questions_to_the_vault_take_no_lock_when_there_is_none_to_ask(self):
        for t in self.punch(3):
            self.work(t, "smiths")
        with mock.patch.object(self.board, "locked", side_effect=AssertionError("locked")):
            self.assertEqual(self.closing.questions(self.config(), NOW), [])


class TheCheck(C.Checking):
    def test_what_an_order_under_way_waits_on_goes_on_and_nothing_else_does(self):
        held, first, other = (self.work(t, "smiths") for t in (self.a, self.b, self.task("shop-t70", "delta")))
        self.board.pick(self.vault, held, "smiths", NOW)
        self.cmd("smiths", "wait", held, "--on", first, "--where", "store/till.py:9")
        self.goals_met()
        self.follow()
        self.assertEqual(self.p()["check"]["state"], "settling")
        self.assertEqual([o["id"] for o in self.places.pickable(self.rec(), "smiths")], [first])
        self.assertIsNone(self.closing.waits(self.config(), self.rec(), self.o(first), NOW))
        self.assertIn("being checked", self.closing.waits(self.config(), self.rec(), self.o(other), NOW))

    def ran_out(self):
        oid = self.under_way()
        self.item(oid, "goal:shop-g1")
        self.meter(20)
        self.follow(NOW + MIN)
        self.cmd("inspector", "check", "end", oid, now=NOW + MIN)
        return oid

    def test_the_screens_and_lists_say_why_one_given_points_waits(self):
        import work_lists
        self.ran_out()
        self.cmd("owner", "points", "5", "5", now=NOW + MIN)

        def shown(at):
            rec = self.rec()
            return work_lists.of_phase(self.closing.of(rec), "5", [], [], [], {}, {}, at, config=self.config())["check"]
        self.assertEqual(shown(NOW + MIN), {"state": "waits", "why": "it goes on once the goals are met and no order of the phase "
                                                                    "is under way"})
        self.meter(88, NOW + 2 * MIN)
        self.assertIn("after the reset", shown(NOW + 2 * MIN)["why"])
        self.assertIn("after the reset", self.cmd("owner", "lists", "5", now=NOW + 2 * MIN))

    def test_more_points_than_a_week_has_are_refused(self):
        self.ran_out()
        self.no("it would hardly ever go on; add 77 at most", "owner", "points", "5", "78", now=NOW + MIN)
        self.assertEqual(self.p()["check"]["state"], "ended")

    def test_the_owner_ends_one_that_waits_to_go_on(self):
        oid = self.ran_out()
        before = self.p()["check"]["left_out"]
        self.cmd("owner", "points", "5", "5", now=NOW + MIN)
        self.assertIn("is ended", self.cmd("owner", "points", "5", "0", now=NOW + MIN))
        c = self.p()["check"]
        self.assertEqual((c["state"], sorted(c["left_out"]), c["order"]), ("ended", sorted(before), oid))
        self.no("0 ends a check that waits", "owner", "points", "5", "0", now=NOW + MIN)

    def test_at_its_limit_what_is_begun_is_recorded_first(self):
        oid = self.under_way()
        self.cmd("inspector", "brief", oid, "--item", "goal:shop-g1")
        self.meter(20)
        said = self.cmd("inspector", "brief", oid, now=NOW + MIN)
        self.assertIn("first: record the answer of each item begun as it comes: goal:shop-g1", said)

    def test_what_replaced_an_order_waited_on_goes_on_too(self):
        held, first = (self.work(t, "smiths") for t in (self.a, self.b))
        self.board.pick(self.vault, held, "smiths", NOW)
        self.cmd("smiths", "wait", held, "--on", first, "--where", "store/till.py:9")
        new = self.work(self.b, "smiths")
        self.cmd("planner", "withdraw", first, "--replaced-by", new)
        self.goals_met()
        self.follow()
        self.assertEqual(self.p()["check"]["state"], "settling")
        self.assertEqual([o["id"] for o in self.places.pickable(self.rec(), "smiths")], [new])

    def test_an_item_begun_is_not_offered_again(self):
        oid = self.under_way()
        self.give(2)
        self.cmd("inspector", "brief", oid, "--item", "goal:shop-g1")
        self.cmd("inspector", "brief", oid, "--item", "security:keys")
        said = self.cmd("inspector", "brief", oid)
        self.assertIn("begun, no answer yet: goal:shop-g1; security:keys on model %s: start one again only if its phase-checker is gone" %
                      self.closing.strongest(self.config()), said)
        offered = next(l for l in said.splitlines() if "a phase-checker each" in l)
        self.assertIn("now, up to 1 more at once", offered)
        self.assertNotIn("security:keys", offered)
        self.assertIn("security:reach", offered)


if __name__ == "__main__":
    unittest.main()
