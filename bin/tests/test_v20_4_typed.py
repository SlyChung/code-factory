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


class BlindBase(T.Pane):
    """A stand-in whose box the kit may not read."""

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
        cmd = [sys.executable, T.claude(self.root), "--log", log, "--paste-ms", "100", "--clear-ms", "600"]
        if unreadable:
            cmd.append("--unreadable")
        if name:
            cmd += ["--name", session]
        if never:
            cmd.append("--never")
        if turn:
            cmd += ["--turn-hook", "%s %s --config %s %s" % (sys.executable, T.RECORD, self.toml, stem)]
        for _ in range(20):           # the last session just killed: tmux's server may still be on its way out, and a new
            r = subprocess.run(["tmux", "new-session", "-d", "-s", session, "-x", "150", "-y", "40"] + cmd,   # one is
                               capture_output=True, text=True)                                        # refused by it
            if r.returncode == 0 or "server exited" not in r.stderr:
                break
            time.sleep(0.1)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.wait_for(lambda: "❯" in self.pane(stem))
        return session

    def send(self, stem, text, lane=IDLE):
        import typist
        return typist.send(self.config(), stem, text, "tell", lane=lane)


class Blind(BlindBase):
    """K2: no box found."""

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


class Said(BlindBase):
    """K3: a screen the kit cannot read is said at once."""

    def findings(self):
        import floor
        floor.clear_findings(self.config(), NOW)
        return [f for f in floor.findings(self.config()) if (f.get("cause") or {}).get("kind") == "unreadable"]

    def test_the_finding_is_there_at_the_first_pass_and_gone_once_the_box_is_read(self):
        self.up = {"builders"}
        self.standin("builders", turn=False)
        self.pass_(NOW)
        got = self.findings()
        self.assertEqual([f["letter"] for f in got], ["builders"])
        subprocess.run(["tmux", "kill-session", "-t", self.config().session("builders")], capture_output=True)
        self.standin("builders", unreadable=False)
        self.pass_(NOW + MIN)
        self.assertEqual(self.findings(), [])


class Stall(T.L.Loop):
    """K3: the owner, once a stall: one letter when no agent's box can be read, none for one."""

    def setUp(self):
        super().setUp()
        import fleetwatch
        self.letters = []
        patch = mock.patch.object(fleetwatch, "write_report",
                                  lambda config, to, slug, subject, body, n, now, **k: self.letters.append(
                                      (slug, body, k)) or True)
        patch.start()
        self.addCleanup(patch.stop)

    def run_unreadable(self, boxes, now, state):
        import theloop
        lanes = {s: dict(IDLE) for s in boxes}
        return theloop.unreadable(self.config(), state, boxes, lanes, now)

    def test_one_letter_for_nine_unreadable_agents(self):
        state = {}
        nine = {"agent-%d" % i: False for i in range(9)}
        self.run_unreadable(nine, NOW, state)
        self.assertEqual(self.letters, [])                     # not before launcher.unreadable_letter_minutes
        for k in range(1, 8):
            self.run_unreadable(nine, NOW + k * MIN, state)
        self.assertEqual(len(self.letters), 1)
        slug, body, k = self.letters[0]
        self.assertIn("way-back", body)
        self.assertIn("factory restart", body)
        self.assertFalse(k.get("ceiling"))                     # one a stall, past the day's ceiling

    def test_none_for_one(self):
        state = {}
        for k in range(0, 8):
            self.run_unreadable({"agent-0": False, "agent-1": True}, NOW + k * MIN, state)
        self.run_unreadable({"agent-0": False}, NOW + 9 * MIN, state)
        self.assertEqual(self.letters, [])

    def test_a_second_stall_later_gets_its_own_letter(self):
        state = {}
        two = {"agent-0": False, "agent-1": False}
        for k in range(0, 7):
            self.run_unreadable(two, NOW + k * MIN, state)
        self.run_unreadable({"agent-0": True, "agent-1": False}, NOW + 10 * MIN, state)
        for k in range(11, 18):
            self.run_unreadable(two, NOW + k * MIN, state)
        self.assertEqual(len(self.letters), 2)


class OwnersPoke(T.L.Loop):
    """K3: `factory poke` and the dashboard's button go through presence.poke_agent: answered in plain words."""

    def test_the_owners_poke_asks_for_plain_words(self):
        import presence
        import fleetagent
        asked = []
        with mock.patch.object(fleetagent, "poke", lambda config, stem, subject, path, line=None, plain=False:
                               asked.append(plain) or "%s: sent: it went in" % stem):
            said = presence.poke_agent(self.config(), "builders", NOW, anyway=True)
        self.assertEqual((said, asked), ("builders: sent: it went in", [True]))


class Poke(unittest.TestCase):
    """K3: the owner's poke answers with the outcome in plain words: sent, or not sent and why."""

    def test_each_outcome_in_plain_words(self):
        import typist
        import fleetagent
        cfg = mock.Mock()
        cfg.agents = {"builders": {"type": "trade"}}
        cfg.session = lambda stem: "s-" + stem
        cases = [(typist.SUBMITTED, "", "builders: sent: it went in"),
                 (typist.SUBMITTED, "no box to read: a tool call stamped by its hook says a turn started after it",
                  "builders: sent: it went in (no box to read"),
                 (typist.UNREAD, typist.NO_BOX + ", and its turn runs: nothing typed",
                  "builders: not sent: the kit cannot read the session's input box (no input box on the pane, and its turn runs"),
                 (typist.BUSY, "a client is attached and typing", "builders: not sent: someone's text"),
                 (typist.HELD, "", "builders: not sent: it was typed and still sits"),
                 (typist.UNSEEN, "typed with no box to read", "builders: not counted sent:"),
                 (typist.DISPUTED, "the box reads empty", "builders: not counted sent: what the kit could see disagrees (the box"),
                 (typist.WAITS, "", "builders: not sent: the kit's earlier line"),
                 (typist.DOWN, "", "builders: not sent: the session is not up")]
        import halt
        import restarts
        for outcome, detail, words in cases:
            with mock.patch.object(halt, "door", lambda config: None), mock.patch.object(restarts, "quiet", lambda config: False), \
                    mock.patch.object(fleetagent, "tmux_sessions", lambda: ["s-builders"]), \
                    mock.patch.object(typist, "send", lambda *a, **k: (outcome, detail)):
                said = fleetagent.poke(cfg, "builders", None, None, line="New mail: x", plain=True)
            self.assertTrue(said.startswith(words), (said, words))
        with mock.patch.object(halt, "door", lambda config: None), mock.patch.object(restarts, "quiet", lambda config: False), \
                mock.patch.object(fleetagent, "tmux_sessions", lambda: []):
            self.assertEqual(fleetagent.poke(cfg, "builders", None, None, plain=True),
                             "builders: not sent: its session is not up")


if __name__ == "__main__":
    unittest.main()
