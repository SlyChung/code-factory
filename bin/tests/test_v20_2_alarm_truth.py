#!/usr/bin/env python3
"""The first-day faults brief (K7): an alarm says what is true, in times that exist.

On the first afternoon the fleet alarm said 7 of 9 sessions had not answered "since" a time more than an hour ahead.
The sessions were working; the collector was frozen. Found: with the heartbeat stale `read_lanes` reads nothing, so no
tool call counts as an answer and every poked agent reads as silent; the earliest unanswered poke can be from before
the ten-day halt (the watch log keeps watch.log_days, 14), and the alarm printed it as a bare HH:MM, an earlier day's
afternoon read as today's. No clock is moved forward for halted time anywhere in the kit.

  stale     with the monitor's heartbeat stale (older than fleetfresh.LANES_STALE_SECONDS) no sessions alarm is raised:
            the stop is K1's (bin/monitorwatch.py)
  dated     the alarm's times carry their date and offset: `2026-10-12 12:00 -04:00`
  future    a silent stamp later than now is never printed: the letter leaves its time out, and the fault is recorded
            (`clock_fault`) for Health

    python3 -m unittest discover -s bin/tests -p 'test_v20_2_alarm_truth.py'
"""
import os
import re
import sqlite3
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetwatch_addendum as A  # noqa: E402
from test_fleetwatch import NOW  # noqa: E402

import fleetwatch  # noqa: E402
import fleetlib  # noqa: E402

STAMP = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d")


def plant_beat(path, beat):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    con = sqlite3.connect(path)
    try:
        con.execute("CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT)")
        con.execute("INSERT OR REPLACE INTO meta (k, v) VALUES ('beat', ?)", (str(beat),))
        con.commit()
    finally:
        con.close()


class Truth(A.Alarm):
    # A.Alarm's own tests run there, once
    test_five_of_nine_silent_give_one_alarm_one_letter_one_command_over_two_hundred_passes = None
    test_one_silent_of_nine_gives_no_alarm = None
    test_the_alarm_clears_and_a_second_incident_raises_a_second = None

    def history(self):
        import fleetfresh
        return fleetfresh.history_db(self.config())

    def alarm_letters(self):
        out = []
        for n in self.box("owner"):
            if "-factory-" in n and "alarm" in n:
                with open(os.path.join(self.root, "mail", "owner", n)) as h:
                    out.append(h.read())
        return out


class Stale(Truth):
    def test_the_first_afternoon_s_shape_gives_no_sessions_alarm(self):
        plant_beat(self.history(), NOW - 3600)             # the collector stopped an hour ago; its rows say nothing
        for i in range(30):
            self.run_at(NOW + i * 120)
        self.assertEqual(self.alarms(), [])
        self.assertEqual(self.calls, [])
        self.assertEqual(self.alarm_letters(), [])

    def test_a_heartbeat_that_beats_leaves_the_alarm_as_it_was(self):
        for i in range(10):
            plant_beat(self.history(), NOW + i * 120 - 5)
            self.run_at(NOW + i * 120)
        self.assertEqual(len(self.alarms()), 1)


class Dated(Truth):
    def test_the_alarm_s_times_carry_their_date_and_offset(self):
        for i in range(10):
            self.run_at(NOW + i * 120)
        stamp = fleetlib.letter_date(self.config(), NOW)[1]
        self.assertRegex(stamp, r"^\d{4}-\d\d-\d\d \d\d:\d\d [+-]\d\d:\d\d$")
        line = self.alarms()[0]["line"]
        self.assertIn("since %s." % stamp, line)
        (text,) = self.alarm_letters()
        for stem in self.silent_ones:
            self.assertIn("- %s: silent since %s" % (stem, stamp), text)

    def test_other_times_in_the_owner_s_letters_carry_their_offset(self):
        self.assertRegex(fleetwatch.clock_text(self.config(), NOW), r"^\d\d:\d\d [+-]\d\d:\d\d$")
        self.assertRegex(fleetwatch.day_clock_text(self.config(), NOW), r" at \d\d:\d\d [+-]\d\d:\d\d$")


class Future(Truth):
    def test_a_silent_stamp_later_than_now_is_never_printed_and_is_recorded_for_health(self):
        later = NOW + 5400                                  # an hour and a half ahead
        for stem in ("builders", "readers"):
            fleetwatch.record(self.config(), {"kind": "silent", "agent": stem, "since": later, "t": NOW - 60})
        for stem in ("hand1", "hand2", "hand3"):
            fleetwatch.record(self.config(), {"kind": "silent", "agent": stem, "since": NOW - 1200, "t": NOW - 60})
        self.run_at(NOW)
        self.run_at(NOW + 60)
        self.assertEqual(len(self.alarms()), 1, "five of nine are silent: the alarm is raised")
        a = self.alarms()[0]
        self.assertEqual(a["since"], NOW - 1200, "the alarm's since is the earliest that is not later than now")
        (text,) = self.alarm_letters()
        now_stamp = fleetlib.letter_date(self.config(), NOW + 60)[1][:16]
        for found in STAMP.findall(text) + STAMP.findall(a["line"]):
            self.assertLessEqual(found, now_stamp, "no time later than now in the letter: " + found)
        for stem in ("builders", "readers"):
            self.assertIn(stem, text)
        faults = [(e["agent"], e["since"]) for e in self.log(every=True) if e["kind"] == "clock_fault"]
        self.assertEqual(sorted(faults), [("builders", later), ("readers", later)], "once each, for Health")


if __name__ == "__main__":
    unittest.main()
