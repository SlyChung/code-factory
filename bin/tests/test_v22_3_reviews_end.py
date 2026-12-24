#!/usr/bin/env python3
"""v22.3: what its thirteenth review and those after it found, a test each. Each failed on the code before its fix.

    python3 -m unittest discover -s bin/tests -p 'test_v22_3_reviews_end.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import phases as P  # noqa: E402
import test_v22_3_phase_check as C  # noqa: E402

NOW, MIN, R1 = P.NOW, P.MIN, P.R1


class TheCheck(C.Checking):
    def test_with_no_extra_places_each_report_that_comes_in_beside_it_is_told(self):
        self.write_config(P.CONFIG.replace("extra_places_max", "#extra_places_max"))
        self.under_way()
        self.lane("inspector", ctx=20000)
        self.turn(NOW)
        told = []
        for n, (task, repo, trade) in enumerate((("shop-t70", "delta", "masons"), ("shop-t71", "gamma", "smiths"))):
            at = NOW + (n * 10 + 5) * MIN
            oid = self.reported(self.work(self.task(task, repo, needed=R1), trade, at=at), at)
            self.lane("inspector", ctx=20000)
            self.turn(at + MIN)
            self.turn(at + 2 * MIN)                   # a line saying its check is still picked may go first
            told.append(oid in "\n".join(self.typed_to("inspector")))
            self.rule(oid, at=at + 3 * MIN)
            self.turn(at + 4 * MIN)
        self.assertEqual(told, [True, True])
        self.assertNotIn("/clear", self.typed_to("inspector"), "its check goes on in the session it has")

    def test_with_no_extra_places_a_merge_order_is_picked_beside_it(self):
        import theloop
        self.write_config(P.CONFIG.replace("extra_places_max", "#extra_places_max"))
        self.under_way()
        n = self.floor.reserve_number(self.config())
        self.board.add_merge_order(self.vault, "inspector", "alpha", "abc1234", None, n, NOW)
        self.assertIsNone(theloop.pick_refused(self.config(), "inspector", n, NOW))
        self.lane("inspector", ctx=20000)
        self.turn(NOW)                                # the loop's own state: a ruling since its last pass
        self.rule(self.reported(self.work(self.task("shop-t70", "delta", needed=R1), "masons")))
        self.assertIsNone(theloop.pick_refused(self.config(), "inspector", n, NOW), "nor after a ruling: no clear is coming")

    def test_a_merge_order_that_comes_in_beside_it_is_told_once(self):
        for places in ("extra_places_max", "#extra_places_max"):
            with self.subTest(places):
                self.write_config(P.CONFIG.replace("extra_places_max", places))
                if places[0] != "#":
                    self.under_way()
                    self.lane("inspector", ctx=20000)
                    self.turn(NOW)
                n, at = self.floor.reserve_number(self.config()), NOW + (20 if places[0] == "#" else 5) * MIN
                self.board.add_merge_order(self.vault, "inspector", "alpha", "abc1234", None, n, at)
                for i in range(4):
                    self.turn(at + i * MIN)
                self.assertEqual(len([l for l in self.typed_to("inspector") if n in l]), 1)


class Closing(C.Checking):
    def test_a_fault_an_inspection_filed_is_carried_with_its_list(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks[self.a].pop("list", None)
            self.board._save(self.vault, rec, "tasks", rec.tasks[self.a], "test", NOW, "set", {})
        self.assertIsNone(self.t(self.a).get("list"))
        self.ended(self.under_way())
        self.cmd("planner", "carry", "5", "--to", "shop-g2")
        self.cmd("owner", "sign", "5", "close", "--confirm")
        self.assertEqual(self.t(self.a)["list"]["on"], "punch")
        self.assertNotIn(self.a, self.closing.of(self.rec()).unlisted("6"))

    def closed_with_a_gap(self):
        self.cmd("planner", "gap", "add", "5", "task", "which of the two?", "--holds", self.b)
        oid = self.work(self.a, "smiths")
        self.ended(self.under_way())
        self.cmd("planner", "carry", "5", "--to", "shop-g2")
        self.cmd("owner", "sign", "5", "close", "--confirm")
        return oid

    def test_a_question_on_what_is_carried_goes_along_and_keeps_no_goal_shut(self):
        import unplanned
        self.closed_with_a_gap()
        self.assertEqual(self.rec().gaps["gap-1"]["phase"], "6")
        self.assertEqual(unplanned.holding(self.rec(), "shop-g2"), [])
        self.assertIn("gap-1", self.cmd("owner", "unplanned", "--phase", "6"))
        rec = self.rec()                              # and none once the next phase is open with no lists
        rec.phases["phase-6"].update(opened=NOW, lists=None)
        self.assertEqual(unplanned.holding(rec, "shop-g2"), [])

    def test_what_is_picked_before_the_next_phase_opens_is_punch_list_work(self):
        oid = self.closed_with_a_gap()
        self.board.pick(self.vault, oid, "smiths", NOW)
        self.assertEqual(self.o(oid).get("list"), "punch")


if __name__ == "__main__":
    unittest.main()
