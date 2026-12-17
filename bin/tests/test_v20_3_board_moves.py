#!/usr/bin/env python3
"""v20.3 (K2): a board verb moves only what is its own to move.

Until v20.3 `_move` checked that the move was in MOVES, not that the verb named was the one that takes it, so `pick`
on a reported order took reported -> picked (the move a denial takes) and the order could never be ruled. And pick,
stuck, done, ask, wait and idle took any agent's order or name.

  verbs     each wrong pair of verb and status is refused with one line naming the verb that takes the move
  owners    one trade's verbs on another's order are refused; idle names only the caller; the owner may
  catch-up  an order a stray pick left picked goes back to reported, once; `factory check` names it before

    python3 -m unittest discover -s bin/tests -p 'test_v20_3_board_moves.py'
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_2_forms as Fm  # noqa: E402

NOW = Fm.W.NOW


class Moves(Fm.Forms):
    """self.wo is picked by builders (Forms), covering clock-t2-r1; self.other is open, builders'."""

    def reported(self):
        r = self.form("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one_commit")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.order()["status"], "reported")

    def refused(self, r, *words):
        self.assertNotEqual(r.returncode, 0, r.stdout)
        lines = [ln for ln in r.stderr.splitlines() if ln.strip()]
        self.assertEqual(len(lines), 1, r.stderr)
        for w in words:
            self.assertIn(w, lines[0])


class VerbAndStatus(Moves):
    def test_pick_on_a_reported_order_is_refused_and_it_stays_reported(self):
        self.reported()
        self.refused(self.form("pick", self.wo), "reported", "pick does not move it", "rule")
        self.assertEqual(self.order()["status"], "reported")

    def test_each_wrong_pair_is_refused_with_one_line(self):
        cases = [("pick", self.wo, "picked"), ("done", self.other, "open"),
                 ("stuck", self.other, "open")]
        for verb, oid, status in cases:
            with self.subTest(verb=verb, status=status):
                args = {"done": ["--commit", "abc1234"], "stuck": ["--where", "the build", "--why", "nothing"]}
                self.refused(self.form(verb, oid, *args.get(verb, [])), status)
        self.reported()
        for verb, args in (("stuck", ["--where", "the build", "--why", "nothing"]),
                           ("done", ["--commit", "abc1234", "--test", "clock-t2-r1=test_one_commit"]),
                           ("pick", [])):
            with self.subTest(verb=verb, status="reported"):
                self.refused(self.form(verb, self.wo, *args), "reported")
        self.assertEqual(self.order()["status"], "reported")

    def test_every_move_names_the_verbs_that_take_it(self):
        import board
        self.assertEqual(sorted(board.MOVES), sorted(board.MOVED_BY))
        o = {"id": self.wo, "status": "reported"}
        with self.assertRaises(board.Refused) as e:
            board._move(dict(o), "picked", "pick", NOW)
        self.assertIn("rule", str(e.exception))
        board._move(dict(o), "picked", "rule", NOW)


class TheCallersOwn(Moves):
    def test_one_trade_s_verbs_on_another_s_order_are_refused(self):
        def readers(*a):
            return self.run_board(*a, where="readers")
        self.refused(readers("pick", self.other), "builders's order", "readers")
        self.refused(readers("stuck", self.wo, "--where", "the build", "--why", "nothing"), "builders's order")
        self.refused(readers("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=t"), "builders's order")
        self.refused(readers("ask", self.wo, "--to", "keeper", "--question", "Which?", "--where", "the store"),
                     "builders's order")
        self.refused(readers("wait", self.wo, "--on", self.other, "--where", "the parser"), "builders's order")
        self.assertEqual(self.order()["status"], "picked")
        self.assertEqual(self.order(self.other)["status"], "open")

    def test_idle_names_only_the_caller(self):
        self.refused(self.run_board("idle", "builders", where="readers"), "an agent says only itself idle")

    def test_the_owner_may(self):
        r = self.run_board("stuck", self.wo, "--where", "the build", "--why", "nothing", session=False)
        self.assertEqual(r.returncode, 0, r.stderr)


class CatchUp(Moves):
    def stray_pick(self):
        """As v20.2 let it: `pick` on a reported order, written as its pick was."""
        import board
        self.reported()

        def apply(rec, o):
            o["status"], o["since"] = "picked", NOW + 60
        board._order_change(self.vault, self.wo, "builders", NOW + 60, "pick", apply)
        self.assertEqual(self.order()["status"], "picked")

    def test_the_catch_up_puts_a_stray_pick_back_to_reported_once(self):
        import board
        self.stray_pick()
        self.assertEqual(board.unpick_reported(self.vault, NOW + 120), [self.wo])
        self.assertEqual(self.order()["status"], "reported")
        self.assertEqual(board.unpick_reported(self.vault, NOW + 180), [], "run twice, it changes nothing")
        self.assertEqual(self.order()["status"], "reported")

    def test_factory_check_names_an_order_no_ruling_can_reach(self):
        import board
        import fleetcheck
        self.stray_pick()
        found = [w for k, w in fleetcheck.check_tasks(self.config()) if k == "order.unruled"]
        self.assertEqual(len(found), 1, found)
        self.assertIn(self.wo, found[0])
        board.unpick_reported(self.vault, NOW + 120)
        self.assertEqual([w for k, w in fleetcheck.check_tasks(self.config()) if k == "order.unruled"], [])

    def test_a_later_change_that_moves_nothing_keeps_the_stray_named(self):
        """The review of #53: a later log entry for the order that changes no status reset the flag."""
        import board
        self.stray_pick()

        def touch(rec, o):
            o["where"] = "the parser"
        board._order_change(self.vault, self.wo, "owner", NOW + 90, "floor", touch)
        self.assertEqual(self.order()["status"], "picked")
        self.assertEqual(board.picked_from_reported(self.vault), [self.wo])

    def test_a_reported_order_picked_by_a_ruling_is_no_stray(self):
        import board
        self.reported()
        self.assertEqual(board.picked_from_reported(self.vault), [])


if __name__ == "__main__":
    unittest.main()
