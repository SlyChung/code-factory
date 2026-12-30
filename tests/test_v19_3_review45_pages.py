"""The review of #45: what the planner's pages and the kit's other pages say matches what the kit does.

- planner 11: a gap's level is one `factory board gap add` takes (`order`, not `work order`).
- planner 15: the planner's charter and method/planning.md name the fourth job, `phase`, which the kit starts.
- planner 13: no page an agent reads names the orchestrator as live; the monitor's roster knows the planner as core.
- spec 9: method/spec-system.md gives `replaces:` to the planner, which writes a task's requirements now.

    python3 -m unittest discover -s tests -p 'test_v19_3_review45_pages.py'
"""
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bin"))


def flat(rel):
    return " ".join((ROOT / rel).read_text().split())


class GapLevels(unittest.TestCase):
    def test_the_levels_the_pages_name_are_the_commands(self):
        import unplanned
        for rel in ("method/planning.md", "agents/planner/skills/file-a-gap/SKILL.md"):
            line = re.search(r"Its level is [^.]*\.", flat(rel)).group(0)     # label, bold off (v19.7, R1104)
            with self.subTest(page=rel):
                self.assertEqual(re.findall(r"`([^`]+)`", line), list(unplanned.LEVELS))


class FourJobs(unittest.TestCase):
    def test_the_charter_and_the_page_name_the_phase_job(self):
        # label, bold off (v19.7, R0186 and R1077): the words stay, not bold
        self.assertIn("a phase job:", flat("agents/planner/charter.md"))
        self.assertNotIn("**a phase job:**", flat("agents/planner/charter.md"))
        self.assertRegex(flat("method/planning.md"), r"\| phase \|")


class NoOrchestratorLive(unittest.TestCase):
    PAGES = ("agents/vault/skeleton/Components.md", "agents/trade/implementation.md", "mail/PROTOCOL.md",
             "hooks/usage_gate/meter_status.py", "hooks/usage_gate/usage_gate.py")

    def test_no_page_names_it_as_working(self):
        for rel in self.PAGES:
            text = flat(rel)
            with self.subTest(page=rel):
                self.assertNotRegex(text, r"(?i)the orchestrator (routes|has released|should hold|keeps|posts)")
                self.assertNotIn("orchestrator/ inspector/", text)
                self.assertNotIn("| the orchestrator;", text)

    def test_the_monitor_knows_the_planner_as_core(self):
        for rel, pattern in (("monitor/collector/factory_site.py", r'CORE_TYPES = \(([^)]*)\)'),
                             ("monitor/collector/efficiency_source.py", r'FLEET_TYPES = \(([^)]*)\)'),
                             ("monitor/static/logic.js", r'CORE_ORDER = \[([^\]]*)\]')):
            m = re.search(pattern, (ROOT / rel).read_text())
            with self.subTest(file=rel):
                self.assertIsNotNone(m, rel)
                self.assertIn("planner", m.group(1))
                self.assertNotIn("orchestrator", m.group(1))


class SpecSystem(unittest.TestCase):
    def test_replaces_is_the_planners(self):
        text = flat("method/spec-system.md")
        self.assertNotIn("The vault writes the change as a pending callout** and gives the task `replaces:", text)
        self.assertIn("A task's own requirement is changed by `replaces: [t212-r1]`:", text)      # v2.0.0 (K4): the spec's are listed


if __name__ == "__main__":
    unittest.main()
