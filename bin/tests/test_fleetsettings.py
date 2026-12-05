#!/usr/bin/env python3
"""Tests for v14's settings that follow factory.toml (K5, bin/fleetsettings.py).

`factory init` writes each agent's .claude/settings.json once, and before v14 a later change to factory.toml never
reached it. Now the kit keeps a record of what it last wrote (<tools_dir>/fleet/settings/<stem>.json): `factory verify`
reports every agent whose settings differ from what factory.toml gives today, as a diff, and `factory apply settings`
brings them into line, showing the diff and asking first. A hand edit the toml doesn't explain is reported, never
overwritten. Every case builds a throwaway factory with the kit's own `factory init`.

    python3 -m unittest discover -s bin/tests -p 'test_fleetsettings.py'
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
sys.path[:0] = [BIN, os.path.join(os.path.dirname(BIN), "hooks")]

CONFIG = """[project]
name = "Toyworks"
root = "{root}"

[owner]
name = "Owner"
mailbox = "owner"

[layout]
vault = "vault"
correspondence = "mail"

[agents.builders]
type = "trade"
dir = "builders"
allow = ["Bash(make test)", "Bash(make lint)"]
"""


class Settings(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="fleet-settings-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = os.path.join(self.tmp, "toyworks")
        os.makedirs(os.path.join(self.root, "builders"))
        self.toml = os.path.join(self.root, "factory.toml")
        with open(self.toml, "w") as h:
            h.write(CONFIG.format(root=self.root))
        code, out = self.factory("init", "--yes")
        self.assertEqual(code, 0, out)
        self.settings = os.path.join(self.root, "builders", ".claude", "settings.json")

    def env(self):
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "FACTORY_TOML")}
        env.update(FACTORY_TOML=self.toml, HOME=self.tmp)
        return env

    def factory(self, *args, answers=None):
        r = subprocess.run([os.path.join(BIN, "factory")] + list(args), capture_output=True, text=True, env=self.env(),
                           cwd=self.root, input=answers, timeout=60, stdin=None if answers is not None else subprocess.DEVNULL)
        return r.returncode, r.stdout + r.stderr

    def config(self):
        import factory_config
        return factory_config.load(self.toml)

    def report(self):
        import fleetsettings
        out = io.StringIO()
        with redirect_stdout(out):
            states = fleetsettings.report(self.config())
        return states, out.getvalue()

    def allow(self):
        with open(self.settings) as h:
            return json.load(h)["permissions"]["allow"]

    def edit_toml(self, old, new):
        with open(self.toml) as h:
            text = h.read()
        self.assertEqual(text.count(old), 1)
        with open(self.toml, "w") as h:
            h.write(text.replace(old, new))

    def test_init_records_what_it_wrote_and_everything_is_in_line(self):
        self.assertTrue(os.path.isfile(os.path.join(self.root, "_tools", "fleet", "settings", "builders.json")))
        states, out = self.report()
        self.assertEqual({s["stem"]: s["state"] for s in states}["builders"], "in line")
        self.assertNotIn("WARN", out)

    def test_a_removed_allow_rule_leaves_the_settings_on_apply(self):
        self.edit_toml('allow = ["Bash(make test)", "Bash(make lint)"]', 'allow = ["Bash(make test)"]')
        states, out = self.report()
        self.assertEqual({s["stem"]: s["state"] for s in states}["builders"], "toml")
        self.assertIn("WARN settings builders", out)
        self.assertIn('-      "Bash(make lint)"', out)
        code, out = self.factory("apply", "settings", answers="n\n")
        self.assertIn("Bash(make lint)", self.allow(), "a no changes nothing")
        code, out = self.factory("apply", "settings", "--yes")
        self.assertEqual(code, 0, out)
        self.assertIn('-      "Bash(make lint)"', out, "the diff is shown first")
        self.assertNotIn("Bash(make lint)", self.allow())
        self.assertIn("Bash(make test)", self.allow())
        self.assertEqual({s["stem"]: s["state"] for s in self.report()[0]}["builders"], "in line")

    def test_a_hand_edit_the_toml_does_not_explain_is_reported_not_overwritten(self):
        with open(self.settings) as h:
            data = json.load(h)
        data["permissions"]["allow"].append("Bash(make deploy)")
        with open(self.settings, "w") as h:
            json.dump(data, h, indent=2)
        self.edit_toml('allow = ["Bash(make test)", "Bash(make lint)"]', 'allow = ["Bash(make test)"]')
        states, out = self.report()
        self.assertEqual({s["stem"]: s["state"] for s in states}["builders"], "hand")
        self.assertIn('+      "Bash(make deploy)"', out)
        code, out = self.factory("apply", "settings", "--yes")
        self.assertEqual(code, 0, out)
        self.assertIn("not overwritten", out)
        self.assertEqual(self.allow(), ["Bash(git commit *)", "Agent(test-maker)", "Agent(implementation)", "Agent(review)",
                                        "Agent(triage)", "Agent(scout)",
                                        "Agent(housekeeper)", "Agent(log-reader)",      # v19.4 (K5): the trade's two
                                        "Bash(make test)", "Bash(make lint)", "Bash(make deploy)"])

    def test_settings_already_in_line_by_hand_are_recorded_as_they_stand(self):
        # an upgrade's update window wrote what the toml now gives: nothing to apply, and the record catches up
        self.edit_toml('allow = ["Bash(make test)", "Bash(make lint)"]', 'allow = ["Bash(make test)"]')
        with open(self.settings) as h:
            data = json.load(h)
        data["permissions"]["allow"].remove("Bash(make lint)")
        with open(self.settings, "w") as h:
            h.write(json.dumps(data, indent=2) + "\n")
        self.assertEqual({s["stem"]: s["state"] for s in self.report()[0]}["builders"], "in line")
        code, out = self.factory("apply", "settings", "--yes")
        self.assertEqual(code, 0, out)
        with open(os.path.join(self.root, "_tools", "fleet", "settings", "builders.json")) as h:
            self.assertNotIn("Bash(make lint)", h.read())

    def test_a_factory_made_before_v14_has_no_record_and_is_asked_each_time(self):
        os.remove(os.path.join(self.root, "_tools", "fleet", "settings", "builders.json"))
        self.edit_toml('allow = ["Bash(make test)", "Bash(make lint)"]', 'allow = ["Bash(make test)"]')
        states, out = self.report()
        self.assertEqual({s["stem"]: s["state"] for s in states}["builders"], "no record")
        self.assertIn("may be a hand edit", out)
        code, out = self.factory("apply", "settings", "--yes")
        self.assertIn("Bash(make lint)", self.allow(), "--yes is not an answer for a file with no record")
        self.assertIn("no record", out)
        code, out = self.factory("apply", "settings", answers="y\n")
        self.assertEqual(code, 0, out)
        self.assertNotIn("Bash(make lint)", self.allow())
        self.assertEqual({s["stem"]: s["state"] for s in self.report()[0]}["builders"], "in line")

    def test_refused_inside_an_agent_session_and_the_usage(self):
        env = self.env()
        env["CLAUDECODE"] = "1"
        r = subprocess.run([os.path.join(BIN, "factory"), "apply", "settings"], capture_output=True, text=True, env=env,
                           cwd=self.root, stdin=subprocess.DEVNULL, timeout=60)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertEqual(self.factory("apply", "settings", "--now")[0], 2)


if __name__ == "__main__":
    unittest.main()
