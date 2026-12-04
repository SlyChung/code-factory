#!/usr/bin/env python3
"""v19.2 (K4): the floor's stages go. In a converted vault an order's status is its only state, moved by the forms:
the floor no longer reads work-order letters, typed done letters or verdict letters, holds no order on a letter, and
leaves the free-order and idle passes to the job lists and the loop. A stall is read from the status: an order picked
and not moved for two floor.stall_hours windows is on Health's stuck list.

    python3 -m unittest discover -s bin/tests -p 'test_v19_2_no_stages.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_1_floor as V  # noqa: E402

NOW = V.NOW
HOUR = 3600


class NoStages(V.Orders):
    def setUp(self):
        super().setUp()
        self.write_config(V.TS.F.INSPECTOR + '\n[board.may]\ntrade = ["pick", "done", "stuck", "ask", "run", "wait"]\n'
                          'inspector = ["rule"]\n')

    def picked(self):
        tests, code = self.board_issue()
        self.board.settle(self.vault, NOW)
        self.board.pick(self.vault, tests, who="builders", now=NOW)
        return tests

    def board_issue(self):
        import board
        out = board.issue_order(self.config(), "clock-t2", "builders", NOW, "orchestrator")
        return out.split()

    def test_a_typed_done_letter_moves_nothing(self):
        n = self.picked()
        self.done(n, "tests", "abc1234")
        self.floor_pass()
        self.assertEqual(self.record(n)["status"], "picked", "only the done form moves it")

    def test_a_filed_work_order_letter_moves_nothing(self):
        n = self.picked()
        self.work_order(n)
        self.floor_pass()
        self.assertEqual(self.record(n)["status"], "picked")
        self.assertNotIn("held", self.record(n))

    def test_a_letter_naming_the_order_holds_nothing(self):
        n = self.picked()
        self.put("keeper", "2026-11-13-builders-clock-t2-%s-which-branch.md" % n,
                 [("From", "builders"), ("To", "keeper"), ("Asking for", "a decision"), ("Task", "clock-t2")], "?\n")
        self.floor_pass()
        self.assertEqual(self.record(n)["status"], "picked", "a hold is a link the form files")

    def test_a_stall_is_read_from_the_status(self):
        n = self.picked()
        import floor
        since = self.record(n)["since"]
        h = floor.health(self.config(), since + 49 * HOUR)
        self.assertEqual([s["order"] for s in h["stuck"]], [n])
        self.assertEqual(h["stuck"][0]["stage"], "picked", "the status, where the stage was")


class CarriedHolds(NoStages):
    """An order the v19.1 install converted while a letter or a waiting run request held it carries a kit-filed link.
    With the stages gone, the loop resolves it: a question link when its letter leaves the top of its mailbox, a run
    link when its request leaves the queue; the order is freed on the pass after."""

    def held_on(self, n, held):
        o = dict(self.record(n), stage="tests out", trade="builders", held=dict(held, since=NOW))
        self.board.put_floor_orders(self.vault, {n: o}, NOW)
        self.assertEqual(self.record(n)["status"], "held")

    def loop(self, now):
        import theloop
        theloop.loop_pass(self.config(), now, send=lambda *a: None, running=lambda s: False, start=lambda *a: None,
                          gate_shut=lambda: True)

    def test_a_letter_s_hold_resolves_when_the_letter_is_filed(self):
        n = self.picked()
        letter = self.put("keeper", "2026-11-13-builders-clock-t2-%s-which-branch.md" % n,
                          [("From", "builders"), ("To", "keeper"), ("Asking for", "a decision")], "?\n")
        self.held_on(n, {"who": "keeper", "letter": os.path.basename(letter)[:-3]})
        self.loop(NOW + 60)
        self.assertEqual(self.record(n)["status"], "held", "the letter still waits")
        os.makedirs(os.path.join(self.root, "mail", "keeper", "handled"), exist_ok=True)
        os.rename(letter, os.path.join(self.root, "mail", "keeper", "handled", os.path.basename(letter)))
        self.loop(NOW + 120)
        self.loop(NOW + 180)
        self.assertEqual(self.record(n)["status"], "open")

    def test_a_run_request_s_hold_resolves_when_it_leaves_the_queue(self):
        n = self.picked()
        queue = os.path.join(self.root, "mail", "runs")
        os.makedirs(queue, exist_ok=True)
        rid = "2026-11-13-builders-clock-t2-%s-install" % n
        with open(os.path.join(queue, rid + ".md"), "w") as h:
            h.write("---\ntask: clock-t2\n---\n")
        import runnumbers
        number = runnumbers.ensure(self.config())[rid]
        self.held_on(n, {"who": "owner", "run": "R-%d" % number})
        self.loop(NOW + 60)
        self.assertEqual(self.record(n)["status"], "held", "the request still waits")
        import fleetruns
        fleetruns.close(self.config(), rid, "ran, exit 0", None)
        self.loop(NOW + 120)
        self.loop(NOW + 180)
        self.assertEqual(self.record(n)["status"], "open")


for _name in dir(V.Orders):          # this class adds only its own rows
    if _name.startswith("test_") and _name not in NoStages.__dict__:
        setattr(NoStages, _name, None)
for _name in NoStages.__dict__:
    if _name.startswith("test_"):
        setattr(CarriedHolds, _name, None)


if __name__ == "__main__":
    unittest.main()
