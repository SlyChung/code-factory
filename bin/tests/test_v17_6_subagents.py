#!/usr/bin/env python3
"""v17.6 (K1, K2): named subagents on the right models.

  K1  the vault delegates to two named readers and nothing else: `reader` (haiku) and `second-reader` (sonnet), both
      read and search only; its settings allow those two and deny every built-in subagent and a fork (Agent(fork):
      an allow can't carve an exception out of a deny, so each other subagent is denied by name), and set the CLI's
      default subagent model (CLAUDE_CODE_SUBAGENT_MODEL) to sonnet as a ceiling for anything a rule misses;
      subagent_models takes the vault's two names; verify reports a definition whose model isn't factory.toml's
  K2  a scout for the rooms and the inspector: `scout` (haiku) reads, searches and runs, writes nothing; allowed to a
      room and to the inspector, installed, applied and verified as the room's other four

Checked against the CLI's documentation (sub-agents, permissions; Claude Code 2.1.328): the `model`, `tools` and
`skills` frontmatter fields, `Agent(<name>)` rules, deny before allow, `Agent(fork)`, CLAUDE_CODE_SUBAGENT_MODEL.

    python3 -m unittest discover -s bin/tests -p 'test_v17_6_subagents.py'
"""
import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetmodels as M  # noqa: E402

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BUILT_IN = ("general-purpose", "Explore", "Plan", "claude", "statusline-setup", "claude-code-guide", "fork")


def front(path):
    """A definition's frontmatter as {key: value} (one line each)."""
    with open(path) as h:
        text = h.read()
    head = text.split("---\n", 2)[1]
    return dict(l.split(": ", 1) for l in head.splitlines() if ": " in l), text


class Definitions(unittest.TestCase):
    def test_the_vault_s_two_readers(self):
        # v19.3 (K5): the second-reader is the planner's now (agents/planner/), still sonnet, read and search only
        for kind, name, model in (("vault", "reader", "haiku"), ("planner", "second-reader", "sonnet")):
            with self.subTest(name=name):
                fm, text = front(os.path.join(KIT, "agents", kind, name + ".md"))
                self.assertEqual((fm["name"], fm["model"]), (name, model))
                self.assertEqual([t.strip() for t in fm["tools"].split(",")], ["Read", "Grep", "Glob"],
                                 "read and search only")
                # v19.7 (R0567 for the reader, R0261 for the second reader, to code): "You change nothing" left; its
                # read and search tools hold it, and the definition says it has none that writes
                self.assertNotRegex(text, r"(?i)you change nothing")
                self.assertIn("You have no tool that writes or runs a command.", " ".join(text.split()))
                if kind == "vault":
                    self.assertRegex(text, r"(?i)never (decide|write)")

    def test_the_scout(self):
        fm, text = front(os.path.join(KIT, "agents", "room", "scout.md"))
        self.assertEqual((fm["name"], fm["model"]), ("scout", "haiku"))
        self.assertEqual([t.strip() for t in fm["tools"].split(",")], ["Read", "Grep", "Glob", "Bash"])
        for needle in ("finds the files", "reads the sections", "runs the tests", "paths", "lines", "counts", "failures"):
            self.assertIn(needle, fm["description"].lower())
        self.assertRegex(text, r"(?i)you write nothing")

    def test_the_names_by_type(self):
        sys.path.insert(0, os.path.join(KIT, "hooks"))
        import factory_config
        self.assertEqual(factory_config.subagents_of("vault")[:1], ("reader",))   # v18.3: + two workers
        self.assertNotIn("second-reader", factory_config.subagents_of("vault"))   # v19.3 (K5): the planner's now
        self.assertIn("second-reader", factory_config.subagents_of("planner"))
        self.assertIn("scout", factory_config.subagents_of("room"))
        self.assertEqual(factory_config.subagents_of("inspector")[:1], ("scout",))   # v19.4 (K1): + its three
        self.assertEqual(factory_config.subagents_of("orchestrator"), ())


