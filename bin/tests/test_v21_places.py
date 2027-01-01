#!/usr/bin/env python3
"""v21 (K1), v2.0.0 (part 4): a moving limit. Each room and the inspection has a baseline of places; past them the factory's places
move by one, never past places.most (bin/supply.py; test_v2_0_0_supply has its rule). Here: where the week lands, what stands when the watcher
does not turn, a hold, the record. places.most = 0: nothing is counted, and each agent has one order in work.

    python3 -m unittest discover -s bin/tests -p 'test_v21_places.py'
"""
import json
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import watched as Wd  # noqa: E402

NOW, MIN = Wd.NOW, Wd.MIN
HOUR, WEEK = 3600.0, 7 * 86400.0
RESETS = NOW + 3.5 * 86400            # the reset half a week away: the line at 43.5 + 12


def write_meter(config, used, now, resets=RESETS):
    path = config.at_root(config.gate["meter_file"])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    week = {"used_percentage": float(used), "resets_at": resets, "observed_at": now}
    with open(path, "w") as h:
        json.dump(dict(week, limits={"seven_day": week}), h)


OWN = 4                               # the toy factory's baselines: two rooms' one, and the inspection's two


class Places(Wd.Watched):
    """The figures here are the places past the baselines (OWN)."""
    ceiling = 3

    def setUp(self):
        super().setUp()
        import places
        import supply
        self.places = places
        busy = mock.patch.object(supply, "in_use", return_value=99)      # an estimate goes up only while every place is used; the move is the matter here
        busy.start()
        self.addCleanup(busy.stop)
        if self.ceiling is not None:
            self.most(self.ceiling)
            self.assertEqual(places.baselines(self.config()), OWN)

    def most(self, extra, board=""):
        self.write_config(Wd.CONFIG + "\n[places]\nmost = %d\n\n[board]\n%s" % (OWN + extra, board))
        return self.config()

    def past(self, config, now=None):
        return self.places.allowed(config, now) - OWN

    def step(self, used, now):
        config = self.config()
        write_meter(config, used, now)
        self.places.step(config, now)
        return self.places.read_state(config)["places"] - OWN

    def a_slow_week(self, start=NOW - 2 * HOUR, until=NOW, used=20.0, per_hour=0.25):
        """Readings every ten minutes from `start`, burning per_hour points: the landing low, three places' worth."""
        t = start
        while t <= until:
            self.step(used + per_hour * (t - start) / HOUR, t)
            t += 10 * MIN


class TheLanding(Places):
    def test_the_landing_is_the_reading_plus_the_burn_to_the_reset(self):
        config = self.config()
        self.a_slow_week()
        got, why = self.places.landing(config, NOW, self.places.read_state(config)["samples"])
        self.assertIsNone(why)
        self.assertAlmostEqual(got["burn"], 0.25, places=2)
        self.assertAlmostEqual(got["landing"], 20.5 + 0.25 * 84, places=1)

    def test_no_reading_or_no_burn_to_go_by_gives_none(self):
        config = self.config()
        self.assertEqual(self.places.landing(config, NOW)[0], None)
        self.step(20, NOW)
        self.step(20, NOW + 20 * MIN)
        got, why = self.places.landing(config, NOW + 20 * MIN)
        self.assertIsNone(got)
        self.assertIn("no burn", why)


class FailsClosed(Places):
    """Review 1 of #57 (2): with places the watcher has not worked out lately each agent has its own, and none is lent (enforcement
    fails closed)."""

    def test_places_older_than_the_bound_are_the_baselines(self):
        config = self.config()
        self.places._write_state(config, {"own": {}, "places": 2, "t": NOW})
        self.assertEqual(self.places.allowed(config, NOW + 60), 2)
        self.assertTrue(self.places.lends(config, NOW + 60))
        self.assertEqual(self.places.allowed(config, NOW + self.places.STATE_STALE + 1), OWN)
        self.assertFalse(self.places.lends(config, NOW + self.places.STATE_STALE + 1))
        self.places._write_state(config, {"own": {}, "places": 2})
        self.assertEqual(self.places.allowed(config, NOW), OWN, "a state that says no time")

    def test_the_caller_s_clock_decides_not_the_wall_clock(self):
        """Review 2 of #57 (1): the Lanes view and the share read the places at the time they are given."""
        config = self.config()
        self.places._write_state(config, {"own": {}, "places": 2, "t": 1000.0})
        self.assertEqual(self.places.lanes_view(config, None, 1060.0)["places"], 2)
        self.assertEqual(self.places.share(config, self.board.load(self.vault), now=1060.0)["places"], 2)

    def test_a_step_that_raises_leaves_the_baselines(self):
        config = self.config()
        self.places._write_state(config, {"own": {}, "places": 7, "t": NOW})
        old = self.places.step
        self.addCleanup(lambda: setattr(self.places, "step", old))

        def broken(config, now=None, rec=None):
            raise OSError("the meter cannot be read")
        self.places.step = broken
        for name, lines in self.fleetwatch.turn(config, NOW + 60):
            if name == "places":
                self.assertIn("cannot be worked out", lines[0][1])
                break
        self.assertEqual(self.places.allowed(config, NOW + 60), OWN)


