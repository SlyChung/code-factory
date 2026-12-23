#!/usr/bin/env python3
"""v21.6 (review 6 of #61): the week's stored reading outlives its reset until the next week's comes, so the usage check
knows a hold ended there; and the check session's redraws do not make its reading younger than its response.

    python3 -m unittest discover -s hooks/usage_gate/tests -p 'test_v21_6_check_reading.py'
"""
import json
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v21_3_newest_response as N  # noqa: E402
import usage_gate  # noqa: E402

_Sessions = N.Sessions


def window(used, resets, seen):
    return {"used_percentage": float(used), "resets_at": float(resets), "observed_at": float(seen)}


class PastItsReset(unittest.TestCase):
    def test_a_redraw_with_the_other_window_alone_keeps_the_week_until_the_next_one(self):
        now, resets = 1.8e9, 1.8e9 - 30
        old = {"limits": {"seven_day": window(95, resets, now - 9000), "five_hour": window(20, now - 5, now - 9000)}}
        got = usage_gate.merge(old, {"limits": {"other": window(1, now + 9000, now)}}, now)
        self.assertEqual(sorted(got["limits"]), ["other", "seven_day"], "a five-hour window past its reset goes, as before")
        self.assertEqual((got["used_percentage"], got["resets_at"]), (95.0, resets))
        new = usage_gate.merge(got, {"limits": {"seven_day": window(1, resets + 7 * 86400, now + 60)}}, now + 60)
        self.assertEqual(new["used_percentage"], 1.0)


class TheCheckSRedraws(_Sessions):
    def test_they_do_not_make_its_reading_younger(self):
        for name, same in (("usage-check", True), ("builders", False)):
            with self.subTest(name=name):
                self.start(name)
                self.redraw(name)
                self.respond(name, 40)
                time.sleep(0.05)
                self.redraw(name)
                with open(self.meter) as h:
                    m = json.load(h)
                self.assertEqual((m["agent"], m["observed_at"] == m["responded_at"]), (name, same))


class NoStaleWriter(_Sessions):
    def test_the_check_s_session_is_not_one_of_the_agents_that_write_old_figures(self):
        self.start("usage-check")
        self.redraw("usage-check")
        self.respond("usage-check", 40)
        self.start("builders")
        self.redraw("builders")
        self.respond("builders", 41)
        with open(self.meter) as h:
            self.assertEqual(json.load(h)["stale"], [])


if __name__ == "__main__":
    unittest.main()
