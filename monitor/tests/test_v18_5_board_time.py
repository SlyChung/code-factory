"""v18.5 (K7): the Board shows each task's hours by what it waited on, and the goal's summed, read from the floor's log
through the kit's own reader (bin/tasktime.py). Counts and times only."""
import copy
import json
import os
import unittest

import _collector_support  # noqa: F401  (puts collector/ on the path)

import factory_site
import test_board_source as tb

H = 3600.0


class Time(tb.Board):
    def setUp(self):
        super().setUp()
        self.floor = self.P("_tools", "floor")
        os.makedirs(self.floor)
        before = factory_site.SITE
        self.addCleanup(factory_site.use, before)
        site = copy.copy(before)
        site.floor = self.floor
        factory_site.use(site)

    def test_a_task_s_hours_and_the_goal_s(self):
        t0 = self.clock() - 10 * H
        with open(os.path.join(self.floor, "floor.jsonl"), "w") as h:
            for e in ({"kind": "task", "task": "p1-t4-builders", "state": "open", "t": t0},
                      {"kind": "task", "task": "p1-t4-builders", "state": "claimed", "t": t0 + 2 * H},
                      {"kind": "issue", "order": "wo11", "task": "p1-t4-builders", "trade": "builders", "t": t0 + 3 * H}):
                h.write(json.dumps(e) + "\n")
        doc = self.board()
        row = self.task(doc, "p1-t4-builders")
        self.assertEqual(row["time"]["hours"]["waiting"], 2.0)
        self.assertEqual(row["time"]["hours"]["grounding"], 1.0)
        self.assertEqual(row["time"]["hours"]["trade"], 7.0)
        self.assertEqual(row["time"]["text"], "waiting to start 2 h · grounding 1 h · with the trade 7 h")
        self.assertIsNone(self.task(doc, "p1-t5-builders")["time"], "no line in the record")
        g = doc["goal"]["time"]
        self.assertEqual((g["tasks"], g["hours"]["trade"]), (1, 7.0))
        self.assertIn("not in the floor's record", g["text"])

    def test_no_record(self):
        doc = self.board()
        self.assertIsNone(self.task(doc, "p1-t4-builders")["time"])


if __name__ == "__main__":
    unittest.main()
