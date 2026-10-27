"""Tests for mailroom/mailroom.py: its settings (a factory.toml project, the explicit form) and one letter's round trip.

The `mcp` package is replaced by a stand-in before the module loads, so these need only the standard library. Each
test loads a fresh copy of the module against a throwaway mailroom.json and factory tree; `tmux_bin` is a fake that
reports no session, so every poke is owed and nothing reaches a real terminal.
"""
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import types
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAILROOM = os.path.join(REPO, "mailroom", "mailroom.py")


def stub_mcp():
    """Stand-ins for the three mcp imports: a server whose tool() decorator returns the function unchanged."""
    if "mcp.server.mcpserver" in sys.modules and getattr(sys.modules["mcp"], "IS_STUB", False):
        return
    mcp = types.ModuleType("mcp")
    mcp.IS_STUB = True
    server = types.ModuleType("mcp.server")
    mcpserver = types.ModuleType("mcp.server.mcpserver")
    exceptions = types.ModuleType("mcp.server.mcpserver.exceptions")
    security = types.ModuleType("mcp.server.transport_security")

    class MCPServer:
        def __init__(self, *args, **kwargs):
            pass

        def tool(self):
            return lambda f: f

    class ToolError(Exception):
        pass

    class TransportSecuritySettings:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    mcpserver.MCPServer = MCPServer
    exceptions.ToolError = ToolError
    security.TransportSecuritySettings = TransportSecuritySettings
    sys.modules.update({"mcp": mcp, "mcp.server": server, "mcp.server.mcpserver": mcpserver,
                        "mcp.server.mcpserver.exceptions": exceptions, "mcp.server.transport_security": security})


FACTORY = """[project]
name = "Toyworks"
root = "{root}"
timezone = "Europe/Paris"

[owner]
name = "Owner"
mailbox = "owner"

[layout]
vault = "vault"
correspondence = "correspondence"

[mailroom]
vault_exclude = ["private/*"]

[agents.keeper]
type = "vault"
dir = "vault"

[agents.builders]
type = "trade"
dir = "builders"

[agents.quiet]
type = "specialist"
dir = "quiet"
poke = false
"""


class Mailroom(unittest.TestCase):
    def setUp(self):
        stub_mcp()
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="mailroom-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = os.path.join(self.tmp, "toyworks")
        for box in ("owner", "keeper", "builders", "quiet", "claude_design"):
            os.makedirs(os.path.join(self.root, "correspondence", box, "handled"))
        os.makedirs(os.path.join(self.root, "vault", "private"))
        self.toml = os.path.join(self.root, "factory.toml")
        with open(self.toml, "w") as h:
            h.write(FACTORY.format(root=self.root))
        self.tmux = os.path.join(self.tmp, "tmux")
        with open(self.tmux, "w") as h:
            h.write("#!/bin/sh\necho \"$*\" >> \"%s/tmux.log\"\nexit 1\n" % self.tmp)
        os.chmod(self.tmux, 0o755)

    def load(self, settings):
        path = os.path.join(self.tmp, "mailroom.json")
        with open(path, "w") as h:
            json.dump(dict({"tmux_bin": self.tmux}, **settings), h)
        old = os.environ.get("MAILROOM_CONFIG")
        os.environ["MAILROOM_CONFIG"] = path
        try:
            spec = importlib.util.spec_from_file_location("mailroom_under_test", MAILROOM)
            module = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = module  # dataclasses look their module up while it loads
            spec.loader.exec_module(module)
        finally:
            if old is None:
                os.environ.pop("MAILROOM_CONFIG", None)
            else:
                os.environ["MAILROOM_CONFIG"] = old
        return module

    def factory_project(self):
        return self.load({"projects": {"toyworks": {"factory": self.toml}}})


