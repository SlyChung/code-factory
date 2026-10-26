#!/usr/bin/env python3
"""Tests for factory_config.py, the one reader of factory.toml every hook uses."""
import os
import shutil
import sys
import tempfile
import unittest

HOOKS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HOOKS)
import factory_config  # noqa: E402

MINIMAL = '[project]\nname = "Toy"\nroot = "%s"\n\n[owner]\nname = "Owner"\n\n[layout]\nvault = "docs/vault"\n\n%s'


class ConfigCase(unittest.TestCase):
    def setUp(self):
        self.sb = tempfile.mkdtemp(prefix="config_")
        self.addCleanup(shutil.rmtree, self.sb, True)
        self.path = os.path.join(self.sb, "factory.toml")

    def load(self, agents='[agents.builders]\ntype = "trade"\n', root=None):
        with open(self.path, "w") as h:
            h.write(MINIMAL % (root or self.sb, agents))
        return factory_config.load(self.path)


class TestDefaults(ConfigCase):
    def test_defaults_fill_what_the_file_leaves_out(self):
        c = self.load()
        self.assertEqual(c.slug, "toy")
        self.assertEqual(c.owner_mailbox, "owner")
        self.assertEqual(c.correspondence, os.path.join(os.path.realpath(self.sb), "correspondence"))
        self.assertEqual(c.roots, os.path.join(os.path.realpath(self.sb), "docs", "vault", "_roots"))
        self.assertEqual(c.gate["threshold"], 87)
        self.assertEqual(c.gate["meter_file"], "_tools/usage/meter.json")
        self.assertEqual(c.fence["hook_dir"], "_tools/write_fence")
        self.assertEqual(c.drain["state_dir"], "$XDG_STATE_HOME/toy-drain")
        self.assertEqual(c.caps["letter"], 400)

    def test_an_agent_takes_its_stem_as_its_dir(self):
        c = self.load()
        self.assertEqual(c.agents["builders"]["dir"], "builders")
        self.assertEqual(c.agents["builders"]["also_dirs"], [])
        self.assertFalse(c.agents["builders"]["all_correspondence"])

    def test_the_vault_may_write_every_mailbox_by_default(self):
        c = self.load('[agents.vault]\ntype = "vault"\ndir = "docs/vault"\n')
        self.assertTrue(c.agents["vault"]["all_correspondence"])

    def test_the_orchestrator_is_found_and_escalation_defaults_to_it(self):
        c = self.load('[agents.orch]\ntype = "orchestrator"\n[agents.b]\ntype = "trade"\n')
        self.assertEqual(c.orchestrator, "orch")
        self.assertEqual(c.gate["escalate_to"], "orch")

    def test_paths_relative_to_root_and_absolute(self):
        c = self.load()
        self.assertEqual(c.at_root("x/y"), os.path.join(os.path.realpath(self.sb), "x", "y"))
        self.assertEqual(c.at_root("/abs/p"), "/abs/p")

    def test_root_expands_home(self):
        c = self.load(root="~")
        self.assertEqual(c.root, os.path.realpath(os.path.expanduser("~")))

    def test_a_relative_root_is_read_from_the_file_s_folder(self):
        os.makedirs(os.path.join(self.sb, "tree"))
        c = self.load(root=".")
        self.assertEqual(c.root, os.path.realpath(self.sb))
        c = self.load(root="tree")
        self.assertEqual(c.root, os.path.realpath(os.path.join(self.sb, "tree")))

    def test_env_var_names_the_file(self):
        self.load()
        old = os.environ.get(factory_config.ENV)
        os.environ[factory_config.ENV] = self.path
        try:
            self.assertEqual(factory_config.load().path, os.path.realpath(self.path))
        finally:
            if old is None:
                del os.environ[factory_config.ENV]
            else:
                os.environ[factory_config.ENV] = old


class TestRefusals(ConfigCase):
    def assertRefused(self, agents, fragment):
        with self.assertRaises(factory_config.ConfigError) as caught:
            self.load(agents)
        self.assertIn(fragment, str(caught.exception))

    def test_no_agents(self):
        self.assertRefused("", "no [agents")

    def test_unknown_type(self):
        self.assertRefused('[agents.x]\ntype = "wizard"\n', "type is 'wizard'")

    def test_bad_stem(self):
        self.assertRefused('[agents.Bad-Name]\ntype = "trade"\n', "naming.stem_pattern")

    def test_bad_also_dirs(self):
        self.assertRefused('[agents.x]\ntype = "trade"\nalso_dirs = "site"\n', "also_dirs")

    def test_two_orchestrators(self):
        self.assertRefused('[agents.a]\ntype = "orchestrator"\n[agents.b]\ntype = "orchestrator"\n', "more than one orchestrator")

    def test_missing_required_keys(self):
        for text, fragment in (('[owner]\nname = "O"\n', "[project]"),
                               ('[project]\nname = "T"\n[owner]\nname = "O"\n', "project.root"),
                               ('[project]\nname = "T"\nroot = "/x"\n[owner]\nname = "O"\n[layout]\n', "layout.vault")):
            with self.subTest(fragment):
                with open(self.path, "w") as h:
                    h.write(text + '[agents.a]\ntype = "trade"\n')
                with self.assertRaises(factory_config.ConfigError) as caught:
                    factory_config.load(self.path)
                self.assertIn(fragment, str(caught.exception))

    def test_missing_file_and_bad_toml(self):
        with self.assertRaises(factory_config.ConfigError):
            factory_config.load(os.path.join(self.sb, "absent.toml"))
        with open(self.path, "w") as h:
            h.write("[project\n")
        with self.assertRaises(factory_config.ConfigError):
            factory_config.load(self.path)


if __name__ == "__main__":
    unittest.main()
