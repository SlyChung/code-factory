#!/usr/bin/env python3
"""v19.3 (K1, K5, K10): the planner takes the orchestrator's place in every factory.

`planner` joins TYPES and CORE and `orchestrator` leaves both: a factory that names no planner gets one, `planner` in
layout.factory, on demand (never a standing session: one job a session). A table that still names an orchestrator is
read as retired: it is not an agent the kit starts or writes to, and `config.retired` names it, for the install's plan.
The usage gate's letter goes to the owner unless gate.escalate_to names an agent. [planner] holds its two models (opus
for a spec job, sonnet for a task's orders and a stuck order) and settle_minutes (5); its context is 400,000. Its six
subagents are the planner's alone, and `second-reader` leaves the vault. `[board.may]` gives the planner `add goal`,
`add task`, `add order`, the gap commands and `set`; the vault loses `add goal` and `add task`.

    python3 -m unittest discover -s hooks/tests -p 'test_v19_3_planner_config.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_factory_config as T  # noqa: E402

factory_config = T.factory_config


class Planner(T.ConfigCase):
    def assertRefused(self, agents, *fragments):
        with self.assertRaises(factory_config.ConfigError) as caught:
            self.load(agents)
        for fragment in fragments:
            self.assertIn(fragment, str(caught.exception))

    def test_the_planner_is_core_and_the_orchestrator_is_not(self):
        self.assertIn("planner", factory_config.TYPES)
        self.assertNotIn("orchestrator", factory_config.TYPES)
        self.assertEqual(factory_config.CORE, ("vault", "planner", "inspector"))

    def test_a_factory_that_names_none_gets_one_on_demand(self):
        c = self.load()
        self.assertEqual(c.planner, "planner")
        self.assertEqual(c.agents["planner"]["type"], "planner")
        self.assertEqual(c.agents["planner"]["dir"], "planner")
        self.assertFalse(c.agents["planner"]["standing"])
        self.assertIn("planner", c.on_demand())
        self.assertEqual(c.agents["planner"]["context"], 400000)
        self.assertNotIn("orchestrator", c.agents)

    def test_a_standing_planner_is_refused(self):
        self.assertRefused('[agents.planner]\nstanding = true\n', "agents.planner.standing", "one job a session")

    def test_an_orchestrator_table_is_read_as_retired(self):
        c = self.load('[agents.orchestrator]\nmodel = "opus"\n[agents.orch]\ntype = "orchestrator"\ndir = "o"\n'
                      '[agents.builders]\ntype = "trade"\n')
        self.assertNotIn("orchestrator", c.agents)
        self.assertNotIn("orch", c.agents)
        self.assertEqual(sorted(c.retired), ["orch", "orchestrator"])
        self.assertEqual(c.retired["orch"]["dir"], "o")
        self.assertEqual(c.retired["orchestrator"]["dir"], "orchestrator")
        self.assertEqual(c.planner, "planner")

    def test_old_orchestrator_settings_are_taken_and_ignored(self):
        c = self.load('[agents.builders]\ntype = "trade"\n[fresh.orchestrator]\nidle_minutes = 20\n'
                      '[idle_compaction.orchestrator]\nenabled = false\n[board.may]\norchestrator = ["add order"]\n'
                      '[floor]\norchestrator_idle_minutes = 10\n')
        self.assertNotIn("orchestrator", c.board["may"])
        self.assertNotIn("orchestrator", c.fresh_types)
        self.assertNotIn("orchestrator", c.idle_compaction_types)
        self.assertTrue(any("orchestrator" in line for line in c.retired_lines))

    def test_a_retired_stem_in_fresh_agents_is_dropped_with_a_line(self):
        # the review of #45 (planner 10): it stopped the whole config, with a reason that did not say why
        c = self.load('[agents.builders]\ntype = "trade"\n[agents.orchestrator]\nmodel = "opus"\n'
                      '[fresh]\nagents = ["orchestrator", "builders"]\n')
        self.assertEqual(c.fresh["agents"], ["builders"])
        self.assertTrue(any(line.startswith("fresh.agents: orchestrator") for line in c.retired_lines), c.retired_lines)

    def test_a_gate_escalation_to_a_retired_agent_goes_to_the_owner_with_a_line(self):
        c = self.load('[agents.builders]\ntype = "trade"\n[agents.orchestrator]\nmodel = "opus"\n'
                      '[gate]\nescalate_to = "orchestrator"\n')
        self.assertIsNone(c.gate["escalate_to"])
        self.assertTrue(any(line.startswith("gate.escalate_to: orchestrator") for line in c.retired_lines),
                        c.retired_lines)

    def test_the_gate_letter_goes_to_the_owner_by_default(self):
        c = self.load()
        self.assertIsNone(c.gate["escalate_to"])

    def test_the_planner_settings(self):
        c = self.load()
        self.assertEqual(c.planner_settings, {"spec_model": "opus", "orders_model": "sonnet", "settle_minutes": 5})
        with open(self.path, "w") as h:
            h.write(T.MINIMAL % (self.sb, '[planner]\nsettle_minutes = 0\n'))
        with self.assertRaises(factory_config.ConfigError) as caught:
            factory_config.load(self.path)
        self.assertIn("planner.settle_minutes", str(caught.exception))
        with open(self.path, "w") as h:
            h.write(T.MINIMAL % (self.sb, '[planner]\nspec_model = "large"\n'))
        with self.assertRaises(factory_config.ConfigError) as caught:
            factory_config.load(self.path)
        self.assertIn("planner.spec_model", str(caught.exception))

    def test_the_planner_may_write_goals_tasks_orders_and_gaps_and_the_vault_no_goals_or_tasks(self):
        may = self.load().board["may"]
        for name in ("add goal", "add task", "add order", "gap", "set"):
            self.assertIn(name, may["planner"], name)
        self.assertNotIn("add goal", may["vault"])
        self.assertNotIn("add task", may["vault"])

    def test_the_six_subagents_are_the_planners(self):
        names = ("spec-reader", "second-reader", "diff-reader", "task-drafter", "code-scout", "order-writer")
        self.assertEqual(factory_config.subagents_of("planner"), names)
        c = self.load('[agents.planner]\nsubagent_models = {spec-reader = "haiku", code-scout = "opus"}\n')
        self.assertEqual(c.agents["planner"]["subagent_models"]["code-scout"], "opus")
        self.assertNotIn("second-reader", factory_config.subagents_of("vault"))
        self.assertRefused('[agents.vault]\nsubagent_models = {spec-reader = "haiku"}\n', "agents.vault.subagent_models")
        self.assertRefused('[agents.vault]\nsubagent_models = {second-reader = "haiku"}\n', "agents.vault.subagent_models")


if __name__ == "__main__":
    unittest.main()
