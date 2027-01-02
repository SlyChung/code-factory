#!/usr/bin/env python3
"""v19.6 (K1), the install: a factory installed mid-week is not held because its week is already ahead of the line.
A factory's first install takes the weekly reading as the pace's anchor; until the reset the line runs from that reading to the ceiling. A later install, or one with no reading, takes
none.

    python3 -m unittest discover -s bin/tests -p 'test_v19_6_install.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_6_pace as T  # noqa: E402
import watched as Wd  # noqa: E402

NOW = Wd.NOW


class Anchor(Wd.Watched):
    def anchored(self, before, release, reading=True):
        import fleetkit
        config = self.config()
        if reading:
            T.write_meter(config, 70, NOW, share=0.5)
        config.kit_release = before
        fleetkit.pace_install(config, release, NOW)
        return self.fleetwatch._pace_record(config).get("anchor")

    def test_a_factory_s_first_install_takes_the_reading(self):
        self.assertEqual(self.anchored(None, "v2.0.0")["used"], 70.0)
        self.assertFalse(self.fleetwatch.pace_now(self.config(), NOW)["holding"])

    def test_a_later_install_takes_none(self):
        self.assertIsNone(self.anchored("v2.0.0", "v2.1.0"))
        self.assertIsNone(self.anchored("v2.1.0", "v2.1.0"))

    def test_no_reading_takes_none_and_says_nothing_is_wrong(self):
        self.assertIsNone(self.anchored(None, "v2.0.0", reading=False))

    def test_apply_release_takes_it_before_the_release_is_recorded(self):
        import inspect
        import fleetkit
        src = inspect.getsource(fleetkit.install_release)
        self.assertLess(src.index("pace_install(config, release"), src.index("set_release(config, release)"))


if __name__ == "__main__":
    unittest.main()
