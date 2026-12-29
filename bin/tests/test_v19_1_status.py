#!/usr/bin/env python3
"""v19.1 (K2): an order's status is worked out from its links. It waits only on things with a number (a question, a run
request, another order) and moves as the brief's table says, and no other way:

  new -> held | open        the kit: it comes after an order not done / it waits on nothing
  open -> picked            pick
  picked -> held            ask, run, wait: a link filed against it
  held -> open              the kit, each pass: every link resolved
  picked -> reported        done: the commit and a test for each requirement it covers
  reported -> done | picked rule: confirmed / denied, with notes (over board.denial_note_words, a warning)
  picked -> stuck           stuck: nothing can be named
  stuck -> open             free: the owner's

A task is done when its last order is done, a goal when its last task is: worked out, and compared with the state the
record keeps only for a task with at least one order (the owner's call, 2026-11-29). An order held longer than
board.held_limit_hours, and every stuck order, is listed for the owner.

    python3 -m unittest discover -s bin/tests -p 'test_v19_1_status.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_1_record as R  # noqa: E402

board = R.board
NOW = R.NOW
HOUR = 3600


def FAILED(vault, oid):
    """v19.4 (K3): a requirement the order may be denied on, or none for one with none to name."""
    rec = board.load(vault)
    return board.coverable(rec, rec.orders[oid])[:1]


class Status(R.Base):
    def setUp(self):
        super().setUp()
        board.convert(self.vault, now=NOW)

    def order(self, after=(), covers=(), task="p1-t2-builders", agent="builders"):
        return board.add_order(self.vault, task, agent, now=NOW, who="orchestrator", after=list(after), covers=list(covers))

    def status(self, oid):
        return board.load(self.vault).orders[oid]["status"]

    def settle(self, now=NOW):
        return board.settle(self.vault, now)


class EveryRow(Status):
    def test_new_to_open_when_it_waits_on_nothing(self):
        a = self.order()
        self.assertEqual(self.status(a), "new")
        self.assertIn((a, "new", "open"), self.settle())
        self.assertEqual(self.status(a), "open")

    def test_new_to_held_when_it_comes_after_an_order_not_done(self):
        a = self.order()
        b = self.order(after=[a])
        self.settle()
        self.assertEqual((self.status(a), self.status(b)), ("open", "held"))

    def test_open_to_picked_by_pick(self):
        a = self.order()
        self.settle()
        board.pick(self.vault, a, who="builders", now=NOW)
        self.assertEqual(self.status(a), "picked")

    def test_picked_to_held_by_ask_run_and_wait_and_back_to_open_when_resolved(self):
        a, other = self.order(), self.order(task="p1-t1301-builders")
        self.settle()
        board.pick(self.vault, a, who="builders", now=NOW)
        q = board.ask(self.vault, a, "inspector", "Which clock does the store read?", who="builders", now=NOW)
        self.assertEqual(self.status(a), "held")
        self.assertEqual(board.load(self.vault).questions[q]["orders"], [a])
        board.answer(self.vault, q, "The one clock.", who="inspector", now=NOW)
        self.settle()
        self.assertEqual(self.status(a), "open")
        board.pick(self.vault, a, who="builders", now=NOW)
        run = board.file_run(self.vault, a, "run4", who="builders", now=NOW)
        self.assertEqual(self.status(a), "held")
        board.result(self.vault, run, "passed", who="kit", now=NOW)
        self.settle()
        board.pick(self.vault, a, who="builders", now=NOW)
        board.wait(self.vault, a, other, who="builders", now=NOW)
        self.assertEqual(self.status(a), "held")

    def test_picked_to_reported_with_a_test_for_each_requirement_it_covers(self):
        a = self.order(covers=["t2-r1", "t2-r2"])
        self.settle()
        board.pick(self.vault, a, who="builders", now=NOW)
        with self.assertRaises(board.Refused) as e:
            board.report_done(self.vault, a, "abc1234", {"t2-r1": "test_one_commit"}, who="builders", now=NOW)
        self.assertIn("t2-r2", str(e.exception))
        board.report_done(self.vault, a, "abc1234", {"t2-r1": "test_one_commit", "t2-r2": "test_none"},
                          who="builders", now=NOW)
        o = board.load(self.vault).orders[a]
        self.assertEqual((o["status"], o["report"]["commit"]), ("reported", "abc1234"))

    def test_reported_to_done_confirmed_or_back_to_picked_denied_with_notes(self):
        a, b = self.order(), self.order()
        self.settle()
        for o in (a, b):
            board.pick(self.vault, o, who="builders", now=NOW)
            board.report_done(self.vault, o, "abc1234", {}, who="builders", now=NOW)
        self.assertEqual(board.rule(self.vault, a, "confirm", None, who="inspector", now=NOW), [])
        self.assertEqual(self.status(a), "done")
        with self.assertRaises(board.Refused):
            board.rule(self.vault, b, "deny", "", who="inspector", now=NOW, failed=FAILED(self.vault, b))  # says why
        warned = board.rule(self.vault, b, "deny", " ".join(["word"] * 151), who="inspector", now=NOW,
                            failed=FAILED(self.vault, b))     # v19.4 (K3): a denial names what failed
        self.assertTrue(warned and "151" in warned[0], warned)
        o = board.load(self.vault).orders[b]
        self.assertEqual(o["status"], "picked")
        self.assertEqual(len(o["notes"][-1].split()), 151, "accepted whole")

    def test_picked_to_stuck_and_the_owner_frees_it(self):
        a = self.order()
        self.settle()
        board.pick(self.vault, a, who="builders", now=NOW)
        board.stuck(self.vault, a, "the build hangs and nothing names why", who="builders", now=NOW)
        self.assertEqual(self.status(a), "stuck")
        board.free(self.vault, a, who="owner", now=NOW)
        self.assertEqual(self.status(a), "open")

    def test_no_other_move(self):
        a = self.order()
        self.settle()
        for call in (lambda: board.report_done(self.vault, a, "abc1234", {}, who="builders", now=NOW),
                     lambda: board.rule(self.vault, a, "confirm", None, who="inspector", now=NOW),
                     lambda: board.stuck(self.vault, a, "why", who="builders", now=NOW),
                     lambda: board.free(self.vault, a, who="owner", now=NOW)):
            with self.assertRaises(board.Refused) as e:
                call()
            self.assertIn("open", str(e.exception), "the refusal names the status it is in")
        self.assertEqual(self.status(a), "open")


class Links(Status):
    def test_an_order_with_three_links_opens_only_at_the_third(self):
        a, b = self.order(), self.order()
        self.settle()
        board.pick(self.vault, a, who="builders", now=NOW)
        q = board.ask(self.vault, a, "inspector", "One?", who="builders", now=NOW)
        run = board.file_run(self.vault, a, "run9", who="builders", now=NOW)
        board.wait(self.vault, a, b, who="builders", now=NOW)
        board.answer(self.vault, q, "yes", who="inspector", now=NOW)
        self.settle()
        self.assertEqual(self.status(a), "held")
        board.result(self.vault, run, "passed", who="kit", now=NOW)
        self.settle()
        self.assertEqual(self.status(a), "held")
        board.pick(self.vault, b, who="builders", now=NOW)
        board.report_done(self.vault, b, "abc1234", {}, who="builders", now=NOW)
        board.rule(self.vault, b, "confirm", None, who="inspector", now=NOW)
        self.settle()
        self.assertEqual(self.status(a), "open")

    def test_a_loop_is_refused_as_it_is_filed_by_name(self):
        a = self.order()
        b = self.order(after=[a])
        c = self.order(after=[b])
        self.settle()
        board.pick(self.vault, a, who="builders", now=NOW)
        with self.assertRaises(board.Refused) as e:
            board.wait(self.vault, a, c, who="builders", now=NOW)
        for o in (a, b, c):
            self.assertIn(o, str(e.exception))
        self.assertEqual(self.status(a), "picked", "nothing written")
        with self.assertRaises(board.Refused):
            board.add_order(self.vault, "p1-t2-builders", "builders", now=NOW, who="orchestrator", after=["wo999"])

    def test_an_order_waits_only_on_something_with_a_number(self):
        a = self.order()
        self.settle()
        board.pick(self.vault, a, who="builders", now=NOW)
        for bad in ("the inspector", "p1-t2-builders"):
            with self.assertRaises(board.Refused):
                board.wait(self.vault, a, bad, who="builders", now=NOW)


class RollUp(Status):
    def done(self, o):
        board.pick(self.vault, o, who="builders", now=NOW)
        board.report_done(self.vault, o, "abc1234", {}, who="builders", now=NOW)
        board.rule(self.vault, o, "confirm", None, who="inspector", now=NOW)

    def test_a_task_is_done_when_its_last_order_is(self):
        a, b = self.order(), self.order()
        self.settle()
        self.done(a)
        rec = board.load(self.vault)
        self.assertEqual(board.rollup(rec, "p1-t2-builders"), "not done")
        self.done(b)
        self.assertEqual(board.rollup(board.load(self.vault), "p1-t2-builders"), "done")

    def test_a_task_with_no_orders_has_no_worked_out_state(self):
        rec = board.load(self.vault)
        self.assertIsNone(board.rollup(rec, "p1-t1301-builders"))
        self.assertIsNone(board.task_state(rec, "p1-t1301-builders"))     # v19.2 (K8): the count of disagreements went

    def test_a_task_whose_orders_are_done_is_worked_out_done(self):
        a = self.order()
        self.settle()
        self.done(a)
        self.assertEqual(board.task_state(board.load(self.vault), "p1-t2-builders"), "done")   # v19.2 (K8)

    def test_a_goal_rolls_up_over_linked_and_unlinked_tasks(self):
        a = self.order()
        b = self.order(after=[a])
        self.settle()
        self.done(a)
        self.settle()
        rec = board.load(self.vault)
        self.assertEqual(board.goal_rollup(rec, "p1-clock1"), "not done")
        self.done(b)
        self.assertEqual(board.goal_rollup(board.load(self.vault), "p1-clock1"), "done",
                         "p1-t2-builders's orders done; a task with no orders counts by the state it keeps")


class ForTheOwner(Status):
    def test_held_too_long_and_every_stuck_order_is_listed(self):
        a, b, c = self.order(), self.order(), self.order()
        self.settle()
        for o in (a, b, c):
            board.pick(self.vault, o, who="builders", now=NOW)
        board.ask(self.vault, a, "inspector", "?", who="builders", now=NOW)
        board.ask(self.vault, b, "inspector", "?", who="builders", now=NOW + 20 * HOUR)
        board.stuck(self.vault, c, "nothing to name", who="builders", now=NOW)
        listed = board.for_owner(board.load(self.vault), NOW + 25 * HOUR, limit_hours=24)
        self.assertEqual(sorted((x["order"], x["why"]) for x in listed), sorted([(a, "held 25 h"), (c, "stuck")]))


if __name__ == "__main__":
    unittest.main()
