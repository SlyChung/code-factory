#!/usr/bin/env python3
"""Tests for the usage gate's logic, meter_status.py and statusline_meter.py. Standard library only; the
scripts run as processes against a throwaway factory.toml and meter."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

GATE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, GATE)
import usage_gate  # noqa: E402

NOW = 1_800_000_000
FUT = NOW + 86400


def reading(used, resets=FUT, observed=NOW - 30):
    return {"used_percentage": used, "resets_at": resets, "observed_at": observed}


class GateCase(unittest.TestCase):
    def setUp(self):
        self.sb = tempfile.mkdtemp(prefix="gate_")
        self.addCleanup(shutil.rmtree, self.sb, True)
        self.meter = os.path.join(self.sb, "root", "tools", "usage", "meter.json")
        os.makedirs(os.path.dirname(self.meter))
        self.toml = os.path.join(self.sb, "factory.toml")
        self.write_toml()

    def write_toml(self, gate=""):
        with open(self.toml, "w") as h:
            h.write('[project]\nname = "Toy"\nroot = "%s"\n\n[owner]\nname = "Owner"\n\n'
                    '[layout]\nvault = "vault"\ncorrespondence = "correspondence"\ntools_dir = "tools"\n\n[gate]\n%s\n'
                    '[agents.orchestrator]\ntype = "orchestrator"\n' % (os.path.join(self.sb, "root"), gate))

    def set_meter(self, value):
        with open(self.meter, "w") as h:
            h.write(value if isinstance(value, str) else json.dumps(value))


class TestState(GateCase):
    def test_below_the_threshold_is_ok(self):
        self.set_meter(reading(86.9))
        self.assertEqual(usage_gate.state(self.meter, 87, NOW)["state"], "ok")

    def test_at_the_threshold_is_gated(self):
        self.set_meter(reading(87))
        self.assertEqual(usage_gate.state(self.meter, 87, NOW)["state"], "gated")

    def test_a_reset_window_opens_the_gate(self):
        self.set_meter(reading(99, resets=NOW))
        self.assertEqual(usage_gate.state(self.meter, 87, NOW)["state"], "ok")

    def test_a_missing_meter_is_not_ok(self):
        self.assertEqual(usage_gate.state(self.meter, 87, NOW)["state"], "missing")

    def test_a_malformed_meter_is_not_ok(self):
        for bad in ("{", "[]", json.dumps(reading("5")), json.dumps(reading(101)), json.dumps(reading(5, resets=0))):
            with self.subTest(bad=bad):
                self.set_meter(bad)
                self.assertEqual(usage_gate.state(self.meter, 87, NOW)["state"], "malformed")

    def test_a_bad_threshold_falls_back_to_the_default(self):
        for bad in (None, "87", 0, 101, True, float("nan")):
            with self.subTest(bad=bad):
                self.assertEqual(usage_gate.read_threshold(bad), usage_gate.DEFAULT_THRESHOLD)
        self.assertEqual(usage_gate.read_threshold(50), 50.0)

    def test_stop_routing_uses_the_margin(self):
        info = {"state": "ok", "used": 83, "threshold": 87, "resets_at": FUT}
        self.assertTrue(usage_gate.stop_routing(info, NOW))
        self.assertFalse(usage_gate.stop_routing(info, NOW, margin=3))
        self.assertTrue(usage_gate.stop_routing({"state": "missing"}, NOW))

    def test_merge_holds_a_higher_reading_for_the_hold_time(self):
        high = reading(90, observed=NOW - 100)
        low = reading(40, observed=NOW)
        self.assertEqual(usage_gate.merge(high, low, NOW), high)
        self.assertEqual(usage_gate.merge(high, low, NOW, hold=60), low)
        self.assertEqual(usage_gate.merge(high, reading(10, resets=FUT - 1), NOW), high)


class TestMeterStatus(GateCase):
    def status(self, *extra):
        r = subprocess.run([sys.executable, os.path.join(GATE, "meter_status.py"), "--config", self.toml, "--now", str(NOW)] + list(extra),
                           capture_output=True, text=True, timeout=60)
        return r.returncode, r.stdout.strip()

    def test_ok_goes(self):
        self.set_meter(reading(10))
        code, out = self.status()
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("OK used=10%"), out)

    def test_threshold_and_margin_come_from_the_settings(self):
        self.set_meter(reading(60))
        self.write_toml("threshold = 60\n")
        code, out = self.status()
        self.assertEqual(code, 3)
        self.assertTrue(out.startswith("GATED used=60% threshold=60%"), out)
        self.write_toml("threshold = 70\nstop_margin = 5\n")
        self.assertEqual(self.status()[0], 0)
        self.write_toml("threshold = 70\nstop_margin = 15\n")
        self.assertEqual(self.status()[0], 3)

    def test_missing_meter_holds(self):
        code, out = self.status()
        self.assertEqual(code, 3)
        self.assertTrue(out.startswith("MISSING"), out)

    def test_unreadable_settings_hold(self):
        with open(self.toml, "w") as h:
            h.write("[project\n")
        code, out = self.status()
        self.assertEqual(code, 3)
        self.assertTrue(out.startswith("CONFIG"), out)


class TestStatusline(GateCase):
    def statusline(self, document, env_meter=True):
        env = dict(os.environ, FACTORY_TOML=self.toml)
        env.pop("FACTORY_METER_FILE", None)
        if env_meter:
            env["FACTORY_METER_FILE"] = self.meter
        r = subprocess.run([sys.executable, os.path.join(GATE, "statusline_meter.py")], input=json.dumps(document),
                           capture_output=True, text=True, env=env, timeout=60)
        return r.returncode, r.stdout.strip()

    def test_writes_the_reading_to_the_configured_meter(self):
        code, out = self.statusline({"rate_limits": {"seven_day": {"used_percentage": 42, "resets_at": FUT}}}, env_meter=False)
        self.assertEqual((code, out), (0, "week 42%"))
        self.assertEqual(json.load(open(self.meter))["used_percentage"], 42)

    def test_config_names_the_file_without_the_environment(self):
        env = {k: v for k, v in os.environ.items() if k not in ("FACTORY_TOML", "FACTORY_METER_FILE")}
        r = subprocess.run([sys.executable, os.path.join(GATE, "statusline_meter.py"), "--config", self.toml],
                           input=json.dumps({"rate_limits": {"seven_day": {"used_percentage": 42, "resets_at": FUT}}}),
                           capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "week 42%"))
        self.assertEqual(json.load(open(self.meter))["used_percentage"], 42)

    def test_no_rate_limits_writes_nothing(self):
        code, out = self.statusline({})
        self.assertEqual((code, out), (0, "week --"))
        self.assertFalse(os.path.exists(self.meter))

    def test_bad_input_never_fails_the_statusline(self):
        code, out = self.statusline({"rate_limits": {"seven_day": {"used_percentage": "x", "resets_at": FUT}}})
        self.assertEqual((code, out), (0, "week ??"))

    def test_unreadable_settings_never_fail_the_statusline(self):
        with open(self.toml, "w") as h:
            h.write("[project\n")
        code, out = self.statusline({"rate_limits": {"seven_day": {"used_percentage": 42, "resets_at": FUT}}}, env_meter=False)
        self.assertEqual((code, out), (0, "week ??"))


if __name__ == "__main__":
    unittest.main()


class TestEveryLimit(GateCase):
    """v19.6 (K1): every limit the status line reports is read and stored; the gate shuts on whichever is at its
    ceiling, and a reading of the old shape (the seven-day window alone) decides as before."""

    def limits(self, **windows):
        return {"limits": {k: dict(v, observed_at=NOW - 30) for k, v in windows.items()}}

    def test_a_shorter_limit_at_its_ceiling_shuts_the_gate(self):
        self.set_meter(dict(reading(40), **self.limits(seven_day={"used_percentage": 40, "resets_at": FUT},
                                                       five_hour={"used_percentage": 91, "resets_at": NOW + 3600})))
        got = usage_gate.state(self.meter, 87, NOW)
        self.assertEqual((got["state"], got["limit"]), ("gated", "five_hour"))

    def test_a_limit_past_its_reset_shuts_nothing(self):
        self.set_meter(dict(reading(40), **self.limits(seven_day={"used_percentage": 40, "resets_at": FUT},
                                                       five_hour={"used_percentage": 99, "resets_at": NOW - 1})))
        self.assertEqual(usage_gate.state(self.meter, 87, NOW)["state"], "ok")

    def test_each_limit_is_in_the_state(self):
        self.set_meter(dict(reading(40), **self.limits(seven_day={"used_percentage": 40, "resets_at": FUT},
                                                       five_hour={"used_percentage": 12, "resets_at": NOW + 3600})))
        got = usage_gate.state(self.meter, 87, NOW)
        self.assertEqual(sorted(got["limits"]), ["five_hour", "seven_day"])
        self.assertEqual((got["state"], got["used"], got["limits"]["five_hour"]["used_percentage"]), ("ok", 40, 12))

    def test_a_reading_of_the_old_shape_decides_as_before(self):
        self.set_meter(reading(90))
        got = usage_gate.state(self.meter, 87, NOW)
        self.assertEqual((got["state"], got["limit"], sorted(got["limits"])), ("gated", "seven_day", ["seven_day"]))

    def test_a_malformed_limit_is_a_malformed_meter(self):
        self.set_meter(dict(reading(40), limits={"five_hour": {"used_percentage": "x", "resets_at": FUT,
                                                               "observed_at": NOW}}))
        self.assertEqual(usage_gate.state(self.meter, 87, NOW)["state"], "malformed")

    def test_merge_keeps_each_window_s_higher_reading_apart(self):
        old = usage_gate.parse_meter(json.dumps(dict(reading(50, observed=NOW - 60), **self.limits(
            seven_day={"used_percentage": 50, "resets_at": FUT}, five_hour={"used_percentage": 30, "resets_at": FUT}))))
        new = usage_gate.parse_meter(json.dumps(dict(reading(48, observed=NOW), **self.limits(
            seven_day={"used_percentage": 48, "resets_at": FUT}, five_hour={"used_percentage": 35, "resets_at": FUT}))))
        got = usage_gate.merge(old, new, NOW)
        self.assertEqual((got["used_percentage"], got["limits"]["seven_day"]["used_percentage"],
                          got["limits"]["five_hour"]["used_percentage"]), (50, 50, 35))


class TestStatuslineEveryLimit(TestStatusline):
    def test_every_window_is_stored(self):
        doc = {"rate_limits": {"seven_day": {"used_percentage": 42, "resets_at": FUT},
                               "five_hour": {"used_percentage": 17, "resets_at": NOW + 3600}}}
        code, out = self.statusline(doc)
        m = json.load(open(self.meter))
        self.assertEqual((code, out), (0, "week 42%"))
        self.assertEqual((m["used_percentage"], m["limits"]["five_hour"]["used_percentage"]), (42, 17))

    def test_a_window_of_another_shape_is_skipped(self):
        doc = {"rate_limits": {"seven_day": {"used_percentage": 42, "resets_at": FUT},   # the gateway's spend limit
                               "spend_limit": {"used_usd": 3.5, "limit_usd": 100, "period": "month"}}}
        code, out = self.statusline(doc)
        self.assertEqual((code, out, sorted(json.load(open(self.meter))["limits"])), (0, "week 42%", ["seven_day"]))

    def test_a_shorter_window_alone_is_stored_and_the_week_is_unknown(self):
        code, out = self.statusline({"rate_limits": {"five_hour": {"used_percentage": 17, "resets_at": NOW + 3600}}})
        m = json.load(open(self.meter))
        self.assertEqual((code, out, "used_percentage" in m, m["limits"]["five_hour"]["used_percentage"]),
                         (0, "week --", False, 17))


class TestPace(unittest.TestCase):
    """v19.6 (K1): the pace line for the weekly limit: the share of the window elapsed x (threshold - reserve) + lead,
    never above threshold - reserve; a hold lifts only pace_resume under it."""
    WEEK = 7 * 86400.0
    S = {"threshold": 87, "pace": True, "pace_lead": 12, "owner_reserve": 0, "pace_resume": 2}

    def at(self, share, used, settings=None, holding=False, anchor=None):
        resets = NOW + (1 - share) * self.WEEK
        info = {"state": "ok", "used": used, "resets_at": resets, "observed_at": NOW,
                "limits": {"seven_day": {"used_percentage": used, "resets_at": resets, "observed_at": NOW}}}
        return usage_gate.pace(info, dict(self.S, **(settings or {})), NOW, holding=holding, anchor=anchor)

    def test_the_line_rises_with_the_window_from_the_lead(self):
        self.assertEqual(self.at(0, 5)["line"], 12)
        self.assertEqual(self.at(0.5, 5)["line"], 0.5 * 87 + 12)
        self.assertEqual(self.at(0.95, 5)["line"], 87, "never above the threshold less the reserve")

    def test_at_the_line_the_factory_holds_and_under_it_runs(self):
        self.assertTrue(self.at(0.5, 0.5 * 87 + 12)["holding"])
        self.assertFalse(self.at(0.5, 0.5 * 87 + 11)["holding"])

    def test_the_reserve_lowers_the_line_by_its_points(self):
        self.assertEqual(self.at(0.99, 0, {"owner_reserve": 10})["line"], 77)
        self.assertEqual(self.at(0.5, 0, {"owner_reserve": 10})["line"], 0.5 * 77 + 12)

    def test_the_resume_margin_keeps_a_hold_until_the_reading_is_under_the_line_by_it(self):
        line = 0.5 * 87 + 12
        self.assertTrue(self.at(0.5, line - 1, holding=True)["holding"], "1 under: still holding")
        self.assertFalse(self.at(0.5, line - 2, holding=True)["holding"], "2 under: lifts")
        self.assertFalse(self.at(0.5, line - 1, holding=False)["holding"], "not holding: runs")

    def test_it_says_when_picking_resumes_at_the_present_line(self):
        got = self.at(0.25, 60)
        share = (60 + 2 - 12) / 87.0      # the line reaches the reading plus the margin
        self.assertAlmostEqual(got["resumes_at"], NOW + (share - 0.25) * self.WEEK, places=3)
        self.assertIsNone(self.at(0.25, 10)["resumes_at"])

    def test_pace_off_never_holds(self):
        got = self.at(0.1, 80, {"pace": False})
        self.assertEqual((got["holding"], got["line"]), (False, None))

    def test_installed_mid_week_the_line_runs_from_the_reading_to_the_ceiling(self):
        resets = NOW + 0.5 * self.WEEK
        anchor = {"resets_at": resets, "t": NOW, "used": 70.0}
        got = self.at(0.5, 70, anchor=anchor)
        self.assertEqual(got["line"], 82, "the reading at install plus the lead")
        self.assertFalse(got["holding"])
        later = usage_gate.pace({"state": "ok", "used": 80, "resets_at": resets, "observed_at": NOW,
                                 "limits": {"seven_day": {"used_percentage": 80, "resets_at": resets}}},
                                self.S, NOW + 0.25 * self.WEEK, anchor=anchor)
        self.assertEqual(later["line"], 87, "halfway to the reset: 70 + half of 17, plus the lead, capped")

    def test_an_anchor_whose_reset_moved_by_seconds_is_the_same_window(self):
        resets = NOW + 0.5 * self.WEEK              # the meter's resets_at moves by seconds between readings
        anchor = {"resets_at": resets - 40, "t": NOW, "used": 70.0}
        self.assertEqual(self.at(0.5, 70, anchor=anchor)["line"], 82)
        self.assertTrue(usage_gate.same_window(resets, resets + 59))
        self.assertFalse(usage_gate.same_window(resets, resets + self.WEEK))
        self.assertFalse(usage_gate.same_window(resets, None))

    def test_an_anchor_of_an_earlier_window_is_not_used(self):
        anchor = {"resets_at": NOW - 1, "t": NOW - self.WEEK, "used": 70.0}
        self.assertEqual(self.at(0, 5, anchor=anchor)["line"], 12)

    def test_no_weekly_reading_never_holds(self):
        got = usage_gate.pace({"state": "missing", "used": None, "resets_at": None, "observed_at": None,
                               "limits": {}}, self.S, NOW)
        self.assertFalse(got["holding"])

