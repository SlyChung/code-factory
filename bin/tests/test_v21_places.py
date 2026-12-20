#!/usr/bin/env python3
"""v21 (K1): a moving limit. Each trade and the inspector may have one order in work; on top of that the factory has
extra places, moved each watcher turn between 0 and board.extra_places_max from where the week will land: one for each
board.place_step points by which the landing falls short of the pace's ceiling. Up by one a turn, only once the
shortfall has held board.shortfall_minutes; down at once; no memory of a past shortfall. Unset, nothing changes.

    python3 -m unittest discover -s bin/tests -p 'test_v21_places.py'
"""
import json
import os
import sys
import unittest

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


def land(landing, used=20.0, line=55.5, ceiling=87.0, holding=False):
    return {"used": used, "line": line, "ceiling": ceiling, "holding": holding, "burn": 0.1, "landing": landing,
            "hours_left": 84}


class Places(Wd.Watched):
    ceiling = 3

    def setUp(self):
        super().setUp()
        import places
        self.places = places
        if self.ceiling is not None:
            self.write_config(Wd.CONFIG + "\n[board]\nextra_places_max = %d\n" % self.ceiling)

    def config_with(self, extra):
        self.write_config(Wd.CONFIG + "\n[board]\n" + extra)
        return self.config()

    def step(self, used, now):
        config = self.config()
        write_meter(config, used, now)
        self.places.step(config, now)
        return self.places.read_state(config).get("places")

    def a_slow_week(self, start=NOW - 2 * HOUR, until=NOW, used=20.0, per_hour=0.25):
        """Readings every ten minutes from `start`, burning per_hour points: the landing low, three places' worth."""
        t = start
        while t <= until:
            self.step(used + per_hour * (t - start) / HOUR, t)
            t += 10 * MIN


class TheLanding(Places):
    def test_the_places_at_each_landing(self):
        config = self.config()
        got = {x: self.places.target(config, land(x)) for x in (100, 87, 80, 77.5, 67, 60, 40, 10)}
        self.assertEqual(got, {100: 0, 87: 0, 80: 0, 77.5: 0, 67: 2, 60: 2, 40: 3, 10: 3})
        self.assertEqual(self.places.target(config, land(76.9)), 1, "one for each 10 points short")

    def test_none_at_or_over_the_line_none_in_a_hold_none_without_a_landing(self):
        config = self.config()
        self.assertEqual(self.places.target(config, land(30, used=56, line=55.5)), 0)
        self.assertEqual(self.places.target(config, land(30, holding=True)), 0)
        self.assertEqual(self.places.target(config, None), 0)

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
        self.assertEqual(self.places.read_state(config)["places"], 0)


