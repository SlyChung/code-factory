#!/usr/bin/env python3
"""v19.4 (K1): the inspector's three subagents.

  test-inspector (opus): the requirements word for word and the tests commit; judges each test cold by the checklist in
  its own definition; returns accepted, or which question failed and why. test-runner (haiku): a commit and which
  tests; runs them in a throwaway copy, changes nothing; returns pass or fail for each with the failing lines, the
  command and the commit. code-checker (sonnet): one requirement and the commit; returns whether the code matches it.
  Each definition is at most 500 words, and none is read by the inspector's own session. The three models are the
  defaults, each settable in agents.<stem>.subagent_models, which refuses them for a trade.

    python3 -m unittest discover -s bin/tests -p 'test_v19_4_inspector.py'
"""
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetmodels as M  # noqa: E402
import test_v17_6_subagents as S  # noqa: E402

KIT = S.KIT
THREE = {"test-inspector": "opus", "test-runner": "haiku", "code-checker": "sonnet"}

# The rules of the charter's "A tests order" section when this build began, each in the checklist now (in the words
# the signed v19.7 table gave the first, C22)
CHECKLIST = (
    "Accept a test only if** every requirement in the order has a test tagged with its ID",
    "each test really exercises its requirement and not something easier",
    "and each fails on the current code",
    "A test marked as covering existing behaviour must pass instead",
    "Each new test must also be able to pass:**",
    "Two that cannot both hold, a fixture that contradicts its own assertion, or a test that pins more than its",
    "A requirement that can't be tested as written is not accepted:**",
    "Tests follow the spec.**",
    "A changed or deleted frozen test is accepted only if every requirement tagged on it is in the task's `replaces:`;**",
    "any other changed frozen test fails acceptance",
    "A rewritten test carries the task's own requirement and fails on the current code like any other",
)


def flat(text):
    return " ".join(text.split())


class Definitions(unittest.TestCase):
    def test_each_names_its_model_its_tools_and_what_it_returns(self):
        for name, model in THREE.items():
            with self.subTest(name=name):
                path = os.path.join(KIT, "agents", "inspector", name + ".md")
                fm, text = S.front(path)
                self.assertEqual((fm["name"], fm["model"]), (name, model))
                self.assertEqual([t.strip() for t in fm["tools"].split(",")], ["Read", "Grep", "Glob", "Bash"])
                self.assertIn("maxTurns", fm)
                self.assertIn("## What you return", text)
                self.assertRegex(flat(text), r"(?i)you change nothing")
                self.assertRegex(flat(text), r"(?i)never a ruling")
                self.assertLessEqual(len(text.split()), 500, "at most 500 words")

    def test_the_checklist_holds_every_rule_of_the_tests_order_section(self):
        with open(os.path.join(KIT, "agents", "inspector", "test-inspector.md")) as h:
            text = flat(h.read())
        for rule in CHECKLIST:
            with self.subTest(rule=rule[:50]):
                self.assertIn(flat(rule), text)
        self.assertRegex(text, r"(?i)there is no sampling")
        self.assertIn("each requirement with no test", text.split("What you return")[1].lower())      # v22.2, review 12

    def test_none_is_read_by_the_inspector_s_own_session(self):
        for page in ("CLAUDE.md", "charter.md"):
            with open(os.path.join(KIT, "agents", "inspector", page)) as h:
                text = h.read()
            for name in THREE:
                with self.subTest(page=page, name=name):
                    self.assertNotRegex(text, r"@\S*%s\.md" % re.escape(name), "no import of a definition")

    def test_the_names_by_type(self):
        sys.path.insert(0, os.path.join(KIT, "hooks"))
        import factory_config
        self.assertEqual(factory_config.subagents_of("inspector"), ("scout",) + tuple(THREE) + ("order-inspector", "phase-checker"))
        for name in THREE:
            self.assertEqual(factory_config.subagent_source("inspector", name), "inspector/%s.md" % name)
            self.assertNotIn(name, factory_config.subagents_of("trade"))


class TheOrderInspector(unittest.TestCase):
    """v22.2 (K1): the one that inspects an order whole and proposes: the inspector's own model unless the factory names
    one, and helpers of its own."""

    def test_its_definition(self):
        fm, text = S.front(os.path.join(KIT, "agents", "inspector", "order-inspector.md"))
        self.assertEqual((fm["name"], fm["model"]), ("order-inspector", "inherit"))
        self.assertEqual([t.strip() for t in fm["tools"].split(",")],
                         ["Read", "Grep", "Glob", "Bash", "Write", "Agent", "Skill"], "Write: its answer's file")
        self.assertRegex(flat(text), r"(?i)you file no ruling")
        self.assertLessEqual(len(text.split()), 500, "at most 500 words")
        self.assertIn("Light", flat(text))
        self.assertIn("Strict", flat(text))


class Settings(unittest.TestCase):
    setUp, write_toml, env, factory, P, config, hash = (M.Models.setUp, M.Models.write_toml, M.Models.env,
                                                        M.Models.factory, M.Models.P, M.Models.config, M.Models.hash)

    def test_subagent_models_takes_the_three_for_an_inspector_and_refuses_them_for_a_trade(self):
        self.write_toml('\n[agents.checker]\ntype = "inspector"\ndir = "checker"\n'
                        'subagent_models = { test-inspector = "sonnet", test-runner = "haiku", code-checker = "opus" }\n')
        self.assertEqual(self.config().agents["checker"]["subagent_models"],
                         {"test-inspector": "sonnet", "test-runner": "haiku", "code-checker": "opus"})
        for name in THREE:
            with self.subTest(name=name):
                self.write_toml('\n[agents.fitters]\ntype = "trade"\ndir = "fitters"\nsubagent_models = { %s = "haiku" }\n'
                                % name)
                with self.assertRaises(Exception) as got:
                    self.config()
                self.assertIn("subagent_models", str(got.exception))

    def test_the_inspector_is_installed_with_the_three_and_allowed_them(self):
        import json
        insp = self.config().agents["inspector"]["dir"]
        with open(os.path.join(self.config().at_root(insp), ".claude", "settings.json")) as h:
            allow = json.load(h)["permissions"]["allow"]
        for name in THREE:
            with self.subTest(name=name):
                self.assertIn("Agent(%s)" % name, allow)
                self.assertTrue(os.path.isfile(os.path.join(self.config().at_root(insp), ".claude", "agents",
                                                            name + ".md")))


class FormsInstalled(unittest.TestCase):
    """Found on the way (v19.4): the loop's form skills (v19.2, K2) reached a factory only by upgrades/v19.2.toml;
    an agent made new (factory init, fleet-agent-new) got none, since skills_of named only each type's own skills."""
    setUp, write_toml, env, factory, P, config, hash = (M.Models.setUp, M.Models.write_toml, M.Models.env,
                                                        M.Models.factory, M.Models.P, M.Models.config, M.Models.hash)

    def test_a_new_agent_gets_its_type_s_forms(self):
        sys.path.insert(0, os.path.join(KIT, "hooks"))
        import factory_config
        import kitskills
        for kind, names in kitskills.FORMS_BY_TYPE.items():
            for name in names:
                with self.subTest(kind=kind, name=name):
                    self.assertIn(name, factory_config.skills_of(kind))
        self.assertTrue(os.path.isfile(self.P("builders", ".claude", "skills", "report-done", "SKILL.md")))
        insp = self.config().at_root(self.config().agents["inspector"]["dir"])
        self.assertTrue(os.path.isfile(os.path.join(insp, ".claude", "skills", "housekeeping", "SKILL.md")))


if __name__ == "__main__":
    unittest.main()
