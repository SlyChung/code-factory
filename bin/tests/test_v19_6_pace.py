#!/usr/bin/env python3
"""v19.6 (K1): the gate paces the week. For the weekly limit the factory may have used, at any moment, the share of the
window elapsed x (gate.threshold - gate.owner_reserve) + gate.pace_lead. At or above that line and under the threshold
the factory holds: what was picked before the hold goes on (its verdict, its fix after a denial, its merge), and nothing
new starts (no order told, a pick refused with the time picking resumes, no planner job, no housekeeping, no morning
pass). It lifts gate.pace_resume under the line, and each waiting agent is then told once. Every test here goes through
the watcher's own turn() (watched.py) with the real meter file.

    python3 -m unittest discover -s bin/tests -p 'test_v19_6_pace.py'
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import watched as Wd  # noqa: E402
import test_v19_3_planner as P  # noqa: E402
import test_v19_4_housekeeping as H  # noqa: E402

NOW, MIN = Wd.NOW, Wd.MIN
WEEK = 7 * 86400.0


def write_meter(config, used, now, share=None, resets=None):
    """A reading of the weekly limit, as the status line's writer stores it, `share` of the way through its window."""
    path = config.at_root(config.gate["meter_file"])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    resets = now + (1 - share) * WEEK if resets is None else resets
    week = {"used_percentage": float(used), "resets_at": resets, "observed_at": now}
    with open(path, "w") as h:
        json.dump(dict(week, limits={"seven_day": week}), h)


def holding_reading(config, now):
    write_meter(config, 60, now, share=0.1)       # the line at a tenth of the week: 8.7 + 12; 60 is far over it


def free_reading(config, now):
    write_meter(config, 5, now, share=0.1)


