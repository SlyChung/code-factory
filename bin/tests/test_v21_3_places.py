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

    def test_the_landing_falls_on_that_pass(self):
        """The first factory's figures: 76% used, landing at 82.9 of 87, 40 hours left."""
        self.a_morning(per_hour=6.9 / 40)
        st = self.state()
        self.assertAlmostEqual(st["landing"]["landing"], 82.9, places=0)
        self.assertAlmostEqual(st["landing"]["used"], 76, places=0)
        write_told(self.config(), 0, NOW)
        self.places.step(self.config(), NOW)
        st = self.state()
        self.assertEqual(st["landing"]["used"], 0)
        self.assertEqual(st["target"], st["places"], "K5: the week has room again, so the estimate goes up from here")
        self.assertIn("behind its pace line", st["why"])

    def test_a_small_step_down_is_no_reset(self):
        self.a_morning()
        for n, used in enumerate((76, 75, 76, 75, 76)):
            write_told(self.config(), used, NOW + n * MIN)
            self.places.step(self.config(), NOW + n * MIN)
        self.assertAlmostEqual(self.state()["landing"]["burn"], 6 / (2 + 4 / 60.0), places=1)

    def burn(self, *figures, untold=()):
        """The burn on the last of the figures, one every half hour; untold: the places of those that do not say when
        their response came."""
        self.places._write_state(self.config(), {})
        for n, used in enumerate(figures):
            t = NOW + n * HOUR / 2
            write_told(self.config(), used, t)
            if n in untold:
                path = self.config().at_root(self.config().gate["meter_file"])
                with open(path) as h:
                    week = json.load(h)["limits"]["seven_day"]
                week.pop("responded_at")
                with open(path, "w") as h:
                    json.dump(dict(week, limits={"seven_day": week}), h)
            self.places.step(self.config(), t)
        return round(self.state()["landing"]["burn"], 2)

    def test_the_burn_after_a_reset_counts_from_it(self):
        self.assertEqual(self.burn(70, 73, 76, 0, 5, 10, 15), 10)
        self.assertEqual(self.burn(70, 73, 76, 0, 5), 5, "over an hour at least")
        self.assertEqual(self.burn(4, 14, 25, 40, 0, 6, 12), 12, "review 15: the window's first reading is a low one")
        self.assertEqual(self.burn(76, 76, 0, 5, 10, untold=range(2)), 10, "review 16: none before it says when")
        self.assertEqual(self.burn(76, 76, 4, 0, 6), 6, "review 16: down in two steps")

    def test_which_reading_a_reset_shows_at(self):
        """Reviews 15 to 19: (figures an hour apart, the place of the reset's reading)."""
        for figures, place in (((76, 0, 0, 0, 0, 0, 5), 1), ((8, 0, 9, 10, 11), 1), ((4, 40, 0, 12), 2), ((76, 4, 0, 6), 2),
                               ((76, 0, 0, 76, 0, 5), 1), ((76, 0, 1, 2, 0, 3), 1),
                               ((76, 0, 0, 76, 76, 1, 2), 1), ((70, 0, 10, 20, 75, 76, 21, 22), 1),     # old high ones
                               ((70, 0, 10, 20, 76, 19, 22), 1),
                               ((60, 70, 64, 64, 70, 71), None), ((66, 70, 64, 70), None),              # old low ones
                               ((1, 8, 9, 3, 9, 10), None), ((76, 0, 10, 20, 29, 30, 24, 30), 1),
                               ((10, 20, 30), None), ((5,), None),
                               ((76, 0, 10, 20, 30, 2, 10, 18), 1), ((76, 9, 12), None)):      # by choice, not seen
            with self.subTest(figures=figures):
                window = [[NOW + n * HOUR, u, RESETS, NOW + n * HOUR] for n, u in enumerate(figures)]
                self.assertEqual(self.places.last_reset(window), None if place is None else window[place])

    def test_an_old_figure_that_comes_and_goes_leaves_no_mark(self):
        """Reviews 1 to 14: calls side by side that began before the reset, dated after another session's first since;
        or a figure a few points old."""
        self.assertEqual(self.burn(70, 0, 76, 1, 2, 3), 1.5)
        self.assertEqual(self.burn(70, 0, 10, 20, 76, 21, 22), 8.8)        # review 16
        self.assertEqual(self.burn(60, 62, 64, 66, 70, 64, 70), 3.33)

    def test_no_reset_and_the_burn_is_as_before(self):
        self.assertEqual(self.burn(10, 14, 13, 40, 50), 20)

    def test_readings_that_do_not_say_are_no_reset(self):
        """v21.2's figures, two sessions' in turn, and an older CLI's: the last less the first."""
        self.assertEqual(self.burn(76, 40, 76, 40, 77, untold=range(4)), .5)
        self.assertEqual(self.burn(40, 76, 40, 76, 48, untold=range(5)), 4)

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
        write_told(self.config(), 20, NOW)
        self.places._write_state(self.config(), dict(self.state(), places=V.OWN, moved=None))
        for n in range(48):
            self.places.step(self.config(), NOW + n * 10 * MIN)
        self.assertEqual((self.state()["places"], self.state()["landing"].get("landing")), (V.OWN + 6, None), "one each ten minutes for an hour, and no more")
        self.assertIn("has said nothing", self.state()["why"])


if __name__ == "__main__":
    unittest.main()
