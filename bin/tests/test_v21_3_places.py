#!/usr/bin/env python3
"""v21.3: the pace and the places work from a mid-week reset on the pass that reads it. The first factory's day: the
week at 76%, its reset time unmoved, then a response reading 0%.

    python3 -m unittest discover -s bin/tests -p 'test_v21_3_places.py'
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v21_places as V  # noqa: E402

NOW, MIN, HOUR = V.NOW, V.MIN, V.HOUR
RESETS = NOW + 40 * HOUR


def write_told(config, used, responded, seen=None, resets=RESETS):
    path = config.at_root(config.gate["meter_file"])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    week = {"used_percentage": float(used), "resets_at": resets, "observed_at": seen or responded,
            "responded_at": responded}
    with open(path, "w") as h:
        json.dump(dict(week, limits={"seven_day": week}), h)
    drawn(config, seen or responded)


def drawn(config, t):
    """An agent's status line drawn at t (readings.json)."""
    path = os.path.join(os.path.dirname(config.at_root(config.gate["meter_file"])), "readings.json")
    with open(path, "w") as h:
        json.dump({"agents": {"readers": {"read_at": t}}}, h)


class TheReset(V.Places):
    ceiling = 8

    def state(self):
        return self.places.read_state(self.config())

    def a_morning(self, per_hour=3.0):
        """Two hours to NOW, rising per_hour points an hour to 76%: the landing at the ceiling or past it, no place."""
        t = NOW - 2 * HOUR
        while t < NOW:
            write_told(self.config(), 76 + per_hour * (t - NOW) / HOUR, t)
            self.places.step(self.config(), t)
            t += 10 * MIN

    def test_the_landing_falls_and_the_shortfall_starts_on_that_pass(self):
        """The first factory's figures: 76% used, landing at 82.9 of 87, 40 hours left."""
        self.a_morning(per_hour=6.9 / 40)
        st = self.state()
        self.assertAlmostEqual(st["landing"]["landing"], 82.9, places=0)
        self.assertEqual((st["target"], st.get("short_since")), (0, None))
        write_told(self.config(), 0, NOW)
        self.places.step(self.config(), NOW)
        st = self.state()
        self.assertEqual(st["landing"]["used"], 0)
        self.assertEqual(st["short_since"], NOW)
        self.assertGreater(st["target"], 0)

    def test_the_burn_after_a_reset_counts_what_was_used_since_it(self):
        """20 points in the two hours after the reset are not hidden behind the 76 before it."""
        self.a_morning()
        for n in range(13):
            t = NOW + n * 10 * MIN
            write_told(self.config(), n * 20 / 12.0, t)
            self.places.step(self.config(), t)
        got = self.state()["landing"]
        self.assertAlmostEqual(got["burn"], (5.5 + 20) / 4.0, places=1)

    def test_a_small_step_down_is_no_reset(self):
        self.a_morning()
        for n, used in enumerate((76, 75, 76, 75, 76)):
            write_told(self.config(), used, NOW + n * MIN)
            self.places.step(self.config(), NOW + n * MIN)
        self.assertAlmostEqual(self.state()["landing"]["burn"], 6 / (2 + 4 / 60.0), places=1)

    def used_over(self, *readings, untold=()):
        """readings: (hours in, used), or (hours in, used, the hour its response came); untold: the places in them of
        those that do not say when it came."""
        return round(self.places.used_over([[NOW + r[0] * HOUR, r[1], RESETS] + (
            [None] if n in untold else [NOW + r[-1 if len(r) > 2 else 0] * HOUR]) for n, r in enumerate(readings)]), 2)

    def test_each_stretch_between_resets_counts(self):
        """Reviews 1 to 10: a fall of RESET_DROP is a reset, at any height, and the use on both sides of it counts."""
        for readings, used in ((((0, 70), (1, 76), (2, 0), (3, 5), (4, 9)), 6 + 9),
                               (((0, 3), (1, 20), (2, 38), (3, 40), (4, 0), (5, 10)), 37 + 10),
                               (((0, 3), (1, 6), (1.1, 0), (1.3, 2), (1.6, 10)), 3 + 10),
                               (((0, 2), (3, 10), (3.1, 0), (3.2, 1)), 8 + 1), ((), 0), (((0, 9),), 0),
                               (((0, 40), (2.97, 40, 0), (3, 52)), 12), (((0, 3), (1, 3, 0), (1.03, 12), (1.06, 0), (1.1, 1)), 10),
                               (((0, 76), (.5, 75), (1, 76), (1.5, 75)), 0),
                               (((0, 41), (1, 53, .25), (4, 53, 3)), 12)):
            with self.subTest(readings=readings):
                self.assertEqual(self.used_over(*readings), used)

    def test_an_old_figure_dated_late_is_hardly_any_use(self):
        """Reviews 8 to 13: calls side by side that began before the reset, dated after another session's first one
        since, however long after, however long the figure stands and whatever follows."""
        stood = [(n / 30.0, 76, 1 / 30.0) for n in range(1, 11)]
        for readings, used in (([(n / 30.0, u) for n, u in enumerate((0, 0, 76, 76, 1, 2))], 1),
                               ([(n / 30.0, u) for n, u in enumerate((76, 0) * 8)], 0),
                               ([(0, 0)] + stood + [(.4, 1), (.45, 2)], 1), ([(0, 70), (1, 71), (1.1, 0), (1.6, 76), (1.65, 1)], 1),
                               ([(0, 0), (2, 76), (2.03, 1), (3, 2)], 1)):
            with self.subTest(readings=readings):
                self.assertAlmostEqual(self.used_over(*readings), used, places=1)

    def test_a_dip_takes_nothing_back(self):
        """Reviews 11 and 13: a figure a few points old for a turn, under a reset's fall."""
        for readings, used in (([(0, 40), (2, 50)] + [(2 + n / 30.0, u) for n, u in enumerate((46, 50) * 4, 1)], 10),
                               ([(0, 1), (.03, 5), (.06, 1), (1, 3), (2, 5)], 4)):
            with self.subTest(readings=readings):
                self.assertAlmostEqual(self.used_over(*readings), used, places=1)

    def test_a_week_going_faster_than_the_bound_still_counts_at_it(self):
        """Review 12: never no burn at all: 40 points an hour for two hours, a response every ten minutes."""
        self.assertGreater(self.used_over(*[(n / 6.0, 10 + n * 40 / 6.0) for n in range(13)]), 59)

    def test_up_to_the_last_reading_that_does_not_say_the_window_counts_as_before(self):
        """The last less the first, as v21.2: figures of two sessions may be taken in turn, for as long as they last."""
        for figures, untold, used in (((40, 76, 40, 76, 41), range(5), 1), ((50, 51, 52, 53, 54), (1, 3), 4),
                                      ((50, 54, 53, 57, 56), range(5), 6), ((70, 76, 0, 5), (0, 1), 6 + 5),
                                      ((50, 60, 76, 0, 20), (0,), 26 + 20)):
            with self.subTest(figures=figures):
                self.assertEqual(self.used_over(*enumerate(figures), untold=untold), used)
        self.assertEqual(self.used_over((0, 40), (3, 52), untold=(0,)), 12)     # review 11: over the install itself
        alternating = [(n / 10.0, u) for n, u in enumerate((76, 40, 76, 40))] + [(.4 + n / 2.0, 77) for n in range(8)]
        self.assertLessEqual(self.used_over(*alternating, untold=range(4)), 5)     # review 12
        redrawn = ((0, 40), (1, 40), (2, 40), (2.97, 40), (3, 52), (3.5, 52), (4, 53))
        self.assertEqual(self.used_over(*redrawn, untold=range(4)), 13)            # review 13

    def test_a_line_drawn_while_the_watcher_worked_is_a_drawing(self):
        """Review 5: the turn's time is taken before its first passes."""
        write_told(self.config(), 40, NOW - 2 * HOUR)
        drawn(self.config(), NOW + 20)
        self.assertEqual(self.places.keep_reading(self.config(), {}, NOW)[-1][0], NOW)

    def test_a_drawing_time_ahead_of_the_clock_is_no_drawing(self):
        """Review 4: the machine's clock was put back."""
        write_told(self.config(), 40, NOW - 6 * HOUR)
        drawn(self.config(), NOW + HOUR)
        self.assertNotIn(NOW, [s[0] for s in self.places.keep_reading(self.config(), {}, NOW)])

    def test_an_idle_factory_s_burn_falls_with_the_clock(self):
        """No response for two hours: nothing was used, as the gate reads it, though the reading is two hours old."""
        self.a_morning()
        for n in range(13):
            drawn(self.config(), NOW + n * 10 * MIN)
            self.places.step(self.config(), NOW + n * 10 * MIN)
        self.assertLess(self.state()["landing"]["burn"], 2.0)

    def test_a_meter_nothing_writes_any_more_is_no_slow_week(self):
        """Review 2: the status lines stopped (a full disk): the figure ages out and gives no place, as before."""
        self.a_morning()
        for n in range(48):
            self.places.step(self.config(), NOW + n * 10 * MIN)
        self.assertEqual((self.state()["places"], self.state()["landing"].get("landing")), (0, None))


if __name__ == "__main__":
    unittest.main()
