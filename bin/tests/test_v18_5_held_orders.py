#!/usr/bin/env python3
"""v18.5 addendum (K9): the record says which order is held, and on whom. An order named by a waiting run request, or
by a letter owed a reply, is held: the record says so and on whom (the owner, a design session, or an agent); its
stage does not change. A held order's stall is never poked to its trade. When the hold lifts it waits on its trade
again and its stall clock starts fresh. A hold naming only the task holds the task as today, and no order.

    python3 -m unittest discover -s bin/tests -p 'test_v18_5_held_orders.py'
"""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v18_2_floor_pass as F  # noqa: E402

NOW = F.NOW
HOUR = 3600


def run_request(wo, task="p1-t2-builders"):
    return {"id": "2026-11-13-builders-%s-%s-ci" % (task, wo), "task": task, "wo": wo, "purpose": "x", "date": "2026-11-13"}


def letter(box, wo, task="p1-t2-builders"):
    return {"box": box, "name": "2026-11-13-builders-%s-%s-which-bound.md" % (task, wo or "x"), "task": task,
            "date": "2026-11-13", "sender": "builders", "wo": wo, "subject": "which bound"}


class HeldOrders(F.Floor):
    def first_order_out(self):
        n = self.issue()
        self.work_order(n)
        self.floor_pass()
        self.poked = []
        return n

    def with_holds(self, owed=(), waiting=(), now=NOW, gate_shut=False):
        import fleetwatch
        import taskholds
        with mock.patch.object(taskholds, "inputs", lambda config, t: (list(owed), list(waiting))), \
                mock.patch.object(fleetwatch, "gate_is_shut", lambda config, t: gate_shut):
            return self.floor_pass(now=now)

    def to(self, stem):
        return [p for p in self.poked if p[0] == stem]

    def test_a_waiting_request_holds_it_on_the_owner_and_no_stall_poke(self):
        n = self.first_order_out()
        self.with_holds(waiting=[run_request(n)], now=NOW + HOUR)
        o = self.order(n)
        self.assertEqual(o["stage"], "tests out", "its stage does not change")
        self.assertEqual((o["held"]["on"], o["waits_on"]), ("owner", "owner"))
        self.with_holds(waiting=[run_request(n)], now=NOW + 25 * HOUR)
        self.assertEqual(self.to("builders"), [], "no stall poke while held")

    def test_the_request_runs_and_it_waits_on_the_trade_again_its_clock_fresh(self):
        n = self.first_order_out()
        self.with_holds(waiting=[run_request(n)], now=NOW + HOUR)
        self.with_holds(now=NOW + 20 * HOUR)                    # it ran: the queue no longer has it
        o = self.order(n)
        self.assertNotIn("held", o)
        self.assertEqual(o["waits_on"], "builders")
        self.with_holds(now=NOW + 30 * HOUR)
        self.assertEqual(self.to("builders"), [], "the clock started again at the release")
        self.with_holds(now=NOW + 45 * HOUR)
        self.assertEqual(len(self.to("builders")), 1, self.poked)

    def test_a_letter_owed_a_reply_holds_it_on_the_letter_s_reader(self):
        n = self.first_order_out()
        self.with_holds(owed=[letter("keeper", n)], now=NOW + HOUR)          # the fixture's vault
        self.assertEqual((self.order(n)["held"]["on"], self.order(n)["held"]["who"]), ("agent", "keeper"))
        self.with_holds(owed=[letter("claude_design", n)], now=NOW + 2 * HOUR)
        self.assertEqual(self.order(n)["held"]["on"], "design")

    def test_a_hold_naming_only_the_task_holds_no_order(self):
        n = self.first_order_out()
        self.with_holds(owed=[letter("keeper", None)], now=NOW + HOUR)
        self.assertNotIn("held", self.order(n))
        self.assertEqual(self.order(n)["waits_on"], "builders")


