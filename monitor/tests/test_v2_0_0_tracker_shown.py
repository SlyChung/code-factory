#!/usr/bin/env python3
"""v2.0.0 (part 5, K1): Health says since when the owner's tracker has not answered, or that none is set, from the record
bin/tracker.py keeps.

    cd monitor && python3 -m unittest discover -s tests -p 'test_v2_0_0_tracker_shown.py'
"""
import copy
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "collector")]

import factory_site  # noqa: E402
import red_lines  # noqa: E402
from test_v21_6_check_shown import Base  # noqa: E402


class OnHealth(Base):
    def shown(self, record):
        site = copy.copy(factory_site.SITE)
        self.addCleanup(factory_site.use, factory_site.SITE)
        path = os.path.join(self.tmp, "posts.json")
        with open(path, "w") as h:
            h.write(record if isinstance(record, str) else json.dumps(record))
        site.tracker = path
        factory_site.use(site)
        src = self.source()
        src.compute()
        doc = src.document()[1]
        return doc["tracker"], [x["text"] for x in red_lines.items(doc) if x["kind"] == "tracker"]

    def test_one_that_does_not_answer_is_red_with_since_when(self):
        got, red = self.shown({"posts": {}, "place": "x", "down": {"since": 1.7e9, "last": 1.7e9, "why": "the tracker cannot be reached"}})
        self.assertIn("no answer since 2023-11-14", got["text"])
        self.assertEqual(red, [got["text"]])

    def test_none_set_is_said_and_is_no_fault(self):
        got, red = self.shown({"posts": {}, "unset": 1.7e9})
        self.assertIn("no tracker is set since 2023-11-14", got["text"])
        self.assertEqual(red, [])

    def test_one_that_answers_is_no_red_line(self):
        self.assertEqual(self.shown({"posts": {}, "place": "x"})[1], [])
        self.assertIsNone(self.shown({"posts": {}})[0], "no pass has run yet")

    def test_a_record_that_cannot_be_read_is_red(self):
        self.assertEqual(len(self.shown("{")[1]), 1)


if __name__ == "__main__":
    unittest.main()
