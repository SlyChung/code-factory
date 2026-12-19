#!/usr/bin/env python3
"""v20.4 (K5): a watcher restart does not cost ten idle minutes. After the watcher starts, an agent whose lane already
reads idle is counted from when its turn ended (the Stop hook's stamp, `<drain.state_dir>/<stem>.turn-ended`), where
that is known, not from when the watcher started.

    python3 -m unittest discover -s bin/tests -p 'test_v20_4_restart.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_2_review44_third as R  # noqa: E402

NOW, MIN = R.NOW, R.MIN


class Restart(R.Third):
    def picked_then_ended(self, ended):
        """An order picked and worked; the turn ends at `ended` (the Stop hook's stamp); then the watcher stops."""
        wo = self.new_order()
        self.board.settle(self.vault, NOW)
        self.turn(NOW)
        self.assertEqual(self.pick(wo).returncode, 0)
        self.lane("readers", state="working", last_call=NOW, session="a", session_t0=NOW - 60)
        self.turn(NOW + MIN)
        where = self.drain_dir()
        os.makedirs(where, exist_ok=True)
        stamp = os.path.join(where, "readers.turn-ended")
        open(stamp, "a").close()
        os.utime(stamp, (ended, ended))
        state = self.loop.read_state(self.config())          # the watcher restarts: what it counted is gone
        state.pop("stopped", None)
        self.loop.write_state(self.config(), state)
        return wo

    def drain_dir(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "hooks", "drain_inbox"))
        import drain_settings
        return drain_settings.state_dir(self.config().drain["state_dir"])

    def test_an_agent_idle_twenty_minutes_before_a_restart_is_listened_to_at_the_first_pass(self):
        wo = self.picked_then_ended(NOW + 2 * MIN)
        self.lane("readers", state="idle", last_call=NOW + 2 * MIN, session="a", session_t0=NOW - 60)
        self.turn(NOW + 22 * MIN)
        self.assertEqual(len([k for k in self.typed_to("readers") if wo in k]), 1, self.typed_to("readers"))

    def test_one_idle_two_minutes_is_not(self):
        wo = self.picked_then_ended(NOW + 2 * MIN)
        self.lane("readers", state="idle", last_call=NOW + 2 * MIN, session="a", session_t0=NOW - 60)
        self.turn(NOW + 4 * MIN)
        self.assertEqual([k for k in self.typed_to("readers") if wo in k], [])

    def test_a_turn_end_from_an_earlier_session_is_not_counted(self):
        wo = self.picked_then_ended(NOW - 30 * MIN)              # before this session began
        self.lane("readers", state="idle", last_call=NOW + 2 * MIN, session="a", session_t0=NOW - 60)
        self.turn(NOW + 4 * MIN)
        self.assertEqual([k for k in self.typed_to("readers") if wo in k], [])


if __name__ == "__main__":
    unittest.main()
