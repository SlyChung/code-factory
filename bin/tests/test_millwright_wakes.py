#!/usr/bin/env python3
"""v17.4 (K2, K3): the millwright wakes for its mail, and `issues` has a middle state.

  morning  once a day, at watch.morning (08:00, the project's time zone), when issues holds anything, the watcher pokes
           the millwright with one line: the count at the top, the count waiting on the kit, the oldest's age; under the
           usage gate, recorded in the watcher's log (`morning`), never twice in a day, nothing when issues is empty
  idle     the millwright has no lane in the monitor's history: its session's last output time (tmux) says whether it
           is idle
  waiting  issues/waiting/ holds the kit defects it diagnosed and reported, which only a release closes: `closes` finds a
           letter there as at the top; the sweep never touches issues

    python3 -m unittest discover -s bin/tests -p 'test_millwright_wakes.py'
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetwatch as W  # noqa: E402
from test_fleetwatch import NOW  # noqa: E402            2027-01-15 08:00 UTC

import fleetwatch  # noqa: E402

WRIGHT = '\n[agents.wright]\ntype = "millwright"\ndir = "kit"\n'
DAY = 86400.0


class Base(W.Watch):
    def setUp(self):
        super().setUp()
        self.write_config(WRIGHT)
        # V20 (K3): the millwright's lane is the loop's (theloop.pane_lanes): its pane quiet, and the Stop hook has let
        # each turn end (drain-inbox.sh's stamp), here after its last print
        import theloop
        old = theloop.turn_ended
        self.addCleanup(lambda: setattr(theloop, "turn_ended", old))
        theloop.turn_ended = lambda config, stem: float("inf")
        self.issues = os.path.join(self.root, "mail", "issues")
        os.makedirs(os.path.join(self.issues, "waiting"), exist_ok=True)
        os.makedirs(os.path.join(self.issues, "handled"), exist_ok=True)

    def issue(self, name, days_old, waiting=False):
        path = os.path.join(self.issues, "waiting" if waiting else "", name)
        with open(path, "w") as h:
            h.write("**From:** builders\n**Asking for:** a fix in the kit\n")
        os.utime(path, (NOW - days_old * DAY, NOW - days_old * DAY))

    def morning(self, now, gate=False, running=True, activity=None):
        return fleetwatch.morning_pass(self.config(), now, poke=lambda s, l: self.poked.append((now, s, l)),
                                       running=lambda s: running, gate_shut=lambda: gate,
                                       activity=activity or (lambda stem: None))


class Morning(Base):
    def test_the_line_and_the_record(self):
        self.issue("2026-11-01-builders-a-stale-line.md", 1)
        self.issue("2026-11-02-builders-the-fence-refuses-x.md", 3, waiting=True)
        self.issue("2026-11-03-wright-the-drain-loops.md", 2, waiting=True)
        self.morning(NOW + 60)
        self.assertEqual([(s, l) for _, s, l in self.poked],
                         [("wright", "issues: 1 at the top, 2 waiting on the kit, the oldest 3 d")])
        self.assertEqual([e["kind"] for e in self.log(every=True)], ["morning"])

    def test_once_a_day_not_twice(self):
        self.issue("2026-11-01-builders-a-stale-line.md", 1)
        for minutes in (1, 30, 120, 600):
            self.morning(NOW + minutes * 60)
        self.assertEqual(len(self.poked), 1)
        self.morning(NOW + DAY + 60)
        self.assertEqual(len(self.poked), 2, "the next morning, again")

    def test_not_before_the_hour(self):
        self.issue("2026-11-01-builders-a-stale-line.md", 1)
        self.morning(NOW - 3600)
        self.assertEqual(self.poked, [], "07:00 is not the morning yet")

    def test_not_with_the_gate_shut_and_then_once_it_opens(self):
        self.issue("2026-11-01-builders-a-stale-line.md", 1)
        self.morning(NOW + 60, gate=True)
        self.assertEqual((self.poked, self.log(every=True)), ([], []))
        self.morning(NOW + 3600)
        self.assertEqual(len(self.poked), 1)

    def test_nothing_in_issues_no_poke(self):
        self.morning(NOW + 60)
        self.assertEqual((self.poked, self.log(every=True)), ([], []))

    def test_a_busy_millwright_is_not_interrupted_and_is_poked_later(self):
        self.issue("2026-11-01-builders-a-stale-line.md", 1)
        self.morning(NOW + 60, activity=lambda stem: NOW + 30)
        self.assertEqual(self.poked, [], "its session printed 30 s ago: busy")
        self.morning(NOW + 900, activity=lambda stem: NOW + 30)
        self.assertEqual(len(self.poked), 1)

    def test_the_setting(self):
        self.assertEqual(self.config().watch["morning"], "08:00")
        import factory_config
        self.write_config(WRIGHT + "\n[watch]\nmorning = \"8am\"\n")
        with self.assertRaises(factory_config.ConfigError) as got:
            self.config()
        self.assertIn("watch.morning", str(got.exception))
        self.write_config(WRIGHT + "\n[watch]\nmorning = \"06:30\"\n")
        self.issue("2026-11-01-builders-a-stale-line.md", 1)
        self.morning(NOW - 5400)
        self.assertEqual(len(self.poked), 1, "06:30 is the morning now")


class Idle(Base):
    """K2: no lane for the millwright in the monitor's history; its session's last output says whether it is idle."""

    def run_mail(self, activity):
        return fleetwatch.mail_pass(self.config(), NOW, lanes={}, poke=lambda s, l: self.poked.append((s, l)),
                                    running=lambda s: True, gate_shut=lambda: False, reads=set(), activity=activity)

    def test_a_millwright_that_printed_a_minute_ago_is_busy(self):
        self.issue("2026-11-01-builders-a-stale-line.md", 1)
        got = dict(self.run_mail(lambda stem: NOW - 60 if stem == "wright" else None))
        self.assertEqual(got.get("wright"), "not: busy")
        self.assertEqual(self.poked, [])

    def test_quiet_for_ten_minutes_it_is_poked(self):
        self.issue("2026-11-01-builders-a-stale-line.md", 1)
        self.run_mail(lambda stem: NOW - 600)
        self.assertEqual([s for s, _ in self.poked], ["wright"])

    def test_a_letter_in_waiting_is_not_mail_to_poke_about(self):
        self.issue("2026-11-01-builders-the-fence-refuses-x.md", 1, waiting=True)
        self.run_mail(lambda stem: None)
        self.assertEqual(self.poked, [])


class Waiting(Base):
    def test_closes_finds_a_letter_at_the_top_or_in_waiting(self):
        import fleetkit
        self.issue("2026-11-01-builders-a-stale-line.md", 1)
        self.issue("2026-11-02-builders-the-fence-refuses-x.md", 3, waiting=True)
        self.assertEqual(fleetkit.at_the_top(self.config(), ["a-stale-line", "the-fence-refuses-x", "nothing-here"]), 2)

    def test_the_sweep_never_touches_issues(self):
        import fleetmail
        self.issue("2026-11-01-builders-a-stale-line.md", 400)
        self.issue("2026-11-02-builders-the-fence-refuses-x.md", 400, waiting=True)
        fleetmail.sweep(self.config(), apply=True, days=1, now=NOW)
        self.assertTrue(os.path.exists(os.path.join(self.issues, "2026-11-01-builders-a-stale-line.md")))
        self.assertTrue(os.path.exists(os.path.join(self.issues, "waiting", "2026-11-02-builders-the-fence-refuses-x.md")))


if __name__ == "__main__":
    unittest.main()
