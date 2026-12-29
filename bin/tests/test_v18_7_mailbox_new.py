#!/usr/bin/env python3
"""v18.7 (K2): `factory mailbox new <name> [--apply]`, the owner's: the mailbox and its handled/, the name allowed to
sign ([mcp] senders, and poke_skip when that is written out, since a chat is never poked), and what the owner tells a
new chat. A dry run unless --apply. A name already taken, or an agent's, is refused. It is never an MCP tool.

    python3 -m unittest discover -s bin/tests -p 'test_v18_7_mailbox_new.py'
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
FACTORY = os.path.join(KIT, "bin", "factory")
sys.path.insert(0, os.path.join(KIT, "hooks"))
import factory_config  # noqa: E402

TOML = """[project]
name = "Toyworks"
root = "{root}"

[owner]
name = "Owner"
mailbox = "owner"

[layout]
vault = "vault"
correspondence = "mail"

[mcp]
port = 8899

[agents.keeper]
type = "vault"
dir = "vault"

[agents.builders]
type = "trade"
dir = "builders"
"""


class MailboxNew(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="mailbox-new-"))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        for d in ("vault", "builders", "mail/owner/handled", "mail/keeper/handled", "mail/builders/handled"):
            os.makedirs(os.path.join(self.root, d))
        self.toml = os.path.join(self.root, "factory.toml")
        self.write(TOML.format(root=self.root))

    def write(self, text):
        with open(self.toml, "w") as h:
            h.write(text)

    def text(self):
        with open(self.toml) as h:
            return h.read()

    def factory(self, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
        env["FACTORY_TOML"] = self.toml
        r = subprocess.run([FACTORY, "mailbox"] + list(args), capture_output=True, text=True, env=env, timeout=60)
        return r.returncode, r.stdout + r.stderr

    def box(self, name):
        return os.path.join(self.root, "mail", name)

    def test_a_dry_run_says_what_it_would_do_and_changes_nothing(self):
        before = self.text()
        code, out = self.factory("new", "designer")
        self.assertEqual(code, 0, out)
        self.assertIn("dry run", out)
        self.assertIn("designer", out)
        self.assertFalse(os.path.exists(self.box("designer")))
        self.assertEqual(self.text(), before)

    def test_apply_makes_the_mailbox_and_allows_the_name(self):
        code, out = self.factory("new", "designer", "--apply")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isdir(os.path.join(self.box("designer"), "handled")))
        self.assertEqual(factory_config.load(self.toml).mcp["senders"], ["owner", "claude_*", "designer"])
        self.assertIn("Tell the new chat", out)
        self.assertIn("Sign every letter as designer", out)

    def test_a_written_poke_skip_gets_the_name_too(self):
        self.write(self.text().replace("[mcp]\n", '[mcp]\npoke_skip = ["owner", "claude_*"]\n'))
        self.factory("new", "designer", "--apply")
        self.assertIn("designer", factory_config.load(self.toml).mcp["poke_skip"])

    def test_a_name_a_pattern_already_allows_leaves_factory_toml_alone(self):
        before = self.text()
        code, out = self.factory("new", "claude_review", "--apply")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isdir(self.box("claude_review")))
        self.assertEqual(self.text(), before)
        self.assertIn("may sign already", out)

    def test_refusals(self):
        # v19.3 (K1): the core agent the kit implies is the planner, where it was the orchestrator
        for name, why in (("keeper", "agent"), ("builders", "agent"), ("owner", "taken"), ("planner", "agent"),
                          ("Bad-Name", "name"), ("runs", "run-request queue"), ("q1", "reads as a number")):
            with self.subTest(name=name):
                before = self.text()
                code, out = self.factory("new", name, "--apply")
                self.assertNotEqual(code, 0, out)
                self.assertIn(why, out)
                self.assertEqual(self.text(), before)

    def test_a_factory_that_runs_no_server_is_told(self):
        self.write(self.text().replace("[mcp]\nport = 8899\n", ""))
        code, out = self.factory("new", "designer", "--apply")
        self.assertNotEqual(code, 0, out)
        self.assertIn("[mcp]", out)
        self.assertFalse(os.path.exists(self.box("designer")))

    def test_never_a_tool(self):
        with open(os.path.join(KIT, "factory_mcp", "server.py")) as h:
            self.assertNotIn("def mailbox_new", h.read())


if __name__ == "__main__":
    unittest.main()