class SettingsTests(Mailroom):
    def test_a_factory_project_reads_factory_toml(self):
        m = self.factory_project()
        p = m.CONFIG.projects["toyworks"]
        self.assertEqual(str(p.root), os.path.join(self.root, "correspondence"))
        self.assertEqual(str(p.vault), os.path.join(self.root, "vault"))
        self.assertEqual(p.senders, ["owner", "claude_*"])
        self.assertEqual(p.no_poke, ["owner", "claude_*", "quiet"])
        self.assertEqual(p.vault_exclude, ["private/*"])
        self.assertEqual(p.poke_map, {s: "toyworks-" + s for s in ("keeper", "orchestrator", "inspector", "builders", "quiet")})
        self.assertEqual(m.CONFIG.timezone, "Europe/Paris")
        self.assertTrue(p.may_act_as("claude_design") and p.may_act_as("owner"))
        self.assertFalse(p.may_act_as("builders"))

    def test_mailroom_settings_override_the_defaults(self):
        with open(self.toml) as h:
            text = h.read()
        text = text.replace('[mailroom]\n', '[mailroom]\nsenders = ["owner"]\npoke_skip = ["owner", "keeper"]\n')
        with open(self.toml, "w") as h:
            h.write(text)
        p = self.factory_project().CONFIG.projects["toyworks"]
        self.assertEqual(p.senders, ["owner"])
        self.assertEqual(p.no_poke, ["owner", "keeper", "quiet"])

    def test_the_server_file_keeps_its_own_timezone_host_and_port(self):
        m = self.load({"host": "0.0.0.0", "port": 9999, "timezone": "Asia/Tokyo",
                       "projects": {"toyworks": {"factory": self.toml}}})
        self.assertEqual((m.CONFIG.host, m.CONFIG.port, m.CONFIG.timezone), ("0.0.0.0", 9999, "Asia/Tokyo"))

    def test_the_explicit_form_still_works_and_skips_its_senders_by_default(self):
        m = self.load({"projects": {"legacy": {"root": os.path.join(self.root, "correspondence"), "senders": ["owner", "claude_*"]}}})
        p = m.CONFIG.projects["legacy"]
        self.assertEqual(p.no_poke, ["owner", "claude_*"])
        self.assertIsNone(p.vault)
        self.assertEqual(m.CONFIG.timezone, "UTC")

    def test_refusals(self):
        corr = os.path.join(self.root, "correspondence")
        for settings, why in (
                ({"projects": {"legacy": {"root": corr}}}, "no senders"),
                ({"projects": {"toyworks": {"factory": self.toml, "senders": ["x"]}}}, "from factory.toml only"),
                ({"projects": {"toyworks": {"factory": os.path.join(self.tmp, "missing.toml")}}}, "project toyworks"),
                ({"projects": {"Bad-Name": {"factory": self.toml}}}, "bad project name")):
            with self.assertRaises(SystemExit) as caught:
                self.load(settings)
            self.assertIn(why, str(caught.exception), settings)


class LetterTests(Mailroom):
    def test_send_then_file_as_handled(self):
        m = self.factory_project()
        sent = m.send_letter("toyworks", "claude_design", "builders", "Try the new reader", "a reply",
                             "Does the reader handle empty input?")
        self.assertEqual(len(sent["filed"]), 1)
        self.assertTrue(sent["filed"][0]["poke"].startswith("POKE OWED"))
        path = os.path.join(self.root, "correspondence", sent["filed"][0]["file"])
        with open(path) as h:
            text = h.read()
        self.assertIn("**From:** claude_design", text)
        self.assertIn("**Asking for:** a reply", text)
        self.assertEqual(len(m.list_mail("toyworks", "builders")["outstanding"]), 1)
        to_owner = m.send_letter("toyworks", "claude_design", "owner", "Ready", "awareness, no action", "Done.")
        name = to_owner["name"]
        self.assertEqual([i["name"] for i in m.list_mail("toyworks", "owner")["outstanding"]], [name])
        m.handled("toyworks", "owner", name)
        listed = m.list_mail("toyworks", "owner", include_handled=True)
        self.assertEqual((listed["outstanding"], [i["name"] for i in listed["handled"]]), ([], [name]))
        with self.assertRaises(Exception):
            m.handled("toyworks", "builders", os.path.basename(path))  # not a mailbox this connector acts as
        with self.assertRaises(Exception):
            m.send_letter("toyworks", "builders", "owner", "x", "a reply", "y")  # not a sender
        with self.assertRaises(Exception):
            m.send_letter("toyworks", "claude_design", "builders", "x", "a work package", "y")

    def test_no_poke_for_an_agent_with_poke_false(self):
        m = self.factory_project()
        sent = m.send_letter("toyworks", "owner", "quiet", "Hello", "awareness, no action", "x")
        self.assertIn("not poked", sent["filed"][0]["poke"])
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "tmux.log")))

    def test_vault_exclude_hides_pages(self):
        m = self.factory_project()
        with open(os.path.join(self.root, "vault", "private", "secret.md"), "w") as h:
            h.write("hidden\n")
        with open(os.path.join(self.root, "vault", "open.md"), "w") as h:
            h.write("shown\n")
        listing = json.dumps(m.vault_list("toyworks"))
        self.assertIn("open.md", listing)
        self.assertNotIn("secret.md", listing)


if __name__ == "__main__":
    unittest.main()
