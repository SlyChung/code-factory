#!/usr/bin/env python3
"""V20 (K3): Health's lines, most urgent first, the series' findings placed among the old. The floor's findings are
served with their cause's kind and tone, most urgent first: an agent that is not working, or a board nothing can move
(red), before what only waits on someone (amber); a letter's own finding last. Health (monitor/static/health-logic.js)
places the red ones with the watcher's lines, near the top, and the rest with the floor's.

    python3 -m unittest discover -s bin/tests -p 'test_v20_health.py'
"""
import datetime
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
UTC = datetime.timezone.utc
T0 = datetime.datetime(2026, 12, 1, 8, 0, tzinfo=UTC).timestamp()


class Order(unittest.TestCase):

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)

    def served(self, found):
        import floor
        with open(os.path.join(self.d, "findings.json"), "w") as h:
            json.dump(found, h)
        return floor.health_at(self.d, 24, UTC, T0 + 3600)["findings"]

    def test_most_urgent_first_whatever_order_they_were_found_in(self):
        found = [
            {"t": T0 + 1, "letter": "2026-12-01-builders-a-note.md", "what": "a letter the floor left", "cause": None},
            {"t": T0 + 2, "letter": "wo-" "7", "what": "over its budget", "cause": {"kind": "budget", "order": "wo-" "7"}},
            {"t": T0 + 3, "letter": "p1-t4-builders", "what": "waited for the planner",
             "cause": {"kind": "planner wait", "task": "p1-t4-builders"}},
            {"t": T0 + 4, "letter": "builders", "what": "builders has an order picked and its session is not up",
             "cause": {"kind": "stopped", "agent": "builders"}},
            {"t": T0 + 5, "letter": "loop", "what": "no monitor lanes", "cause": {"kind": "no lanes", "since": T0}},
            {"t": T0 + 6, "letter": "planner", "what": "the planner's session did not come up",
             "cause": {"kind": "planner down"}},
        ]
        got = self.served(found)
        self.assertEqual([f["kind"] for f in got], ["no lanes", "stopped", "planner down", "planner wait", "budget", None])
        self.assertEqual([f["tone"] for f in got], ["red", "red", "red", "amber", "amber", "amber"])

    def test_one_kind_keeps_the_order_it_was_found_in(self):
        found = [{"t": T0 + i, "letter": a, "what": "%s stopped" % a, "cause": {"kind": "stopped", "agent": a}}
                 for i, a in enumerate(("readers", "builders"))]
        self.assertEqual([f["letter"] for f in self.served(found)], ["readers", "builders"])

    def test_every_kind_the_kit_finds_has_a_place(self):
        import re
        import floor
        kinds = set()
        for name in os.listdir(os.path.dirname(HERE)):
            if name.endswith(".py"):
                with open(os.path.join(os.path.dirname(HERE), name), encoding="utf-8") as h:
                    kinds |= set(re.findall(r'cause=\{"kind": "([a-z ]+)"', h.read()))
        self.assertTrue(kinds)
        self.assertEqual(sorted(kinds - set(floor.FINDING_RANK)), [])


if __name__ == "__main__":
    unittest.main()
