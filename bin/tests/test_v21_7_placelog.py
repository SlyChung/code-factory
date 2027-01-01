#!/usr/bin/env python3
"""v21.7, v2.0.0 (part 4, K3): every place in one state, now and in any past hour (bin/placelog.py): own, borrowed, kept or free;
a stop of the watcher's turns ends the measure; the exports' rows; and the screen's document.

    python3 -m unittest discover -s bin/tests -p 'test_v21_7_placelog.py'
"""
import datetime
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import test_v2_0_0_places as S  # noqa: E402

NOW, MIN = S.NOW, S.MIN
HOUR = 3600.0
UTC = datetime.timezone.utc


def line(t, own=0, borrowed=0, kept=0, free=0, **more):
    return dict({"t": t, "places": {"own": own, "borrowed": borrowed, "kept": kept, "free": free},
                 "held": {"weavers": {"own": own, "borrowed": borrowed}}}, **more)


class TheScreen(S.Seats):
    def view(self, now=NOW):
        import placelog
        return placelog.view(self.config(), self.board.load(self.vault), now)

    def test_every_place_is_in_one_state_and_every_subagent_on_its_agent_s_row(self):
        self.give(3)                                   # 4 with builders' own order
        self.run_("builders", self.wo, "a1")
        self.run_("builders", self.wo, "a2", parent="a1")
        self.run_("builders", self.wo, "a3")
        theirs = self.order("alpha", "smiths")
        self.line("smiths", theirs, NOW - 5 * MIN)
        v = self.view()
        c = v["counts"]
        self.assertEqual({k: c[k] for k in ("open", "running", "own", "borrowed", "kept", "free", "in_line")},
                         {"open": 4, "running": 2, "own": 1, "borrowed": 1, "kept": 1, "free": 1, "in_line": 1})
        self.assertEqual(c["waiting_since"], NOW - 5 * MIN)
        got = {a["agent"]: a for a in v["agents"]}
        self.assertEqual(sorted(got), ["builders", "smiths"])
        self.assertEqual([(r["order"], r["helper"], r["waits"]) for r in got["builders"]["rows"]],
                         [(self.wo, False, True), (self.wo, True, False), (self.wo, False, False)])
        self.assertEqual([w["order"] for w in got["smiths"]["waiting"]], [theirs])
        self.assertEqual(v["folded"], {"agents": ["masons", "readers", "inspector"], "places": 4})

    def test_lent_are_the_own_places_others_run_on(self):
        self.give(0)                                   # one place, builders' own
        self.places._write_state(self.config(), dict(self.places.read_state(self.config()), places=6, own={}))
        for n in range(4):
            self.run_("builders", self.wo, "a%d" % n)
        c = self.view()["counts"]
        self.assertEqual((c["baseline"], c["own"], c["borrowed"], c["lent"], c["free"]), (6, 1, 3, 3, 2))

    def test_an_order_in_work_with_no_subagent_is_on_its_room_s_panel(self):
        self.give(2)
        a, = self.view()["agents"]
        self.assertEqual((a["agent"], [p["order"] for p in a["picked"]], a["rows"]), ("builders", [self.wo], []))

    def test_where_nothing_is_counted_it_says_so(self):
        import test_v21_several as V
        self.write_config(V.Wd.CONFIG + V.EXTRA)
        v = self.view()
        self.assertEqual((v["most"], v["why"], v["counts"]["open"], v["counts"]["baseline"]), (0, None, 0, 0))