class FreeOrder(HeldOrders):
    """K10: when an order becomes held and its trade has another that is free, the kit says so to the trade, once."""

    def two(self, trade2="builders"):
        a = self.issue()
        self.work_order(a)
        b = self.issue(trade=trade2)
        self.work_order(b, trade=trade2)
        self.floor_pass()
        self.poked = []
        return a, b

    def lines(self, stem="builders"):
        return [p[1] for p in self.poked if p[0] == stem and "is free" in p[1]]

    def test_one_line_naming_the_free_order_not_repeated(self):
        a, b = self.two()
        self.with_holds(waiting=[run_request(a)], now=NOW + HOUR)
        self.assertEqual(len(self.lines()), 1, self.poked)
        self.assertIn(b, self.lines()[0])
        self.assertIn("%s (p1-t2-builders) is held on the owner" % a, self.lines()[0])
        self.with_holds(waiting=[run_request(a)], now=NOW + 2 * HOUR)
        self.assertEqual(len(self.lines()), 1, "once per hold")

    def test_none_when_the_second_is_held_too(self):
        a, b = self.two()
        self.with_holds(waiting=[run_request(a), run_request(b)], now=NOW + HOUR)
        self.assertEqual(self.lines(), [])

    def test_none_when_the_second_is_another_trade_s(self):
        a, b = self.two(trade2="readers")
        self.with_holds(waiting=[run_request(a)], now=NOW + HOUR)
        self.assertEqual(self.lines("builders") + self.lines("readers"), [])

    def test_none_with_the_gate_shut(self):
        a, b = self.two()
        self.with_holds(waiting=[run_request(a)], now=NOW + HOUR, gate_shut=True)
        self.assertEqual(self.lines(), [])


class OnHealth(HeldOrders):
    def test_a_held_order_shows_with_whom_it_waits_on(self):
        import datetime
        import floor
        n = self.first_order_out()
        self.with_holds(waiting=[run_request(n)], now=NOW + HOUR)
        got = floor.health_at(floor.folder(self.config()), 24, datetime.timezone.utc, NOW + 2 * HOUR)
        self.assertEqual([(h["order"], h["task"], h["on"], h["who"]) for h in got["held"]],
                         [(n, "p1-t2-builders", "owner", "owner")])


