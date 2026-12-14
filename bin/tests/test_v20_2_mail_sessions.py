#!/usr/bin/env python3
"""v20.2 (K9), the day made cheaper where it can be: the mail pass lists the tmux sessions once a pass, not once an
agent. It already froze each agent's answer for the pass, so what it decides is unchanged. (The day's profile: 1,656
`tmux has-session` calls, 36 s of a class's 523.)

    python3 -m unittest discover -s bin/tests -p 'test_v20_2_mail_sessions.py'
"""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetwatch as W  # noqa: E402

NOW = W.NOW


class OneListingAPass(W.Watch):
    def test_the_mail_pass_asks_tmux_once_and_reads_each_agent_from_the_list(self):
        import fleetagent
        import fleetfresh
        import fleetwatch
        self.letter("builders", "a-question", 30, sender="readers")
        self.letter("readers", "an-answer", 30, sender="builders")
        config = self.config()
        up = {config.session("builders")}
        listed, asked = [], []
        with mock.patch.object(fleetagent, "tmux_sessions", lambda: listed.append(1) or set(up)), \
                mock.patch.object(fleetfresh, "is_running", lambda c, stem: asked.append(stem) or False):
            out = fleetwatch.mail_pass(config, NOW, lanes={"builders": self.lane(), "readers": self.lane()},
                                       poke=lambda stem, line: self.poked.append((stem, line)),
                                       gate_shut=lambda: False, reads=set())
        self.assertEqual(asked, [], "no agent is asked about one by one")
        self.assertEqual(len(listed), 1, out)
        self.assertEqual([s for s, _ in self.poked], ["builders"], out)    # up: poked; readers' session is down


if __name__ == "__main__":
    unittest.main()
