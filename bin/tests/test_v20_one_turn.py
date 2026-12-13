#!/usr/bin/env python3
"""V20 (K3): one notion of an agent's turn being over. The loop (theloop) judged it by the lane: idle, and none of
the agent's subagents running; the watcher's other passes (fleetwatch.idle: the morning pass, the notices, the roll
call) by no tool call for three minutes, which reads a long quiet call mid-turn as over, and gave the millwright a
lane of its own from its pane alone (with_millwright_lanes) where the loop waits for the Stop hook (pane_lanes). Now
one: fleetwatch.turn_over, and the millwright's lane from theloop.pane_lanes for both.

    python3 -m unittest discover -s bin/tests -p 'test_v20_one_turn.py'
"""
import os
import re
import shutil
import sys
import tempfile
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
sys.path.insert(0, BIN)
NOW = 1_800_000_000.0


class Idle(unittest.TestCase):

    def test_a_lane_mid_turn_is_not_idle_however_long_since_its_last_call(self):
        import fleetwatch
        self.assertFalse(fleetwatch.idle({"state": "working", "last_call": NOW - 600}, NOW))

    def test_a_subagent_running_is_not_idle(self):
        import fleetwatch
        self.assertFalse(fleetwatch.idle({"state": "idle", "subs_running": 1, "last_call": NOW - 600}, NOW))

    def test_a_turn_ended_is_idle(self):
        import fleetwatch
        self.assertTrue(fleetwatch.idle({"state": "idle", "subs_running": 0, "last_call": NOW - 30}, NOW))

    def test_no_lane_is_left_to_its_session(self):
        import fleetwatch
        self.assertTrue(fleetwatch.idle(None, NOW))


class Millwright(unittest.TestCase):

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.config = types.SimpleNamespace(agents={"keeper": {"type": "millwright"}}, drain={"state_dir": self.d})

    def test_a_quiet_pane_with_no_turn_ended_is_working_for_the_watcher_too(self):
        import fleetwatch
        lanes = fleetwatch.with_millwright_lanes(self.config, {}, lambda stem: NOW - 600, now=NOW)
        self.assertFalse(fleetwatch.idle(lanes.get("keeper"), NOW))

    def test_a_turn_the_stop_hook_ended_is_idle(self):
        import fleetwatch
        stamp = os.path.join(self.d, "keeper.turn-ended")
        open(stamp, "w").close()
        os.utime(stamp, (NOW - 590, NOW - 590))
        lanes = fleetwatch.with_millwright_lanes(self.config, {}, lambda stem: NOW - 600, now=NOW)
        self.assertTrue(fleetwatch.idle(lanes.get("keeper"), NOW))


class One(unittest.TestCase):

    def test_one_definition(self):
        found = []
        for name in sorted(os.listdir(BIN)):
            if name.endswith(".py"):
                with open(os.path.join(BIN, name), encoding="utf-8") as h:
                    found += ["%s: %s" % (name, m) for m in re.findall(r"^\s*def (turn_over)\(", h.read(), re.M)]
        self.assertEqual(found, ["fleetwatch.py: turn_over"])


if __name__ == "__main__":
    unittest.main()
