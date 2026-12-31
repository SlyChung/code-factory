"""What the tests of the tracker (v2.0.0, part 5) share: a factory of its own with an invented tracker beside it."""
import glob
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
KIT = os.path.dirname(BIN)
sys.path[:0] = [HERE, BIN, os.path.join(KIT, "hooks")]

import factory_config  # noqa: E402
import fleetlib  # noqa: E402
import tracker  # noqa: E402
import trackers  # noqa: E402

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
NOW = 1800000000.0
MIN, HOUR = 60, 3600


PASS = ("import sys; sys.path[:0] = [%r]; import fleetlib; fleetlib.claude_ancestor = lambda *a, **k: None; "
        "import tracker; sys.exit(tracker.main(['pass']))")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="tracker-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.toml = os.path.join(self.tmp, "factory.toml")
        os.makedirs(os.path.join(self.tmp, "mail", "owner"))
        patch = mock.patch.dict(os.environ, {"FACTORY_TOML": self.toml})
        patch.start()
        self.addCleanup(patch.stop)
        os.environ.pop("CLAUDECODE", None)        # these run below a session too: the pass's own refusal has its tests
        for patch in (mock.patch.object(fleetlib, "claude_ancestor", lambda *a, **k: None),
                      mock.patch.object(tracker, "PASS", [sys.executable, "-c", PASS % BIN], create=True)):
            patch.start()
            self.addCleanup(patch.stop)
        self.far = trackers.Tracker().start()
        self.addCleanup(self.far.stop)
        self.config = self.settings()
        self.put_key(self.config)

    def put_key(self, config, key=trackers.KEY):
        tracker.put_key(config, key)

    def settings(self, find="", more="", rest="", tables=None):
        if tables is None:
            tables = trackers.SETTINGS.format(port=self.far.port, find=find, more=more)
        with open(self.toml, "w") as h:
            h.write(CONFIG.format(root=self.tmp) + tables + rest)
        self.config = factory_config.load(self.toml)
        return self.config

    def ask(self, key="q1", title="Which paint?", text="It holds up the shelf. Answer on the board.", now=NOW):
        tracker.want_notice(self.config, key, title, text, now)

    def letters(self):
        out = []
        for p in sorted(glob.glob(os.path.join(self.tmp, "mail", "owner", "*.md"))):
            with open(p) as h:
                out.append(h.read())
        return out

    def pass_(self, now=NOW):
        return tracker.flush(self.config, now)

    def cards(self, key, up=False):
        return [c for c in (tracker._entry(self.config, key) or {}).get("cards") or () if c.get("up") or not up]

    def health(self):
        return tracker.health_at(tracker.posts_path(self.config))
