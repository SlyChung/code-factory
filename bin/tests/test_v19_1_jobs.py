#!/usr/bin/env python3
"""v19.1 (K4): a ranked job list for every agent, worked out by the kit and never stored: its orders in progress first,
then the ones it can take, linked orders before free ones, by task priority (rank) within each, then the held ones,
each with its status and what it waits on by number. The inspector's list also holds every order reported to it.

    python3 -m unittest discover -s bin/tests -p 'test_v19_1_jobs.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_1_status as S  # noqa: E402

board = S.board
NOW = S.NOW


class Jobs(S.Status):
    def setUp(self):
        super().setUp()
        board.change(self.vault, "p1-t1301-builders", {"rank": "1"}, who="vault", now=NOW)      # p1-t1301-builders before p1-t2-builders (2)

    def ids(self, agent="builders"):
        return [j["order"] for j in board.jobs(board.load(self.vault), agent)]

    def test_the_order_of_a_sample_list(self):
        free_late = self.order(task="p1-t2-builders")                 # free, rank 2
        free_soon = self.order(task="p1-t1301-builders")                 # free, rank 1
        first = self.order(task="p1-t2-builders")                     # linked: second comes after it
        second = self.order(task="p1-t2-builders", after=[first])     # linked, held on first
        other = self.order(task="p1-t1301-builders", agent="readers")
        self.settle()
        doing = self.order(task="p1-t2-builders")
        self.settle()
        board.pick(self.vault, doing, who="builders", now=NOW)
        self.assertEqual(self.ids(), [doing, first, free_soon, free_late, second])
        self.assertEqual(self.ids("readers"), [other])
        lines = board.job_lines(board.load(self.vault), "builders")
        self.assertIn("%s · held · p1-t2-builders · rank 2 · linked · waits on %s" % (second, first), lines[-1])
        self.assertTrue(lines[0].startswith("1. %s · picked" % doing), lines[0])

    def test_a_held_linked_order_lets_a_free_one_rise_above_it(self):
        linked = self.order(task="p1-t1301-builders")
        after = self.order(task="p1-t1301-builders", after=[linked])
        free = self.order(task="p1-t2-builders")
        self.settle()
        self.assertEqual(self.ids(), [linked, free, after])
        board.pick(self.vault, linked, who="builders", now=NOW)
        board.ask(self.vault, linked, "inspector", "?", who="builders", now=NOW)
        self.assertEqual(self.ids(), [free, linked, after], "the free order rises above the held linked one")

    def test_a_freed_order_returns_at_its_priority(self):
        soon = self.order(task="p1-t1301-builders")
        late = self.order(task="p1-t2-builders")
        self.settle()
        board.pick(self.vault, soon, who="builders", now=NOW)
        board.stuck(self.vault, soon, "nothing to name", who="builders", now=NOW)
        self.assertEqual(self.ids(), [late, soon])
        board.free(self.vault, soon, who="owner", now=NOW)
        self.assertEqual(self.ids(), [soon, late])

    def test_done_orders_are_off_the_list_and_the_inspector_sees_what_is_reported(self):
        a = self.order()
        self.settle()
        board.pick(self.vault, a, who="builders", now=NOW)
        board.report_done(self.vault, a, "abc1234", {}, who="builders", now=NOW)
        self.assertEqual([j["order"] for j in board.jobs(board.load(self.vault), "inspector", rules=True)], [a])
        board.rule(self.vault, a, "confirm", None, who="inspector", now=NOW)
        self.assertEqual(self.ids(), [])
        self.assertEqual(board.job_lines(board.load(self.vault), "builders"), ["builders: no work orders"])


if __name__ == "__main__":
    unittest.main()
