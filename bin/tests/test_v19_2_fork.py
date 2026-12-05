#!/usr/bin/env python3
"""v19.2 (K6): every agent's subagents start without the parent's conversation. `agents.fork_subagents = false` (the
default) renders Claude Code's own setting into every type's settings: the environment variable
CLAUDE_CODE_FORK_SUBAGENT = "0" in the settings' `env`, which turns fork mode off (code.claude.com/docs/en/sub-agents,
"Turn fork mode off"; docs/en/env-vars). `true` leaves fork mode as the CLI has it.

    python3 -m unittest discover -s bin/tests -p 'test_v19_2_fork.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v18_2_floor_pass as F  # noqa: E402

MILLWRIGHT = '\n[agents.wright]\ntype = "millwright"\ndir = "kit"\n'


class Fork(F.Floor):
    def settings(self, extra=""):
        self.write_config(F.INSPECTOR + MILLWRIGHT + extra)
        import fleetsettings
        config = self.config()
        return {stem: fleetsettings.desired(config, stem) for stem in config.agents}

    def test_every_type_starts_its_subagents_clean_by_default(self):
        got = self.settings()
        self.assertEqual(sorted({self.config().agents[s]["type"] for s in got}),
                         ["inspector", "millwright", "planner", "trade", "vault"])     # v19.3 (K1): the planner's
        for stem, data in got.items():
            self.assertEqual(data.get("env", {}).get("CLAUDE_CODE_FORK_SUBAGENT"), "0", stem)

    def test_true_leaves_fork_mode_to_the_cli(self):
        for stem, data in self.settings('\n[agents]\nfork_subagents = true\n').items():
            self.assertNotIn("CLAUDE_CODE_FORK_SUBAGENT", data.get("env", {}), stem)

    def test_the_setting_is_true_or_false(self):
        import factory_config
        self.write_config(F.INSPECTOR + '\n[agents]\nfork_subagents = "no"\n')
        with self.assertRaises(factory_config.ConfigError) as e:
            self.config()
        self.assertIn("agents.fork_subagents", str(e.exception))


if __name__ == "__main__":
    unittest.main()