class TheRecord(S.Seats):
    def turn_at(self, t):
        import test_v21_places as P
        P.write_meter(self.config(), 20, t)
        return self.shipped(self.config(), t)

    def test_a_halt_ends_the_measure_there_and_the_turn_after_it_starts_it_again(self):
        import placelog
        self.turn_at(NOW)
        placelog.note_stop(self.config(), NOW + 3 * MIN, "gate")
        placelog.note_stop(self.config(), NOW + 5 * MIN, "gate")
        placelog.note_stop(self.config(), NOW + 5 * MIN, "halt")
        self.assertEqual(placelog.read_state(self.config())["stopped"], "halt", "what stops it now, and no second event")
        self.turn_at(NOW + 6 * MIN)
        self.assertEqual([(e["t"], e["why"]) for e in placelog.read_events(self.config())], [(NOW + 3 * MIN, "gate")], "said once")
        lines = self.places.read_lines(self.places.capacity_path(self.config()))
        got = placelog.totals(lines + placelog.stops(placelog.read_events(self.config())), [(NOW, NOW + 10 * MIN)], NOW + 10 * MIN)
        self.assertEqual(got[0]["measured"], 7 * MIN)

    def test_the_last_turn_of_the_day_before_is_kept(self):
        import placelog
        self.turn_at(NOW)
        self.assertIsNone(placelog.read_state(self.config())["day_before"])
        self.turn_at(NOW + 86400)
        self.turn_at(NOW + 86400 + 2 * MIN)
        self.assertEqual((placelog.read_state(self.config())["day_before"], placelog.read_state(self.config())["t"]), (NOW, NOW + 86400 + 2 * MIN))

    def test_a_record_that_fails_leaves_the_turn_whole_and_says_so(self):
        import placelog
        os.makedirs(placelog.state_path(self.config()) + ".tmp")
        self.assertIn("the places' record failed", str(self.turn_at(NOW)))
        self.assertEqual(self.places.read_state(self.config())["t"], NOW)

    def test_a_start_put_right_is_no_second_start(self):
        """The seventh review of part 4, K3: two of one kind that started in the other order were three on the screen."""
        import placelog
        rows = placelog.count_rows([
            {"t": 1, "event": "taken", "id": "c7", "entry": {"type": "builder"}}, {"t": 1, "event": "taken", "id": "c8", "entry": {"type": "builder"}},
            {"t": 2, "event": "started", "id": "c7", "agent": "b8", "stem": "builders", "order": "wo7"},
            {"t": 3, "event": "started", "id": "c8", "agent": "b8", "stem": "builders", "order": "wo8", "again": True},
            {"t": 4, "event": "started", "id": "c7", "agent": "b7", "stem": "builders", "order": "wo7"}])
        self.assertEqual([(r["t"], r["subagent"], r["order"]) for r in rows], [(2, "b8", "wo8"), (4, "b7", "wo7")])

    def test_a_start_an_end_and_a_refusal_are_the_day_s_rows(self):
        import placelog
        rows = placelog.count_rows([
            {"t": NOW, "event": "taken", "id": "x", "stem": "smiths", "order": "wo1", "entry": {"id": "x", "stem": "smiths", "type": "builder"}},
            {"t": NOW + 1, "event": "started", "id": "x", "agent": "a1", "stem": "smiths", "order": "wo1"},
            {"t": NOW + 2, "event": "refused", "stem": "masons", "order": "wo2", "type": "scout", "why": "none free"},
            {"t": NOW + 3, "event": "ended", "id": "y", "agent": None, "stem": "smiths", "order": "wo1", "why": "never started"},
            {"t": NOW + 9, "event": "ended", "id": "x", "agent": "a1", "stem": "smiths", "order": "wo1"}])
        self.assertEqual([(r["event"], r["agent"], r["order"], r["type"]) for r in rows],
                         [("started", "smiths", "wo1", "builder"), ("refused", "masons", "wo2", "scout"), ("ended", "smiths", "wo1", "builder")])


class TheClock(unittest.TestCase):
    def test_the_offsets_name_each_change_of_the_clocks_to_the_minute(self):
        from zoneinfo import ZoneInfo
        import placelog
        at = lambda *a: datetime.datetime(*a, tzinfo=UTC).timestamp()                            # noqa: E731
        got = placelog.offsets(at(2026, 1, 1), at(2026, 12, 22, 5, 17), ZoneInfo("EST5EDT"))
        self.assertEqual(got, [[at(2026, 1, 1), -18000], [at(2026, 3, 8, 7), -14400], [at(2026, 11, 1, 6), -18000]])
        self.assertEqual(placelog.offsets(at(2026, 1, 1), at(2026, 2, 1), UTC), [[at(2026, 1, 1), 0]])


