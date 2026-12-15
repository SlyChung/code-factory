#!/usr/bin/env python3
"""The first-day faults brief (K2): without the monitor's lanes the loop still tells and clears.

On the first afternoon the collector's heartbeat stopped, `read_lanes` read nothing, and the loop typed no clear and
told no idle agent its next order for about 35 minutes. The kit has its own evidence that a turn has ended: the tmux
pane (quiet PANE_QUIET_SECONDS) and the Stop hook's stamp since it last printed, which the millwright's lane has used
since the fourth review of #44. With no monitor lanes at all, every list-working agent gets that lane.

  told      an idle trade whose order ended, with work left on its list, is cleared and told in one pass
  mid-turn  a session whose pane still prints is never typed into
  unread    an agent whose pane cannot be read is left alone, and Health names it

    python3 -m unittest discover -s bin/tests -p 'test_v20_2_no_lanes.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_2_review44_fourth as F4  # noqa: E402

NOW, MIN = F4.NOW, F4.MIN


class Frozen(F4.Fourth):
    def setUp(self):
        super().setUp()
        self.beat = NOW - 10 * MIN                   # the collector stopped before the test began; its rows stay
        self.ended = {}
        import theloop
        old = theloop.turn_ended
        self.addCleanup(lambda: setattr(theloop, "turn_ended", old))
        theloop.turn_ended = lambda config, stem: self.ended.get(stem)

    def ended_stuck_with_one_left(self):
        a, b = self.new_order(), self.new_order()
        self.board.settle(self.vault, NOW)
        self.pane["readers"], self.ended["readers"] = NOW - 600, NOW - 590
        self.turn(NOW)
        self.assertEqual(self.run_board("pick", a, where="readers").returncode, 0)
        self.pane["readers"] = NOW + MIN                  # it works the order
        self.turn(NOW + MIN)
        r = self.run_board("stuck", a, "--where", "the store", "--why", "cannot tell", where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        return a, b

    def test_an_idle_trade_whose_order_ended_is_cleared_and_told_in_one_pass(self):
        import theloop
        self.ended_stuck_with_one_left()
        self.pane["readers"], self.ended["readers"] = NOW + 2 * MIN, NOW + 2 * MIN + 5     # its turn ended
        self.turn(NOW + 5 * MIN)
        typed = self.typed_to("readers")
        self.assertIn("/clear", typed, typed)
        self.assertIn(theloop.START_LINE % ("readers", "readers"), typed[typed.index("/clear"):])

    def test_a_session_whose_pane_still_prints_is_not_typed_into(self):
        self.ended_stuck_with_one_left()
        before = len(self.typed_to("readers"))
        for k in range(3, 30, 3):
            self.pane["readers"] = NOW + k * MIN - 10         # still printing: its turn runs
            self.turn(NOW + k * MIN)
        self.assertEqual(self.typed_to("readers")[before:], [])

    def test_an_agent_whose_pane_cannot_be_read_is_left_alone_and_named(self):
        self.ended_stuck_with_one_left()
        self.pane.pop("readers")                              # tmux cannot say when it last printed
        before = len(self.typed_to("readers"))
        self.turn(NOW + 5 * MIN)
        self.assertEqual(self.typed_to("readers")[before:], [])
        self.assertTrue(any("pane cannot be read" in w for w in self.findings("readers")), self.findings("readers"))


if __name__ == "__main__":
    unittest.main()
