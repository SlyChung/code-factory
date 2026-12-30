"""v19.4: the release's CHANGELOG entry. The entry names the five subagents with their models, says the
read hook enforces what the inspector's own session reads, lists every default one edit can undo and what no hook
enforces.

    python3 tests/run_detached.py python3 -m unittest discover -s tests -p 'test_v19_4_release.py'
"""
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BIN = REPO / "bin"


def entry():
    text = (REPO / "CHANGELOG.md").read_text()
    return text.split("\n## v19.4\n", 1)[1].split("\n## v19.3\n", 1)[0] if "\n## v19.4\n" in text else ""


class TheEntry(unittest.TestCase):
    def setUp(self):
        self.flat = " ".join(entry().split())

    def test_the_row_and_the_sections(self):
        self.assertIn("| v19.4 | at the tag |", (REPO / "CHANGELOG.md").read_text())
        for head in ("### Every rule moved or retired", "### Defaults one edit can undo", "### What no hook enforces",
                     "### What each agent will notice", "### Upgrading from v19.3"):
            self.assertIn(head, entry())

    def test_the_five_subagents_with_their_models(self):
        for pair in ("`test-inspector` opus", "`test-runner` haiku", "`code-checker` sonnet", "`housekeeper` sonnet",
                     "`log-reader` haiku"):
            self.assertIn(pair, self.flat)

    def test_every_default(self):
        defaults = self.flat.split("### Defaults one edit can undo", 1)[1].split("###", 1)[0]
        for key in ("housekeeping.every_days = 7", "housekeeping.minutes = 20", "trade.log_lines = 200",
                    "agents.start_size_warn"):
            self.assertIn(key, defaults)

    def test_the_read_hook_and_what_no_hook_enforces(self):
        self.assertIn("the read hook enforces it", self.flat)
        rest = self.flat.split("### What no hook enforces", 1)[1].split("###", 1)[0]
        self.assertIn("A linter run by Bash writes files the fence cannot name.", rest)

    def test_the_upgrade_order_restarts_the_monitor_before_the_agents(self):
        steps = self.flat.split("### Upgrading from v19.3", 1)[1]
        order = [steps.index(w) for w in ("`factory down`", "`factory apply kit v19.4`", "Restart the monitor",
                                           "`factory verify`", "`factory up`")]
        self.assertEqual(order, sorted(order))


if __name__ == "__main__":
    unittest.main()