class AnyPastHour(unittest.TestCase):
    DAY = datetime.datetime(2026, 12, 22, tzinfo=UTC).timestamp()

    def setUp(self):
        import placelog
        self.log = placelog

    def made_up(self):
        """A day of lines every ten minutes: one on its own place all day, one borrowed on odd hours, two kept from noon."""
        return [line(self.DAY + n * 600, 1, (n // 6) % 2, 2 if n >= 72 else 0, 5) for n in range(144)]

    def test_the_hourly_totals_equal_the_sums_of_the_lines(self):
        hours = self.log.hour_rows(self.made_up(), self.DAY, self.DAY + 86400, UTC, until=self.DAY + 86400)
        whole = [r for r in hours if r[1] == ""]
        self.assertEqual(len(whole), 24)
        by = {k: round(sum(r[self.log.HOUR_COLS.index(k)] for r in whole), 3) for k in self.log.STATES}
        self.assertEqual(by, {"own": 24.0, "borrowed": 12.0, "kept": 24.0, "free": 120.0})
        for k in self.log.STATES:
            self.assertAlmostEqual(by[k], sum(l["places"][k] for l in self.made_up()) / 6.0, places=2)
        room = [r for r in hours if r[1] == "weavers"]
        self.assertEqual([round(sum(r[k] for r in room), 3) for k in (2, 3, 4)], [36.0, 24.0, 12.0])
        day = self.log.hour_rows(self.made_up(), self.DAY, self.DAY + 86400, UTC, unit=86400, until=self.DAY + 86400)
        self.assertEqual(day[0][2], 24 + 12 + 24 + 120)

    def test_a_line_before_the_record_is_not_measured_and_never_zero(self):
        """And one of v21.7's, which counted orders."""
        old = {"t": self.DAY + 60, "allowed": 3, "in_use": 1, "working": ["weavers"]}
        orders = {"t": self.DAY + 90, "places": {"working": 1, "lent": 0, "could": 0, "free": 5, "own": 4, "extra": 2}}
        got = self.log.totals([old, orders], self.log.buckets("hour", 24, self.DAY + 3000, UTC), self.DAY + 3000)
        self.assertEqual([c["measured"] for c in got], [0.0] * 24)
        self.assertEqual(self.log.hour_rows([old, orders], self.DAY, self.DAY + 86400, UTC), [])

    def test_a_watcher_that_stopped_measures_nothing_past_two_waits(self):
        got = self.log.totals([line(self.DAY, 1, free=1)], [(self.DAY, self.DAY + 3600)], self.DAY + 3600)
        self.assertEqual(got[0]["measured"], self.log.LINE_HOLDS)

    def test_a_watcher_told_to_turn_seldom_measures_every_minute_of_the_hour(self):
        lines = [line(self.DAY + n * 1800, 1, free=1, gap=3600) for n in range(3)]
        got = self.log.totals(lines, [(self.DAY, self.DAY + 3600)], self.DAY + 3600)
        self.assertEqual(got[0]["measured"], 3600)

    def test_the_period_s_events_in_order(self):
        lines = [line(self.DAY, free=6, holding=False, max=3), line(self.DAY + 600, free=6, holding=True, max=3),
                 line(self.DAY + 1200, free=6, holding=False, max=3), line(self.DAY + 1800, free=6, holding=False, max=8)]
        steps = [{"t": self.DAY + 2000 + n * 120, "was": n, "places": n + 1} for n in range(8)]
        got = self.log.happened(lines, steps, [{"release": "v21.7", "at": "2026-12-22T01:00:00Z"}], self.DAY,
                                self.DAY + 86400)
        self.assertEqual([e["text"] for e in got], ["pace hold", "hold lifted", "the most places raised to 8",
                                                    "places 0 to 8", "v21.7 installed"])

    def test_days_are_the_factory_s_own_across_a_clock_change(self):
        from zoneinfo import ZoneInfo
        tz = ZoneInfo("EST5EDT")
        now = datetime.datetime(2026, 11, 3, 12, tzinfo=tz).timestamp()
        got = self.log.buckets("day", 14, now, tz)
        self.assertEqual({b - a for a, b in got}, {86400.0, 90000.0})
        self.assertTrue(all(a[1] == b[0] for a, b in zip(got, got[1:])))

    def test_a_long_record_is_read_from_its_end(self):
        import tempfile
        import places
        path = os.path.join(tempfile.mkdtemp(prefix="cf-v217-"), "r.jsonl")
        with open(path, "w") as h:
            for n in range(20000):
                h.write(json.dumps({"t": 1000.0 * n, "x": "y" * 40}) + "\n")
        got = places.read_lines(path, since=1000.0 * 19000)
        self.assertEqual([l["t"] for l in got], [1000.0 * n for n in range(19000, 20000)])
        with open(path, "rb") as h:
            places._from(h, 1000.0 * 19000)
            self.assertGreater(h.tell(), os.path.getsize(path) / 2)


if __name__ == "__main__":
    unittest.main()
