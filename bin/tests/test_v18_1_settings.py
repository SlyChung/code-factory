#!/usr/bin/env python3
"""v18.1 (K3): an install's settings are the kit's to write.

`factory apply kit <release>` brings every agent's settings in line itself, as `factory apply settings` does, before it
works out what the window holds: the plan shows the settings diffs first, then the window's lines, and nothing is
written before the owner says yes. A file edited by hand is shown with its edit and not overwritten; the plan names
each check that will fail because of it, and `--yes` is not an answer to that. An edit toward what factory.toml gives
is not a hand edit.

    python3 -m unittest discover -s bin/tests -p 'test_v18_1_settings.py'
"""
import json
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetkit_catchup_v18_1 as R  # noqa: E402


class InstallWritesSettings(R.FirstFactory):
    """The first factory's toy, the half-written settings (R.HALF's, v19.3: the inspector's) put back to v17's for a
    clean start."""

    def state(self, stem):
        code = ("import json, sys; sys.path[:0] = [%r, %r]\nimport factory_config, fleetsettings\n"
                "print(fleetsettings.status(factory_config.load(%r), %r)['state'])"
                % (os.path.join(self.kit, "bin"), os.path.join(self.kit, "hooks"), self.toml, stem))
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=dict(os.environ, FACTORY_TOML=self.toml))
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def test_on_the_old_default_the_install_writes_every_settings_file_and_the_window_lists_none(self):
        self.v17_files()
        code, out = self.kit_cmd("v2.18.0", "--yes")
        self.assertEqual(code, 0, out)
        for stem in R.V18.LIVE:       # v19.3 (K1): the retired orchestrator's settings are not the kit's to write
            self.assertEqual(self.settings(stem), self.desired(stem), stem)
        self.assertEqual([p for p in self.window_paths() if p.endswith("settings.json")], [])
        self.assertLess(out.index("settings %s:" % R.HALF), out.index("update window for"), "the settings diffs first")

    def test_nothing_is_written_before_yes(self):
        self.v17_files()
        before = self.settings(R.HALF)
        code, out = self.kit_cmd("v2.18.0", stdin="n\n")
        self.assertNotEqual(code, 0, out)
        self.assertEqual(self.settings(R.HALF), before)

    def test_a_line_factory_toml_does_not_explain_is_kept_the_failing_checks_named_and_yes_alone_does_not_install(self):
        self.v17_files()
        path = self.P(R.HALF + "/.claude/settings.json")
        data = self.settings(R.HALF)
        data["permissions"]["allow"] = ["Bash(make lint)"]           # nothing in factory.toml explains it
        with open(path, "w") as h:
            json.dump(data, h, indent=2)
        code, out = self.kit_cmd("v2.18.0", "--yes")
        self.assertNotEqual(code, 0, "--yes is not an answer to a hand edit")
        self.assertEqual(self.settings(R.HALF), data, "not overwritten")
        self.assertIn("Bash(make lint)", out, "the edit shown")
        self.assertRegex(out, R.HALF + r": its settings were edited by hand")
        self.assertRegex(out, r"will fail because of it:[^\n]*\n(?:.*\n)*?.*compaction window, 200000")
        self.assertEqual(self.release(), "v2.17.0", "nothing installed")

    def test_half_of_the_release_s_changes_and_nothing_else_is_toml_and_apply_settings_writes_the_rest(self):
        self.assertEqual(self.state(R.HALF), "toml", "the hooks added toward factory.toml are no hand edit")
        r = self.apply_settings()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.settings(R.HALF), self.desired(R.HALF))

    def test_half_of_them_and_one_unexplained_key_is_hand(self):
        path = self.P(R.HALF + "/.claude/settings.json")
        data = self.settings(R.HALF)
        data["includeCoAuthoredBy"] = False
        with open(path, "w") as h:
            json.dump(data, h, indent=2)
        self.assertEqual(self.state(R.HALF), "hand")


for name in [n for n in dir(R.FirstFactory) if n.startswith("test_") and n not in InstallWritesSettings.__dict__]:
    setattr(InstallWritesSettings, name, None)            # the inherited tests run once, in their own files

if __name__ == "__main__":
    unittest.main()
