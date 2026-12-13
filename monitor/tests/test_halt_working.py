"""V20 halt review, H-8: Health names who is still working past the halt's grace, read from the watcher's own entries
(`{"kind": "halt working", "since": <the halt's start as the record has it>, "agents": [...], "t": ...}` in
<tools_dir>/watch/pokes.jsonl, bin/fleetwatch.halt_pass), the last one for the halt under way. Nothing is read from
interrupted.json for it: the kit interrupts nothing.

    python3 -m unittest discover -s tests -p 'test_halt_working.py'     (from monitor/)
"""
import copy
import datetime
import json
import os
import shutil
import tempfile
import unittest

import _collector_support as cs
import factory_site
import halt_source as hs
from test_halt_shown import WithSite, halt_dir, write_halt

UTC = datetime.timezone.utc
NOW = cs.epoch(2026, 12, 10, 15, 0)
SINCE = "2026-12-10T12:00:00Z"


class Working(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.dir = os.path.join(self.tmp, "tools", "halt")
        self.pokes = os.path.join(self.tmp, "tools", "watch", "pokes.jsonl")
        os.makedirs(os.path.dirname(self.pokes))

    def line(self, **e):
        with open(self.pokes, "a") as h:
            h.write(json.dumps(e) + "\n")

    def test_the_last_entry_for_the_halt_under_way_names_who_still_works(self):
        write_halt(self.dir, since=SINCE)
        self.line(kind="halt working", since="2026-12-09T08:00:00Z", agents=["readers"], t=NOW - 86400)
        self.line(kind="silent", agent="keeper", since=NOW - 9000, t=NOW - 9000)
        self.line(kind="halt working", since=SINCE, agents=["builders"], t=NOW - 9600)
        self.line(kind="halt working", since=SINCE, agents=["builders", "gauges", "../x"], t=NOW - 9000)
        got = hs.block(self.dir, NOW, UTC, pokes=self.pokes)["working"]
        self.assertEqual(got, {"agents": ["builders", "gauges"], "at": "2026-12-10T12:30:00+00:00"})

    def test_no_one_left_working_names_no_one(self):
        write_halt(self.dir, since=SINCE)
        self.line(kind="halt working", since=SINCE, agents=["builders"], t=NOW - 9600)
        self.line(kind="halt working", since=SINCE, agents=[], t=NOW - 9000)
        self.assertIsNone(hs.block(self.dir, NOW, UTC, pokes=self.pokes)["working"])

    def test_an_earlier_halt_s_entries_or_no_halt_name_no_one(self):
        self.line(kind="halt working", since=SINCE, agents=["builders"], t=NOW - 9600)
        self.assertIsNone(hs.block(self.dir, NOW, UTC, pokes=self.pokes)["working"], "not halted")
        write_halt(self.dir, since="2026-12-10T14:00:00Z")
        self.assertIsNone(hs.block(self.dir, NOW, UTC, pokes=self.pokes)["working"], "another halt's")
        self.assertIsNone(hs.block(self.dir, NOW, UTC)["working"], "no watcher's log")

    def test_a_record_that_cannot_be_read_matches_by_its_file_s_own_time(self):
        os.makedirs(self.dir)
        record = os.path.join(self.dir, "halt.json")
        with open(record, "w") as h:
            h.write("{")
        os.utime(record, (NOW - 3599.6, NOW - 3599.6))      # the watcher writes it to the second
        self.line(kind="halt working", since="2026-12-10T14:00:00Z", agents=["builders"], t=NOW - 1800)
        self.assertEqual(hs.block(self.dir, NOW, UTC, pokes=self.pokes)["working"]["agents"], ["builders"])


class Served(WithSite, unittest.TestCase):
    def test_the_snapshot_carries_who_still_works(self):
        tree = cs.Tree()
        self.addCleanup(tree.close)
        tree.write_meter()
        where = halt_dir(tree.root)
        self.use_halt(where)
        pokes = os.path.join(tree.root, "_tools", "watch", "pokes.jsonl")
        os.makedirs(os.path.dirname(pokes))
        site = copy.copy(factory_site.SITE)
        site.pokes = pokes
        factory_site.use(site)
        app = tree.app()
        write_halt(where, since="2026-10-12T05:00:00Z")
        with open(pokes, "w") as h:
            h.write(json.dumps({"kind": "halt working", "since": "2026-10-12T05:00:00Z", "agents": ["builders"],
                                "t": cs.epoch(2026, 10, 12, 5, 11)}) + "\n")
        self.assertEqual(app.snapshot()["halt"]["working"]["agents"], ["builders"])


if __name__ == "__main__":
    unittest.main()
