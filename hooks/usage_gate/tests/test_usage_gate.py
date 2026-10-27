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
