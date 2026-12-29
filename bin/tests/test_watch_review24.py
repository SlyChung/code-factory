#!/usr/bin/env python3
"""The review of #24 (v17.3), items 1 to 4, each shown failing first.

  1  the fleet alarm counted silent agents against every running session, but only an agent with mail is ever asked:
     when two are silent, the watcher asks every other running session once (a roll call), and judges the alarm
     watch.answer_minutes later, over the sessions it has now all asked; one roll call per incident
  2  a silent agent was probed only while a letter was due, and the open and fresh passes wait on that probe: a silent
     agent is probed every watch.silent_minutes, mail or none, with a line that asks for a sign of life
  3  watch.answer_minutes past mail_minutes x mail_pokes is refused: letters would go stuck before the agent is known
     silent
  4  the notice test: settle, wanted, question, ruling and confirm ask; a full stop breaks a clause; the millwright's
     closing job is not a notice

    python3 -m unittest discover -s bin/tests -p 'test_watch_review24.py'
"""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetwatch as W  # noqa: E402
from test_fleetwatch import NOW  # noqa: E402
from test_fleetwatch_addendum import NINE, Base  # noqa: E402

import fleetwatch  # noqa: E402

PROBE_ASK = "factory watch: list your mailbox, so the watcher knows you are here"


class RollCall(Base):
    """Item 1: the night of 11-15 replayed. Five sessions up, none able to act, two holding mail."""

    # v19.3 (K1): the fifth session up was the standing orchestrator; it retired, and the planner is never a standing
    # session, so the fifth is another trade (t3)
    UP = ("hand3", "builders", "readers", "hand1", "hand2")

    def setUp(self):
        super().setUp()
        self.write_config(NINE + '\n[watch]\nalarm_cmd = ["notify"]\n')
        self.calls = []
        for stem in ("builders", "readers"):
            self.letter(stem, "p1-t4-builders-for-%s" % stem, 10)

    def run_at(self, now, lanes):
        return fleetwatch.mail_pass(self.config(), now, lanes=lanes, poke=lambda s, l: self.poked.append((now, s, l)),
                                    running=lambda s: s in self.UP, gate_shut=lambda: False, reads=set(),
                                    alarm_run=lambda argv, **kw: self.calls.append(argv), auth_check=lambda: None)

    def entries(self, kind):
        return [e for e in self.log(every=True) if e["kind"] == kind]

    def test_ten_hours_of_a_dead_fleet_raise_one_alarm_one_letter_one_command(self):
        dead = {s: {"last_call": NOW - 3600, "state": "idle"} for s in self.UP}
        for i in range(300):
            self.run_at(NOW + i * 120, dead)
        self.assertEqual(len(self.entries("alarm")), 1, "the fleet is dead: one alarm")
        a = self.entries("alarm")[0]
        self.assertEqual((a["silent"], a["running"]), (5, 5))
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(len([n for n in self.box("owner") if "-factory-alarm" in n]), 1)

    def test_the_roll_call_is_sent_once_per_incident_to_every_other_running_session(self):
        dead = {s: {"last_call": NOW - 3600, "state": "idle"} for s in self.UP}
        for i in range(300):
            self.run_at(NOW + i * 120, dead)
        calls = self.entries("rollcall")
        self.assertEqual(len(calls), 1, "never per pass")
        self.assertEqual(sorted(calls[0]["agents"]), ["hand1", "hand2", "hand3"], "the running ones not yet silent")
        asked = [(s, l) for t, s, l in self.poked if t == calls[0]["t"] and s in ("hand1", "hand2", "hand3")]
        self.assertEqual(sorted(s for s, _ in asked), ["hand1", "hand2", "hand3"])
        for _, line in asked:
            self.assertTrue(line.startswith(PROBE_ASK), line)
        alarm = self.entries("alarm")[0]
        self.assertGreaterEqual(alarm["t"] - calls[0]["t"], 600, "judged watch.answer_minutes after the roll call")

    def test_two_silent_and_the_rest_answering_the_roll_call_raise_none(self):
        for i in range(300):
            now = NOW + i * 120
            calls = self.entries("rollcall")
            lanes = {s: {"last_call": NOW - 3600, "state": "idle"} for s in ("builders", "readers")}
            for s in ("hand3", "hand1", "hand2"):
                lanes[s] = {"last_call": (calls[0]["t"] + 60) if calls and now > calls[0]["t"] + 60 else NOW - 3600,
                            "state": "idle"}
            self.run_at(now, lanes)
        self.assertEqual(len(self.entries("rollcall")), 1)
        self.assertEqual(self.entries("alarm"), [])
        self.assertEqual(self.calls, [])


