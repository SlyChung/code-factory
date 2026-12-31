#!/usr/bin/env python3
"""v17.8 (K3): smaller windows for the two on Sonnet, and a compaction that keeps what matters.

  windows   TYPE_DEFAULTS: the orchestrator and the inspector compact at 200,000; the vault and the millwright stay at
            400,000, a trade at 150,000; a factory's own `context` still wins; the rendered settings carry the window
  keep      each type says what a compaction must keep, by the CLI's documented way: a PreCompact hook, whose stdout
            Claude Code uses as the compaction summary's instructions, for `auto` as for `manual` (code.claude.com
            /docs/en/hooks), written in the settings template the kit owns: hooks/compact_keep/keep.py <type>
  reported  `factory apply settings` sees the change on a factory installed before it

    python3 -m unittest discover -s bin/tests -p 'test_v17_8_compact.py'
"""
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetmodels as M  # noqa: E402

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
KEEP = os.path.join(KIT, "hooks", "compact_keep", "keep.py")
WANT = {"vault": ("job in hand", "rulings made and not yet written down", "letters read and not yet answered"),
        "planner": ("job in hand", "what is filed", "gaps found"),       # v19.3 (K1): the orchestrator's text retired
        "inspector": ("inspection in hand", "its commit", "what is left to check"),
        "trade": ("order and stage in hand", "failing test", "what is uncommitted")}


class Windows(unittest.TestCase):
    def test_the_defaults(self):
        import factory_config
        self.assertEqual({k: v[1] for k, v in factory_config.TYPE_DEFAULTS.items()},
                         {"vault": 400000, "planner": 400000, "inspector": 200000, "trade": 150000,
                          "millwright": 400000, "desk": 200000})          # v19.3 (K1): the planner in the orchestrator's place


class Installed(unittest.TestCase):
    setUp, write_toml, env, factory, P, config, hash = (M.Models.setUp, M.Models.write_toml, M.Models.env,
                                                        M.Models.factory, M.Models.P, M.Models.config, M.Models.hash)

    def stem_of(self, kind):
        return next(s for s, a in self.config().agents.items() if a["type"] == kind)

    def test_the_rendered_settings_carry_the_window_and_the_hook(self):
        import fleetsettings
        for kind, window in (("planner", 400000), ("inspector", 200000), ("vault", 400000), ("trade", 150000)):  # v19.3
            want = fleetsettings.desired(self.config(), self.stem_of(kind))
            with self.subTest(kind=kind):
                self.assertEqual(want["autoCompactWindow"], window)
                commands = [h["command"] for e in want["hooks"]["PreCompact"] for h in e["hooks"]]
                self.assertEqual(len(commands), 1)
                self.assertTrue(commands[0].endswith("compact_keep/keep.py %s" % kind), commands[0])

    def test_a_factory_s_own_context_still_wins(self):
        self.write_toml('\n[agents.inspector]\ntype = "inspector"\ncontext = 300000\n')
        import fleetsettings
        self.assertEqual(fleetsettings.desired(self.config(), "inspector")["autoCompactWindow"], 300000)

    def test_apply_settings_reports_the_change(self):
        import fleetsettings
        stem = self.stem_of("planner")            # v19.3 (K1): the planner, whose window is 400,000, in the orchestrator's place
        cfg = self.config()
        old = fleetsettings.desired(cfg, stem)
        old["autoCompactWindow"] = 200000
        del old["hooks"]["PreCompact"]
        for path in (fleetsettings.settings_path(cfg, stem), fleetsettings.record_path(cfg, stem)):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as h:
                h.write(fleetsettings.text_of(old))
        st = fleetsettings.status(cfg, stem)
        self.assertEqual(st["state"], "toml")
        text = "\n".join(st["diff"])
        self.assertIn("PreCompact", text)
        self.assertIn("400000", text)


class WhatIsKept(unittest.TestCase):
    def test_each_type_s_text_on_stdout(self):
        for kind, needles in WANT.items():
            r = subprocess.run([sys.executable, KEEP, kind], capture_output=True, text=True, timeout=30)
            with self.subTest(kind=kind):
                self.assertEqual(r.returncode, 0, r.stderr)
                for needle in needles:
                    self.assertIn(needle, r.stdout)
                self.assertLess(len(r.stdout), 10000)

    def test_an_unknown_type_prints_nothing_and_never_blocks(self):
        r = subprocess.run([sys.executable, KEEP, "millwright"], capture_output=True, text=True, timeout=30)
        self.assertEqual((r.returncode, r.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
