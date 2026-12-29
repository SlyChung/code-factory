"""v18.7 (K1.1, K1.2): the factory's MCP server, which the mailroom became, takes its settings from `[mcp]` in
factory.toml. The old table `[mailroom]` is still read this release, with one line saying the new name; both at once is
refused. A factory with neither runs none. The address does not change (127.0.0.1:8765, the mailroom's), so a
connector keeps it; the secret lives in a file outside git, never in factory.toml.

    python3 -m unittest discover -s tests -p 'test_factory_mcp_settings.py'
"""
import os
import shutil
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "hooks"))
import factory_config  # noqa: E402

BASE = """[project]
name = "Toyworks"
root = "{root}"

[owner]
name = "Owner"
mailbox = "owner"

[layout]
vault = "vault"
correspondence = "mail"

[launcher]
session_prefix = "toy-"
"""


class McpSettings(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="mcp-settings-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def load(self, extra=""):
        path = os.path.join(self.tmp, "factory.toml")
        with open(path, "w") as h:
            h.write(BASE.format(root=self.tmp) + extra)
        return factory_config.load(path)

    def test_no_table_runs_none(self):
        c = self.load()
        self.assertFalse(c.mcp["enabled"])
        self.assertEqual(c.renamed, [])

    def test_the_table_and_its_defaults(self):
        c = self.load("\n[mcp]\n")
        m = c.mcp
        self.assertTrue(m["enabled"], "a factory that has the table runs one")
        self.assertEqual((m["host"], m["port"]), ("127.0.0.1", 8765), "the mailroom's address: a connector keeps it")
        self.assertEqual(m["public_hosts"], [])
        self.assertFalse({"senders", "poke_skip"} & set(m), "v2.0.0 (part 5, K5): nobody signs through it")
        self.assertEqual(m["file_roots"], {})
        self.assertEqual(m["tmux_session"], "toy-mcp")
        self.assertTrue(m["secret_file"].endswith(os.path.join("mcp", "secret.env")))
        self.assertNotIn("secret", " ".join(k for k in m if k != "secret_file"))

    def test_off(self):
        self.assertFalse(self.load("\n[mcp]\nenabled = false\n").mcp["enabled"])

    def test_the_old_table_is_read_with_one_line(self):
        c = self.load('\n[mailroom]\nvault_exclude = ["private/*"]\n')
        self.assertTrue(c.mcp["enabled"])
        self.assertEqual(c.mcp["vault_exclude"], ["private/*"])
        self.assertEqual(len(c.renamed), 1)
        self.assertIn("[mailroom]", c.renamed[0])
        self.assertIn("[mcp]", c.renamed[0])

    def test_both_tables_are_refused(self):
        with self.assertRaises(factory_config.ConfigError) as got:
            self.load("\n[mcp]\n\n[mailroom]\n")
        self.assertIn("[mcp]", str(got.exception))

    def test_the_senders_are_read_by_nothing_and_said_so(self):
        # v2.0.0 (part 5, K5): the server only reads; a factory whose file still names them starts, and is told
        c = self.load('\n[mcp]\nsenders = ["owner", "claude_*"]\npoke_skip = ["owner"]\n')
        self.assertTrue(c.mcp["enabled"])
        self.assertFalse({"senders", "poke_skip"} & set(c.mcp))
        self.assertEqual([l.split(": ", 1)[1].split()[0] for l in c.renamed], ["mcp.senders", "mcp.poke_skip"])
        self.assertIn("take it out", c.renamed[0])

    def test_values_are_checked(self):
        for bad in ("port = 0", 'port = "8765"', "enabled = 1", 'host = ""', 'vault_exclude = "x"',
                    'file_roots = ["a"]', 'public_hosts = [""]'):
            with self.subTest(bad=bad):
                with self.assertRaises(factory_config.ConfigError):
                    self.load("\n[mcp]\n%s\n" % bad)


if __name__ == "__main__":
    unittest.main()
