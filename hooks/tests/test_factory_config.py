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
        self.assertEqual(c.correspondence, os.path.join(os.path.realpath(self.sb), "mail"))
        self.assertEqual(c.roots, os.path.join(os.path.realpath(self.sb), "docs", "vault", "_roots"))
        self.assertEqual(c.gate["threshold"], 87)
        self.assertEqual(c.gate["meter_file"], "_tools/usage/meter.json")
        self.assertEqual(c.fence["hook_dir"], "_tools/hooks/write_fence")
        self.assertEqual(c.fence["pin_dir"], "_tools/hooks")
        self.assertEqual(c.launcher["session_prefix"], c.slug + "-")
        self.assertEqual(c.session("vault"), c.slug + "-vault")
        self.assertEqual(c.monitor["tmux_session"], c.slug + "-monitor")
        self.assertEqual(c.ops["dispatch_dir"], "/usr/local/lib/code-factory")
        self.assertEqual(c.ops["seal_bin"], "/usr/local/sbin/fleet-seal-" + c.slug)
        self.assertEqual(c.drain["state_dir"], "$XDG_STATE_HOME/toy-drain")
        self.assertEqual(c.caps["letter"], 400)
        # v10: the vault's layout is the kit's; the project's rules live on Rules.md unless it says otherwise.
        self.assertEqual(c.vault["rules_page"], "Rules.md")
        self.assertEqual(c.vault["may_do_page"], "Rules.md")
        self.assertEqual(factory_config.VAULT_FOLDERS,
                         ("Specs", "Specs/Interfaces", "Board", "Board/Goals", "Board/Tasks", "Decisions", "Conformance",
                          "Questions", "Design"))
        self.assertEqual(factory_config.VAULT_PAGES, ("Home.md", "Rules.md", "Components.md", "Glossary.md"))

    def test_an_agent_takes_its_stem_as_its_dir(self):
        c = self.load()
        self.assertEqual(c.agents["builders"]["dir"], "builders")
        self.assertEqual(c.agents["builders"]["also_dirs"], [])
        self.assertFalse(c.agents["builders"]["all_correspondence"])

    def test_the_vault_may_write_every_mailbox_by_default(self):
        c = self.load('[agents.vault]\ntype = "vault"\ndir = "docs/vault"\n')
        self.assertTrue(c.agents["vault"]["all_correspondence"])

    def test_the_planner_is_found_and_escalation_defaults_to_the_owner(self):
        # v19.3 (K10): the gate's letter went to the orchestrator; the planner writes no letters, so the owner's
        c = self.load('[agents.plans]\ntype = "planner"\n[agents.b]\ntype = "trade"\n')
        self.assertEqual(c.planner, "plans")
        self.assertIsNone(c.gate["escalate_to"])

    def test_the_three_core_agents_are_always_there(self):
        c = self.load("")
        self.assertEqual(list(c.agents), ["vault", "planner", "inspector"])
        self.assertEqual([c.agents[s]["dir"] for s in c.agents], ["docs/vault", "planner", "inspector"])
        self.assertEqual((c.vault_stem, c.planner, c.inspector), ("vault", "planner", "inspector"))
        self.assertEqual(c.agents["vault"]["model"], "opus")
        self.assertTrue(c.agents["vault"]["all_correspondence"])

    def test_core_agents_live_in_the_factory_folder(self):
        os.makedirs(os.path.join(self.sb, "factory"))
        self.path = os.path.join(self.sb, "factory", "factory.toml")
        c = self.load("", root="..")
        self.assertEqual(c.layout["factory"], "factory")
        self.assertEqual(c.at_root(c.agents["planner"]["dir"]), os.path.join(os.path.realpath(self.sb), "factory", "planner"))
        self.assertEqual(c.agents["inspector"]["dir"], "factory/inspector")

    def test_a_core_table_only_overrides_its_defaults(self):
        c = self.load('[agents.planner]\nmodel = "sonnet"\n[agents.keeper]\ntype = "vault"\ndir = "k"\n'
                      '[agents.b]\ntype = "trade"\n')
        self.assertEqual(list(c.agents), ["inspector", "planner", "keeper", "b"])
        self.assertEqual(c.agents["planner"]["type"], "planner")
        self.assertEqual(c.agents["planner"]["model"], "sonnet")
        self.assertEqual(c.agents["planner"]["dir"], "planner")
        self.assertEqual(c.vault_stem, "keeper")
        self.assertNotIn("vault", c.agents)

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


