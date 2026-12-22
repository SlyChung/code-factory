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

    def test_a_stray_high_figure_gone_again_is_no_use(self):
        """Review 1: one pass's 76 between readings of 0 and 1."""
        w = [[n, u, RESETS] for n, u in enumerate((0, 0, 76, 0, 1))]
        self.assertEqual(self.places.used_over(w), 1)
        self.assertEqual(self.places.used_over([[n, u, RESETS] for n, u in enumerate((70, 74, 76, 76, 0, 5, 9))]), 6 + 9)
        self.assertEqual(self.places.used_over([]), 0)

    def test_a_reset_early_in_the_week_is_one(self):
        """Review 2: the readings began under RESET_DROP."""
        w = [[n, u, RESETS] for n, u in enumerate((3, 20, 38, 40, 0, 10))]
        self.assertEqual(self.places.used_over(w), 37 + 10)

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
