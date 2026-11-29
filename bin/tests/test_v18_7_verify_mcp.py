#!/usr/bin/env python3
"""v18.7 (K1.3): `factory verify` treats the factory's MCP server as it treats the monitor's parts: a factory that runs
one fails while it is down, and the line names the owner and the fix; a factory that runs none is not asked for one.

    python3 -m unittest discover -s bin/tests -p 'test_v18_7_verify_mcp.py'
"""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(KIT, "bin"), os.path.join(KIT, "hooks")]
import factory_config  # noqa: E402
import fleetkit  # noqa: E402

TOML = """[project]
name = "Toyworks"
root = "{root}"

[owner]
name = "Owner"

[layout]
vault = "vault"
correspondence = "mail"

[launcher]
session_prefix = "toy-"
"""


class VerifyLine(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="verify-mcp-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def config(self, extra=""):
        path = os.path.join(self.tmp, "factory.toml")
        with open(path, "w") as h:
            h.write(TOML.format(root=self.tmp) + extra)
        return factory_config.load(path)

    def test_down_fails_naming_the_owner_and_the_fix(self):
        ok, line = fleetkit.mcp_line(self.config("\n[mcp]\n"), sessions=set())
        self.assertFalse(ok)
        self.assertTrue(line.startswith("FAIL"), line)
        self.assertIn("toy-mcp", line)
        self.assertIn("127.0.0.1:8765", line)
        self.assertIn("-> the owner: factory up", line)

    def test_up_is_ok(self):
        ok, line = fleetkit.mcp_line(self.config("\n[mcp]\n"), sessions={"toy-mcp", "toy-watch"})
        self.assertTrue(ok)
        self.assertTrue(line.startswith("ok"), line)

    def test_a_factory_that_runs_none_is_not_asked(self):
        self.assertIsNone(fleetkit.mcp_line(self.config(), sessions=set()))
        self.assertIsNone(fleetkit.mcp_line(self.config("\n[mcp]\nenabled = false\n"), sessions=set()))

    def test_verify_calls_it(self):
        with open(os.path.join(KIT, "bin", "fleetkit.py")) as h:
            self.assertIn("mcp_line(config", h.read().split("def verify", 1)[1].split("\ndef ", 1)[0])


if __name__ == "__main__":
    unittest.main()
