#!/usr/bin/env python3
"""v16.2 (K1, K3): what the readiness review found by hand, the everyday `factory check vault` now finds when a note is
written. Each is a finding (reported, never failing, as v15.2's): a decision note that says not who decided
(decision.by), with `by: vault` and `by_default: true` the marked default; an interface page that is not a contract
(interface.contract); a spec section linking an open question (section.question); a section linking an interface page
its `contracts::` does not name (section.contracts).

    python3 -m unittest discover -s bin/tests -p 'test_fleetcheck_everyday.py'
"""
import io
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_fleetcheck import Vault  # noqa: E402

D1 = "Decisions/D-0001 Ticks Are UTC.md"
IFACE = "Specs/Interfaces/Store to Ledger.md"
SPEC = "Specs/The Tick Clock.md"
QUESTION = "Questions/How Far May the Ledger Lag.md"

DECISION = """---
type: decision
{by}tags: [decision]
---

# D-0003 The Ledger Keeps a Day

The ledger keeps one day of ticks.
"""


class Everyday(Vault):
    def checked(self):
        import fleetcheck
        findings = []
        failures = fleetcheck.check_vault(self.config(), findings=findings)
        return failures, findings

    def found(self, rule):
        failures, findings = self.checked()
        self.assertEqual(failures, [], "a finding never fails the check")
        return [(f["path"], f["found"]) for f in findings if f["rule"] == rule]

    def test_the_toy_vault_has_none_of_them(self):
        failures, findings = self.checked()
        self.assertEqual(failures, [])
        rules = {"decision.by", "interface.contract", "section.question", "section.contracts"}
        self.assertEqual([f for f in findings if f["rule"] in rules], [])


class DecisionBy(Everyday):
    def test_a_decision_note_with_no_by_is_a_finding(self):
        self.edit(D1, "by: vault\n", "")
        got = self.found("decision.by")
        self.assertEqual([p for p, _ in got], [D1])
        self.assertIn("by:", got[0][1])

    def test_an_empty_by_is_a_finding(self):
        self.edit(D1, "by: vault\n", "by:\n")
        self.assertEqual([p for p, _ in self.found("decision.by")], [D1])

    def test_in_any_folder_of_decisions(self):
        self.write("Decisions/Before phases/D-0003 The Ledger Keeps a Day.md", DECISION.format(by=""))
        self.assertEqual([p for p, _ in self.found("decision.by")], ["Decisions/Before phases/D-0003 The Ledger Keeps a Day.md"])

    def test_the_marked_default_passes(self):
        self.write("Decisions/D-0003 The Ledger Keeps a Day.md", DECISION.format(by="by: vault\nby_default: true\n"))
        self.assertEqual(self.found("decision.by"), [])

    def test_a_default_is_by_vault_only(self):
        self.write("Decisions/D-0003 The Ledger Keeps a Day.md", DECISION.format(by="by: owner\nby_default: true\n"))
        got = self.found("decision.by")
        self.assertEqual([p for p, _ in got], ["Decisions/D-0003 The Ledger Keeps a Day.md"])
        self.assertIn("by: vault", got[0][1])

    def test_a_design_session_or_an_agent_by_name(self):
        for who in ("claude_alpha", "builders", "owner"):
            self.write("Decisions/D-0003 The Ledger Keeps a Day.md", DECISION.format(by="by: %s\n" % who))
            self.assertEqual(self.found("decision.by"), [], who)

    def test_the_command_passes_and_names_it(self):
        import fleetcheck
        self.edit(D1, "by: vault\n", "")
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(os.environ.pop, "FACTORY_TOML", None)
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(fleetcheck.main(["vault"], out, err), 0, err.getvalue())
        self.assertIn("%s:1: decision.by (a finding):" % D1, out.getvalue())
        out = io.StringIO()
        self.assertEqual(fleetcheck.main(["vault", "--json"], out, err), 0)
        self.assertIn("decision.by", [f["rule"] for f in json.loads(out.getvalue())["findings"]])


class InterfaceContract(Everyday):
    def test_an_interface_page_that_is_not_a_contract(self):
        self.write(IFACE, "---\ntype: interface\ntags: [spec, interface]\n---\n\n# Store to Ledger\n\n"
                          "## The store hands each tick to the ledger\nstate:: planned · tasks:: [[p1-t3-builders]] ^iface-hand-off\n\n"
                          "Each committed tick is handed to the ledger once, in order.\n")
        got = self.found("interface.contract")
        self.assertEqual([p for p, _ in got], [IFACE] * 3)
        self.assertEqual([f.rsplit(" ", 2)[-2:] for _, f in got], [["headed", "Shapes"], ["headed", "Examples"],
                                                                   ["Failure", "behaviour"]])

    def test_an_empty_part(self):
        with open(self.P(IFACE)) as h:
            text = h.read()
        start = text.index("## Examples")
        end = text.index("## Failure behaviour")
        head = text[start:end].split("\n")[:2]                     # the heading and its state line, no body
        self.write(IFACE, text[:start] + "\n".join(head) + "\n\n" + text[end:])
        got = self.found("interface.contract")
        self.assertEqual(len(got), 1)
        self.assertIn("Examples", got[0][1])
        self.assertIn("empty", got[0][1])

    def test_a_page_outside_the_interfaces_folder_is_not_held_to_it(self):
        self.assertEqual(self.found("interface.contract"), [])


class SectionQuestion(Everyday):
    def test_a_section_linking_an_open_question(self):
        self.edit(SPEC, "from what the store hands it", "from what the store hands it ([[How Far May the Ledger Lag]])")
        got = self.found("section.question")
        self.assertEqual([p for p, _ in got], [SPEC])
        self.assertIn("How Far May the Ledger Lag", got[0][1])
        self.assertIn("clock-ledger-posts", got[0][1])

    def test_a_settled_question_is_not(self):
        self.edit(SPEC, "from what the store hands it", "from what the store hands it ([[How Far May the Ledger Lag]])")
        self.edit(QUESTION, "Open: is one tick", "settled:: [[D-0001 Ticks Are UTC]]\n\nOpen: is one tick")
        self.assertEqual(self.found("section.question"), [])

    def test_the_question_linking_the_section_is_the_convention(self):
        self.edit(QUESTION, "It decides", "It shapes [[The Tick Clock#^clock-ledger-posts]]. It decides")
        self.assertEqual(self.found("section.question"), [])


class SectionContracts(Everyday):
    def test_a_section_linking_an_interface_its_contracts_does_not_name(self):
        self.edit(SPEC, " · contracts:: [[Store to Ledger]] ^clock-ledger-posts", " ^clock-ledger-posts")
        got = self.found("section.contracts")
        self.assertEqual([p for p, _ in got], [SPEC])
        self.assertIn("Store to Ledger", got[0][1])
        self.assertIn("contracts::", got[0][1])

    def test_named_in_contracts_it_passes(self):
        self.assertEqual(self.found("section.contracts"), [])

    def test_a_link_from_a_page_that_is_not_a_section_is_not_held_to_it(self):
        self.edit(D1, "Shapes\n[[The Tick Clock#^clock-store-commits]].",
                  "Shapes\n[[The Tick Clock#^clock-store-commits]], through [[Store to Ledger]].")
        self.assertEqual(self.found("section.contracts"), [])


if __name__ == "__main__":
    unittest.main()