class TradeWindow(ConfigCase):
    """v16.7 (K1): a trade's main session coordinates and its subagents do the heavy reading, so trades default to a
    150,000-token window; the core agents stay at 400,000; an agent's own context still wins."""

    def test_a_trade_defaults_to_150k_and_the_core_agents_to_their_own(self):
        # v17.8 (K3): the inspector compacts at 200k; the vault and the millwright stay at 400k; v19.3 (K1): the
        # planner (the orchestrator's place, at 200k) at 400k
        c = self.load('[agents.builders]\ntype = "trade"\n[agents.keeper]\ntype = "vault"\n'
                      '[agents.planner]\ntype = "planner"\n[agents.inspector]\ntype = "inspector"\n'
                      '[agents.wright]\ntype = "millwright"\n')
        self.assertEqual(c.agents["builders"]["context"], 150000)
        for stem, n in (("keeper", 400000), ("planner", 400000), ("inspector", 200000), ("wright", 400000)):
            self.assertEqual(c.agents[stem]["context"], n, stem)

    def test_an_agent_s_own_context_still_wins(self):
        c = self.load('[agents.builders]\ntype = "trade"\ncontext = 500000\n')
        self.assertEqual(c.agents["builders"]["context"], 500000)


class TestRefusals(ConfigCase):
    def assertRefused(self, agents, fragment):
        with self.assertRaises(factory_config.ConfigError) as caught:
            self.load(agents)
        self.assertIn(fragment, str(caught.exception))

    def test_a_core_default_stem_taken_by_another_type(self):
        self.assertRefused('[agents.inspector]\ntype = "trade"\n', "give the inspector a table of its own")

    def test_unknown_type(self):
        self.assertRefused('[agents.x]\ntype = "wizard"\n', "type is 'wizard'")

    def test_a_branch_is_a_space_s(self):
        trade = '[agents.builders]\ntype = "trade"\n'
        self.assertRefused(trade + 'branch = "main"\n', "[spaces.<name>]")
        self.assertEqual(self.load(trade + '[spaces.shop]\nroom = "builders"\nbranch = "release/2"\n').spaces["shop"]["branch"],
                         "release/2")
        for bad in ("a b", "", "-x", "a;b"):
            with self.subTest(branch=bad):
                self.assertRefused(trade + '[spaces.shop]\nroom = "builders"\nbranch = "%s"\n' % bad, "branch")

    def test_no_agent_may_be_named_for_the_run_queue(self):
        self.assertRefused('[agents.runs]\ntype = "trade"\n', "layout.runs")
        self.assertEqual(self.load().layout["runs"], "runs")

    def test_the_millwright_reads_the_issues_mailbox(self):
        # v14, K2: a factory's issues mailbox is its one millwright's inbox; no agent takes its name
        c = self.load('[agents.wright]\ntype = "millwright"\n[agents.builders]\ntype = "trade"\n')
        self.assertEqual((c.millwright, c.mailbox("wright"), c.mailbox("builders")), ("wright", "issues", "builders"))
        self.assertIsNone(self.load().millwright)
        self.assertRefused('[agents.issues]\ntype = "trade"\n', "millwright's mailbox")
        self.assertRefused('[agents.a]\ntype = "millwright"\n[agents.b]\ntype = "millwright"\n', "more than one millwright")

    def test_the_audience_settings_are_retired(self):
        # v10: no audience folders; the read hook decides who reads what. A file that still sets one is refused.
        for key in ("tiers", "audiences", "agent_folders"):
            with self.subTest(key=key):
                with open(self.path, "w") as h:
                    h.write('[project]\nname = "Toy"\nroot = "%s"\n[owner]\nname = "O"\n[layout]\nvault = "v"\n'
                            '[vault]\n%s = ["shared"]\n' % (self.sb, key))
                with self.assertRaises(factory_config.ConfigError) as caught:
                    factory_config.load(self.path)
                self.assertIn("vault.%s" % key, str(caught.exception))
                self.assertIn("read hook", str(caught.exception))

    def test_the_specialist_type_is_gone(self):
        # v10: a specialist is a trade whose crew is one repository. The message says what to write instead.
        self.assertRefused('[agents.store]\ntype = "specialist"\n', 'type = "trade"')
        self.assertRefused('[agents.store]\ntype = "specialist"\n', "one repository")
        self.assertNotIn("specialist", factory_config.TYPES)
        self.assertNotIn("specialist", factory_config.TYPE_DEFAULTS)

    def test_a_session_prefix_tmux_cannot_name(self):
        for prefix in ("toy.", "toy:", "a b"):
            self.assertRefused('[launcher]\nsession_prefix = "%s"\n' % prefix, "session_prefix")

    def test_an_empty_session_prefix_keeps_bare_names(self):
        c = self.load('[launcher]\nsession_prefix = ""\n')
        self.assertEqual((c.session("vault"), c.monitor["tmux_session"]), ("vault", "monitor"))

    def test_a_slug_tmux_cannot_name_gives_a_safe_default_prefix(self):
        with open(self.path, "w") as h:
            h.write((MINIMAL % (self.sb, "")).replace('name = "Toy"', 'name = "Toy"\nslug = "toy.works"'))
        self.assertEqual(factory_config.load(self.path).session("vault"), "toy-works-vault")

    def test_bad_stem(self):
        self.assertRefused('[agents.Bad-Name]\ntype = "trade"\n', "naming.stem_pattern")

    def test_bad_also_dirs(self):
        self.assertRefused('[agents.x]\ntype = "trade"\nalso_dirs = "site"\n', "also_dirs")

    def test_two_planners(self):
        self.assertRefused('[agents.a]\ntype = "planner"\n[agents.b]\ntype = "planner"\n', "more than one planner")

    def test_a_second_vault_or_inspector(self):
        self.assertRefused('[agents.vault]\n[agents.b]\ntype = "vault"\n', "more than one vault (vault, b)")
        self.assertRefused('[agents.a]\ntype = "inspector"\n[agents.b]\ntype = "inspector"\n', "more than one inspector")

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


class ContextWindow(unittest.TestCase):
    """v15.4 (K3): Claude Code takes autoCompactWindow only as an integer from 100000 to 1000000 and ignores anything else
    without a word, so factory.toml refuses an agent's context outside it, naming the agent."""

    def setUp(self):
        self.sb = tempfile.mkdtemp(prefix="factory-config-context-")
        self.addCleanup(shutil.rmtree, self.sb, ignore_errors=True)

    def load(self, context):
        path = os.path.join(self.sb, "factory.toml")
        with open(path, "w") as h:
            h.write(MINIMAL % (self.sb, '[agents.builders]\ntype = "trade"\ncontext = %s\n' % context))
        return factory_config.load(path)

    def test_the_bounds_are_taken(self):
        for n in (100000, 1000000, 400000):
            with self.subTest(context=n):
                self.assertEqual(self.load(n).agents["builders"]["context"], n)

    def test_outside_them_is_refused_naming_the_agent(self):
        for n in ("99999", "1000001", "0", '"400000"', "4.5e5"):
            with self.subTest(context=n):
                with self.assertRaises(factory_config.ConfigError) as caught:
                    self.load(n)
                self.assertIn("agents.builders.context", str(caught.exception))
                self.assertIn("100000", str(caught.exception))
