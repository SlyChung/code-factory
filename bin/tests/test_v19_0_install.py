#!/usr/bin/env python3
"""v19.0: the fix release after v19, tagged `v19.0`. The kit reads a release as vN or vN.M (fleetkit.RELEASE), so a
fix between v19 and v19.1 is v19.0, which sorts after v19 and before v19.1 (fleetkit.number). `factory apply kit v19.0`
from a factory on v18 walks v18.1 to v18.7, v19 and v19.0, and verify passes; from v19 it applies v19.0 alone.

    python3 -m unittest discover -s bin/tests -p 'test_v19_0_install.py'
"""
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import catchup as C  # noqa: E402

C.real_kit_path()
import fleetkit  # noqa: E402


class TheName(unittest.TestCase):
    def test_v19_0_is_a_release_between_v19_and_v19_1(self):
        self.assertTrue(fleetkit.RELEASE.match("v19.0"))
        self.assertLess(fleetkit.number("v19"), fleetkit.number("v19.0"))
        self.assertLess(fleetkit.number("v19.0"), fleetkit.number("v19.1"))
        self.assertEqual(sorted(["v19.1", "v19.0", "v19", "v18.7"], key=fleetkit.number), ["v18.7", "v19", "v19.0", "v19.1"])


class FromV18(C.Running):
    """The first factory's own install, on its real shape (catchup.Running): on v18, to v19.0."""

    POINTS = ["v18.%d" % n for n in range(1, 8)] + ["v19"]
    TARGET = "v19.0"

    def kit_path(self):
        C.real_kit_path()

    def test_the_walk_ends_at_v19_0_and_verify_passes(self):
        out = self.install()
        self.assertIn("from v18, %d releases, in order:" % len(self.walk), out)
        walked = [l.split()[0] for l in out.splitlines() if re.match(r"^    v\d", l)]
        self.assertEqual(walked, self.POINTS + ["v19.0"])
        with open(self.toml) as h:
            self.assertRegex(h.read(), r'(?m)^kit_release = "v19\.0"')


class FromV19(unittest.TestCase):
    def test_a_factory_on_v19_applies_v19_0_alone(self):
        class Config:
            kit_release = "v19"
        self.assertEqual(fleetkit.walk(Config(), "v19.0"), ["v19.0"])


if __name__ == "__main__":
    unittest.main()
