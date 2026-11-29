"""v18.6 (K4): what a stranger's mailroom listens on, and that it ships no credential.

The mailroom binds `host` from its mailroom.json, 127.0.0.1 when the file gives none, and will not start without
MAILROOM_SECRET from the environment: 24 or more URL-safe characters, with no default anywhere in the kit. The
monitor's half is monitor/tests/test_public_listen.py.

    python3 -m unittest discover -s tests -p 'test_public_listen.py'
"""
import json
import os
import unittest

import test_factory_mcp as M

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class MailroomListensOnLoopback(M.Mailroom):
    def started(self, module, secret):
        """Run main() with this secret in the environment -> the arguments it gave the server, or the SystemExit."""
        got = {}
        module.mcp.run = lambda **kw: got.update(kw)
        old = os.environ.get("MAILROOM_SECRET")
        if secret is None:
            os.environ.pop("MAILROOM_SECRET", None)
        else:
            os.environ["MAILROOM_SECRET"] = secret
        try:
            module.main()
        finally:
            if old is None:
                os.environ.pop("MAILROOM_SECRET", None)
            else:
                os.environ["MAILROOM_SECRET"] = old
        return got

    def test_the_host_is_loopback_when_the_settings_give_none(self):
        m = self.factory_project()
        self.assertEqual(m.CONFIG.host, "127.0.0.1")
        got = self.started(m, "a" * 24)
        self.assertEqual(got["host"], "127.0.0.1")

    def test_a_host_is_a_setting(self):
        m = self.load({"host": "127.0.0.2", "projects": {"toyworks": {"factory": self.toml}}})
        self.assertEqual(self.started(m, "a" * 24)["host"], "127.0.0.2")

    def test_no_secret_no_start(self):
        m = self.factory_project()
        for secret in (None, "", "short", "a" * 23, "has space " + "a" * 20, "slash/" + "a" * 20):
            with self.subTest(secret=secret), self.assertRaises(SystemExit) as stop:
                self.started(m, secret)
            self.assertIn("FACTORY_MCP_SECRET", str(stop.exception.code))     # v18.7: the new name

    def test_the_secret_is_the_path_and_nothing_else_serves(self):
        m = self.factory_project()
        secret = "s3cret-" + "b" * 20
        got = self.started(m, secret)
        self.assertEqual(got["streamable_http_path"], "/%s/mcp" % secret)

    def test_the_example_settings_carry_no_credential(self):
        with open(os.path.join(REPO, "factory_mcp", "mailroom.example.json")) as h:
            example = json.load(h)
        self.assertEqual(example["host"], "127.0.0.1")
        text = json.dumps(example).lower()
        for word in ("secret", "token", "password", "key\""):
            self.assertNotIn(word, text)


for _name in [n for n in dir(M.Mailroom) if n.startswith("test_")]:
    setattr(MailroomListensOnLoopback, _name, None)


if __name__ == "__main__":
    unittest.main()
