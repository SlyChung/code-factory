#!/usr/bin/env python3
"""v21.1 (K1, K3): `factory monitor front-door` makes the front door's secret: a long random value in
monitor.front_door_secret_file (<tools_dir>/monitor/front-door.key), mode 0600 in a folder of 0700, written whole and
renamed, printed once for the owner to give his front door. Run again, it makes a new one; the old stops working at
the monitor's next request. It refuses a caller with Claude Code among its parents, writing nothing. `factory status`
says whether the front door is on (bin/monitorwatch.py status).

    python3 -m unittest discover -s bin/tests -p 'test_v21_1_front_door_cmd.py'
"""
import contextlib
import io
import os
import re
import shutil
import stat
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
KIT = os.path.dirname(BIN)
sys.path[:0] = [BIN, os.path.join(KIT, "hooks"), os.path.join(KIT, "monitor", "collector")]

CONFIG = """[project]
name = "Toyworks"
root = "{root}"
timezone = "UTC"

[owner]
name = "Owner"
mailbox = "owner"

[layout]
vault = "vault"
correspondence = "mail"

[monitor]
{monitor}

[agents.builders]
type = "trade"
"""


class Base(unittest.TestCase):
    monitor = ""

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="front-door-cmd-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.toml = os.path.join(self.tmp, "factory.toml")
        with open(self.toml, "w") as h:
            h.write(CONFIG.format(root=self.tmp, monitor=self.monitor))
        saved = os.environ.get("FACTORY_TOML")
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(lambda: os.environ.pop("FACTORY_TOML", None) if saved is None
                        else os.environ.__setitem__("FACTORY_TOML", saved))
        self.key = os.path.join(self.tmp, "_tools", "monitor", "front-door.key")
        import fleetlib                       # it reads the settings once a process: another file's test, run before this
        kept, fleetlib._CONFIG = fleetlib._CONFIG, None     # one in the same process, left its own there
        self.addCleanup(setattr, fleetlib, "_CONFIG", kept)

    def factory(self, *args, caller=None):
        import factorycli
        import fleetlib
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(fleetlib, "claude_ancestor", lambda *a, **k: caller), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = factorycli.run("monitor", list(args))
        return code, out.getvalue(), err.getvalue()


class Command(Base):
    def test_it_makes_the_secret_0600_and_prints_it_once(self):
        code, out, err = self.factory("front-door")
        self.assertEqual(code, 0, out + err)
        with open(self.key) as h:
            secret = h.read().strip()
        self.assertGreaterEqual(len(secret), 64)
        self.assertRegex(secret, r"^[A-Za-z0-9_-]+$")
        self.assertEqual(stat.S_IMODE(os.stat(self.key).st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.dirname(self.key)).st_mode), 0o700)
        self.assertEqual(out.count(secret), 1, "printed once")
        self.assertNotIn(secret, err)
        self.assertIn("X-Factory-Front-Door", out, "it says which header carries it")
        import front_door
        door = front_door.FrontDoor(self.key, ["owner"], "X-Forwarded-User", "X-Factory-Front-Door")
        self.assertEqual(door.state(), (secret, None))

    def test_run_again_it_makes_a_new_one(self):
        self.factory("front-door")
        with open(self.key) as h:
            first = h.read().strip()
        code, out, _ = self.factory("front-door")
        self.assertEqual(code, 0)
        with open(self.key) as h:
            second = h.read().strip()
        self.assertNotEqual(first, second)
        self.assertIn("old one stops working", out)
        self.assertEqual([f for f in os.listdir(os.path.dirname(self.key)) if f.endswith(".tmp")], [])

    def test_it_refuses_a_caller_with_claude_code_among_its_parents_and_writes_nothing(self):
        code, out, err = self.factory("front-door", caller="claude, process 4242")
        self.assertEqual(code, 2)
        self.assertIn("Claude Code", err)
        self.assertFalse(os.path.exists(self.key))
        self.assertEqual(out, "")

    def test_it_refuses_when_its_parents_cannot_be_read(self):
        import factorycli
        import fleetlib

        def unknown(*a, **k):
            raise fleetlib.AncestryUnknown("no /proc")
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(fleetlib, "claude_ancestor", unknown), contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(err):
            code = factorycli.run("monitor", ["front-door"])
        self.assertEqual(code, 2)
        self.assertFalse(os.path.exists(self.key))

    def test_a_wrong_usage(self):
        self.assertEqual(self.factory("front-door", "extra")[0], 2)
        self.assertFalse(os.path.exists(self.key))


class ReviewOneRevoke(Base):
    def test_a_revoke_from_the_terminal_on_an_unreadable_record_says_why(self):
        rec = os.path.join(self.tmp, "_tools", "monitor", "devices.json")
        os.makedirs(os.path.dirname(rec), mode=0o700)
        with open(rec, "w") as h:
            h.write("{")
        code, out, err = self.factory("devices", "--revoke", "Safari on iPhone")
        self.assertEqual(code, 2)
        self.assertIn("could not be read", err)
        self.assertNotIn("no remembered device", err)
        with open(rec) as h:
            self.assertEqual(h.read(), "{")


class Status(Base):
    monitor = 'front_door_users = ["owner@example.invalid"]\nenabled = true'

    def status(self):
        import monitorwatch
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch.object(monitorwatch, "running", lambda c: False):
            self.assertEqual(monitorwatch.main(["status"]), 0)
        return out.getvalue()

    def test_factory_status_says_whether_the_front_door_is_on(self):
        line = [l for l in self.status().splitlines() if l.startswith("front door")]
        self.assertEqual(len(line), 1, self.status())
        self.assertIn("off: no secret file", line[0])
        self.factory("front-door")
        with open(self.key) as h:
            secret = h.read().strip()
        out = self.status()
        line = [l for l in out.splitlines() if l.startswith("front door")][0]
        self.assertRegex(line, r"\bon\b")
        self.assertIn("1 user", line)
        self.assertNotIn(secret, out)


class StatusUnset(Base):
    monitor = "enabled = true"

    def test_with_none_set_status_says_off(self):
        import monitorwatch
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch.object(monitorwatch, "running", lambda c: False):
            monitorwatch.main(["status"])
        self.assertTrue(re.search(r"^front door\s+off\b", out.getvalue(), re.M), out.getvalue())


if __name__ == "__main__":
    unittest.main()
