"""v19.3, the review of #45 (planner 13): the planner is a core agent on the monitor, where the orchestrator was.

  Live       a `planner` type is kind `core`, its own Health column, measured against the fleet, second in Core's order
  Retired    an orchestrator still on a roster counts in the planner's column, so a factory's older letters stay put
"""
import os
import re
import unittest

from _collector_support import factory_site  # noqa: F401  (puts collector/ on sys.path)
import health_source as hs

HERE = os.path.dirname(os.path.abspath(__file__))


class Planner(unittest.TestCase):
    def setUp(self):
        before = factory_site.SITE
        self.addCleanup(factory_site.use, before)
        factory_site.use(factory_site.Site(owner="amelia", roster=[
            ("vault", "core", "vault"), ("planner", factory_site.monitor_kind({"type": "planner"}), "planner"),
            ("inspector", "core", "inspector"), ("orchestrator", "core", "orchestrator"),
            ("parcels", "trade", "trade")]))

    def test_the_planner_is_core_with_its_own_column(self):
        self.assertEqual(factory_site.SITE.roster["planner"], "core")
        self.assertEqual(hs.groups()[:3], ("vault", "planner", "inspector"))
        self.assertEqual(hs.group_of("planner", factory_site.SITE.roster), "planner")

    def test_a_retired_orchestrator_counts_in_the_planners_column(self):
        self.assertEqual(hs.group_of("orchestrator", factory_site.SITE.roster), "planner")

    def test_the_planner_is_measured_against_the_fleet_and_ordered_in_core(self):
        import efficiency_source
        self.assertIn("planner", efficiency_source.FLEET_TYPES)
        with open(os.path.join(HERE, "..", "static", "logic.js")) as h:
            order = re.search(r"CORE_ORDER = \[([^\]]*)\]", h.read()).group(1)
        self.assertEqual(re.findall(r'"(\w+)"', order), ["vault", "planner", "inspector"])


if __name__ == "__main__":
    unittest.main()
