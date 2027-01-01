#!/usr/bin/env python3
"""v19.6 (K2): how many subagents an agent runs at once and how deep they nest, by agent type, from factory.toml's
[subagents] table (concurrent, default 3; depth, default 1: a subagent starts none) and its [subagents.<type>] tables.
Each type's rendered settings carry them through Claude Code's own settings, the `env` block's
CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS and CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH (code.claude.com/docs/en/env-vars,
v2.1.217+; 1 turns nesting off).

    python3 -m unittest discover -s bin/tests -p 'test_v19_6_subagents.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v18_2_floor_pass as F  # noqa: E402
import test_v19_2_fork as K  # noqa: E402

CON, DEPTH = "CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS", "CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH"


class Limits(F.Floor):
    def settings(self, extra=""):
        self.write_config(F.INSPECTOR + K.MILLWRIGHT + extra)
        import fleetsettings
        config = self.config()
        return {config.agents[s]["type"]: fleetsettings.desired(config, s).get("env", {}) for s in config.agents}

    def refused(self, extra, key):
        import factory_config
        self.write_config(F.INSPECTOR + extra)
        with self.assertRaises(factory_config.ConfigError) as e:
            self.config()
        self.assertIn(key, str(e.exception))

    def test_every_type_carries_both_limits_by_default(self):
        got = self.settings()
        self.assertEqual(sorted(got), ["inspector", "millwright", "planner", "room", "vault"])
        for kind, env in got.items():
            # v22.2 (K1): the inspector's order-inspector starts three of its own
            # v2.0.0 (part 4): a room's subagent may start a helper on its own place
            self.assertEqual((env.get(CON), env.get(DEPTH)), {"inspector": ("4", "2"), "room": ("3", "2")}.get(kind, ("3", "1")), kind)

    def test_the_table_sets_every_type_and_a_type_s_table_its_own(self):
        got = self.settings("\n[subagents]\nconcurrent = 5\n\n[subagents.room]\ndepth = 2\n")
        self.assertEqual((got["room"][CON], got["room"][DEPTH]), ("5", "2"))
        self.assertEqual((got["vault"][CON], got["vault"][DEPTH]), ("5", "1"))

    def test_a_limit_is_a_whole_number_of_one_or_more(self):
        self.refused("\n[subagents]\nconcurrent = 0\n", "subagents.concurrent")
        self.refused('\n[subagents]\ndepth = "one"\n', "subagents.depth")
        self.refused("\n[subagents.room]\ndepth = true\n", "subagents.room.depth")

    def test_only_the_two_limits_and_the_kit_s_types(self):
        self.refused("\n[subagents]\nwidth = 2\n", "subagents.width")
        self.refused("\n[subagents.builder]\ndepth = 2\n", "subagents.builder")


if __name__ == "__main__":
    unittest.main()
