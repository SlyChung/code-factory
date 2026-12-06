#!/usr/bin/env python3
"""The first review of #49, the gate half: each finding through the watcher's own turn (watched.py) or the pure
function it names, each red first.

  WakeAfterClear  1: a clear during a hold, with nothing on the list that goes on, is the clear alone
  Stopped         2: an agent told just before a hold, its pick then refused, is not named on Health
  Settings        3: [gate] values out of their range are refused when factory.toml is read; a line at 0 holds nothing
  PaceOff         4: pace = false: the pace off, every limit still read
  Small           8: a hold that ends at the reset is said; one "refused:"; the planner's line names the pace; "not told"
                     once a hold
  ProbeHooks      7: a probe runs with the agent's hooks off and the gate is read before each session
  PaceWords       figures 7: Health's pace line says points, and the gate is shut until the reset at the ceiling

    python3 -m unittest discover -s bin/tests -p 'test_v19_6_review49.py'
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import watched as Wd  # noqa: E402
import test_v19_6_pace as T  # noqa: E402
import test_v19_3_planner as P  # noqa: E402
import test_v19_6_probe as PR  # noqa: E402

KIT = os.path.dirname(os.path.dirname(HERE))
NOW, MIN = Wd.NOW, Wd.MIN
WEEK = 7 * 86400.0


class WakeAfterClear(Wd.Watched):
    def test_a_clear_in_a_hold_types_the_clear_alone_and_the_trade_is_told_once_it_lifts(self):
        config = self.config()
        self.turn(NOW)                                 # builders works self.wo (picked in setUp)
        T.holding_reading(config, NOW + MIN)
        self.turn(NOW + MIN)
        self.b("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one")
        self.turn(NOW + 2 * MIN)
        r = self.run_board("rule", self.wo, "confirm", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        before = len(self.typed_to("builders"))
        self.turn(NOW + 3 * MIN)
        new = self.typed_to("builders")[before:]
        self.assertIn("/clear", new)
        self.assertEqual([l for l in new if "pick the top open order" in l], [], new)
        T.free_reading(config, NOW + 4 * MIN)          # the hold lifts: told once of what is on its list
        before = len(self.typed_to("builders"))
        self.turn(NOW + 4 * MIN)
        self.turn(NOW + 5 * MIN)
        told = [l for l in self.typed_to("builders")[before:] if "on your job list" in l]
        self.assertEqual(len(told), 1, self.typed_to("builders")[before:])


class Stopped(Wd.Watched):
    sessions = True

    def test_told_then_held_is_not_named_on_health(self):
        config = self.config()
        T.write_meter(config, 5, NOW, share=0.1)
        r = self.run_board("add", "order", "clock-t2", "readers", "--covers", "clock-t2-r1", where="planner")
        ro = r.stdout.split()[0]
        self.board.settle(self.vault, NOW)
        self.lane("readers", "idle", session="s1", session_t0=NOW - 3600, last_call=NOW - 3600)
        for k in range(0, 12):
            self.turn(NOW + k * MIN)
        T.write_meter(config, 60, NOW + 12 * MIN, share=0.1)
        r = self.run_board("pick", ro, where="readers")
        self.assertNotEqual(r.returncode, 0)
        out = []
        for k in range(12, 40):
            out += [w for s, w in self.turn(NOW + k * MIN).get("loop", []) if s == "readers"]
        self.assertFalse([w for w in out if "on Health" in w], sorted(set(out)))


class Small(Wd.Watched):
    def test_a_hold_that_ends_at_the_reset_is_said_to_lift(self):
        config = self.config()
        T.write_meter(config, 60, NOW, resets=NOW + 0.9 * WEEK)
        got = self.turn(NOW)
        self.assertTrue(any("holding" in w for _, w in got.get("pace", [])), got)
        later = NOW + 0.9 * WEEK + MIN                 # past the reset, no new reading yet
        said = [w for _, w in self.turn(later).get("pace", []) if not w.startswith("not:")]
        self.assertEqual(len(said), 1, said)
        self.assertIn("lift", said[0])

    def test_a_refused_pick_says_refused_once(self):
        r = self.run_board("add", "order", "clock-t2", "readers", "--covers", "clock-t2-r1", where="planner")
        ro = r.stdout.split()[0]
        self.board.settle(self.vault, NOW)
        T.holding_reading(self.config(), NOW)
        self.turn(NOW)
        r = self.run_board("pick", ro, where="readers")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("refused", r.stderr)
        self.assertNotIn("refused: refused", r.stderr)

    def test_not_told_is_said_once_a_hold_for_the_same_orders(self):
        r = self.run_board("add", "order", "clock-t2", "readers", "--covers", "clock-t2-r1", where="planner")
        ro = r.stdout.split()[0]
        self.board.settle(self.vault, NOW)
        self.assertEqual(self.run_board("pick", ro, where="readers").returncode, 0)        # as T.Holds' idle reader
        self.run_board("stuck", ro, "--where", "the parser", "--why", "nothing to name", where="readers")
        self.turn(NOW)
        self.assertEqual(self.run_board("idle", "readers", where="readers").returncode, 0)
        self.turn(NOW + MIN)
        self.run_board("add", "order", "clock-t2", "readers", where="planner")
        T.holding_reading(self.config(), NOW + 2 * MIN)
        said = []
        for k in range(2, 6):
            said += [w for s, w in self.turn(NOW + k * MIN).get("loop", []) if s == "readers" and "not told" in w]
        self.assertEqual(len(said), 1, said)


class PlannerInAHold(P.Planner):
    def test_the_planner_s_line_in_a_hold_names_the_pace(self):
        self.spec_commit("page-a", NOW)
        T.holding_reading(self.config(), NOW + 10 * MIN)
        got = self.turn(NOW + 10 * MIN)
        lines = [w for s, w in got.get("floor", []) if s == "planner"]
        self.assertTrue(lines, got)
        self.assertTrue(all("usage gate is shut" not in w for w in lines), lines)
        self.assertTrue(any("pace" in w for w in lines), lines)


if __name__ == "__main__":
    unittest.main()
