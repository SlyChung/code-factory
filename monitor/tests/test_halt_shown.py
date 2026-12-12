"""V20 (H5): the halt as the collector serves it. The snapshot carries the halt block (every screen: Lanes, the time
axes) and the page hears a `halt` event when it changes; the Health document carries it too; the work document's
health gains the usage gate, so Health can give one reason nothing moves (ruling 9: halted, then the gate shut, then
the pace hold). The dashboard only reads: serving the halt types into no session and writes nothing.

    python3 -m unittest discover -s tests -p 'test_halt_shown.py'     (from monitor/)
"""
import copy
import json
import os
import shutil
import tempfile
import unittest

import _collector_support as cs
import factory_site
from test_health_source import Base, NOON
import test_v19_6_health_pace as P


def halt_dir(root):
    return os.path.join(root, "_tools", "halt")


def write_halt(where, since="2026-10-12T05:00:00Z", why="the update is built", now=False):
    os.makedirs(where, exist_ok=True)
    with open(os.path.join(where, "halt.json"), "w") as h:
        json.dump({"since": since, "why": why, "now": now}, h)


class WithSite:
    def use_halt(self, where):
        before = factory_site.SITE
        self.addCleanup(factory_site.use, before)
        site = copy.copy(before)
        site.halt = where
        factory_site.use(site)


class Snapshot(WithSite, unittest.TestCase):
    def setUp(self):
        self.tree = cs.Tree()
        self.addCleanup(self.tree.close)
        self.tree.write_meter()
        self.dir = halt_dir(self.tree.root)
        self.use_halt(self.dir)
        self.pokes = []
        self.app = self.tree.app(reply_poke=lambda *a: self.pokes.append(a) or "poked")

    def test_never_halted(self):
        h = self.app.snapshot()["halt"]
        self.assertEqual((h["halted"], h["spans"], h["interrupted"]), (False, [], None))

    def test_halted_the_snapshot_says_since_when_and_why(self):
        write_halt(self.dir)
        h = self.app.snapshot()["halt"]
        self.assertEqual((h["halted"], h["why"], h["unknown"]), (True, "the update is built", False))
        self.assertTrue(h["since"].startswith("2026-10-12T01:00:00"), h["since"])   # the toy factory's zone, UTC-4
        self.assertEqual(len(h["spans"]), 1)

    def test_an_unreadable_record_is_served_halted_since_its_file_s_own_time(self):
        os.makedirs(self.dir)
        with open(os.path.join(self.dir, "halt.json"), "w") as h:
            h.write("{")
        os.utime(os.path.join(self.dir, "halt.json"), (cs.epoch(2026, 10, 12, 5), cs.epoch(2026, 10, 12, 5)))
        h = self.app.snapshot()["halt"]
        self.assertEqual((h["halted"], h["unknown"]), (True, True))
        self.assertTrue(h["since"].startswith("2026-10-12T01:00:00"), h["since"])   # H-9: the file's own time

    def test_a_halt_event_when_it_changes_and_only_then(self):
        sub = self.app.subscribe()
        self.app.poll_once()
        self.drain(sub)
        write_halt(self.dir)
        self.app.poll_once()
        got = [d for e, d in self.drain(sub) if e == "halt"]
        self.assertEqual(len(got), 1)
        self.assertTrue(got[0]["halted"])
        self.app.poll_once()
        self.assertEqual([d for e, d in self.drain(sub) if e == "halt"], [])

    def test_showing_the_halt_types_into_no_session_and_writes_nothing(self):
        write_halt(self.dir)
        before = sorted(os.listdir(self.dir))
        self.app.snapshot()
        self.app.poll_once()
        self.assertEqual(self.pokes, [])
        self.assertEqual(sorted(os.listdir(self.dir)), before)

    @staticmethod
    def drain(sub):
        out = []
        while not sub.q.empty():
            out.append(sub.q.get_nowait())
        return out


class HealthDocument(WithSite, Base):
    def test_the_health_document_carries_the_halt(self):
        where = halt_dir(self.tmp)
        self.use_halt(where)
        write_halt(where, since="2026-10-12T15:00:00Z")
        with open(os.path.join(where, "interrupted.json"), "w") as h:
            json.dump({"sessions": [{"agent": "builders", "order": "job-7", "uncommitted": 2,
                                     "at": "2026-10-12T15:05:00Z"}]}, h)
        src = self.source()
        src.compute()
        doc = src.document()[1]
        self.assertTrue(doc["halt"]["halted"])
        self.assertEqual(doc["halt"]["interrupted"]["sessions"][0]["agent"], "builders")

    def test_without_a_halt_folder_the_document_says_never_halted(self):
        self.use_halt(None)
        src = self.source()
        src.compute()
        self.assertFalse(src.document()[1]["halt"]["halted"])


class Gate(unittest.TestCase):
    setUp = P.Health.setUp
    meter = P.Health.meter

    def gate(self):
        import work_source
        code, doc = work_source.WorkSource(self.config, agents=lambda: P.T.AGENTS, clock=lambda: P.NOW).doc()
        self.assertEqual(code, 200, doc)
        return doc["health"].get("gate", "absent")

    def test_the_gate_shut_at_the_threshold(self):
        self.meter(91.0, 0.5)
        g = self.gate()
        self.assertEqual((g["shut"], g["state"], round(g["used"]), g["threshold"]), (True, "gated", 91, 87))

    def test_the_gate_open_under_it(self):
        self.meter(10.0, 0.5)
        self.assertEqual(self.gate()["shut"], False)

    def test_a_meter_that_cannot_be_read_is_a_shut_gate(self):
        self.assertEqual((self.gate()["shut"], self.gate()["state"]), (True, "missing"))

    def test_no_gate_in_the_settings_is_none(self):
        del self.config.gate
        self.assertIsNone(self.gate())


if __name__ == "__main__":
    unittest.main()
