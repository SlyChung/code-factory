#!/usr/bin/env python3
"""v21.4 (K2, K4): the meter says who wrote what. A line in meter-writes.jsonl for each figure that is new to its
session, taken or refused with the reason, and none for a redraw; the meter names the agents whose last response is
older than the reading it holds. Standard library only.

    python3 -m unittest discover -s hooks/usage_gate/tests -p 'test_v21_4_*.py'
"""
import datetime
import json
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v21_3_newest_response as N  # noqa: E402


class Written(N.Sessions):
    def record(self):
        return os.path.join(os.path.dirname(self.meter), "meter-writes.jsonl")

    def lines(self, taken=None):
        try:
            with open(self.record()) as h:
                got = [json.loads(line) for line in h]
        except OSError:
            return []
        return [e for e in got if taken is None or e["taken"] is taken]

    def readings(self):
        with open(os.path.join(os.path.dirname(self.meter), "readings.json")) as h:
            return json.load(h)["agents"]

    def stored(self):
        with open(self.meter) as h:
            return json.load(h)


class TheDaysCase(Written):
    def test_the_record_names_the_sessions_at_76_and_why_each_was_refused(self):
        old = self.nine_sessions((76, 76, 76, 76))
        self.start("fresh")
        self.redraw("fresh")
        self.respond("fresh", 0)
        self.assertEqual(self.used(), 0)
        for name in old:
            self.redraw(name)
        refused = self.lines(taken=False)
        self.assertEqual(sorted(e["agent"] for e in refused), sorted(old))
        for e in refused:
            self.assertEqual((e["used"], e["resets_at"], e["was"], e["was_agent"]), (76, self.resets, 0, "fresh"))
            self.assertIn("a later response", e["why"])
        self.assertEqual([(e["used"], e["was"]) for e in self.lines(taken=True) if e["agent"] == "fresh"], [(0, 76)])

    def test_a_redraw_that_changes_nothing_adds_no_line(self):
        old = self.nine_sessions((76, 76))
        self.start("fresh")
        self.redraw("fresh")
        self.respond("fresh", 0)
        for name in old:
            self.redraw(name)
        before = self.lines()
        for _ in range(3):
            for name in old + ["fresh"]:
                self.redraw(name)
        self.assertEqual(self.lines(), before)

    def test_a_refusal_is_said_once_though_the_stored_reading_moves(self):
        self.nine_sessions((76,))
        self.start("fresh")
        self.redraw("fresh")
        for used in (0, 1, 2):
            self.respond("fresh", used)
            self.redraw("crew-0")
        self.assertEqual(len(self.lines(taken=False)), 1)

    def test_two_sessions_of_one_name_redrawing_in_turn_add_nothing(self):
        self.start("crew")
        self.redraw("crew")
        self.respond("crew", 40)
        first = dict(self.sessions["crew"])
        self.start("crew", session="crew-2")
        self.redraw("crew")
        self.respond("crew", 41)
        second = dict(self.sessions["crew"])
        for s in (first, second):
            self.sessions["crew"] = s
            self.redraw("crew")
        before = self.lines()
        for s in (first, second, first, second):
            self.sessions["crew"] = s
            self.redraw("crew")
        self.assertEqual(self.lines(), before)

    def test_an_earlier_weeks_figure_is_refused_as_one(self):
        self.nine_sessions((76,))
        self.start("fresh")
        self.redraw("fresh")
        self.respond("fresh", 3, resets=self.resets + 7 * 86400)
        self.redraw("crew-0")
        self.assertIn("an earlier window", self.lines(taken=False)[0]["why"])

    def test_an_older_cli_is_refused_by_the_hold(self):
        for name, used in (("a", 50), ("b", 40)):
            self.start(name, used=used, api=None)
            self.redraw(name)
        got, = self.lines(taken=False)
        self.assertEqual((got["agent"], got["used"], got["was"]), ("b", 40, 50))
        self.assertIn("lower", got["why"])


class Kept(Written):
    def test_lines_past_fourteen_days_are_dropped(self):
        os.makedirs(os.path.dirname(self.meter), exist_ok=True)
        now = time.time()
        with open(self.record(), "w") as h:
            for days in (20, 14.1, 13):
                h.write(json.dumps({"t": now - days * 86400, "agent": "old", "used": days, "taken": True}) + "\n")
            h.write("half a li\n")
        self.start("crew")
        self.redraw("crew")
        self.respond("crew", 5)
        self.assertEqual([(e["agent"], e["used"]) for e in self.lines()], [("old", 13), ("crew", 5)])

    def test_a_record_that_cannot_be_written_leaves_the_meter_working(self):
        os.makedirs(self.record())
        self.start("crew")
        self.redraw("crew")
        self.respond("crew", 5)
        self.assertEqual(self.used(), 5)

    def test_each_time_has_its_local_one_beside_it(self):
        self.start("crew")
        self.redraw("crew")
        self.respond("crew", 5)
        for e, t in ((self.lines()[0], "t"), (self.stored(), "observed_at"), (self.readings()["crew"], "read_at")):
            at = datetime.datetime.fromisoformat(e["at"])
            self.assertIsNotNone(at.tzinfo)
            self.assertLess(abs(at.timestamp() - e[t]), 1.0)


class Stale(Written):
    def test_the_meter_names_the_agents_whose_response_is_older(self):
        self.nine_sessions((76, 76))
        self.start("fresh")
        self.redraw("fresh")
        self.respond("fresh", 0)
        self.assertEqual(self.stored()["stale"], ["crew-0", "crew-1"])
        self.respond("crew-1", 1)
        self.assertEqual(self.stored()["stale"], ["crew-0", "fresh"])

    def test_a_session_that_is_down_keeps_its_reading_and_is_named(self):
        self.nine_sessions((76,))
        came = self.readings()["crew-0"]["responded_at"]
        self.start("fresh")
        self.redraw("fresh")
        self.respond("fresh", 0)
        r = self.readings()["crew-0"]
        self.assertEqual((r["limits"]["seven_day"]["used_percentage"], r["responded_at"]), (76, came))
        self.assertEqual(self.stored()["stale"], ["crew-0"])

    def test_one_with_no_response_seen_is_named_only_when_its_figure_differs(self):
        self.start("late", used=76, api=500)
        self.start("same", used=0, api=500)
        self.start("fresh")
        self.redraw("fresh")
        self.respond("fresh", 0)
        self.redraw("late")
        self.redraw("same")
        self.assertEqual(self.stored()["stale"], ["late"])


if __name__ == "__main__":
    unittest.main()
