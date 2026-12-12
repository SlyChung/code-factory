#!/usr/bin/env python3
"""V20 halt review, H-2 and kit finding 6: the kit's one reading of the halt record (`halt.read`, and the door that asks
it). open() it; nothing at its path means not halted; anything else that fails means halted, the start the record
file's own time. A dangling link is something at the path: halted, as the Stop hook holds it. A record that is not
UTF-8 halts too; the reader never raises. The dashboard reads it through this same function
(monitor/tests/test_halt_agree.py feeds both every odd shape).

    python3 -m unittest discover -s bin/tests -p 'test_v20_halt_read.py'
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import halt  # noqa: E402


class Read(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.where = os.path.join(self.tmp, "tools", "halt")
        os.makedirs(self.where)
        self.record = os.path.join(self.where, "halt.json")

    def test_a_dangling_link_is_a_halt_its_start_the_links_own_time(self):
        os.symlink(os.path.join(self.where, "nowhere.json"), self.record)
        os.utime(self.record, (1700000000, 1700000000), follow_symlinks=False)
        h = halt.read(self.where)
        self.assertIsNotNone(h, "a link at the record's path is something there: halted, as the Stop hook says")
        self.assertIsNotNone(h["problem"])
        self.assertEqual(h["t"], 1700000000)
        self.assertIn("held as halted", halt.door(self.where))

    def test_a_record_that_is_not_utf8_halts_and_never_raises(self):
        with open(self.record, "wb") as h:
            h.write(b'{"since": "\xff", "why": null, "now": false}')
        h = halt.read(self.where)
        self.assertIsNotNone(h)
        self.assertIsNotNone(h["problem"])
        self.assertIsNotNone(halt.door(self.where))

    def test_a_missing_reason_is_accepted(self):
        with open(self.record, "w") as h:
            h.write(json.dumps({"since": "2026-12-10T12:00:00Z", "now": False}))
        h = halt.read(self.where)
        self.assertEqual((h["problem"], h["why"], h["since"]), (None, None, "2026-12-10T12:00:00Z"))

    def test_nothing_at_the_path_is_not_halted(self):
        self.assertIsNone(halt.read(self.where))
        self.assertIsNone(halt.read(os.path.join(self.tmp, "never")))
        self.assertIsNone(halt.door(self.where))

    def test_the_text_alone_reads_as_the_file(self):
        good = json.dumps({"since": "2026-12-10T12:00:00Z", "why": "x", "now": True})
        self.assertEqual(halt.parse(good), {"since": "2026-12-10T12:00:00Z", "t": halt.epoch("2026-12-10T12:00:00Z"),
                                            "why": "x", "now": True, "problem": None})
        self.assertEqual(halt.parse("{"), "it is not JSON")


if __name__ == "__main__":
    unittest.main()