class Unset(Places):
    ceiling = None

    def test_with_none_counted_the_places_stay_none_and_the_settings_have_their_defaults(self):
        import factory_config
        config = self.config()
        self.assertEqual((config.places["most"], config.places["move_minutes"], config.board["burn_hours"]), (0, 10, 6))
        self.assertEqual({k: factory_config.DEFAULTS["places"][k] for k in ("most", "room", "inspection")},
                         {"most": 24, "room": 1, "inspection": 2}, "what a factory that says nothing has")
        self.a_slow_week()
        self.assertEqual(self.places.allowed(config, NOW), 0)
        self.assertFalse(self.places.multi(config, "builders"))

    def test_with_none_counted_a_second_pick_is_refused_as_in_v20_6(self):
        r = self.add_order(task="p1-t1301-builders", stem="builders")
        gauge = r.stdout.split()[0]
        self.board.settle(self.vault, NOW)
        self.turn(NOW)                         # the loop sees the order picked
        self.b("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one")
        self.turn(NOW + MIN)
        r = self.run_board("pick", gauge, where="builders")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("one order a session", r.stderr)

    def test_a_bad_setting_is_refused(self):
        import factory_config
        for extra, words in (("[board]\nburn_hours = 0\n", "burn_hours"), ("[places]\nmove_minutes = 1.5\n", "move_minutes"),
                             ("[places]\nmove_minutes = 0\n", "move_minutes")):
            self.write_config(Wd.CONFIG + "\n" + extra)
            with self.assertRaises(factory_config.ConfigError) as e:
                self.config()
            self.assertIn(words, str(e.exception))


class AHold(Places):
    def test_a_hold_still_holds(self):
        self.a_slow_week()
        config = self.config()
        self.assertEqual(self.past(config, NOW), 3)
        write_meter(config, 60, NOW + 10 * MIN)     # over the line: the pace holds
        self.places.step(config, NOW + 10 * MIN)
        self.assertEqual(self.past(config, NOW + 10 * MIN), 2, "one less, and nothing starts")
        r = self.add_order(task="p1-t1301-builders", stem="builders")
        gauge = r.stdout.split()[0]
        self.board.settle(self.vault, NOW)
        import theloop
        self.assertIn("pace", theloop.pick_refused(config, "builders", gauge, now=NOW + 10 * MIN) or "")


class TheMeasure(Places):
    """K5: the capacity record, one line at every change and at least every ten minutes."""

    def lines(self):
        return self.places.read_lines(self.places.capacity_path(self.config()))

    def test_a_line_at_a_change_and_on_the_clock(self):
        config = self.config()
        for k in range(0, 6):                        # every two minutes, nothing changing: one line, then one at 10 min
            self.places.step(config, NOW + 2 * k * MIN)
        self.assertEqual([l["t"] for l in self.lines()], [NOW, NOW + 10 * MIN])
        self.b("stuck", self.wo, "--where", "the build", "--why", "nothing to name")   # builders: nothing in work
        self.places.step(config, NOW + 11 * MIN)
        got = self.lines()
        self.assertEqual(len(got), 3, "a change in what is in work is a line at once")
        for k in ("allowed", "in_use", "working", "idle_with_work", "idle_without", "waiting"):
            self.assertIn(k, got[-1])
        self.assertNotIn("builders", got[-1]["working"])
        self.assertIn("builders", got[0]["working"])

    def test_places_allowed_and_no_work_shows_as_that(self):
        self.a_slow_week()
        self.b("stuck", self.wo, "--where", "the build", "--why", "nothing to name")
        self.places.step(self.config(), NOW + MIN)
        last = self.lines()[-1]
        self.assertEqual((last["allowed"], last["in_use"], last["working"]), (OWN + 3, 0, []))
        self.assertIn("builders", last["idle_with_work"] + last["idle_without"])

    def test_status_says_it_in_one_line(self):
        self.a_slow_week()
        line = self.places.status_line(self.config(), now=NOW)
        self.assertNotIn("\n", line)
        self.assertRegex(line, r"^places: 7 of 7 at most, 0 subagents running, 0 on a borrowed place, 0 in line, the week lands at [0-9.]+ of 87")
        self.write_config(Wd.CONFIG)
        self.assertIn("not counted", self.places.status_line(self.config()))

    def test_the_watcher_s_turn_moves_the_places_and_says_a_change(self):
        config = self.most(3)
        write_meter(config, 20, NOW - 2 * HOUR)
        self.turn(NOW - 2 * HOUR)
        write_meter(config, 20.5, NOW)
        got = self.turn(NOW)
        self.assertTrue(any("places 5 -> 6" in w for _, w in got.get("places", [])), got)


if __name__ == "__main__":
    unittest.main()
