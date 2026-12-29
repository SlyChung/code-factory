#!/usr/bin/env python3
"""V20, found merging #49 (and with it the second reviews of #46 and #47) into v20.

  - The second review of #46 (1) tells the inspector the top of its job list in rank. In the reported group that rank
    was task priority, so while the trades kept reporting, a verdict on a low-priority task never reached the top: the
    simulated day ended with two orders in flight at the install still reported. Verdicts now wait their turn, linked
    or free: the longest waiting first, then by number. The open groups keep task priority.
  - The second review of #46 (4) added Health's "merge wait" finding with no place in floor.FINDING_RANK
    (test_v20_health.Order holds every kind to one).

    python3 -m unittest discover -s bin/tests -p 'test_v20_merge49.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_1_status as S  # noqa: E402

board = S.board
NOW = S.NOW


class VerdictsWaitTheirTurn(S.Status):
    def setUp(self):
        super().setUp()
        board.change(self.vault, "p1-t1301-builders", {"rank": "1"}, who="vault", now=NOW)      # p1-t1301-builders before p1-t2-builders (2)

    def report(self, task, at):
        oid = self.order(task=task)
        self.settle()
        board.pick(self.vault, oid, who="builders", now=at)
        board.report_done(self.vault, oid, "abc1234", {}, who="builders", now=at)
        return oid

    def ruled_first(self):
        return [j["order"] for j in board.jobs(board.load(self.vault), "inspector", rules=True)]

    def test_the_longest_waiting_verdict_is_first_whatever_its_task_s_priority(self):
        low = self.report("p1-t2-builders", NOW)                       # rank 2, reported first
        high = self.report("p1-t1301-builders", NOW + 600)                # rank 1, reported ten minutes later
        self.assertEqual(self.ruled_first(), [low, high])

    def test_a_linked_report_does_not_pass_a_free_one_that_waited_longer(self):
        free = self.report("p1-t2-builders", NOW)                      # free, reported first
        first = self.order(task="p1-t1301-builders")                      # linked: another comes after it
        self.order(task="p1-t1301-builders", after=[first])
        self.settle()
        board.pick(self.vault, first, who="builders", now=NOW + 600)
        board.report_done(self.vault, first, "abc1234", {}, who="builders", now=NOW + 600)
        self.assertEqual(self.ruled_first()[:2], [free, first])

    def test_open_orders_keep_task_priority(self):
        late = self.order(task="p1-t2-builders")
        soon = self.order(task="p1-t1301-builders")
        self.settle()
        self.assertEqual([j["order"] for j in board.jobs(board.load(self.vault), "builders")], [soon, late])


class EveryFindingHasAPlace(unittest.TestCase):
    def test_merge_wait_is_ranked_on_health(self):
        sys.path.insert(0, os.path.dirname(HERE))
        import floor
        self.assertIn("merge wait", floor.FINDING_RANK)
        self.assertNotIn("merge wait", floor.RED_FINDINGS, "a merge waiting on its verdicts is not red")


if __name__ == "__main__":
    unittest.main()
