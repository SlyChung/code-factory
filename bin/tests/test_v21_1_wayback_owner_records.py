#!/usr/bin/env python3
"""v21.1 (K1, K2): the way back neither copies nor rolls back the monitor's owner records. The restore point keeps a
copy of the tools folder beside factory.toml, where the fences do not keep an agent from reading it; the front door's
secret (monitor.front_door_secret_file) and the remembered devices (<tools_dir>/monitor/devices.json) are left out of
that copy, and going back leaves the live ones as they are: a device remembered or revoked since the install stays so,
and an old secret never works again.

    python3 -m unittest discover -s bin/tests -p 'test_v21_1_wayback_owner_records.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v20_wayback import Base  # noqa: E402

KEY, DEVICES = "_tools/monitor/front-door.key", "_tools/monitor/devices.json"


class OwnerRecords(Base):
    def write(self, rel, text):
        path = self.P(rel)
        os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
        with open(path, "w") as h:
            h.write(text)
        os.chmod(path, 0o600)

    def read(self, rel):
        with open(self.P(rel)) as h:
            return h.read()

    def test_the_point_holds_no_copy_and_the_way_back_keeps_the_live_ones(self):
        self.write(KEY, "old-secret-NOT-REAL-" + "a" * 44 + "\n")
        self.write(DEVICES, '{"devices": [{"id": "aaaaaaaaaaaa", "name": "the desk", "hash": "00"}]}')
        code, out = self.kit_cmd("v2.20.0", "--yes", env_extra={"FACTORY_TEST_KILL_AFTER": "pin"})
        self.assertNotEqual(code, 0, out[-2000:])
        files = os.path.join(self.root, "way-back", "files")
        self.assertTrue(os.path.isdir(files), out[-2000:])
        copied = [os.path.join(d, n) for d, _, names in os.walk(files) for n in names]
        self.assertFalse([p for p in copied if os.path.basename(p) in ("front-door.key", "devices.json")], copied)
        self.write(KEY, "new-secret-NOT-REAL-" + "b" * 44 + "\n")           # made since the install began
        self.write(DEVICES, '{"devices": []}')                              # every device revoked since
        code, said = self.back("--apply")
        self.assertEqual(code, 0, said[-3000:])
        self.assertEqual(self.read(KEY), "new-secret-NOT-REAL-" + "b" * 44 + "\n")
        self.assertEqual(self.read(DEVICES), '{"devices": []}')
        self.assertEqual(oct(os.stat(self.P(KEY)).st_mode & 0o777), "0o600")


if __name__ == "__main__":
    unittest.main()
