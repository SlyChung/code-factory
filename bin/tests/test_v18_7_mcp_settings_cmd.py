#!/usr/bin/env python3
"""The review of #40, item 1: `factory mcp settings [--from <mailroom.json>]`, the owner's. It reads the old service's
settings file and prints the `[mcp]` table to paste into factory.toml (host, port, public_hosts, file_roots, and the
keys the old table had, and (v19) the project's old name as `name`), with what is not a setting there: the secret to put
in the secret file and the timezone the old file set. It writes nothing.

    python3 -m unittest discover -s bin/tests -p 'test_v18_7_mcp_settings_cmd.py'
"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
FACTORY = os.path.join(KIT, "bin", "factory")

TOML = """[project]
name = "Toyworks"
root = "{root}"
timezone = "Europe/Paris"

[owner]
name = "Owner"
mailbox = "owner"

[layout]
vault = "vault"
correspondence = "mail"

[mailroom]
vault_exclude = ["private/*"]
"""


class McpSettings(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="mcp-settings-cmd-"))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        for d in ("vault", "mail/owner/handled", "notes"):
            os.makedirs(os.path.join(self.root, d))
        self.toml = os.path.join(self.root, "factory.toml")
        with open(self.toml, "w") as h:
            h.write(TOML.format(root=self.root))
        self.old = os.path.join(self.root, "service", "mailroom.json")
        os.makedirs(os.path.dirname(self.old))
        with open(self.old, "w") as h:
            json.dump({"host": "127.0.0.1", "port": 8765, "public_hosts": ["mail.example.invalid"],
                       "timezone": "Asia/Tokyo",
                       "projects": {"toys": {"factory": self.toml,
                                             "file_roots": {"notes": os.path.join(self.root, "notes")}}}}, h)

    def run_it(self, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
        env["FACTORY_TOML"] = self.toml
        r = subprocess.run([FACTORY, "mcp", "settings"] + list(args), capture_output=True, text=True, env=env,
                           timeout=60)
        return r.returncode, r.stdout + r.stderr

    def tree(self):
        out = {}
        for d, _, files in os.walk(self.root):
            for n in files:
                if n == "fleet-ops.log":         # the kit's run log records every command, this one included
                    continue
                p = os.path.join(d, n)
                out[p] = os.stat(p).st_mtime_ns
        return out

    def test_the_table_to_paste_and_what_is_not_a_setting(self):
        before = self.tree()
        code, out = self.run_it("--from", self.old)
        self.assertEqual(code, 0, out)
        table = out.split("[mcp]", 1)[1].split("\n\n", 1)[0]
        for line in ('host = "127.0.0.1"', "port = 8765", 'public_hosts = ["mail.example.invalid"]',
                     'vault_exclude = ["private/*"]', "notes = "):
            with self.subTest(line=line):
                self.assertIn(line, table)
        self.assertIn("FACTORY_MCP_SECRET=", out)
        self.assertIn(os.path.join("_tools", "mcp", "secret.env"), out)
        self.assertIn("Asia/Tokyo", out, "the old file's timezone, which project.timezone replaces")
        self.assertIn('name = "toys"', table, "v19 (K1): the project keeps the name its chats call it by")
        self.assertNotIn("unknown project", out)
        self.assertEqual(self.tree(), before, "it writes nothing")

    def test_no_old_file(self):
        code, out = self.run_it("--from", os.path.join(self.root, "nothing.json"))
        self.assertNotEqual(code, 0)
        self.assertIn("nothing.json", out)


if __name__ == "__main__":
    unittest.main()
