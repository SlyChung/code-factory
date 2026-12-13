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


class Spans(unittest.TestCase):
    """The second review of #48 (package 19, M-6): a line of spans.jsonl that is not UTF-8, or not a span, is skipped
    and the rest counted; every clock reads elapsed time through it, so it never raises. The record alone says halted."""

    setUp = Read.setUp

    def test_a_line_that_cannot_be_decoded_or_parsed_is_skipped_and_the_rest_counted(self):
        a = ("2026-12-10T12:00:00Z", "2026-12-10T13:00:00Z")
        b = ("2026-12-11T12:00:00Z", "2026-12-11T12:30:00Z")
        with open(os.path.join(self.where, "spans.jsonl"), "wb") as h:
            h.write(json.dumps({"halted": a[0], "resumed": a[1], "why": None, "now": False}).encode() + b"\n")
            h.write(b'{"halted": "2026-12-10T20:00:00Z", "resumed": "\xff\xfe", "why": null}\n')
            h.write(b"\x80 not a span at all\n")
            h.write(b"[1, 2]\n")
            h.write(b'{"halted": "2026-12-10T2\n')
            h.write(json.dumps({"halted": b[0], "resumed": b[1], "why": "x", "now": True}).encode() + b"\n")
        want = [(halt.epoch(a[0]), halt.epoch(a[1])), (halt.epoch(b[0]), halt.epoch(b[1]))]
        self.assertEqual(halt.spans(self.where), want)
        start, end = halt.epoch("2026-12-10T00:00:00Z"), halt.epoch("2026-12-12T00:00:00Z")
        self.assertEqual(halt.elapsed(self.where, start, end), end - start - 3600 - 1800)
        self.assertEqual(halt.last_resumed(self.where), b[1])
        self.assertIsNone(halt.door(self.where), "the spans say nothing of a halt under way: the record does")
        with open(self.record, "w") as h:
            h.write(json.dumps({"since": "2026-12-11T18:00:00Z", "why": None, "now": False}))
        self.assertEqual(halt.spans(self.where), want + [(halt.epoch("2026-12-11T18:00:00Z"), None)])
        self.assertIsNotNone(halt.door(self.where))


if __name__ == "__main__":
    unittest.main()
