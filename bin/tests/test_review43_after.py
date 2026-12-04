#!/usr/bin/env python3
"""The second review of #43 (v19.1), finding 4: K2's "an order that comes after another not done is held" was applied
by settle() alone, which nothing outside the tests calls. Live orders take their status from sync_order, through the
floor's put_floor_orders, and it mapped the stage alone; `factory board add order --after` set `after` once the status
was already worked out. So the second order of a sequence showed open in the job lists while the first was unfinished.

Now the order is filed with what it comes after before its status is first worked out, sync_order holds an order
while anything it waits on is unresolved (an order not done, a question unanswered, a run request with no result), and
a write that resolves one releases the orders it held. Through the real floor path, not settle().

v19.2: the release is the loop's pass (settle, which tells the agent the order is free, K3), not the write: the
order stays held through the floor's writes until that pass, then is open on its agent's list.

    python3 -m unittest discover -s bin/tests -p 'test_review43_after.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetwatch as W  # noqa: E402
import test_v19_1_commands as C  # noqa: E402


class After(C.Board):
    def add(self, *more):
        r = self.run_board("add", "order", "clock-t2", "builders", *more, where="orchestrator")
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.split()[0]

    def status(self, oid):
        return self.board.load(self.vault).orders[oid]["status"]

    def test_an_order_after_another_is_held_until_it_is_done(self):
        import floor
        first = self.add()
        second = self.add("--after", first)
        self.assertEqual(self.status(first), "open")
        self.assertEqual(self.status(second), "held")
        jobs = self.run_board("jobs", "builders", where="builders").stdout
        self.assertIn("%s · held" % second, jobs)
        self.assertIn("waits on %s" % first, jobs)
        floor.move(self.config(), second, "code out", "kit", now=W.NOW)          # the trade starts it all the same
        self.assertEqual(self.status(second), "held", "the floor's stage does not lift what it comes after")
        floor.move(self.config(), first, "code out", "kit", now=W.NOW)
        floor.move(self.config(), first, "code done", "kit", now=W.NOW)
        self.assertEqual(self.status(first), "reported")
        self.assertEqual(self.status(second), "held")
        self.board.orders_done(self.vault, "clock-t2", now=W.NOW)              # `done accepted`
        self.assertEqual(self.status(first), "done")
        self.assertEqual(self.status(second), "held", "v19.2: until the loop's pass")
        self.board.settle(self.vault, W.NOW)
        self.assertEqual(self.status(second), "open", "freed by the loop's pass, and told")

    def test_a_question_filed_on_a_picked_order_keeps_it_held_through_the_floor(self):
        import floor
        oid = self.add()
        floor.move(self.config(), oid, "code out", "kit", now=W.NOW)
        self.assertEqual(self.status(oid), "picked")
        qid = self.board.ask(self.vault, oid, "keeper", "which store?", who="builders", now=W.NOW)
        self.assertEqual(self.status(oid), "held")
        floor.move(self.config(), oid, "code out", "kit", now=W.NOW + 60)       # the floor's pass writes it again
        self.assertEqual(self.status(oid), "held")
        self.board.answer(self.vault, qid, "the tick store", who="keeper", now=W.NOW + 120)
        self.assertEqual(self.status(oid), "held", "v19.2: until the loop's pass")
        self.board.settle(self.vault, W.NOW + 180)
        self.assertEqual(self.status(oid), "open")


if __name__ == "__main__":
    unittest.main()
