#!/usr/bin/env python3
"""v2.0.0 (part 6, K1): a restart the millwright asked for, by the kit's worker with the real factory-up on a tmux server of the
test's own (test_v21_8_launch.py's sandbox). What is refused, held and told is test_v2_0_0_millwright.py's.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_restarts.py'
"""
import os
import sys
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
KIT = os.path.dirname(BIN)
sys.path[:0] = [HERE, BIN, os.path.join(KIT, "hooks")]
import test_factory_up as U  # noqa: E402
import test_v21_8_launch as L  # noqa: E402


class OnARealTmux(L.Real):
    QUIET = ("[watch]\nmail_enabled = false\nopen_enabled = false\n\n[fresh]\nenabled = false\n\n[monitor]\nenabled = false\n\n"
             "[mcp]\nenabled = false\n\n")

    def setUp(self):
        super().setUp()
        self.write_toml("start_seen_seconds = 20\n", roster="\n" + self.QUIET + U.ROSTER)

    def sessions(self):
        import fleetagent
        return {s for s in fleetagent.agents_up() if "usage" not in s}

    def test_a_session_with_no_claude_is_closed_and_started(self):
        import restarts
        self.shell_session()
        self.shell_session("toy-builders")
        restarts.ask(self.config(), "store", "it holds a shell", by="wright")
        self.assertIn("it is up again", " ".join(restarts.work(self.config(), "restarts")))
        self.assertEqual(self.sessions(), {"toy-store"})

    def test_the_whole_factory_is_stopped_and_started_and_the_owner_s_down_kept(self):
        import restarts
        self.assertEqual(self.run_up("up", "store", "vault")[0], 0)
        self.run_up("down", "vault")
        config = self.config()
        restarts.note_running(config, time.time())
        restarts.ask(config, "factory", "nothing answers", by="wright")
        with mock.patch("halt.sessions", lambda *a, **k: {"idle": [], "working": [], "down": []}):
            said = " ".join(restarts.work(config, "restarts"))
        self.assertIn("done: 1 agent up", said)
        self.assertEqual(self.sessions(), {"toy-store"})
        self.assertTrue(self.wait_for(lambda: len(self.seen("store")) == 2))
        self.assertTrue(restarts.stopped(config, "vault"))
        self.assertFalse(restarts.stopped(config), "the kit's own stop is no owner's down")


if __name__ == "__main__":
    unittest.main()
