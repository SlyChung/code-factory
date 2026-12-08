#!/usr/bin/env python3
"""v19.6 (K1): who resumes after a usage limit is the gate's decision. Claude Code continues a session by itself when
a usage limit resets (`autoContinueAtUsageLimit`, true by default from v2.1.234: code.claude.com/docs/en/settings);
every type's rendered settings set it to false, so no session resumes while the factory's gate is shut.

    python3 -m unittest discover -s bin/tests -p 'test_v19_6_settings.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v18_2_floor_pass as F  # noqa: E402
import test_v19_2_fork as K  # noqa: E402


class Resume(F.Floor):
    def settings(self, extra=""):
        self.write_config(F.INSPECTOR + K.MILLWRIGHT + extra)
        import fleetsettings
        config = self.config()
        return {stem: fleetsettings.desired(config, stem) for stem in config.agents}

    def test_no_type_resumes_by_itself_at_a_usage_limit(self):
        got = self.settings()
        self.assertEqual(sorted({self.config().agents[s]["type"] for s in got}),
                         ["inspector", "millwright", "planner", "trade", "vault"])
        for stem, data in got.items():
            self.assertIs(data.get("autoContinueAtUsageLimit"), False, stem)

    def test_with_the_pace_off_too(self):
        for stem, data in self.settings('\n[gate]\npace = false\n').items():
            self.assertIs(data.get("autoContinueAtUsageLimit"), False, stem)


class UserSettings(unittest.TestCase):
    """Claude Code reads autoContinueAtUsageLimit from user and managed settings first: a project file's false turns it
    off only when neither sets it. A bare `factory check` names either file that sets it true."""

    def setUp(self):
        import tempfile
        self.home = tempfile.mkdtemp(prefix="resume-")
        self.addCleanup(__import__("shutil").rmtree, self.home, True)

    def found(self, text, where="user"):
        import fleetcheck
        user, managed = os.path.join(self.home, "user.json"), os.path.join(self.home, "managed.json")
        if text is not None:
            with open(user if where == "user" else managed, "w") as h:
                h.write(text)
        return fleetcheck.check_resume(paths=(user, managed))

    def test_a_user_settings_true_is_named(self):
        (rule, line), = self.found('{"autoContinueAtUsageLimit": true}')
        self.assertEqual(rule, "settings.resume")
        self.assertIn("user.json", line)
        self.assertIn("autoContinueAtUsageLimit", line)

    def test_a_managed_settings_true_is_named(self):
        self.assertEqual(len(self.found('{"autoContinueAtUsageLimit": true}', where="managed")), 1)

    def test_false_absent_or_unreadable_is_not(self):
        self.assertEqual(self.found('{"autoContinueAtUsageLimit": false}'), [])
        self.assertEqual(self.found('{"theme": "dark"}'), [])
        self.assertEqual(self.found(None), [])
        self.assertEqual(self.found("{not json"), [])


if __name__ == "__main__":
    unittest.main()