class Holds(Wd.Watched):
    def setUp(self):
        super().setUp()
        r = self.run_board("add", "order", "clock-t2", "readers", "--covers", "clock-t2-r1", where="planner")
        self.ro = r.stdout.split()[0]
        self.board.settle(self.vault, NOW)

    def told_of(self, oid, stem="readers"):
        return [k for k in self.typed_to(stem) if k.startswith(oid + " ") or k.startswith(oid + ":")] + \
            [l for s, l in self.launched if s == stem and l.startswith(oid)]

    def an_idle_reader_with_a_new_order(self):
        self.assertEqual(self.run_board("pick", self.ro, where="readers").returncode, 0)
        self.run_board("stuck", self.ro, "--where", "the parser", "--why", "nothing to name", where="readers")
        self.turn(NOW)
        self.assertEqual(self.run_board("idle", "readers", where="readers").returncode, 0)
        self.turn(NOW + MIN)
        r = self.run_board("add", "order", "clock-t2", "readers", where="planner")
        return r.stdout.split()[0]

    def test_a_new_order_is_not_told_during_a_hold_and_is_told_once_when_it_lifts(self):
        new = self.an_idle_reader_with_a_new_order()
        holding_reading(self.config(), NOW + 2 * MIN)
        got = self.turn(NOW + 2 * MIN)
        self.turn(NOW + 3 * MIN)
        self.assertEqual(self.told_of(new), [], self.typed_to("readers"))
        self.assertTrue(any("holding" in what for _, what in got.get("pace", [])), got)
        free_reading(self.config(), NOW + 4 * MIN)
        self.turn(NOW + 4 * MIN)
        self.turn(NOW + 5 * MIN)
        self.assertEqual(len(self.told_of(new)), 1, self.typed_to("readers"))

    def test_the_watcher_says_a_hold_once_when_it_starts_and_once_when_it_lifts(self):
        said = lambda got: [w for _, w in got.get("pace", []) if not w.startswith("not:")]
        holding_reading(self.config(), NOW)
        self.assertEqual(len(said(self.turn(NOW))), 1)
        self.assertEqual(said(self.turn(NOW + MIN)), [], "a hold that goes on is not said again")
        free_reading(self.config(), NOW + 2 * MIN)
        first = said(self.turn(NOW + 2 * MIN))
        self.assertEqual(len(first), 1)
        self.assertIn("running under the pace", first[0])
        self.assertEqual(said(self.turn(NOW + 3 * MIN)), [])

    def test_the_pace_record_keeps_each_hold_start_and_lift(self):
        """V20 addendum (A4): the rehearsal's pace row reads when a hold started and lifted off the pace's record."""
        import fleetwatch
        holding_reading(self.config(), NOW)
        self.turn(NOW)
        self.turn(NOW + MIN)
        free_reading(self.config(), NOW + 2 * MIN)
        self.turn(NOW + 2 * MIN)
        holds = fleetwatch._pace_record(self.config()).get("holds")
        self.assertEqual([(h["t"], h["holding"]) for h in holds or []], [(NOW, True), (NOW + 2 * MIN, False)], holds)
        self.assertEqual([round(h["used"]) for h in holds], [60, 5])
        self.assertTrue(all(isinstance(h["line"], float) for h in holds), holds)

    def test_a_pick_during_a_hold_is_refused_with_the_time_picking_resumes(self):
        new = self.an_idle_reader_with_a_new_order()
        holding_reading(self.config(), NOW + 2 * MIN)
        self.turn(NOW + 2 * MIN)
        r = self.run_board("pick", new, where="readers")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("pace", r.stderr)
        self.assertIn("picking resumes", r.stderr)
        self.assertEqual(self.status(new), "open")

    def test_an_order_picked_before_the_hold_reaches_its_verdict_and_its_second(self):
        self.turn(NOW)                                            # builders' order is picked
        holding_reading(self.config(), NOW + MIN)
        self.turn(NOW + MIN)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one")
        self.turn(NOW + 2 * MIN)
        r = self.run_board("rule", self.wo, "deny", "--failed", "clock-t2-r1", "the test does not prove r1",
                           where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + 3 * MIN)
        self.assertIn("the test does not prove r1", self.typed_to("builders")[-1], "its fix after a denial goes on")
        self.b("done", self.wo, "--commit", "abc1235", "--test", "clock-t2-r1=test_one")
        self.turn(NOW + 4 * MIN)
        r = self.run_board("rule", self.wo, "confirm", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + 5 * MIN)
        self.assertNotIn(self.status(self.wo), ("open", "picked", "reported"))

    def test_a_merge_order_goes_on_and_a_new_work_order_does_not(self):
        import theloop
        config = self.config()
        holding_reading(config, NOW)
        self.turn(NOW)
        merge = self.board.add_merge_order(self.vault, "inspector", "builders", "abc1234", None, "wo-%d" % 90, NOW)
        self.assertIsNone(theloop.pick_refused(config, "inspector", merge, now=NOW))
        self.assertIn("pace", theloop.pick_refused(config, "readers", self.ro, now=NOW) or "")

    def test_a_stale_reading_under_the_rising_line_lifts_the_hold(self):
        config = self.config()
        write_meter(config, 40, NOW, share=0.2)                   # line 17.4 + 12: holding
        self.assertTrue(self.fleetwatch.pace_now(config, NOW, write=True)["holding"])
        later = NOW + 0.2 * WEEK                                  # no new reading; the line is 34.8 + 12
        self.assertFalse(self.fleetwatch.pace_now(config, later, write=True)["holding"])

    def test_with_pace_off_nothing_holds(self):
        self.write_config(Wd.CONFIG + "\n[gate]\npace = false\n")
        new = self.an_idle_reader_with_a_new_order()
        holding_reading(self.config(), NOW + 2 * MIN)
        got = self.turn(NOW + 2 * MIN)
        self.turn(NOW + 3 * MIN)
        self.assertEqual(len(self.told_of(new)), 1, self.typed_to("readers"))
        self.assertNotIn("pace", got)

    def test_installed_mid_week_ahead_of_the_line_it_is_not_held(self):
        config = self.config()
        write_meter(config, 70, NOW, share=0.5)                   # the line would be 43.5 + 12
        self.assertTrue(self.fleetwatch.pace_now(config, NOW)["holding"], "without the install's anchor")
        self.fleetwatch.pace_anchor(config, NOW)                   # factory apply kit v19.6 takes the reading
        self.assertFalse(self.fleetwatch.pace_now(config, NOW, write=True)["holding"], "the install's reading anchors")
        write_meter(config, 78, NOW + 0.1 * WEEK, resets=NOW + 0.5 * WEEK)
        got = self.fleetwatch.pace_now(config, NOW + 0.1 * WEEK, write=True)
        self.assertFalse(got["holding"], got)

    def test_the_settings_and_their_defaults(self):
        g = self.config().gate
        self.assertEqual((g["pace"], g["pace_lead"], g["owner_reserve"], g["pace_resume"]), (True, 12, 0, 2))


