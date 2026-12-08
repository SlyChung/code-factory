#!/usr/bin/env python3
"""v19.6 (K3): effort is a setting, fixed at a session's start. factory.toml's [effort] gives each agent type its level,
rendered as `effortLevel` in the type's settings file (low, medium, high, xhigh: code.claude.com/docs/en/settings); its
[effort.subagents.<type>] tables give each subagent definition its level, rendered as the definition's `effort:` front
matter (low, medium, high, xhigh, max: code.claude.com/docs/en/sub-agents). The default for each is the level it runs
at today, medium, the documented default of the models the kit names (code.claude.com/docs/en/model-config), so the
release changes no behaviour. A level the CLI does not document is refused when the file is read.

    python3 -m unittest discover -s bin/tests -p 'test_v19_6_effort.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v18_2_floor_pass as F  # noqa: E402
import test_v19_2_fork as K  # noqa: E402


def front(text):
    """The definition's front matter as {key: value}."""
    head = text.split("\n---", 1)[0]
    return dict(line.split(":", 1) for line in head.splitlines()[1:] if ":" in line)


class Effort(F.Floor):
    def config_with(self, extra=""):
        self.write_config(F.INSPECTOR + K.MILLWRIGHT + extra)
        return self.config()

    def levels(self, extra=""):
        import fleetsettings
        config = self.config_with(extra)
        return {config.agents[s]["type"]: fleetsettings.desired(config, s).get("effortLevel") for s in config.agents}

    def definitions(self, extra=""):
        """{(type, name): the definition as the kit would write it}, for every agent's every subagent."""
        import factory_config
        import fleetsettings
        config = self.config_with(extra)
        out = {}
        for stem, a in config.agents.items():
            for name in factory_config.subagents_of(a["type"]):
                path = os.path.join(config.at_root(a["dir"]), ".claude", "agents", name + ".md")
                out[(a["type"], name)] = fleetsettings.definition_status(config, stem, name, path)["want"]
        return out

    def refused(self, extra, key):
        import factory_config
        self.write_config(F.INSPECTOR + extra)
        with self.assertRaises(factory_config.ConfigError) as e:
            self.config()
        self.assertIn(key, str(e.exception))

    def test_every_type_s_settings_carry_medium_by_default(self):
        got = self.levels()
        self.assertEqual(sorted(got), ["inspector", "millwright", "planner", "trade", "vault"])
        self.assertEqual(set(got.values()), {"medium"}, got)

    def test_a_type_s_level_is_rendered(self):
        got = self.levels('\n[effort]\ntrade = "high"\ninspector = "xhigh"\n')
        self.assertEqual((got["trade"], got["inspector"], got["vault"]), ("high", "xhigh", "medium"))

    def test_every_definition_carries_medium_by_default(self):
        got = self.definitions()
        self.assertEqual(len({n for _, n in got}), 19)
        for key, text in got.items():
            self.assertEqual(front(text).get("effort", "").strip(), "medium", key)
            self.assertEqual(text.count("\neffort:"), 1, key)

    def test_a_definition_s_level_is_rendered_for_its_type_only(self):
        got = self.definitions('\n[effort.subagents.trade]\nscout = "low"\n\n[effort.subagents.inspector]\n'
                               'test-inspector = "max"\n')
        self.assertEqual(front(got[("trade", "scout")])["effort"].strip(), "low")
        self.assertEqual(front(got[("inspector", "scout")])["effort"].strip(), "medium", "the inspector's own scout")
        self.assertEqual(front(got[("inspector", "test-inspector")])["effort"].strip(), "max")

    def test_the_model_line_stays_as_it_was(self):
        got = self.definitions('\n[effort.subagents.vault]\nscribe = "high"\n')
        self.assertEqual(front(got[("vault", "scribe")])["model"].strip(), "sonnet")

    def test_a_definition_differing_only_in_effort_is_the_toml_s_to_write(self):
        import fleetsettings
        config = self.config_with('\n[effort.subagents.trade]\nscout = "low"\n')
        stem = next(s for s, a in config.agents.items() if a["type"] == "trade")
        path = os.path.join(config.at_root(config.agents[stem]["dir"]), ".claude", "agents", "scout.md")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write(self.definitions()[("trade", "scout")])          # as rendered with medium
        self.config_with('\n[effort.subagents.trade]\nscout = "low"\n')
        self.assertEqual(fleetsettings.definition_status(self.config(), stem, "scout", path)["state"], "toml")

    def test_the_install_writes_the_definition_with_its_effort(self):
        import fleetkit
        config = self.config_with('\n[effort.subagents.trade]\ntriage = "high"\n')
        stem = next(s for s, a in config.agents.items() if a["type"] == "trade")
        path = os.path.join(config.at_root(config.agents[stem]["dir"]), ".claude", "agents", "triage.md")
        with open(os.path.join(fleetkit.KIT, "agents", "trade", "triage.md"), "rb") as h:
            raw = h.read()
        self.assertEqual(front(fleetkit.wanted_bytes(config, path, raw).decode())["effort"].strip(), "high")

    def test_a_level_the_cli_does_not_document_is_refused(self):
        self.refused('\n[effort]\ntrade = "extreme"\n', "effort.trade")
        self.refused('\n[effort.subagents.trade]\nscout = "turbo"\n', "effort.subagents.trade.scout")
        self.refused('\n[effort]\ntrade = 3\n', "effort.trade")

    def test_max_is_not_an_agent_s_level(self):
        self.refused('\n[effort]\nvault = "max"\n', "effort.vault")

    def test_only_the_kit_s_types_and_definitions(self):
        self.refused('\n[effort]\nbuilder = "low"\n', "effort.builder")
        self.refused('\n[effort.subagents.trade]\nscribe = "low"\n', "effort.subagents.trade.scribe")
        self.refused('\n[effort.subagents.builder]\nscout = "low"\n', "effort.subagents.builder")


if __name__ == "__main__":
    unittest.main()
