#!/usr/bin/env python3
"""The fifth review of #44 (v19.2), through the watcher's own turn().

S1  a clear owed while the monitor was down became a clear that did not take (no lane, the fourth review (1)); when the
    lanes came back, the session was never cleared: it was told of new work and picked a third order in the session.
    A failure for want of a lane ends when the lane is read again, and the clear it stood for is owed then.
S3  the millwright's pane quiet PANE_QUIET_SECONDS read idle, so a session at a prompt, or in a long silent call, was
    typed /clear. Its turn is over only when the Stop hook has let it end since the pane last printed
    (drain-inbox.sh stamps <state_dir>/<stem>.turn-ended).
S4  a stopped agent told once of the work on its list, whose turn then picked nothing, sat idle in that session for
    hours with nothing on Health. Told, then stopped board.stopped_minutes again, it is one finding, kept while it holds.
H1  a filed issue order the millwright marked stuck (its Stop hook asked for an ending) stayed stuck: a mail or issue
    order whose letter is filed is closed by the kit, stuck or not.

    python3 -m unittest discover -s bin/tests -p 'test_v19_2_review44_fifth.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_2_review44_fourth as F4  # noqa: E402
import watched as Wd  # noqa: E402

NOW, MIN = Wd.NOW, Wd.MIN


class Outage(F4.Fourth):
    def test_the_lanes_back_the_session_never_cleared_is_cleared(self):
        a, b = self.new_order(), self.new_order()
        self.board.settle(self.vault, NOW)
        self.beat = NOW
        self.turn(NOW)
        self.assertEqual(self.run_board("pick", a, where="readers").returncode, 0)
        self.L("working")
        self.beat = NOW + MIN
        self.turn(NOW + MIN)
        self.run_board("stuck", a, "--where", "x", "--why", "y", where="readers")
        self.L("working", last=NOW + 2 * MIN)
        self.beat = NOW + 2 * MIN                       # the collector stops: its heartbeat goes stale
        for k in range(4, 76, 4):
            self.turn(NOW + k * MIN)
        self.assertIn("readers", self.loop.read_state(self.config()).get("clear_failed") or [])
        before = len(self.typed_to("readers"))
        for k in range(80, 100, 4):                     # it comes back: the same session, idle
            self.beat = NOW + k * MIN
            cleared = "/clear" in self.typed_to("readers")[before:]
            self.L("idle", session="b" if cleared else "a", t0=NOW + 81 * MIN if cleared else NOW - 60,
                   last=NOW + 82 * MIN if cleared else NOW + 78 * MIN)
            self.turn(NOW + k * MIN)
        typed = self.typed_to("readers")[before:]
        self.assertIn("/clear", typed, typed)
        self.assertNotIn(b, " ".join(typed[:typed.index("/clear")]), "no work told into the uncleared session")
        self.assertEqual(self.loop.read_state(self.config()).get("clear_failed") or [], [])


class WrightQuiet(F4.Millwright):
    def setUp(self):
        super().setUp()
        import theloop
        self.ended = {}
        old = theloop.turn_ended
        self.addCleanup(lambda: setattr(theloop, "turn_ended", old))
        theloop.turn_ended = lambda config, stem: self.ended.get(stem)
        self.worked = {}                # the third review of #45 (4): record.py's stamp of a tool call or a prompt
        old_worked = getattr(theloop, "turn_worked", None)
        self.addCleanup(lambda: setattr(theloop, "turn_worked", old_worked))
        theloop.turn_worked = lambda config, stem: self.worked.get(stem)

    def test_a_quiet_pane_whose_turn_has_not_ended_is_not_cleared(self):
        letter = self.issue("2026-11-30-builders-hook-refuses-a-pick.md")
        self.pane["wright"] = NOW - 600
        self.ended["wright"] = NOW - 600
        self.turn(NOW)
        first = self.mine()[0]
        self.assertEqual(self.run_board("pick", first, where="millwright").returncode, 0)
        self.pane["wright"] = NOW + MIN
        self.turn(NOW + MIN)
        os.rename(letter, os.path.join(self.root, "mail", "issues", "handled", os.path.basename(letter)))
        self.worked["wright"] = NOW + 2 * MIN           # the move is a tool call (the third review of #45, 4)
        self.pane["wright"] = NOW + 2 * MIN             # at a prompt, or in a long silent call: no Stop hook yet
        for k in (3, 5, 8):
            self.turn(NOW + k * MIN)
        self.assertNotIn("/clear", self.typed_to("wright"))
        self.ended["wright"] = NOW + 9 * MIN            # its turn ends; the pane prints as it does
        self.pane["wright"] = NOW + 9 * MIN
        self.turn(NOW + 10 * MIN)
        self.assertNotIn("/clear", self.typed_to("wright"), "the pane printed at the stop: not yet quiet")
        self.turn(NOW + 12 * MIN)
        self.assertIn("/clear", self.typed_to("wright"))

    test_an_issue_order_filed_is_cleared_and_the_next_is_picked = None
    test_an_idle_millwright_is_typed_one_line_for_a_new_issue = None
    test_a_working_pane_is_not_cleared_mid_turn = None


class FiledThenStuck(F4.Millwright):
    def test_a_filed_issue_order_marked_stuck_is_closed(self):
        letter = self.issue("2026-11-30-builders-hook-refuses-a-pick.md")
        self.pane["wright"] = NOW - 600
        self.turn(NOW)
        first = self.mine()[0]
        self.assertEqual(self.run_board("pick", first, where="millwright").returncode, 0)
        os.rename(letter, os.path.join(self.root, "mail", "issues", "handled", os.path.basename(letter)))
        r = self.run_board("stuck", first, "--where", "filed the letter", "--why", "asked for an ending",
                           where="millwright")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + 2 * MIN)
        self.assertEqual(self.status(first), "done")

    test_an_issue_order_filed_is_cleared_and_the_next_is_picked = None
    test_an_idle_millwright_is_typed_one_line_for_a_new_issue = None
    test_a_working_pane_is_not_cleared_mid_turn = None


class ToldOnceThenNothing(F4.Fourth):
    def test_a_stopped_trade_told_once_that_picks_nothing_is_named(self):
        wo = self.new_order()
        self.board.settle(self.vault, NOW)
        for k in range(0, 14, 2):
            self.L("idle", session="s1", last=NOW - 3600)
            self.turn(NOW + k * MIN)
        self.assertEqual(len([x for x in self.typed_to("readers") if wo in x]), 1)
        self.L("working", session="s1", last=NOW + 14 * MIN)     # the turn that line started: nothing picked
        self.turn(NOW + 14 * MIN)
        t = 14
        while t < 60:
            t += 5
            self.L("idle", session="s1", last=NOW + 15 * MIN)
            self.turn(NOW + t * MIN)
        got = [f for f in self.findings() if wo in f]
        self.assertEqual(len(got), 1, self.findings())
        self.assertIn("factory restart readers", got[0])
        self.assertEqual(len([x for x in self.typed_to("readers") if wo in x]), 1, "told once a session still")
        self.assertEqual(self.run_board("pick", wo, where="readers").returncode, 0)
        self.L("working", session="s1", last=NOW + (t + 1) * MIN)
        self.turn(NOW + (t + 1) * MIN)
        self.turn(NOW + (t + 2) * MIN)
        self.assertEqual([f for f in self.findings() if wo in f and "told" in f], [])


if __name__ == "__main__":
    unittest.main()
