#!/usr/bin/env python3
"""v19.7, step 2: a rule the signed table moves "to code" leaves the prose only where a test shows the code named in
its Held by refusing (docs/build/v19.7/table.md). Most are shown by the kit's own tests already
(tests/test_v19_7_step2.py names each); these show the ones no test showed by itself: the planner neither picks, reports
nor rules an order; no agent type signs a phase; the kit numbers an order; a code order is not picked before its tests
order is done; and a second pick in one session is refused.

    python3 -m unittest discover -s bin/tests -p 'test_v19_7_to_code.py'
"""
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_1_commands as C  # noqa: E402


class ToCode(C.Board):
    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(self.root, "checker"), exist_ok=True)
        self.write_config('\n[agents.checker]\ntype = "inspector"\ndir = "checker"\n')
        r = self.add_order("--covers", "t2-r1", stem="builders")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.tests, self.code = r.stdout.split()[:2]

    def order(self, oid):
        return self.board.load(self.vault).orders[oid]

    def refused(self, where, *args, **kw):
        r = self.run_board(*args, where=where, **kw)
        self.assertEqual(r.returncode, 2, (where, args, r.stdout))
        return r.stderr

    def test_the_planner_neither_picks_reports_nor_rules_an_order(self):
        # R0221 (planner: work an order), R0222 (rule on one), R0042 (call a task done): BOARD-MAY
        for args in (("pick", self.tests), ("done", self.tests, "--commit", "abc1234", "--test", "t2-r1=test_x"),
                     ("rule", self.tests, "confirm")):
            with self.subTest(command=args[0]):
                self.assertIn("`%s` is not the planner's (board.may)" % args[0], self.refused("planner", *args))
        self.assertEqual(self.order(self.tests)["status"], "open")

    def test_no_agent_type_signs_a_phase(self):
        # R0701: a phase opens and closes only by the owner's `sign` (BOARD-MAY, `sign` in no type's list)
        for where, kind in (("vault", "vault"), ("planner", "planner"), ("checker", "inspector"), ("builders", "trade")):
            with self.subTest(type=kind):
                self.assertIn("`sign` is not the %s's" % kind, self.refused(where, "sign", "1", "open"))

    def test_the_kit_numbers_an_order_and_takes_no_number_given(self):
        # R0194: only the kit issues an order's number (BOARD-ADD-ORDER: floor.issue numbers it)
        self.assertRegex(self.tests, r"^p1-t2-wo\d+-store-the-piece-tests$")
        self.assertRegex(self.code, r"^p1-t2-wo\d+-store-the-piece$")
        before = sorted(self.board.load(self.vault).orders)
        self.refused("planner", "add", "order", "p1-t2-builders", "store-the-piece", "--id", "wo900")
        self.assertEqual(sorted(self.board.load(self.vault).orders), before)

    def test_a_code_order_is_not_picked_before_its_tests_order_is_done(self):
        # R0339 (trade) and R0042: BOARD-ADD-ORDER links the pair; BOARD-MOVES picks only an open order
        self.assertNotEqual(self.order(self.code)["status"], "open")
        self.refused("builders", "pick", self.code)
        self.assertNotEqual(self.order(self.code)["status"], "picked")
        # R0953 (package 18, E8): reported, waiting for the inspector, the code order is still held when the kit
        # settles; the inspector's confirmation opens it
        self.assertEqual(self.run_board("pick", self.tests, where="builders").returncode, 0)
        r = self.run_board("done", self.tests, "--commit", "abc1234", "--test", "t2-r1=test_x", where="builders")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.order(self.tests)["status"], "reported")
        self.board.settle(self.vault, time.time())
        self.assertIn("%s is held" % self.code, self.refused("builders", "pick", self.code))
        self.assertEqual(self.order(self.code)["status"], "held")
        self.holding("abc1234", "abc1235", "def5678")
        self.assertEqual(self.run_board("rule", self.tests, "confirm", where="checker").returncode, 0)
        self.board.settle(self.vault, time.time())
        self.assertEqual(self.order(self.code)["status"], "open")

    def test_a_second_pick_in_one_session_is_refused(self):
        # R1253: one order a session (BOARD-ONE-A-SESSION)
        r = self.add_order(stem="builders")
        other = r.stdout.split()[0]
        self.assertEqual(self.run_board("pick", self.tests, where="builders").returncode, 0)
        self.assertIn("%s is picked" % self.tests, self.refused("builders", "pick", other))
        self.assertEqual(self.order(other)["status"], "open")


if __name__ == "__main__":
    unittest.main()
