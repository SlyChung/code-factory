#!/usr/bin/env python3
"""v21.1 (K2): a device remembered before the collector stops is let in after it starts, each way it starts:
`factory up` (bin/monitorwatch.py start, as factory-up runs it), the watcher's restart (monitorwatch.restart) and
after an install (`factory apply kit` then `factory up`: tests/test_v21_1_install_devices.py holds the install's part).

The real collector, started by the real commands in a tmux server of the test's own, on a free port; logged in twice
by its printed token (read from its pane, as factory-monitor.sh reads it), stopped, started, and asked by both cookies.

    python3 -m unittest discover -s bin/tests -p 'test_v21_1_restarts.py'
"""
import http.client
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
KIT = os.path.dirname(BIN)
sys.path[:0] = [BIN, os.path.join(KIT, "hooks")]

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

[gate]
meter_file = "{root}/usage/meter.json"

[monitor]
port = {port}
tmux_session = "toy-monitor-{tag}"
socket = "{root}/run/mod.sock"
history_db = "{root}/state/history.sqlite3"

[agents.builders]
type = "trade"
"""


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@unittest.skipUnless(shutil.which("tmux"), "no tmux")
class Restarts(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="v21-1-restarts-"))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        for d in ("usage", "run", "state", "vault", "mail/owner", "tmux"):
            os.makedirs(os.path.join(self.root, d), mode=0o700, exist_ok=True)
        with open(os.path.join(self.root, "usage", "meter.json"), "w") as h:
            json.dump({"used_percentage": 10, "resets_at": time.time() + 86400, "observed_at": time.time()}, h)
        self.port = free_port()
        self.toml = os.path.join(self.root, "factory.toml")
        with open(self.toml, "w") as h:
            h.write(CONFIG.format(root=self.root, port=self.port, tag=os.getpid()))
        saved = {k: os.environ.get(k) for k in ("FACTORY_TOML", "TMUX_TMPDIR", "TMUX")}
        self.addCleanup(lambda: [os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
                                 for k, v in saved.items()])
        os.environ["FACTORY_TOML"] = self.toml
        os.environ["TMUX_TMPDIR"] = os.path.join(self.root, "tmux")     # a tmux server of the test's own
        os.environ.pop("TMUX", None)
        self.addCleanup(subprocess.run, ["tmux", "kill-server"], capture_output=True)
        import factory_config
        import monitorwatch
        self.config = factory_config.load(self.toml)
        self.M = monitorwatch

    def pane(self):
        r = self.M.tm("capture-pane", "-p", "-J", "-S", "-200", "-t", "=%s:" % self.M.session(self.config))
        return r.stdout

    def token(self, old=None):
        """The login token the collector printed on its pane (a new one each start)."""
        end = time.time() + 60
        while time.time() < end:
            found = re.findall(r"/login#(\S+)", self.pane())
            if found and found[-1] != old:
                return found[-1]
            time.sleep(0.2)
            if "[collector exit status" in self.pane():
                break
        self.fail("the collector printed no login line:\n" + self.pane())

    def request(self, method, path, cookie=None, body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Host": "localhost:%d" % self.port}
        if cookie:
            headers["Cookie"] = cookie
        c.request(method, path, body=body, headers=headers)
        r = c.getresponse()
        r.read()
        c.close()
        return r.status, dict((k.lower(), v) for k, v in r.getheaders())

    def login(self, token):
        st, h = self.request("POST", "/api/login", body=json.dumps({"token": token}))
        self.assertEqual(st, 204)
        return h["set-cookie"].split(";", 1)[0]

    def factory_up(self):
        r = subprocess.run([sys.executable, os.path.join(BIN, "monitorwatch.py"), "start"], capture_output=True,
                           text=True, timeout=60, env=dict(os.environ, FACTORY_TOML=self.toml))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_two_devices_survive_factory_up_then_the_watcher_s_restart(self):
        self.factory_up()                                   # as factory-up starts it
        token = self.token()
        desk, phone = self.login(token), self.login(token)
        self.assertIsNone(self.M.restart(self.config))      # as the watcher restarts it
        token2 = self.token(old=token)
        for cookie in (desk, phone):
            self.assertEqual(self.request("GET", "/api/snapshot", cookie=cookie)[0], 200, "after the watcher's restart")
        self.M.tm("kill-session", "-t", "=" + self.M.session(self.config))     # stopped (factory down)
        self.factory_up()                                   # and started again by factory up
        self.token(old=token2)
        for cookie in (desk, phone):
            self.assertEqual(self.request("GET", "/api/snapshot", cookie=cookie)[0], 200, "after factory up")
        with open(os.path.join(self.root, "_tools", "monitor", "devices.json")) as h:
            self.assertEqual(len(json.load(h)["devices"]), 2)


if __name__ == "__main__":
    unittest.main()
