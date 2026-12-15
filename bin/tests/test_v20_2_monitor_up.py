#!/usr/bin/env python3
"""The first-day faults brief (K6): the monitor starts and reports like the rest.

  up        `factory up` starts the monitor's collector in its tmux session (monitor.tmux_session) when the monitor is
            on and its session is gone, as factory-monitor.sh starts it; an up session is left alone
  status    `factory status` names it, up or down
  off       with monitor.enabled = false, neither says a word of it

tmux, conda and claude are the stand-ins of test_factory_up; no collector is ever started.

    python3 -m unittest discover -s bin/tests -p 'test_v20_2_monitor_up.py'
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_factory_up as U  # noqa: E402

KIT = os.path.dirname(os.path.dirname(HERE))
MONITOR = "toy-monitor"          # monitor.tmux_session's default: the launcher's prefix and `monitor`


class Monitor(U.Sandbox):
    def setUp(self):
        super().setUp()
        for name in ("vault", "planner", "builders", "store", "millwright"):
            self.make_env("toy_" + name)

    def calls(self):
        try:
            with open(os.path.join(self.sb, "tmux.log")) as h:
                return [json.loads(line) for line in h]
        except OSError:
            return []

    def monitor_starts(self):
        return [c for c in self.calls() if c[:1] == ["new-session"] and c[c.index("-s") + 1] == MONITOR]

    def sessions(self):
        path = os.path.join(self.sb, "sessions")
        with open(path) as h:
            return h.read().split()

    def test_up_starts_the_monitor_whose_session_is_gone(self):
        rc, out, err = self.run_up("up")
        self.assertEqual(rc, 0, out + err)
        starts = self.monitor_starts()
        self.assertEqual(len(starts), 1, out)
        self.assertIn(os.path.join(KIT, "monitor", "tools", "start-collector.sh"), starts[0])
        self.assertIn("remain-on-exit", starts[0])
        self.assertIn("+  monitor started (%s)" % MONITOR, out)

    def test_up_leaves_a_monitor_that_is_up(self):
        with open(os.path.join(self.sb, "sessions"), "w") as h:
            h.write(MONITOR + "\n")
        rc, out, err = self.run_up("up")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.monitor_starts(), [])
        self.assertIn("=  monitor already up (%s)" % MONITOR, out)

    def test_up_for_named_agents_does_not_start_it(self):
        rc, out, err = self.run_up("up", "builders")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.monitor_starts(), [])

    def test_status_names_it_up_or_down(self):
        rc, out, err = self.run_up("status")
        self.assertEqual(rc, 0, out + err)
        self.assertRegex(out, r"(?m)^monitor\s+down\s")
        with open(os.path.join(self.sb, "sessions"), "w") as h:
            h.write(MONITOR + "\n")
        rc, out, err = self.run_up("status")
        self.assertRegex(out, r"(?m)^monitor\s+up\s")

    def test_a_monitor_turned_off_is_not_started_or_named(self):
        self.write_toml(extra="[monitor]\nenabled = false\n\n")
        rc, out, err = self.run_up("up")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.monitor_starts(), [])
        self.assertNotIn("monitor", out.replace("FACTORY_MONITOR", ""))
        rc, out, err = self.run_up("status")
        self.assertNotRegex(out, r"(?m)^monitor\s")


if __name__ == "__main__":
    unittest.main()
