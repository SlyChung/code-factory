#!/usr/bin/env python3
"""v16.4: `factory monitor devices` lists the monitor's remembered devices (name, made, last seen, expiry, "never" for
none), and `factory monitor devices --revoke <name|id|all>` revokes from the terminal by editing
<tools_dir>/monitor/devices.json, so it works with the monitor stopped: the way back if a phone is lost.

    python3 -m unittest discover -s bin/tests -p 'test_monitor_devices.py'
"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import time
import unittest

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

[agents.builders]
type = "trade"
"""


class MonitorDevices(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="monitor-devices-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.toml = os.path.join(self.tmp, "factory.toml")
        with open(self.toml, "w") as h:
            h.write(CONFIG.format(root=self.tmp))
        os.environ["FACTORY_TOML"] = self.toml
        self.addCleanup(os.environ.pop, "FACTORY_TOML", None)
        import devices
        self.file = os.path.join(self.tmp, "_tools", "monitor", "devices.json")
        self.now = time.time()
        store = devices.Devices(self.file, clock=lambda: self.now)
        store.add("Safari on iPhone", "never")
        store.add("the desk", 90)

    def factory(self, *args):
        import factorycli
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = factorycli.run("monitor", list(args))
        return code, out.getvalue() + err.getvalue()

    def names(self):
        with open(self.file) as h:
            return [d["name"] for d in json.load(h)["devices"]]

    def test_the_list(self):
        code, out = self.factory("devices")
        self.assertEqual(code, 0, out)
        lines = [l for l in out.splitlines() if l.strip()]
        self.assertEqual(len(lines), 2, out)
        self.assertIn("Safari on iPhone", lines[0])
        self.assertIn("expires never", lines[0])
        self.assertIn("last seen", lines[0])
        self.assertIn("the desk", lines[1])
        self.assertIn("expires %s" % time.strftime("%Y-%m-%d", time.gmtime(self.now + 90 * 86400)), lines[1])
        self.assertNotIn("hash", out)

    def test_revoke_by_name_with_the_monitor_stopped(self):
        code, out = self.factory("devices", "--revoke", "Safari on iPhone")
        self.assertEqual(code, 0, out)
        self.assertIn("revoked Safari on iPhone", out)
        self.assertEqual(self.names(), ["the desk"])

    def test_revoke_all(self):
        self.assertEqual(self.factory("devices", "--revoke", "all")[0], 0)
        self.assertEqual(self.names(), [])
        code, out = self.factory("devices")
        self.assertIn("no remembered devices", out)

    def test_an_unknown_device_or_usage_is_refused(self):
        self.assertEqual(self.factory("devices", "--revoke", "a toaster")[0], 2)
        self.assertEqual(self.names(), ["Safari on iPhone", "the desk"])
        self.assertEqual(self.factory("devices", "--revoke")[0], 2)
        self.assertEqual(self.factory("nonsense")[0], 2)

    def test_no_file_no_devices(self):
        os.remove(self.file)
        code, out = self.factory("devices")
        self.assertEqual(code, 0)
        self.assertIn("no remembered devices", out)


if __name__ == "__main__":
    unittest.main()
