"""v18.2 (K7): the snapshot's factory block names the agents that run on demand (agents.<stem>.standing = false: the
orchestrator by default), so the page shows a stopped one as "on demand", never as down or offline.

    python3 -m unittest tests.test_v18_2_on_demand_block
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "collector"))

import factory_site  # noqa: E402
from test_factory_block import Config  # noqa: E402


class OnDemand(Config):
    def on_demand(self):
        return ["orchestrator"]


class Block(unittest.TestCase):
    def test_the_on_demand_agents_are_named(self):
        self.assertEqual(factory_site.from_config(OnDemand()).block()["on_demand"], ["orchestrator"])

    def test_none_without_the_setting(self):
        self.assertEqual(factory_site.from_config(Config()).block()["on_demand"], [])
        self.assertEqual(factory_site.Site().block()["on_demand"], [])


if __name__ == "__main__":
    unittest.main()