class Installed(unittest.TestCase):
    setUp, write_toml, env, factory, P, config, hash = (M.Models.setUp, M.Models.write_toml, M.Models.env,
                                                        M.Models.factory, M.Models.P, M.Models.config, M.Models.hash)

    def settings(self, stem):
        with open(self.P(stem, ".claude", "settings.json") if stem != "vault" else
                  self.P("vault", ".claude", "settings.json")) as h:
            return json.load(h)

    def test_the_vault_s_settings_allow_its_two_and_deny_the_rest(self):
        s = self.settings("vault")
        allow, deny = s["permissions"]["allow"], s["permissions"]["deny"]
        self.assertIn("Agent(reader)", allow)
        self.assertNotIn("Agent(second-reader)", allow)          # v19.3 (K5): the planner's now
        with open(os.path.join(self.planner_dir(), ".claude", "settings.json")) as h:
            self.assertIn("Agent(second-reader)", json.load(h)["permissions"]["allow"])
        for name in BUILT_IN:
            with self.subTest(name=name):
                self.assertIn("Agent(%s)" % name, deny)
        self.assertNotIn("Agent", deny, "a bare Agent deny would refuse the two readers too: deny wins over allow")
        self.assertEqual(s["env"]["CLAUDE_CODE_SUBAGENT_MODEL"], "sonnet")
        self.assertNotIn("CLAUDE_CODE_SUBAGENT_MODEL_FORCE", s["env"], "forcing would override the reader's haiku")

    def planner_dir(self):
        return self.config().at_root(self.config().agents["planner"]["dir"])

    def test_the_vault_s_definitions_are_installed(self):
        self.assertTrue(os.path.isfile(self.P("vault", ".claude", "agents", "reader.md")))
        # v19.3 (K5): the second-reader is installed in the planner's folder, not the vault's
        self.assertFalse(os.path.exists(self.P("vault", ".claude", "agents", "second-reader.md")))
        self.assertTrue(os.path.isfile(os.path.join(self.planner_dir(), ".claude", "agents", "second-reader.md")))

    def test_a_room_and_the_inspector_get_the_scout(self):
        self.assertIn("Agent", self.settings("builders")["permissions"]["allow"])      # v2.0.0 (part 4, K1): any kind
        self.assertTrue(os.path.isfile(self.P("builders", ".claude", "agents", "scout.md")))
        insp = self.config().agents["inspector"]["dir"]
        with open(os.path.join(self.config().at_root(insp), ".claude", "settings.json")) as h:
            self.assertIn("Agent(scout)", json.load(h)["permissions"]["allow"])
        self.assertTrue(os.path.isfile(os.path.join(self.config().at_root(insp), ".claude", "agents", "scout.md")))

    def test_subagent_models_for_the_vault_and_refused_for_a_type_with_none(self):
        import factory_config
        self.write_toml('\n[agents.vault]\ntype = "vault"\ndir = "vault"\nsubagent_models = { reader = "sonnet" }\n')
        self.assertEqual(self.config().agents["vault"]["subagent_models"], {"reader": "sonnet"})
        self.write_toml('\n[agents.vault]\ntype = "vault"\ndir = "vault"\nsubagent_models = { scout = "haiku" }\n')
        with self.assertRaises(factory_config.ConfigError):
            self.config()
        # v19.3 (K1): the orchestrator was the type with none; the millwright has none either
        self.write_toml('\n[agents.wright]\ntype = "millwright"\ndir = "wright"\nsubagent_models = { reader = "haiku" }\n')
        with self.assertRaises(factory_config.ConfigError) as got:
            self.config()
        self.assertIn("subagent_models", str(got.exception))

    def test_verify_reports_a_definition_whose_model_is_not_factory_toml_s(self):
        import fleetsettings
        self.write_toml('\n[agents.vault]\ntype = "vault"\ndir = "vault"\nsubagent_models = { reader = "sonnet" }\n')
        found = {(s["stem"], s["definition"]): s["state"] for s in
                 [fleetsettings.definition_status(self.config(), st, n, p) for st, n, p in fleetsettings.definitions(self.config())]}
        self.assertEqual(found[("vault", "reader")], "toml")
        self.assertEqual(found[("planner", "second-reader")], "in line")      # v19.3 (K5): the planner's
        self.assertEqual(found[("builders", "scout")], "in line")
        code, out = self.factory("apply", "settings", "--yes")
        self.assertEqual(code, 0, out)
        with open(self.P("vault", ".claude", "agents", "reader.md")) as h:
            self.assertIn("model: sonnet", h.read())


class Charters(unittest.TestCase):
    def words(self, kind):
        with open(os.path.join(KIT, "agents", kind, "charter.md")) as h:
            text = h.read()
        return len(text.split()), " ".join(text.replace("**", "").split())

    def test_the_vault_s_line(self):
        n, text = self.words("vault")
        self.assertLess(n, 1500)
        # v18.3 (K3): the workers write now; the vault decides, and a worker's "done" is checked
        # C8 (v19.7): the vault's workers are the reader, the scribe and the mail clerk; the second reader is the planner's
        for needle in ("the reader, the scribe and the mail clerk", "You decide",
                       "a claim until its check line is in the result"):
            self.assertIn(needle, text)
        self.assertNotIn("second reader", text)

    def test_the_room_s_line(self):
        n, text = self.words("room")
        self.assertLess(n, 1500)
        # v2.0.0 (part 4, K2): the scout is a tool the room may use, no longer a step
        self.assertRegex(text, r"(?i)named ones \(scout, .{0,80}are tools you may use, never steps")

    def test_the_inspector_s_line(self):
        n, text = self.words("inspector")
        self.assertLess(n, 1500)
        # v19.4 (K2): the test-runner runs every suite now; the scout stays, and the verdict is still the inspector's
        # v22.2 (K1): the order-inspector's own test-runner for a report; the inspector's for a merge and a goal
        self.assertRegex(text, r"(?i)test-runner.{0,120}runs? (the )?tests")
        self.assertRegex(text, r"(?i)verdict (stays|is) yours")


if __name__ == "__main__":
    unittest.main()
