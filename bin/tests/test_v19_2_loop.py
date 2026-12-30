#!/usr/bin/env python3
"""v19.2 (K1, K5, K6): the loop. An agent that works orders (trade, inspector, vault, millwright) starts each order with a
clear session, works one order a session, and the kit clears its session when the order ends: held on a link it
filed, stuck, or confirmed done. After a done report the session waits for the verdict: a denial's notes reach the same
session, which works on; past board.verdict_wait_minutes it is cleared, and a later denial returns the order open with
its notes. With nothing open the agent does its housekeeping, registers idle, and is cleared a second time.

A clear is `/clear` typed into the agent's session, then one line naming its job list. Nothing here writes a letter,
and telling an agent changes nothing on the board.

    python3 -m unittest discover -s bin/tests -p 'test_v19_2_loop.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_2_forms as Fm  # noqa: E402

W = Fm.W
NOW = W.NOW
MIN = 60


class Loop(Fm.Forms):
    def setUp(self):
        super().setUp()
        self.write_config(
            '\n[agents.inspector]\ntype = "inspector"\ndir = "inspector"\n'
            '\n[board.may]\ntrade = ["pick", "done", "stuck", "ask", "run", "wait", "idle"]\ninspector = ["rule"]\n')
        os.makedirs(os.path.join(self.root, "inspector"), exist_ok=True)
        import theloop
        self.loop = theloop
        self.typed = []
        self.up = {"builders", "readers", "inspector", "keeper"}

    def run_pass(self, now=NOW):
        # the review of #44 (3): a clear waits for the turn's end; here every session that is up is between turns
        lanes = {s: {"state": "idle", "context_tokens": None, "last_call": now, "subs_running": 0} for s in self.up}
        return self.loop.loop_pass(self.config(), now, send=lambda stem, keys: self.typed.append((stem, keys)),
                                   running=lambda stem: stem in self.up, lanes=lanes)

    def clears(self, stem="builders"):
        return [k for s, k in self.typed if s == stem and k == "/clear"]

    def lines(self, stem="builders"):
        return [k for s, k in self.typed if s == stem and k != "/clear"]

    def b(self, *args):
        r = self.run_board(*args, where="builders")
        self.assertEqual(r.returncode, 0, r.stderr)
        return r


class Endings(Loop):
    def test_held_on_a_link_it_filed_clears_the_session_and_names_the_list(self):
        self.run_pass()                                          # the pass sees the order picked: working
        self.assertEqual(self.clears(), [])
        self.b("wait", self.wo, "--on", self.other, "--where", "the parser")
        self.run_pass(NOW + MIN)
        self.assertEqual(self.clears(), ["/clear"])
        self.assertIn("factory board jobs builders", self.lines()[-1])
        self.run_pass(NOW + 2 * MIN)
        self.assertEqual(self.clears(), ["/clear"], "once")

    def test_stuck_clears_the_session(self):
        self.run_pass()
        self.b("stuck", self.wo, "--where", "the build", "--why", "nothing to name")
        self.run_pass(NOW + MIN)
        self.assertEqual(self.clears(), ["/clear"])

    def test_done_waits_for_the_verdict_and_confirmed_clears(self):
        self.run_pass()
        self.b("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one")
        self.run_pass(NOW + MIN)
        self.assertEqual(self.clears(), [], "the session stays as it is until the verdict")
        self.holding("abc1234", "abc1235", "def5678")
        r = self.run_board("rule", self.wo, "confirm", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.run_pass(NOW + 2 * MIN)
        self.assertEqual(self.clears(), ["/clear"])

    def test_denied_the_notes_reach_the_same_session_which_works_on(self):
        self.run_pass()
        self.b("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one")
        self.run_pass(NOW + MIN)
        r = self.run_board("rule", self.wo, "deny", "--failed", "t2-r1", "the test does not prove r1", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.run_pass(NOW + 2 * MIN)
        self.assertEqual(self.clears(), [])
        self.assertIn("the test does not prove r1", self.lines()[-1])
        self.assertEqual(self.board.load(self.vault).orders[self.wo]["status"], "picked")

    def test_past_the_wait_it_clears_and_a_later_denial_returns_the_order_open(self):
        self.run_pass()
        self.b("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one")
        self.run_pass(NOW + MIN)
        self.run_pass(NOW + 31 * MIN)
        self.assertEqual(self.clears(), ["/clear"], "board.verdict_wait_minutes (30)")
        r = self.run_board("rule", self.wo, "deny", "--failed", "t2-r1", "the test does not prove r1", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        o = self.board.load(self.vault).orders[self.wo]
        self.assertEqual(o["status"], "open", "open again, with its notes")
        self.assertEqual(o["notes"][-1], "1. t2-r1, exercises, at store/x.py:1: the test does not prove r1")

    def test_the_default_wait(self):
        self.assertEqual(self.config().board["verdict_wait_minutes"], 30)


class Idle(Loop):
    def test_after_housekeeping_idle_is_a_second_clear(self):
        self.run_pass(NOW)                         # the second review of #44 (F10): no idle before the first run replayed
        r = self.run_board("idle", "readers", where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.run_pass(NOW + MIN)
        self.assertEqual(self.clears("readers"), ["/clear"])
        self.run_pass(NOW + 2 * MIN)
        self.assertEqual(self.clears("readers"), ["/clear"], "once")

    def test_a_session_that_is_down_is_never_typed_into(self):
        self.up.discard("builders")
        self.run_pass()
        self.b("stuck", self.wo, "--where", "the build", "--why", "nothing to name")
        self.run_pass(NOW + MIN)
        self.assertEqual(self.clears(), [], "it starts clear at its next start")


class NothingElse(Loop):
    def test_the_pass_changes_nothing_on_the_board_and_writes_no_letter(self):
        self.run_pass()
        self.b("stuck", self.wo, "--where", "the build", "--why", "nothing to name")
        import board
        before = [e for e in board.log_entries(self.vault)]
        mail = sorted(os.path.join(d, f) for d, _, fs in os.walk(os.path.join(self.root, "mail")) for f in fs)
        self.run_pass(NOW + MIN)
        self.assertEqual(board.log_entries(self.vault), before)
        self.assertEqual(sorted(os.path.join(d, f) for d, _, fs in os.walk(os.path.join(self.root, "mail")) for f in fs),
                         mail)


if __name__ == "__main__":
    unittest.main()
