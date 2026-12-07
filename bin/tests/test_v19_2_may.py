#!/usr/bin/env python3
"""v19.2 (K1, K2): the status commands v19.1 left to the kit are the agents' now. By default each type that works
orders may pick, go idle, and run the command of each form it has as a skill (bin/kitskills.py, FORMS_BY_TYPE); the
inspector rules; the vault answers the questions put to it. The orchestrator still only adds orders.

v19.3 (K1): the orchestrator retired; the planner adds orders (and goals, tasks and requirements), and writes no form.

    python3 -m unittest discover -s bin/tests -p 'test_v19_2_may.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "hooks"))
sys.path.insert(0, os.path.dirname(HERE))
import factory_config  # noqa: E402
import kitskills  # noqa: E402

COMMAND = {"report-done": "done", "report-stuck": "stuck", "ask-a-question": "ask", "file-a-run-request": "run",
           "wait-on-an-order": "wait"}


class Defaults(unittest.TestCase):
    def may(self):
        return factory_config.DEFAULTS["board"]["may"]

    def test_each_type_that_works_orders_may_run_its_forms_pick_and_idle(self):
        for kind, skills in kitskills.FORMS_BY_TYPE.items():
            want = {"pick", "idle"} | {COMMAND[s] for s in skills if s in COMMAND}
            self.assertLessEqual(want, set(self.may().get(kind, [])), kind)

    def test_no_type_may_run_a_form_it_has_no_skill_for(self):
        for kind, skills in kitskills.FORMS_BY_TYPE.items():
            mine = {COMMAND[s] for s in skills if s in COMMAND}
            self.assertEqual(set(self.may()[kind]) & set(COMMAND.values()), mine, kind)

    def test_the_inspector_rules_the_vault_answers_the_planner_adds_orders(self):
        self.assertIn("rule", self.may()["inspector"])
        self.assertIn("answer", self.may()["vault"])
        # v19.3 (K1): the planner adds orders where the orchestrator did, and runs none of the forms
        self.assertNotIn("orchestrator", self.may())
        self.assertIn("add order", self.may()["planner"])
        self.assertEqual(set(self.may()["planner"]) & set(COMMAND.values()), set())


if __name__ == "__main__":
    unittest.main()
