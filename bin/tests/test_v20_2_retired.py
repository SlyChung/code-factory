#!/usr/bin/env python3
"""The first-day faults brief (K8): a retired agent's leftovers. Health counts the letters waiting in a retired agent's
mailbox and names the command that files them (`factory mail sweep --old-names --apply`, to the vault); the finding goes
once the mailbox is empty. The install's plan says when a retired agent still has a table in the settings, with its
letters and what to do.

    python3 -m unittest discover -s bin/tests -p 'test_v20_2_retired.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetwatch as W  # noqa: E402

NOW = W.NOW
RETIRED = '\n[agents.conductor]\ntype = "orchestrator"\ndir = "orchestrator"\n'


class Retired(W.Watch):
    def setUp(self):
        super().setUp()
        self.write_config(RETIRED)
        self.box = os.path.join(self.root, "mail", "conductor")
        os.makedirs(os.path.join(self.box, "handled"), exist_ok=True)
        for name in ("2026-12-01-0900-planner-a-question.md", "2026-12-02-0900-builders-done.md"):
            with open(os.path.join(self.box, name), "w") as h:
                h.write("# a letter\n")
        with open(os.path.join(self.box, "handled", "2026-11-01-0900-planner-old.md"), "w") as h:
            h.write("# filed\n")

    def found(self):
        import floor
        return [f for f in floor.findings(self.config()) if floor.finding_kind(f) == "retired letters"]

    def test_health_counts_a_retired_agents_waiting_letters_and_names_the_command_until_the_mailbox_is_empty(self):
        import floor
        floor.floor_pass(self.config(), NOW)
        found = self.found()
        self.assertEqual(len(found), 1, floor.findings(self.config()))
        what = found[0]["what"]
        self.assertIn("conductor", what)
        self.assertIn("2 letters", what, "the top of the mailbox only, never handled/")
        self.assertIn("factory mail sweep --old-names --apply", what)
        os.remove(os.path.join(self.box, "2026-12-01-0900-planner-a-question.md"))
        floor.floor_pass(self.config(), NOW + 60)
        self.assertEqual(len(self.found()), 1)
        self.assertIn("1 letter ", self.found()[0]["what"] + " ", "the count brought up to date")
        os.remove(os.path.join(self.box, "2026-12-02-0900-builders-done.md"))
        floor.floor_pass(self.config(), NOW + 120)
        self.assertEqual(self.found(), [], "the mailbox empty: the finding goes")

    def test_the_install_plan_says_a_retired_agent_still_has_a_table_with_its_letters_and_what_to_do(self):
        import rollup
        lines = "\n".join(rollup.settings_lines(self.config()))
        self.assertRegex(lines, r"agents\.conductor: the retired orchestrator still has a table in factory\.toml")
        self.assertIn("2 letters wait in conductor/", lines)
        self.assertIn("factory mail sweep --old-names --apply", lines)
        self.assertIn("then delete the table", lines)

    def test_a_retired_agent_with_an_empty_mailbox_is_said_and_no_finding_is_raised(self):
        import floor
        import rollup
        for name in os.listdir(self.box):
            if name.endswith(".md"):
                os.remove(os.path.join(self.box, name))
        floor.floor_pass(self.config(), NOW)
        self.assertEqual(self.found(), [])
        lines = "\n".join(rollup.settings_lines(self.config()))
        self.assertIn("agents.conductor: the retired orchestrator still has a table in factory.toml; its mailbox is "
                      "empty: delete the table", lines)


if __name__ == "__main__":
    unittest.main()
