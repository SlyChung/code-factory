#!/usr/bin/env python3
"""v19.2 (K8): the worked-out state takes over. For a task with at least one order, and for every goal between its
opening and its sign-off, the state is the one the kit works out from the orders (v19.1, K2); nothing else sets it, and
v19.1's count of disagreements on Health goes. A task with no orders (one done before the conversion among them) keeps
the state it was recorded with. A goal still opens by the vault's readiness review, and the owner still signs it off.

    python3 -m unittest discover -s bin/tests -p 'test_v19_2_worked_out.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_1_status as S  # noqa: E402

board = S.board
NOW = S.NOW


class WorkedOut(S.Status):
    def state(self, task="p1-t2-builders"):
        board.derive(self.vault, NOW)
        return board.load(self.vault).tasks[task]["front"]["state"]

    def test_a_task_s_state_from_its_orders(self):
        a, b = self.order(), self.order()
        self.settle()
        self.assertEqual(self.state(), "open")
        board.pick(self.vault, a, who="builders", now=NOW)
        self.assertEqual(self.state(), "claimed")
        board.ask(self.vault, a, "keeper", "?", who="builders", now=NOW)
        self.assertEqual(self.state(), "held", "held, and nothing picked")
        board.pick(self.vault, b, who="builders", now=NOW)
        self.assertEqual(self.state(), "claimed")
        board.report_done(self.vault, b, "abc1234", {}, who="builders", now=NOW)
        self.assertEqual(self.state(), "held")
        q = board.load(self.vault).questions
        board.answer(self.vault, sorted(q)[0], "yes", who="keeper", now=NOW)
        self.settle()
        board.pick(self.vault, a, who="builders", now=NOW)
        board.report_done(self.vault, a, "abc1234", {}, who="builders", now=NOW)
        self.assertEqual(self.state(), "proposed done")
        board.rule(self.vault, a, "confirm", None, who="inspector", now=NOW)
        board.rule(self.vault, b, "confirm", None, who="inspector", now=NOW)
        self.assertEqual(self.state(), "done")

    def test_a_task_with_no_orders_keeps_its_state(self):
        self.assertEqual(self.state("p1-t1301-builders"), "planned")

    def test_nothing_else_sets_a_worked_out_state(self):
        self.order()
        with self.assertRaises(board.Refused) as e:
            board.change(self.vault, "p1-t2-builders", {"state": "done"}, who="vault", now=NOW)
        self.assertIn("worked out from its orders", str(e.exception))
        board.change(self.vault, "p1-t1301-builders", {"state": "open"}, who="vault", now=NOW)     # no orders: the vault's

    def test_a_goal_between_its_opening_and_its_sign_off(self):
        a = self.order()
        self.settle()
        board.derive(self.vault, NOW)
        self.assertEqual(board.load(self.vault).goals["p1-clock1"]["front"]["state"], "working")
        board.pick(self.vault, a, who="builders", now=NOW)
        board.report_done(self.vault, a, "abc1234", {}, who="builders", now=NOW)
        board.rule(self.vault, a, "confirm", None, who="inspector", now=NOW)
        board.derive(self.vault, NOW)
        self.assertEqual(board.load(self.vault).goals["p1-clock1"]["front"]["state"], "ready for review")
        with self.assertRaises(board.Refused):
            board.change(self.vault, "p1-clock1", {"state": "working"}, who="vault", now=NOW)

    def test_the_disagreements_are_gone(self):
        self.assertFalse(hasattr(board, "disagreements"))

    def test_the_install_plan_lists_each_task_the_rule_changes(self):
        a = self.order()
        self.settle()
        board.pick(self.vault, a, who="builders", now=NOW)
        changes = board.derive(self.vault, NOW, dry=True)
        self.assertEqual([(c["id"], c["kept"], c["worked_out"]) for c in changes], [("p1-t2-builders", "held", "claimed")])
        self.assertEqual(board.load(self.vault).tasks["p1-t2-builders"]["front"]["state"], "held", "a dry run writes nothing")


if __name__ == "__main__":
    unittest.main()
