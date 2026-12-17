#!/usr/bin/env python3
"""v20.3 (K5): an order a spec change overturned can be retired.

Until v20.3 the planner could withdraw only an order stuck by denials, and the orders after a withdrawn order stayed
held for good, on both withdrawal paths. Now the planner withdraws an order nobody has picked, naming what replaces
it; the orders after it follow its replacement; a withdrawal that would strand an order refuses and names it; a
picked order is not withdrawn from under its agent; and a requirement the withdrawn order covered that no order
covers now is named, not dropped.

  chain      three orders, each after the one before: withdrawn at the first, then at the second
  picked     a picked order is refused
  strand     a replacement that comes after the order's follower is refused, naming it
  covers     a requirement left uncovered is named
  stuck      an order stuck by denials, withdrawn as before, its followers follow too

    python3 -m unittest discover -s bin/tests -p 'test_v20_3_withdraw.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_1_commands as C  # noqa: E402

NOW = C.W.NOW


class Withdraw(C.Board):
    def setUp(self):
        super().setUp()
        self.write_config('\n[board.may]\ntrade = ["pick", "done", "stuck", "ask", "run", "wait", "idle"]\n')

    def add(self, *extra, covers=None):
        args = ["add", "order", "clock-t2", "builders"] + list(extra)
        if covers:
            args += ["--covers", covers]
        r = self.run_board(*args, where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.split()[0]

    def chain(self):
        a = self.add(covers="clock-t2-r1")
        b = self.add("--after", a)
        c = self.add("--after", b)
        self.board.settle(self.vault, NOW)
        return a, b, c

    def withdraw(self, oid, by):
        return self.run_board("withdraw", oid, "--replaced-by", by, where="planner")

    def status(self, oid):
        return self.board.load(self.vault).orders[oid]["status"]

    def done(self, oid):
        """The order done, as a ruling would leave it (the test's own shortcut)."""
        def apply(rec, o):
            o["status"], o["since"] = "done", NOW + 60
        self.board._order_change(self.vault, oid, "kit", NOW + 60, "rule confirm", apply)


class Chain(Withdraw):
    def test_withdrawn_at_the_first_the_rest_follow_its_replacement(self):
        a, b, c = self.chain()
        a2 = self.add(covers="clock-t2-r1")
        r = self.withdraw(a, a2)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.status(a), "withdrawn")
        self.board.settle(self.vault, NOW + 30)
        self.assertEqual((self.status(b), self.status(c)), ("held", "held"))
        self.done(a2)
        self.board.settle(self.vault, NOW + 90)
        self.assertEqual((self.status(b), self.status(c)), ("open", "held"))

    def test_withdrawn_at_the_second_the_third_follows_its_replacement(self):
        a, b, c = self.chain()
        b2 = self.add("--after", a)
        self.board.settle(self.vault, NOW + 10)
        r = self.withdraw(b, b2)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.done(a)
        self.board.settle(self.vault, NOW + 90)
        self.assertEqual((self.status(b2), self.status(c)), ("open", "held"))
        self.done(b2)
        self.board.settle(self.vault, NOW + 120)
        self.assertEqual(self.status(c), "open")


class NotFromUnderItsAgent(Withdraw):
    def test_a_picked_order_is_not_withdrawn(self):
        a = self.add()
        self.board.settle(self.vault, NOW)
        r = self.run_board("pick", a, where="builders")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.withdraw(a, self.add())
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("not withdrawn from under its agent", r.stderr)
        self.assertEqual(self.status(a), "picked")


class Strand(Withdraw):
    def test_a_withdrawal_that_would_strand_an_order_refuses_and_names_it(self):
        a, b, c = self.chain()
        a2 = self.add("--after", b)                # the replacement comes after a's own follower
        r = self.withdraw(a, a2)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("would strand %s" % b, r.stderr)
        self.assertEqual(self.status(a), "open")


class Covers(Withdraw):
    def pair(self, covers=None):
        """`add order` issues an order's two halves (tests, then code: the default tests_and_code = "two")."""
        args = ["add", "order", "clock-t2", "builders"] + (["--covers", covers] if covers else [])
        r = self.run_board(*args, where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.split()[:2]

    def test_a_covered_requirement_left_uncovered_is_named(self):
        (a, a_code), (a2, a2_code) = self.pair(covers="clock-t2-r1"), self.pair()
        self.board.settle(self.vault, NOW)
        r = self.withdraw(a, a2)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("warning", r.stdout)          # its code half still covers it
        r = self.withdraw(a_code, a2_code)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("warning: %s covered clock-t2-r1" % a_code, r.stdout)
        self.assertIn("no order of clock-t2 covers it now", r.stdout)

    def test_a_requirement_the_replacement_covers_is_not_named(self):
        a = self.add(covers="clock-t2-r1")
        a2 = self.add(covers="clock-t2-r1")
        r = self.withdraw(a, a2)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("warning", r.stdout)


class Stuck(Withdraw):
    def test_an_order_stuck_by_denials_withdrawn_its_followers_follow_too(self):
        a, b, c = self.chain()

        def apply(rec, o):
            o["status"], o["stuck"], o["stuck_by"], o["picked_at"] = "stuck", "denied twice", "rule", NOW
        self.board._order_change(self.vault, a, "inspector", NOW + 5, "rule deny", apply)
        a2 = self.add()
        r = self.withdraw(a, a2)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.done(a2)
        self.board.settle(self.vault, NOW + 90)
        self.assertEqual(self.status(b), "open")


if __name__ == "__main__":
    unittest.main()