class SilentWithoutMail(Base):
    """Item 2: a silent agent with no letter due is probed on its own clock, and the open pass is unblocked.

    v19.3 (K1): test_the_orchestrator_that_answers_in_words_is_probed_answers_and_is_poked_again is retired with the
    standing orchestrator: the open pass pokes no agent now (the planner is never typed to; its jobs are
    test_v19_3_planner's). The probe on the clock, mail or none, is the test below."""

    def test_a_silent_agent_with_no_mail_is_probed_on_the_clock_not_every_pass(self):
        self.letter("builders", "p1-t4-builders-tests-ready", 10)
        dead = {"builders": {"last_call": NOW - 3600, "state": "idle"}}
        self.run_pass(NOW, dead)
        self.run_pass(NOW + 600, dead)
        os.remove(os.path.join(self.root, "mail", "builders", "2026-11-13-orchestrator-p1-t4-builders-tests-ready.md"))
        for i in range(6, 60):
            self.run_pass(NOW + i * 120, dead)
        probes = [e["t"] - NOW for e in self.log(every=True) if e["kind"] == "probe"]
        self.assertEqual(probes, [2400, 4200, 6000], "every thirty minutes from going silent, its mailbox empty")
        lines = [l for s, l in self.poked if l.startswith(PROBE_ASK)]
        self.assertEqual(lines, [PROBE_ASK] * 3, "nothing after the ask when there is nothing waiting")


class AnswerMinutes(W.Watch):
    """Item 3."""

    def test_answer_minutes_past_the_stuck_point_is_refused_naming_both(self):
        import factory_config
        self.write_config("\n[watch]\nanswer_minutes = 16\n")             # mail_minutes 5 x mail_pokes 3 = 15
        with self.assertRaises(factory_config.ConfigError) as got:
            self.config()
        for word in ("watch.answer_minutes", "mail_minutes", "mail_pokes", "15"):
            self.assertIn(word, str(got.exception))
        self.write_config("\n[watch]\nanswer_minutes = 15\n")
        self.assertEqual(self.config().watch["answer_minutes"], 15, "at the stuck point: the silence is judged first")


class Notices(unittest.TestCase):
    """Item 4."""

    def test_the_first_factory_s_asks_are_not_notices(self):
        import mailclosed
        for ask in ("nothing for the commit. One spec point is yours to settle",
                    "nothing new; the zone's answer is still wanted",
                    "nothing yet: a question on the clock",
                    "awareness, then your ruling on the schema",
                    "none. Confirm the release date"):
            self.assertFalse(mailclosed.is_notice(ask), ask)
        for ask in ("nothing for the commit.", "awareness, no action: the release is out", "fyi. v17.3 is out"):
            self.assertTrue(mailclosed.is_notice(ask), ask)

    def test_the_millwright_s_closing_job_is_mail(self):
        import fleetkit
        import mailclosed
        got = {}

        def file_letter(config, to, slug, subject, asking, body, next_free=False, sender=None):
            got["asking"] = asking
            return "/x/issues/letter.md"

        cfg = mock.Mock()
        cfg.session.return_value = "factory-millwright"
        tools = self.enterContext(tempfile.TemporaryDirectory())    # V20 (H2): hand_closes asks the halt's door first
        cfg.layout = {"tools_dir": tools}
        cfg.at_root.side_effect = lambda p: p
        cfg.correspondence, cfg.mailbox.side_effect = tools, lambda stem: stem    # v21.8: letters of an earlier try
        with mock.patch("fleetagent.tmux_sessions", return_value={"factory-millwright"}), \
                mock.patch("fleetagent.file_letter", side_effect=file_letter), \
                mock.patch("fleetagent.poke", return_value="poked"):
            fleetkit.hand_closes(cfg, "millwright", "v17.3", ["a-slug"])
        self.assertFalse(mailclosed.is_notice(got["asking"]), got["asking"])


if __name__ == "__main__":
    unittest.main()
