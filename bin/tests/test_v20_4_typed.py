#!/usr/bin/env python3
"""v20.4 (K2, K3, K5): a line's going in is judged by more than the drawing; a screen the kit cannot read is said at
once; a watcher restart does not cost ten idle minutes.

The stand-in session (standin_cli.py) runs in a real tmux pane, as in test_v20_3_typist. `--unreadable` draws its box
with rules the kit cannot read, as a CLI release might; `--turn-hook` gives each submission the session's own sign that
a turn started (record.py, as for a tool call).

    python3 -m unittest discover -s bin/tests -p 'test_v20_4_typed.py'
"""
import json
import os
import subprocess
import sys
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v20_3_typist as T  # noqa: E402

NOW, MIN = T.NOW, T.MIN
IDLE = {"state": "idle", "context_tokens": None, "last_call": 1.0, "subs_running": 0}


class Blind(T.Pane):
    """K2: no box found."""

    def setUp(self):
        super().setUp()
        self.conf()

    def conf(self, launcher=""):
        self.write_config(
            '\n[agents.inspector]\ntype = "inspector"\ndir = "inspector"\n'
            '\n[board.may]\ntrade = ["pick", "done", "stuck", "ask", "run", "wait", "idle"]\ninspector = ["rule"]\n'
            '\n[launcher]\nenter_pause_seconds = %s\nclear_seen_seconds = 5\nturn_seen_seconds = 3\n%s'
            '\n[drain]\nstate_dir = "%s/drain"\n' % (T.PAUSE, launcher, self.root))

    def standin(self, stem, unreadable=True, turn=True, name=True, never=False):
        session = self.config().session(stem)
        log = os.path.join(self.root, "standin-%s.jsonl" % stem)
        self.logs[stem] = log
        cmd = [sys.executable, T.STANDIN, "--log", log, "--paste-ms", "100", "--clear-ms", "600"]
        if unreadable:
            cmd.append("--unreadable")
        if name:
            cmd += ["--name", session]
        if never:
            cmd.append("--never")
        if turn:
            cmd += ["--turn-hook", "%s %s --config %s %s" % (sys.executable, T.RECORD, self.toml, stem)]
        r = subprocess.run(["tmux", "new-session", "-d", "-s", session, "-x", "150", "-y", "40"] + cmd,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.wait_for(lambda: "❯" in self.pane(stem))
        return session

    def send(self, stem, text, lane=IDLE):
        import typist
        return typist.send(self.config(), stem, text, "tell", lane=lane)

    def test_a_box_the_kit_cannot_read_with_the_turn_over_takes_the_line_once_and_is_told(self):
        import typist
        self.standin("builders")
        self.assertIsNone(self.box("builders"))
        typist.new_pass()
        got = self.send("builders", "read your list")
        self.assertEqual(got[0], typist.SUBMITTED, got)
        self.assertEqual(self.texts("builders"), ["read your list"])
        self.assertIsNone(typist.unsent(self.config(), "builders"))

    def test_the_same_with_a_question_pending_gets_nothing(self):
        import typist
        self.standin("builders")
        watch = os.path.join(self.config().at_root(self.config().layout["tools_dir"]), "watch")
        os.makedirs(watch, exist_ok=True)
        with open(os.path.join(watch, "at-prompt.json"), "w") as h:
            json.dump({"builders": NOW}, h)
        typist.new_pass()
        got = self.send("builders", "read your list")
        self.assertEqual(got[0], typist.UNREAD, got)
        self.assertIn("a question or a prompt waits", got[1])
        time.sleep(0.4)
        self.assertEqual(self.texts("builders"), [])
        self.assertNotIn("read your list", self.pane("builders"))

    def test_the_same_while_its_turn_runs_gets_nothing(self):
        import typist
        self.standin("builders")
        typist.new_pass()
        got = self.send("builders", "read your list", lane=dict(IDLE, state="working"))
        self.assertEqual(got[0], typist.UNREAD, got)
        self.assertNotIn("read your list", self.pane("builders"))

    def test_a_line_typed_that_starts_no_turn_is_not_counted_told(self):
        import typist
        self.standin("builders", turn=False)
        typist.new_pass()
        got = self.send("builders", "read your list")
        self.assertEqual(got[0], typist.UNSEEN, got)
        u = typist.unsent(self.config(), "builders")
        self.assertEqual((u["outcome"], u["blind"]), (typist.UNSEEN, True))

    def test_never_typed_twice_in_one_pass(self):
        import typist
        self.standin("builders", turn=False)
        typist.new_pass()
        self.send("builders", "read your list")
        got = self.send("builders", "read your list")
        self.assertEqual(got[0], typist.UNREAD, got)
        self.assertIn("this pass already", got[1])
        self.assertEqual(self.pane("builders").count("read your list"), 1)

    def test_the_next_pass_tries_again_after_emptying_its_own_line(self):
        import typist
        self.standin("builders", turn=False, never=True)       # the line stays in the box, unsent
        typist.new_pass()
        self.send("builders", "read your list")
        typist.new_pass()
        self.send("builders", "read your list")
        self.assertEqual(self.pane("builders").count("read your list"), 1)

    def test_with_type_without_box_off_nothing_is_typed(self):
        import typist
        self.conf("type_without_box = false\n")
        self.standin("builders")
        typist.new_pass()
        got = self.send("builders", "read your list")
        self.assertEqual(got[0], typist.UNREAD, got)
        self.assertNotIn("read your list", self.pane("builders"))


class Disagree(unittest.TestCase):
    """K2: where both pieces of evidence exist and disagree, the line is not told, and Health says which said what."""

    def run_blind(self, after, said):
        import typist
        cfg = mock.Mock()
        cfg.launcher = {}
        seq = iter(after)
        with mock.patch.object(typist, "_keys", lambda *a: True), \
                mock.patch.object(typist, "capture", lambda *a: "x"), \
                mock.patch.object(typist, "box", lambda pane: next(seq)), \
                mock.patch.object(typist, "typing", lambda *a: False), \
                mock.patch.object(typist, "turn_state", lambda *a, **k: "over"), \
                mock.patch.object(typist, "turn_started", lambda *a, **k: said), \
                mock.patch.dict(os.environ, {"FACTORY_TEST_TYPIST_PAUSE": "0"}):
            typist.new_pass()
            s = dict(typist.settings(cfg), turn_seen=0.5)
            return typist.blind(cfg, "builders", "s-job-7", "read your list", IDLE, None, s, NOW)

    def test_the_box_empties_but_no_turn_starts(self):
        import typist
        got = self.run_blind([""], None)
        self.assertEqual(got[0], typist.DISPUTED)
        self.assertIn("the box reads empty", got[1])

    def test_a_turn_starts_but_the_box_still_holds_the_line(self):
        import typist
        got = self.run_blind(["read your list"], "a tool call stamped by its hook")
        self.assertEqual(got[0], typist.DISPUTED)
        self.assertIn("the box still holds the line, and a tool call", got[1])

    def test_both_agree(self):
        import typist
        self.assertEqual(self.run_blind([""], "a tool call stamped by its hook")[0], typist.SUBMITTED)
        self.assertEqual(self.run_blind([None], None)[0], typist.UNSEEN)


if __name__ == "__main__":
    unittest.main()
