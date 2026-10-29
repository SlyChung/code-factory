"""Checks on upgrades/: each release's manifest, what the millwright installs inside the update window (V8).

A manifest is generic: it names agents by type and paths by placeholder, never a project. The test that matters is the
round trip: a factory made fresh at this release, by `factory init` and `factory new trade`, already holds everything
the manifest asks for, so `factory verify` would pass on it, and an older factory that gets those files is the same.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest

from test_agents import REPO

UPGRADES = REPO / "upgrades"
BIN = REPO / "bin"


class TestManifests(unittest.TestCase):
    def test_v10_exists_and_names_itself(self):
        with open(UPGRADES / "v10.toml", "rb") as h:
            manifest = tomllib.load(h)
        self.assertEqual(manifest["release"], "v10")
        self.assertTrue(manifest["change"])

    def test_kit_files_are_checked_by_content_not_a_string_in_them(self):
        with open(UPGRADES / "v10.toml", "rb") as h:
            manifest = tomllib.load(h)
        for change in manifest["change"]:
            if "/.claude/agents/" in change["path"]:
                with self.subTest(path=change["path"]):
                    self.assertEqual(change["check"], "same_as")
                    self.assertTrue((REPO / change["expect"]).is_file())

    def test_every_manifest_names_agents_by_type_only(self):
        for path in sorted(UPGRADES.glob("*.toml")):
            with open(path, "rb") as h:
                manifest = tomllib.load(h)
            self.assertEqual(manifest["release"], path.stem)
            for n, change in enumerate(manifest["change"], 1):
                with self.subTest(manifest=path.name, change=n):
                    picks = change.get("agents", "*")
                    for pick in picks if isinstance(picks, list) else [picks]:
                        self.assertTrue(pick == "*" or pick.startswith("type:"), "a manifest never names a stem: %r" % pick)


class TestRoundTrip(unittest.TestCase):
    """A factory made fresh at this release passes every check v10's manifest makes."""

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="upgrades-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = os.path.join(self.tmp, "Toyworks")
        os.makedirs(os.path.join(self.root, "shop"))
        self.env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "FACTORY_TOML")}
        self.env.update(HOME=self.tmp, TZ="UTC")

    def run_factory(self, *args, cwd=None):
        r = subprocess.run([str(BIN / "factory")] + list(args), cwd=cwd or self.root, env=self.env, capture_output=True,
                           text=True, timeout=120, stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_fresh_factory_already_holds_what_v10_installs(self):
        self.run_factory("init", "--yes")
        self.run_factory("new", "trade", "--yes", "--apply", cwd=os.path.join(self.root, "shop"))
        sys.path.insert(0, str(BIN))
        sys.path.insert(0, str(REPO / "hooks"))
        import factory_config
        import fleetkit
        config = factory_config.load(os.path.join(self.root, "factory", "factory.toml"))
        with open(UPGRADES / "v10.toml", "rb") as h:
            changes = fleetkit.expand(config, tomllib.load(h))
        self.assertTrue(changes)
        self.assertEqual({c["agent"] for c in changes}, {"shop"})
        for change in changes:
            with self.subTest(what=change["what"], path=change["path"]):
                self.assertIsNone(fleetkit.read_back(change))


if __name__ == "__main__":
    unittest.main()