class PlannerHeld(P.Planner):
    def test_no_planner_job_starts_during_a_hold(self):
        self.spec_commit("page-a", NOW)
        holding_reading(self.config(), NOW + 10 * MIN)
        self.turn(NOW + 10 * MIN)
        self.assertEqual(self.planner_starts(), [])
        free_reading(self.config(), NOW + 11 * MIN)
        self.turn(NOW + 11 * MIN)
        self.assertEqual(len(self.planner_starts()), 1)


class HousekeepingHeld(H.Housekeeping):
    def test_no_housekeeping_starts_during_a_hold(self):
        holding_reading(self.config(), H.NOW)
        repo, why = self.start()
        self.assertIsNone(repo)
        self.assertIn("pace", why)
        free_reading(self.config(), H.NOW)
        repo, why = self.start()
        self.assertEqual(repo, self.repos["builders"], why)


class Week(Wd.Watched):
    """A week of readings replayed through turn(), every two hours: the fleet spends 3 points a turn while it runs,
    0.3 in each of a hold's first two turns (what was picked before it finishes), nothing while the gate is shut."""

    def setUp(self):
        import fleetwatch
        real = fleetwatch.gate_is_shut
        super().setUp()
        fleetwatch.gate_is_shut = real               # the real gate, on the meter this test writes

    def replay(self):
        used, states, held = 0.0, [], 0
        for k in range(84):
            t = NOW + k * 2 * 3600
            write_meter(self.config(), min(100.0, used), t, resets=NOW + WEEK)
            got = self.turn(t)
            state = "shut" if not got else (
                "hold" if any("holding" in w for _, w in got.get("pace", [])) else "run")
            held = held + 1 if state == "hold" else 0          # turns into this hold
            states.append(state)
            used += {"run": 3.0, "hold": 0.3 if held <= 2 else 0.0, "shut": 0.0}[state]
        return used, states

    def test_without_the_pace_line_the_fleet_runs_to_the_threshold_and_stops_until_the_reset(self):
        self.write_config(Wd.CONFIG + "\n[gate]\npace = false\n")
        used, states = self.replay()
        first = states.index("shut")
        self.assertLess(first, 42, "the threshold is reached before the middle of the week")
        self.assertEqual(set(states[first:]), {"shut"}, "and nothing runs until the reset")
        self.assertNotIn("hold", states)

    def test_with_it_the_fleet_holds_and_resumes_and_is_under_the_ceiling_until_the_line_reaches_it(self):
        used, states = self.replay()
        resumed = sum(1 for a, b in zip(states, states[1:]) if (a, b) == ("hold", "run"))
        self.assertGreaterEqual(resumed, 3, states)
        top = int(84 * (87 - 12) / 87.0)          # the turn the line reaches the ceiling (threshold - reserve)
        self.assertNotIn("shut", states[:top], "under the ceiling while the line is under it")
        self.assertGreater(used, 75, "spread to the reset, not starved")

    def test_a_reserve_keeps_the_week_under_the_threshold_to_the_reset(self):
        self.write_config(Wd.CONFIG + "\n[gate]\nowner_reserve = 6\n")
        used, states = self.replay()
        self.assertNotIn("shut", states, "the reserve's points stay the owner's")
        self.assertLess(used, 87)


if __name__ == "__main__":
    unittest.main()
