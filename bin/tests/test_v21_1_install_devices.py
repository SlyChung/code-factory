#!/usr/bin/env python3
"""v21.1 (K2): an install leaves the monitor's remembered devices as they were. `factory apply kit` and its read-back
(`kit verify`) never write <tools_dir>/monitor/devices.json, so a device remembered before the install is let in by
the collector `factory up` starts after it (bin/tests/test_v21_1_restarts.py starts the real collector each way).

    python3 -m unittest discover -s bin/tests -p 'test_v21_1_install_devices.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(KIT, "monitor", "collector"))
import test_fleetkit as T  # noqa: E402

RECORD = "_tools/monitor/devices.json"


class InstallKeepsDevices(T.Kit):
    def test_two_devices_before_an_install_are_both_let_in_after_it(self):
        import devices
        store = devices.Devices(self.P(RECORD))
        a, _ = store.add("the desk", 90)
        b, _ = store.add("Safari on iPhone", "never")
        with open(self.P(RECORD), "rb") as h:
            before = h.read()
        code, out = self.kit_cmd("v2.1.0", "--yes")
        self.assertEqual(code, 0, out)
        self.do_the_changes()
        code, out = self.kit_cmd("verify")
        self.assertEqual(code, 0, out)
        with open(self.P(RECORD), "rb") as h:
            self.assertEqual(h.read(), before, "the install wrote nothing over the record")
        after = devices.Devices(self.P(RECORD))          # the collector factory up starts after the install
        self.assertIsNotNone(after.check(a))
        self.assertIsNotNone(after.check(b))


if __name__ == "__main__":
    unittest.main()
