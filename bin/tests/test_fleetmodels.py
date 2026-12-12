#!/usr/bin/env python3
"""Tests for v15's model choices (K6, bin/fleetmodels.py): a setting per subagent, and trials.

`agents.<stem>.subagent_models` sets a trade's subagent's model: `factory apply settings` writes the definition with that
one line changed, and `factory verify` checks it against the release's file with that line applied; unset, nothing
changes. `factory trial <agent>[.<subagent>] <model> <days>` switches one model for a fixed time, asking first; the next
`factory up`, `restart` or `status` after its end reverts it; `factory trial end ... keep|revert` ends one early. One
trial per agent; factory.toml is never written.

    python3 -m unittest discover -s bin/tests -p 'test_fleetmodels.py'
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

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
{extra}"""

DAY = 86400
NOW = 1793000000


class Models(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="fleet-models-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = os.path.join(self.tmp, "toyworks")
        os.makedirs(os.path.join(self.root, "builders"))
        self.toml = os.path.join(self.root, "factory.toml")
        self.write_toml()
        code, out = self.factory("init", "--yes")
        self.assertEqual(code, 0, out)
        self.restarts = os.path.join(self.tmp, "restarts.log")
        fake = os.path.join(self.tmp, "fake-restart")
        with open(fake, "w") as h:
            h.write("#!/bin/sh\necho \"$@\" >> %s\n" % self.restarts)
        os.chmod(fake, 0o755)
        self.fake_restart = fake
        self.toml_hash = self.hash()

    def write_toml(self, extra=""):
        with open(self.toml, "w") as h:
            h.write(CONFIG.format(root=self.root, extra=extra))

    def hash(self):
        with open(self.toml, "rb") as h:
            return hashlib.sha256(h.read()).hexdigest()

    def env(self, now=NOW):
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "FACTORY_TOML")}
        env.update(FACTORY_TOML=self.toml, HOME=self.tmp, FACTORY_TEST_NOW=str(now),
                   FACTORY_TEST_RESTART=getattr(self, "fake_restart", ""))
        return env

    def factory(self, *args, answers=None, now=NOW):
        r = subprocess.run([os.path.join(BIN, "factory")] + list(args), capture_output=True, text=True, env=self.env(now),
                           cwd=self.root, input=answers, timeout=60, stdin=None if answers is not None else subprocess.DEVNULL)
        return r.returncode, r.stdout + r.stderr

    def P(self, *parts):
        return os.path.join(self.root, *parts)

    def definition(self, name):
        with open(self.P("builders", ".claude", "agents", name + ".md")) as h:
            return h.read()

    def model_line(self, name):
        return next(l for l in self.definition(name).splitlines() if l.startswith("model:"))

    def settings_model(self):
        with open(self.P("builders", ".claude", "settings.json")) as h:
            return json.load(h)["model"]

    def config(self):
        import factory_config
        return factory_config.load(self.toml)

    def restarted(self):
        try:
            with open(self.restarts) as h:
                return h.read().split()
        except FileNotFoundError:
            return []

    # ------------------------------------------------------------------ subagent_models
    def test_unset_changes_nothing(self):
        import fleetsettings
        self.assertEqual(self.model_line("review"), "model: inherit")
        self.assertEqual(self.model_line("triage"), "model: haiku")
        states = fleetsettings.report(self.config())
        self.assertTrue(all(s["state"] == "in line" for s in states), states)

    def test_a_subagent_s_model_is_written_and_verified_with_that_line(self):
        import fleetkit
        import fleetsettings
        self.write_toml('subagent_models = { review = "haiku" }\n')
        self.toml_hash = self.hash()
        states = {s["path"]: s for s in fleetsettings.report(self.config())}
        review = states[self.P("builders", ".claude", "agents", "review.md")]
        self.assertEqual(review["state"], "toml")
        self.assertIn("+model: haiku", "\n".join(review["diff"]))
        code, out = self.factory("apply", "settings", "--yes")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.model_line("review"), "model: haiku")
        self.assertEqual(self.model_line("test-maker"), "model: inherit", "only the one line, of the one subagent")
        self.assertTrue(all(s["state"] == "in line" for s in fleetsettings.report(self.config())))
        # verify reads the release's file with that line applied: the installed definition is what it wants
        kit_file = os.path.join(os.path.dirname(BIN), "agents", "trade", "review.md")
        with open(kit_file, "rb") as h:
            want = fleetkit.wanted_bytes(self.config(), self.P("builders", ".claude", "agents", "review.md"), h.read())
        with open(self.P("builders", ".claude", "agents", "review.md"), "rb") as h:
            self.assertEqual(h.read(), want)
        self.assertEqual(self.hash(), self.toml_hash, "factory.toml never written")

    def test_a_bad_subagent_models_table_is_refused(self):
        import factory_config
        for bad in ('subagent_models = { reviewer = "haiku" }', 'subagent_models = { review = "gpt" }',
                    'subagent_models = "haiku"'):
            with self.subTest(bad=bad):
                self.write_toml(bad + "\n")
                with self.assertRaises(factory_config.ConfigError):
                    factory_config.load(self.toml)

    # ------------------------------------------------------------------ trials
    def test_a_trial_asks_first_switches_records_and_restarts(self):
        code, out = self.factory("trial", "builders", "haiku", "3", answers="n\n")
        self.assertEqual(self.settings_model(), "sonnet", "a no changes nothing")
        self.assertIn('"model": "haiku"', out, "what changes is shown first")
        code, out = self.factory("trial", "builders", "haiku", "3", answers="y\ny\n")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.settings_model(), "haiku")
        with open(self.P("_tools", "fleet", "trials.json")) as h:
            t = json.load(h)["trials"]
        self.assertEqual([(x["agent"], x["sub"], x["before"], x["during"], x["start"], x["end"]) for x in t],
                         [("builders", None, "sonnet", "haiku", NOW, NOW + 3 * DAY)])
        self.assertEqual(self.restarted(), ["builders"])
        self.assertEqual(self.hash(), self.toml_hash, "factory.toml never written")

    def test_verify_expects_the_trial_s_model_and_says_a_trial_is_on(self):
        import fleetsettings
        import io
        from contextlib import redirect_stdout
        self.factory("trial", "builders", "haiku", "3", answers="y\nn\n")
        os.environ["FACTORY_TEST_NOW"] = str(NOW + DAY)
        self.addCleanup(os.environ.pop, "FACTORY_TEST_NOW", None)
        out = io.StringIO()
        with redirect_stdout(out):
            states = fleetsettings.report(self.config())
        self.assertTrue(all(s["state"] == "in line" for s in states), states)
        self.assertIn("a trial is on: builders runs haiku (its own model sonnet), 2 days left", out.getvalue())
        code, out = self.factory("status", now=NOW + DAY)
        self.assertIn("trial: builders runs haiku, 2 days left", out)

    def test_one_trial_per_agent(self):
        self.factory("trial", "builders", "haiku", "3", answers="y\nn\n")
        code, out = self.factory("trial", "builders.review", "haiku", "3", answers="y\nn\n")
        self.assertEqual(code, 2, out)
        self.assertIn("already has a trial", out)

    def test_a_subagent_s_trial_writes_its_definition(self):
        code, out = self.factory("trial", "builders.review", "haiku", "2", answers="y\nn\n")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.model_line("review"), "model: haiku")
        self.assertEqual(self.settings_model(), "sonnet")

    def test_end_keep_names_the_line_and_never_edits_factory_toml(self):
        self.factory("trial", "builders.review", "haiku", "2", answers="y\nn\n")
        code, out = self.factory("trial", "end", "builders.review", "keep")
        self.assertEqual(code, 0, out)
        self.assertIn('[agents.builders] subagent_models = { review = "haiku" }', out)
        self.assertEqual(self.model_line("review"), "model: haiku", "kept as it runs")
        with open(self.P("_tools", "fleet", "trials.json")) as h:
            self.assertEqual(json.load(h)["trials"], [])
        self.assertEqual(self.hash(), self.toml_hash)

    def test_end_revert_puts_its_own_model_back(self):
        self.factory("trial", "builders", "haiku", "3", answers="y\nn\n")
        code, out = self.factory("trial", "end", "builders", "revert", answers="y\n")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.settings_model(), "sonnet")
        self.assertEqual(self.restarted(), ["builders"])

    def test_status_after_the_end_reverts_and_says_a_restart_finishes_it(self):
        self.factory("trial", "builders", "haiku", "3", answers="y\nn\n")
        code, out = self.factory("status", now=NOW + 4 * DAY)
        self.assertIn("trial over: builders back on sonnet; restart builders to finish", out)
        self.assertEqual(self.settings_model(), "sonnet")
        self.assertEqual(self.restarted(), [], "status restarts nothing")

    def test_up_or_restart_after_the_end_restarts_the_agent_on_its_own_model(self):
        for cmd in ("up", "restart"):
            with self.subTest(cmd=cmd):
                self.factory("trial", "builders", "haiku", "3", answers="y\nn\n")
                if os.path.exists(self.restarts):
                    os.remove(self.restarts)
                self.factory(cmd, "--help", now=NOW + 4 * DAY)
                self.assertEqual(self.settings_model(), "sonnet")
                self.assertEqual(self.restarted(), ["builders"])

    def test_up_while_halted_writes_the_model_back_and_restarts_nothing(self):
        """V20, the first review of #48 (H-4): `factory up` while halted types nothing into a session, so an expired
        trial's model is written back and a restart finishes it; no Escape, no /exit, no restart."""
        import halt
        self.factory("trial", "builders", "haiku", "3", answers="y\nn\n")
        record = halt.path(self.config())
        os.makedirs(os.path.dirname(record), exist_ok=True)
        with open(record, "w") as h:
            json.dump({"since": "2026-10-26T08:00:00Z", "why": None, "now": False}, h)
        code, out = self.factory("up", "--help", now=NOW + 4 * DAY)
        self.assertEqual(self.settings_model(), "sonnet", "the model written back")
        self.assertEqual(self.restarted(), [], "nothing restarted while halted")
        self.assertIn("trial over: builders back on sonnet; restart builders to finish", out)
        self.assertIn("halted", out)

    def test_the_usage(self):
        for args in (("trial",), ("trial", "builders", "haiku"), ("trial", "builders", "gpt", "3"),
                     ("trial", "nobody", "haiku", "3"), ("trial", "builders.reviewer", "haiku", "3"),
                     ("trial", "builders", "haiku", "0"), ("trial", "end", "builders", "maybe")):
            with self.subTest(args=args):
                code, out = self.factory(*args)
                self.assertEqual(code, 2, out)
                self.assertIn("factory trial", out)
                self.assertNotIn("unknown command", out)


if __name__ == "__main__":
    unittest.main()
