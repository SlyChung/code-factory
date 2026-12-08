"""v19.6 (K1): Health says, in points of the weekly limit, where the reading is against the pace line and the ceiling,
whether the factory holds, and when picking resumes at the present line. The collector reads it with the kit's own
reading (bin/fleetwatch.py's pace_now), read only; the page draws its words, and a factory with no reading shows none.

    python3 -m unittest discover -s tests -p 'test_v19_6_health_pace.py'     (from monitor/)
"""
import json
import os
import unittest

from _collector_support import factory_site  # noqa: F401  (collector/ on sys.path)
import test_v19_5_work as T

NOW = T.NOW
WEEK = 7 * 86400.0
GATE = {"threshold": 87, "stop_margin": 5, "hold_seconds": 600, "pace": True, "pace_lead": 12, "owner_reserve": 0,
        "pace_resume": 2, "meter_file": "tools/usage/meter.json"}


class Health(unittest.TestCase):
    def setUp(self):
        T.Source.setUp(self)
        root = self.vault
        self.config.gate = dict(GATE)
        self.config.timezone = "UTC"
        self.config.at_root = lambda rel: os.path.join(root, rel)

    def meter(self, used, share):
        path = self.config.at_root(GATE["meter_file"])
        os.makedirs(os.path.dirname(path), exist_ok=True)
        week = {"used_percentage": used, "resets_at": NOW + (1 - share) * WEEK, "observed_at": NOW}
        with open(path, "w") as h:
            json.dump(dict(week, limits={"seven_day": week}), h)

    def pace(self):
        import work_source
        code, doc = work_source.WorkSource(self.config, agents=lambda: T.AGENTS, clock=lambda: NOW).doc()
        self.assertEqual(code, 200, doc)
        return doc["health"].get("pace", "absent")

    def test_a_hold_is_shown_in_points_with_the_time_picking_resumes(self):
        self.meter(60.0, 0.1)
        p = self.pace()
        self.assertEqual((p["holding"], round(p["used"]), round(p["line"]), round(p["ceiling"])), (True, 60, 21, 87))
        self.assertIn("holding to the pace: 60 points of the week used, the line at 21, the ceiling 87", p["words"])
        self.assertIn("picking resumes at 2026-", p["words"])
        self.assertGreater(p["resumes_at"], NOW)

    def test_running_under_the_line(self):
        self.meter(5.0, 0.1)
        p = self.pace()
        self.assertFalse(p["holding"])
        self.assertEqual(p["words"], "running under the pace: 5 points of the week used, the line at 21, the ceiling 87")

    def test_no_reading_and_no_gate_show_none(self):
        self.assertIsNone(self.pace())
        del self.config.gate
        self.assertIsNone(self.pace())

    def test_the_collector_reads_and_writes_nothing_of_the_watcher_s(self):
        self.meter(60.0, 0.1)
        self.pace()
        self.assertFalse(os.path.exists(os.path.join(os.path.dirname(self.config.at_root(GATE["meter_file"])),
                                                     "pace.json")))


if __name__ == "__main__":
    unittest.main()
