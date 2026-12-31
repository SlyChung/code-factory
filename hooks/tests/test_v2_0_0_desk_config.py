#!/usr/bin/env python3
"""v2.0.0 (part 5, K2, K4): the type `desk` and its settings. A factory has a desk when its factory.toml names one, at most one, and
never a standing session; [desk] and tracker.owners are read whole or refused.

    python3 -m unittest discover -s hooks/tests -p 'test_v2_0_0_desk_config.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_factory_config as T  # noqa: E402

factory_config = T.factory_config
DESK = '[agents.desk]\ntype = "desk"\n'


class Desk(T.ConfigCase):
    def assertRefused(self, text, *fragments):
        with self.assertRaises(factory_config.ConfigError) as caught:
            self.load(text)
        for fragment in fragments:
            self.assertIn(fragment, str(caught.exception))

    def test_none_unless_it_is_named(self):
        c = self.load()
        self.assertIsNone(c.desk_stem)
        self.assertNotIn("desk", c.agents)
        self.assertEqual(c.desk, {"day_line": "18:00", "settle_minutes": 2, "wait_minutes": 60, "session_minutes": 15})
        self.assertEqual(c.tracker["owners"], [])

    def test_named_it_is_started_for_one_job_on_the_cheapest_model(self):
        c = self.load(DESK)
        self.assertEqual((c.desk_stem, c.agents["desk"]["model"], c.agents["desk"]["standing"]), ("desk", "haiku", False))
        self.assertIn("desk", c.on_demand())

    def test_never_standing_and_never_two(self):
        self.assertRefused(DESK + "standing = true\n", "agents.desk.standing", "one job a session")
        self.assertRefused(DESK + '[agents.porter]\ntype = "desk"\n', "more than one desk (desk, porter)")

    def test_a_wrong_setting_is_refused(self):
        for line, said in (('day_line = "6 pm"', "desk.day_line"), ("settle_minutes = -1", "desk.settle_minutes"),
                           ("wait_minutes = 5000", "desk.wait_minutes"), ("session_minutes = 0", "desk.session_minutes")):
            with self.subTest(line=line):
                self.assertRefused("[desk]\n%s\n" % line, said)
        self.assertEqual(self.load('[desk]\nday_line = ""\n').desk["day_line"], "")

    def test_owners_is_a_list_of_names(self):
        self.assertRefused('[tracker]\nowners = [""]\n', "tracker.owners")
        self.assertRefused('[tracker]\nowners = "Sam"\n', "tracker.owners")


if __name__ == "__main__":
    unittest.main()