class TheMove(Places):
    def test_up_by_one_a_turn_and_only_after_the_set_time(self):
        self.a_slow_week()                     # two hours of readings, the target 3 from the first hour on
        config = self.config()
        lines = self.places.read_lines(self.places.record_path(config))
        self.assertEqual([l["places"] for l in lines], [1, 2, 3], lines)
        first = lines[0]["t"]
        self.assertEqual(first, NOW - HOUR + 30 * MIN, "the target stood from the hour's reading; 30 min after it")
        self.assertEqual([l["t"] - first for l in lines], [0, 10 * MIN, 20 * MIN], "one a turn, never two")
        for k in ("used", "line", "ceiling", "burn", "landing", "why"):
            self.assertIn(k, lines[0])

    def test_down_at_once(self):
        self.a_slow_week()
        self.assertEqual(self.step(70, NOW + 10 * MIN), 0, "a burn that lands past the ceiling: none, at once")
        lines = self.places.read_lines(self.places.record_path(self.config()))
        self.assertEqual((lines[-1]["was"], lines[-1]["places"]), (3, 0))

    def test_never_over_the_ceiling_of_places(self):
        self.write_config(Wd.CONFIG + "\n[board]\nextra_places_max = 1\n")
        self.a_slow_week()
        self.assertEqual(self.places.read_state(self.config())["places"], 1)

    def test_an_empty_list_for_a_day_builds_no_claim(self):
        """A day of readings that never move (nothing to work), then work: the places the landing gives now, no
        more; the integral a PID loop would have wound up is not there."""
        self.write_config(Wd.CONFIG + "\n[board]\nextra_places_max = 9\n")
        self.a_slow_week(start=NOW - 26 * HOUR, until=NOW - 2 * HOUR, used=20.0, per_hour=0.0)
        config = self.config()
        self.assertEqual(self.places.read_state(config)["places"], 6, "a landing at 20: 67 short, six places")
        self.a_slow_week(start=NOW - 2 * HOUR + 10 * MIN, until=NOW + 2 * HOUR, used=20.0, per_hour=0.5)
        got, _ = self.places.landing(config, NOW + 2 * HOUR)
        self.assertEqual(self.places.read_state(config)["places"], self.places.target(config, got))
        self.assertEqual(self.places.target(config, got), int((87 - got["landing"]) // 10))


class AHalt(Places):
    def test_the_shortfall_clock_leaves_a_halt_out(self):
        """The rulings of 2026-12-10 evening, 2: a clock that waits reads halt.elapsed. A shortfall that stood 30 minutes,
        20 of them inside a halt, has stood 10: no place yet."""
        import json as _json
        import halt
        config = self.config()
        self.a_slow_week(start=NOW - 2 * HOUR, until=NOW - HOUR)     # an hour of readings: the burn, and the target
        st = self.places.read_state(config)
        st.update(places=0, short_since=None)
        self.places._write_state(config, st)
        os.makedirs(halt.folder(config), exist_ok=True)
        with open(halt.path(config, halt.SPANS), "a") as h:
            h.write(_json.dumps({"halted": halt.iso(NOW - HOUR + 5 * MIN), "resumed": halt.iso(NOW - HOUR + 25 * MIN),
                                 "why": None, "now": False}) + "\n")
        self.step(20.0 + 0.25, NOW - HOUR)                           # the shortfall starts its clock
        self.assertEqual(self.step(20.0 + 0.25, NOW - HOUR + 30 * MIN), 0, "10 minutes outside the halt: not yet")
        self.assertEqual(self.step(20.0 + 0.25, NOW - HOUR + 50 * MIN), 1, "30 minutes outside it: one place")


class FailsClosed(Places):
    """Review 1 of #57 (2): places the watcher has not worked out lately are none (enforcement fails closed)."""

    def test_places_older_than_the_bound_are_none(self):
        config = self.config()
        self.places._write_state(config, {"places": 2, "t": NOW})
        self.assertEqual(self.places.allowed(config, NOW + 60), 2)
        self.assertEqual(self.places.allowed(config, NOW + self.places.STATE_STALE + 1), 0)
        self.places._write_state(config, {"places": 2})
        self.assertEqual(self.places.allowed(config, NOW), 0, "a state that says no time")

    def test_the_caller_s_clock_decides_not_the_wall_clock(self):
        """Review 2 of #57 (1): the Lanes view and the share read the places at the time they are given."""
        config = self.config()
        self.places._write_state(config, {"places": 2, "t": 1000.0})
        self.assertEqual(self.places.lanes_view(config, None, 1060.0)["places"], 2)
        self.assertEqual(self.places.share(config, self.board.load(self.vault), now=1060.0)["places"], 2)

    def test_a_step_that_raises_leaves_no_place(self):
        config = self.config()
        self.places._write_state(config, {"places": 3, "t": NOW})
        old = self.places.step
        self.addCleanup(lambda: setattr(self.places, "step", old))

        def broken(config, now=None, rec=None):
            raise OSError("the meter cannot be read")
        self.places.step = broken
        for name, lines in self.fleetwatch.turn(config, NOW + 60):
            if name == "places":
                self.assertIn("cannot be worked out", lines[0][1])
                break
        self.assertEqual(self.places.allowed(config, NOW + 60), 0)


class Unset(Places):
    ceiling = None

    def test_unset_the_places_stay_none_and_the_settings_have_their_defaults(self):
        config = self.config()
        self.assertEqual((config.board["extra_places_max"], config.board["place_step"], config.board["burn_hours"],
                          config.board["shortfall_minutes"]), (None, 10, 6, 30))
        self.a_slow_week()
        self.assertEqual(self.places.allowed(config, NOW), 0)
        self.assertFalse(self.places.multi(config, "builders"))

    def test_unset_a_second_pick_is_refused_as_in_v20_6(self):
        r = self.run_board("add", "order", "gauge-t1", "builders", where="planner")
        gauge = r.stdout.split()[0]
        self.board.settle(self.vault, NOW)
        self.turn(NOW)                         # the loop sees the order picked
        self.b("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one")
        self.turn(NOW + MIN)
        r = self.run_board("pick", gauge, where="builders")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("one order a session", r.stderr)

    def test_a_bad_setting_is_refused(self):
        import factory_config
        for extra, words in (("extra_places_max = -1\n", "extra_places_max"), ('place_step = "ten"\n', "place_step"),
                             ("burn_hours = 0\n", "burn_hours"), ("shortfall_minutes = 1.5\n", "shortfall_minutes")):
            self.write_config(Wd.CONFIG + "\n[board]\n" + extra)
            with self.assertRaises(factory_config.ConfigError) as e:
                self.config()
            self.assertIn(words, str(e.exception))


class AHold(Places):
    def test_a_hold_still_holds(self):
        self.a_slow_week()
        config = self.config()
        self.assertEqual(self.places.allowed(config, NOW), 3)
        write_meter(config, 60, NOW + 10 * MIN)     # over the line: the pace holds
        self.places.step(config, NOW + 10 * MIN)
        self.assertEqual(self.places.allowed(config, NOW + 10 * MIN), 0)
        r = self.run_board("add", "order", "gauge-t1", "builders", where="planner")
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
        self.assertEqual((last["allowed"], last["in_use"], last["working"]), (3, 0, []))
        self.assertIn("builders", last["idle_with_work"] + last["idle_without"])

    def test_status_says_it_in_one_line(self):
        self.a_slow_week()
        line = self.places.status_line(self.config(), now=NOW)
        self.assertNotIn("\n", line)
        self.assertRegex(line, r"^places: 3 extra of 3 allowed, 0 in use \(0 for verdicts\), the week lands at [0-9.]+ of 87")
        self.write_config(Wd.CONFIG)
        self.assertIn("unset", self.places.status_line(self.config()))

    def test_the_watcher_s_turn_moves_the_places_and_says_a_change(self):
        config = self.config_with("extra_places_max = 3\nshortfall_minutes = 0\n")
        write_meter(config, 20, NOW - 2 * HOUR)
        self.turn(NOW - 2 * HOUR)
        write_meter(config, 20.5, NOW)
        got = self.turn(NOW)
        self.assertTrue(any("extra places 0 -> 1" in w for _, w in got.get("places", [])), got)


if __name__ == "__main__":
    unittest.main()
