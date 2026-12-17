#!/usr/bin/env python3
"""The first-day faults brief (K3): an order's end always leads somewhere.

  told      an order goes stuck with two open orders on the agent's list: cleared and told in one pass
  bound     an ending not followed by a clear and a tell within board.told_minutes (10): Health names the agent, and
            the owner gets one letter
  retried   a clear the session ignores is typed once more at its turn's end; ignored again, Health and one letter;
            a session still at work when the check falls due gets no second clear, and the letter says one was typed
  record    the loop's record of an agent's order that names an order gone (withdrawn, unknown, another agent's) is
            corrected at the next pass

    python3 -m unittest discover -s bin/tests -p 'test_v20_2_order_ends.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_2_review44_fourth as F4  # noqa: E402

NOW, MIN = F4.NOW, F4.MIN


class Ends(F4.Fourth):
    def owner_letters(self, word):
        config = self.config()
        box = os.path.join(config.correspondence, config.owner_mailbox)
        out = []
        for n in sorted(os.listdir(box)) if os.path.isdir(box) else []:
            if n.endswith(".md") and word in n:
                out.append(n)
        return out

    def letter_text(self, word):
        config = self.config()
        box = os.path.join(config.correspondence, config.owner_mailbox)
        with open(os.path.join(box, self.owner_letters(word)[0]), encoding="utf-8") as h:
            return h.read()

    def stuck_with_two_left(self):
        a, b, c = self.new_order(), self.new_order(), self.new_order()
        self.board.settle(self.vault, NOW)
        self.L("idle", last=NOW - 300)
        self.turn(NOW)
        self.assertEqual(self.run_board("pick", a, where="readers").returncode, 0)
        self.L("working", last=NOW + 30)
        self.turn(NOW + MIN)
        r = self.run_board("stuck", a, "--where", "the store", "--why", "cannot tell", where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        return a, b, c

    def test_an_order_gone_stuck_with_two_open_is_cleared_and_told_in_one_pass(self):
        import theloop
        self.stuck_with_two_left()
        self.L("idle", last=NOW + 90)
        self.turn(NOW + 2 * MIN)
        typed = self.typed_to("readers")
        self.assertIn("/clear", typed, typed)
        self.assertIn(theloop.START_LINE % ("readers", "readers"), typed[typed.index("/clear"):])
        self.assertEqual(self.owner_letters("not-told"), [])

    def test_an_ending_left_untold_ten_minutes_is_on_health_with_one_letter(self):
        self.stuck_with_two_left()
        for k in range(2, 31, 2):                            # its turn never ends: nothing can be typed
            self.L("working", last=NOW + k * MIN - 5)
            self.turn(NOW + k * MIN)
            if k == 10:
                self.assertEqual(self.owner_letters("not-told"), [], "nine minutes in, nothing yet")
        self.assertTrue(any("has not been cleared and told" in w for w in self.findings()), self.findings())
        self.assertEqual(len(self.owner_letters("not-told")), 1)

    def test_a_clear_the_session_ignores_is_tried_once_more_then_on_health_with_one_letter(self):
        os.environ.pop("FAKE_TMUX_STAMPS", None)    # v20.3 (K1): the clear does not take: no new session
        self.stuck_with_two_left()
        for k in range(2, 40, 2):                            # idle, in the same session, never a call after the clear
            self.L("idle", session="a", last=NOW + 90)
            self.turn(NOW + k * MIN)
        self.assertEqual(self.typed_to("readers").count("/clear"), 2, self.typed_to("readers"))
        self.assertTrue(any("did not take" in w for w in self.findings()), self.findings())
        self.assertEqual(len(self.owner_letters("clear-did-not-take")), 1)
        self.assertIn("twice", self.letter_text("clear-did-not-take"))

    def test_a_clear_not_tried_again_because_its_turn_ran_on_is_told_as_one_clear(self):
        os.environ.pop("FAKE_TMUX_STAMPS", None)    # v20.3 (K1): the clear does not take: no new session
        self.stuck_with_two_left()
        self.L("idle", session="a", last=NOW + 90)
        self.turn(NOW + 2 * MIN)
        for k in range(4, 40, 2):                            # at work in the same session: no second clear is typed
            self.L("working", session="a", last=NOW + 90)
            self.turn(NOW + k * MIN)
        self.assertEqual(self.typed_to("readers").count("/clear"), 1, self.typed_to("readers"))
        self.assertEqual(len(self.owner_letters("clear-did-not-take")), 1)
        text = self.letter_text("clear-did-not-take")
        self.assertNotIn("twice", text)
        self.assertIn("once", text)

    def test_a_record_naming_an_order_gone_is_corrected(self):
        import theloop
        self.turn(NOW)
        st = theloop.read_state(self.config())
        st.setdefault("agents", {})["readers"] = {"order": "wo-gone", "phase": "working", "since": NOW - 3600}
        theloop.write_state(self.config(), st)
        self.turn(NOW + MIN)
        self.assertNotIn("readers", theloop.read_state(self.config()).get("agents") or {})


if __name__ == "__main__":
    unittest.main()
