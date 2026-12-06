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


class Settings(Wd.Watched):
    def refused(self, extra):
        import factory_config
        self.write_config(Wd.CONFIG + "\n[gate]\n" + extra + "\n")
        with self.assertRaises(factory_config.ConfigError) as got:
            self.config()
        return str(got.exception)

    def test_pace_is_true_or_false(self):
        for v in ('"false"', "0", "1", '"no"'):
            self.assertIn("gate.pace", self.refused("pace = %s" % v))

    def test_the_numbers_are_numbers_of_0_or_more(self):
        for key in ("pace_lead", "owner_reserve", "pace_resume"):
            for v in ('"a lot"', "-5", "true"):
                self.assertIn("gate.%s" % key, self.refused("%s = %s" % (key, v)))

    def test_the_reserve_is_under_the_threshold(self):
        self.assertIn("gate.owner_reserve", self.refused("owner_reserve = 90"))
        self.assertIn("gate.owner_reserve", self.refused("threshold = 80\nowner_reserve = 80"))
        self.write_config(Wd.CONFIG + "\n[gate]\nowner_reserve = 10\npace_lead = 0\n")
        self.assertEqual(self.config().gate["owner_reserve"], 10)

    def test_a_line_at_0_holds_nothing(self):
        sys.path[:0] = [os.path.join(KIT, "hooks", "usage_gate")]
        import usage_gate as U
        info = {"limits": {"seven_day": {"used_percentage": 0.0, "resets_at": NOW + WEEK, "observed_at": NOW}}}
        got = U.pace(info, {"threshold": 87, "pace_lead": 0}, NOW, holding=False)
        self.assertEqual((got["line"], got["holding"]), (0.0, False))


class PaceOff(unittest.TestCase):
    def test_pace_off_still_reads_every_limit_and_the_texts_say_so(self):
        import tempfile
        sys.path[:0] = [os.path.join(KIT, "hooks", "usage_gate")]
        import usage_gate as U
        d = tempfile.mkdtemp()
        m = os.path.join(d, "meter.json")
        week = {"used_percentage": 50.0, "resets_at": NOW + 3 * 86400, "observed_at": NOW}
        with open(m, "w") as h:
            json.dump(dict(week, limits={"seven_day": week, "five_hour": {"used_percentage": 90.0,
                                                                         "resets_at": NOW + 3600, "observed_at": NOW}}), h)
        self.assertEqual(U.state(m, 87, NOW)["state"], "gated", "a five-hour window at the threshold shuts the gate")
        for path in ("CHANGELOG.md", "docs/build/factory.toml.md", "hooks/factory_config.py"):
            with open(os.path.join(KIT, path), encoding="utf-8") as h:
                text = h.read()
            self.assertFalse("v19.5's gate exactly" in text, path + " still promises v19.5's gate exactly")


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


class ProbeHooks(PR.Probe):
    def test_a_probe_session_runs_with_the_agent_s_hooks_off(self):
        import fleetprobe
        config = self.config()
        stem, kind, name = [t for t in fleetprobe.plan(config) if t[0]][0]
        os.makedirs(config.at_root(config.agents[stem]["dir"]), exist_ok=True)
        import shutil
        import tempfile
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        stand = os.path.join(tmp, "standin")
        os.makedirs(stand)
        record = os.path.join(tmp, "argv.json")
        with open(os.path.join(stand, "claude"), "w") as h:
            h.write("#!%s\nimport json, sys\njson.dump(sys.argv[1:], open(%r, 'w'))\n"
                    "print(json.dumps({'type': 'assistant', 'parent_tool_use_id': 't1', 'message': {'usage': "
                    "{'input_tokens': 7, 'cache_creation_input_tokens': 0, 'cache_read_input_tokens': 0}}}))\n"
                    % (sys.executable, record))
        os.chmod(os.path.join(stand, "claude"), 0o755)
        old = os.environ["PATH"]
        os.environ["PATH"] = stand + os.pathsep + old
        try:
            self.assertEqual(fleetprobe.run_claude(config, stem, kind, name), 7)
        finally:
            os.environ["PATH"] = old
        with open(record) as h:
            argv = json.load(h)
        self.assertIn("--settings", argv, argv)
        self.assertEqual(json.loads(argv[argv.index("--settings") + 1]), {"disableAllHooks": True})

    def test_a_gate_shut_after_the_third_probe_stops_the_fourth(self):
        import fleetprobe
        lines, started = [], []

        def run(config, stem, kind, name):
            started.append(name)
            if len(started) == 3:
                T.write_meter(config, 90, T.NOW, share=0.5)
            return 12000
        code = fleetprobe.probe(self.config(), ["--yes"], run=run, now=T.NOW, say=lines.append)
        self.assertEqual(len(started), 3, lines)
        self.assertEqual(code, 2)
        self.assertTrue(lines[-1].startswith("refused: the usage gate is shut"), lines)
        self.assertIn("16 not started", lines[-1])
        self.assertEqual(len(self.rows()), 3)


class PaceWords(unittest.TestCase):
    """Figures finding 7: the words name their unit, and at or over the ceiling they say the gate is shut until the
    reset rather than "holding to the pace"."""

    def config(self):
        class C:
            timezone = "UTC"
        return C()

    def words(self, **got):
        import fleetwatch
        base = {"line": 21.0, "ceiling": 87.0, "holding": False, "resumes_at": None, "used": 5.0, "resets_at": NOW + 3600}
        base.update(got)
        return fleetwatch.pace_words(self.config(), base, NOW)

    def test_points_are_named(self):
        self.assertIn("5 points of the week used", self.words())
        self.assertIn("points", self.words(holding=True, used=60.0, resumes_at=NOW + 600))

    def test_at_or_over_the_ceiling_the_gate_is_shut_until_the_reset(self):
        for used in (87.0, 90.0):
            w = self.words(holding=True, used=used, line=87.0, resumes_at=NOW + 3600)
            self.assertTrue(w.startswith("the gate is shut until "), w)
            self.assertNotIn("holding to the pace", w)

    def test_with_a_reserve_the_ceiling_under_the_threshold_is_a_hold_not_a_shut_gate(self):
        w = self.words(holding=True, used=82.0, line=81.0, ceiling=81.0, resumes_at=NOW + 3600)
        self.assertTrue(w.startswith("holding to the pace: 82 points"), w)


if __name__ == "__main__":
    unittest.main()