class RealFiles(HeldOrders):
    """The review of #39, item 1: holds read from real files through the real readers (taskholds.inputs, not a stand-in),
    whose order numbers come back as numbers. A question letter naming the order holds it on its reader; a waiting run
    request naming it holds it on the owner; the order's own work-order letter, in its trade's mailbox, never holds it."""

    def question(self, n, box="keeper", task="p1-t2-builders", trade="builders"):
        return self.put(box, "2026-11-13-%s-%s-which-bound.md" % (trade, F.short(n)),
                        [("From", trade), ("To", box), ("Asking for", "a decision"), ("Task", task),
                         ("Subject", "which bound")], "Which bound applies?\n")

    def run_waiting(self, n, task="p1-t2-builders", trade="builders"):
        import test_fleetruns as R
        folder = os.path.join(self.root, "mail", "runs")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "2026-11-13-%s-%s-ci.md" % (trade, F.short(n)))
        with open(path, "w") as h:
            import getpass
            cwd = os.path.join(self.root, self.config().agents[trade]["dir"])
            os.makedirs(cwd, exist_ok=True)
            h.write(R.request(task=task, wo=F.short(n)[2:], sender=trade, cwd=cwd, user=getpass.getuser()))
        return path

    def test_a_question_letter_naming_the_order_holds_it_on_its_reader(self):
        n = self.first_order_out()
        self.question(n)
        self.floor_pass(now=NOW + HOUR)
        held = self.order(n).get("held")
        self.assertIsNotNone(held, "the letter names %s; the order is held" % n)
        self.assertEqual((held["on"], held["who"]), ("agent", "keeper"))

    def test_a_waiting_run_request_naming_the_order_holds_it_on_the_owner(self):
        n = self.first_order_out()
        self.run_waiting(n)
        self.floor_pass(now=NOW + HOUR)
        held = self.order(n).get("held")
        self.assertIsNotNone(held)
        self.assertEqual((held["on"], held["who"]), ("owner", "owner"))

    def test_a_plain_dispatched_order_is_not_held_and_still_draws_its_stall_poke(self):
        n = self.first_order_out()
        self.floor_pass(now=NOW + HOUR)
        self.assertNotIn("held", self.order(n), "its own work-order letter does not hold it")
        self.floor_pass(now=NOW + 25 * HOUR)
        self.assertEqual(len(self.to("builders")), 1, self.poked)

    def test_a_letter_in_the_trade_s_own_mailbox_never_holds_its_order(self):
        n = self.first_order_out()
        self.question(n, box="builders", trade="orchestrator")
        self.floor_pass(now=NOW + HOUR)
        self.assertNotIn("held", self.order(n))

    def test_the_free_order_line_reaches_the_trade_end_to_end(self):
        a = self.issue()
        self.work_order(a)
        b = self.issue()
        self.work_order(b)
        self.floor_pass()
        self.poked = []
        self.question(a)
        import fleetwatch
        with mock.patch.object(fleetwatch, "gate_is_shut", lambda config, t: False):     # the meter: the gate open
            self.floor_pass(now=NOW + HOUR)
        lines = [p[1] for p in self.poked if p[0] == "builders" and "is free" in p[1]]
        self.assertEqual(len(lines), 1, self.poked)
        self.assertIn("%s (p1-t2-builders) is held on keeper; %s (p1-t2-builders) is free: take it up" % (a, b), lines[0])

    def test_the_hold_lifts_when_the_letter_is_handled(self):
        n = self.first_order_out()
        path = self.question(n)
        self.floor_pass(now=NOW + HOUR)
        self.assertIn("held", self.order(n))
        os.makedirs(os.path.join(self.root, "mail", "keeper", "handled"), exist_ok=True)
        os.rename(path, os.path.join(self.root, "mail", "keeper", "handled", os.path.basename(path)))
        self.floor_pass(now=NOW + 2 * HOUR)
        self.assertNotIn("held", self.order(n))
        self.assertEqual(self.order(n)["waits_on"], "builders")


class TheTradesPage(unittest.TestCase):
    def test_the_trade_no_longer_writes_that_an_order_is_held(self):
        with open(os.path.join(os.path.dirname(os.path.dirname(HERE)), "agents", "trade", "charter.md")) as h:
            text = " ".join(h.read().replace("**", "").split())
        self.assertNotIn("the order is held", text)
        self.assertEqual(text.count("the task ID and the order's number in the filename"), 0)   # v19.2: the form names it


for _name in [n for n in dir(F.Floor) if n.startswith("test_")]:     # its own tests, not the fixture's again
    for _cls in (HeldOrders, FreeOrder, OnHealth, RealFiles):
        setattr(_cls, _name, None)
for _name in [n for n in dir(HeldOrders) if n.startswith("test_")]:
    for _cls in (FreeOrder, OnHealth, RealFiles):
        if _name not in _cls.__dict__:
            setattr(_cls, _name, None)
del _cls, _name


if __name__ == "__main__":
    unittest.main()


class ParkItAndMoveOn(unittest.TestCase):
    """K11: the three rules for a trade with an order held, a page's (no hook can see them), and K10.4's order."""

    def test_the_page_holds_the_three_rules_and_the_counts(self):
        path = os.path.join(os.path.dirname(os.path.dirname(HERE)), "method", "how-the-factory-works.md")
        with open(path) as h:
            text = h.read()
        self.assertLess(len(text.split()), 2000)
        section = text.split("## Park it and move on", 1)[1].split("\n## ", 1)[0]
        flat = " ".join(section.replace("**", "").split())
        for rule in ("Ask first.", "list what it needs from anyone else, every run and every question, and file them "
                     "together before writing anything", "Then start the part that needs none of them.",
                     "Park clean.", "A held order leaves the repository's tree clean", "the form's `--where` says where it "
                     "stopped", "Never wait on a hold. File its form and stop",     # v19.2's second review (F4)
                     "An order whose hold has lifted comes before starting a new one."):
            self.assertIn(rule, flat)
