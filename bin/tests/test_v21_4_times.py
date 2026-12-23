#!/usr/bin/env python3
"""v21.4 (K4): every record the kit writes carries `at`, a local ISO time, beside its epoch time; and every reader takes
a line without it, or one whose `at` says something else (nothing decides by it).

    python3 -m unittest discover -s bin/tests -p 'test_v21_4_times.py'
"""
import datetime
import json
import os
import sys
import unittest
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v21_places as V  # noqa: E402

NOW, MIN, HOUR = V.NOW, V.MIN, V.HOUR


def rows(path):
    with open(path) as h:
        return [json.loads(line) for line in h]


class Times(V.Places):
    ceiling = 4

    def right(self, line, key="t"):
        self.assertIn("at", line)
        at = datetime.datetime.fromisoformat(line["at"])
        self.assertLess(abs(at.timestamp() - line[key]), 1.0)
        zone = ZoneInfo(self.config().timezone)
        self.assertEqual(at.utcoffset(), datetime.datetime.fromtimestamp(line[key], zone).utcoffset())

    def test_the_places_and_the_capacity_record(self):
        config = self.config()
        self.a_slow_week()
        self.assertGreater(self.places.read_state(config)["places"], 0)
        self.right(self.places.read_state(config))
        for path in (self.places.record_path(config), self.places.capacity_path(config)):
            for line in rows(path):
                self.right(line)

    def test_the_clears(self):
        import theloop
        config = self.config()
        theloop.record_clear(config, "readers", "cleared", "idle after housekeeping", NOW)
        self.right(rows(theloop.clears_path(config))[0])

    def test_the_boards_log(self):
        import board
        import localtime
        self.addCleanup(localtime.use, None)
        localtime.use(self.config().timezone)
        board.idle(self.vault, "readers", "readers", NOW)
        log = board._log_files(self.vault)
        self.right(log[-1][1][-1])

    def test_the_paces_holds_and_the_watchers_log(self):
        import fleetwatch
        config = self.config()
        fleetwatch._write_pace(config, {"holding": False, "resets_at": V.RESETS, "t": NOW, "holds": []})
        V.write_meter(config, 86, NOW)
        fleetwatch.pace_now(config, NOW, write=True)
        with open(fleetwatch.pace_path(config)) as h:
            got = json.load(h)
        self.right(got)
        self.right(got["holds"][-1])
        fleetwatch.record(config, {"kind": "poke", "agent": "readers", "t": NOW})
        self.right(rows(fleetwatch.log_path(config))[-1])

    def test_a_config_read_sets_the_zone(self):
        import fleetlib
        import localtime
        self.addCleanup(localtime.use, None)
        localtime.use(None)
        self.addCleanup(setattr, fleetlib, "_CONFIG", fleetlib._CONFIG)
        fleetlib._CONFIG = None
        self.addCleanup(os.environ.pop, "FACTORY_TOML", None)
        os.environ["FACTORY_TOML"] = self.config().path
        fleetlib.config()
        self.assertEqual(localtime.stamp(NOW), localtime.stamp(NOW, self.config().timezone))


if __name__ == "__main__":
    unittest.main()
