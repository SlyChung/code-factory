"""V20 (H5): the halt as the dashboard reads it, from the record `factory halt` and `factory resume` keep in
<tools_dir>/halt/ (halt.json while halted, spans.jsonl one line per finished halt, interrupted.json while a halt has
interrupted sessions). Read only, from disk; a missing folder is a factory never halted; a halt.json that is there but
cannot be read, or has the wrong shape, is a halt whose start is unknown (fail closed), taken from the record file's
own time as the kit takes it.

    python3 -m unittest discover -s tests -p 'test_halt_source.py'     (from monitor/)
"""
import datetime
import json
import os
import shutil
import tempfile
import unittest

from _collector_support import factory_site, epoch  # noqa: F401  (collector/ on sys.path)
import halt_source as hs

UTC = datetime.timezone.utc
ZONE = datetime.timezone(datetime.timedelta(hours=-5))
NOW = epoch(2026, 12, 10, 15, 0)          # 15:00 UTC


class Record(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.dir = os.path.join(self.tmp, "tools", "halt")

    def write(self, name, text):
        os.makedirs(self.dir, exist_ok=True)
        with open(os.path.join(self.dir, name), "w", encoding="utf-8") as h:
            h.write(text)

    def halted(self, since="2026-12-10T12:00:00Z", why=None, now=False):
        self.write("halt.json", json.dumps({"since": since, "why": why, "now": now}))

    def spans(self, *rows):
        self.write("spans.jsonl", "".join(json.dumps(r) + "\n" for r in rows))

    # ---------------------------------------------------------------- the state
    def test_a_missing_folder_is_a_factory_never_halted(self):
        self.assertIsNone(hs.state(self.dir))
        self.assertIsNone(hs.state(None))
        self.assertEqual(hs.spans(self.dir, NOW), [])
        self.assertIsNone(hs.interrupted(self.dir))

    def test_a_folder_without_halt_json_is_not_halted(self):
        self.spans({"halted": "2026-12-09T10:00:00Z", "resumed": "2026-12-09T11:00:00Z", "why": None, "now": False})
        self.assertIsNone(hs.state(self.dir))

    def test_halted_since_with_its_reason(self):
        self.halted(why="the update is built", now=True)
        self.assertEqual(hs.state(self.dir), {"since": epoch(2026, 12, 10, 12, 0), "why": "the update is built",
                                              "now": True, "unknown": False})

    def test_an_unreadable_or_misshapen_record_is_halted_since_its_file_s_own_time(self):
        # H-9 of the halt review: the start the record does not say is its file's own time, as the kit takes it
        unknown = {"since": NOW - 600, "why": None, "now": False, "unknown": True}
        for text in ("{not json", "[]", "null", json.dumps({"why": None, "now": False}),
                     json.dumps({"since": "yesterday", "why": None, "now": False}),
                     json.dumps({"since": "2026-12-10T12:00:00Z", "why": 3, "now": False}),
                     json.dumps({"since": "2026-12-10T12:00:00Z", "why": None, "now": "yes"}),
                     json.dumps({"since": "2026-12-10T12:00:00Z", "why": None})):
            self.write("halt.json", text)
            os.utime(os.path.join(self.dir, "halt.json"), (NOW - 600, NOW - 600))
            self.assertEqual(hs.state(self.dir), unknown, text)

    def test_a_halt_json_that_is_a_folder_is_halted_since_unknown(self):
        os.makedirs(os.path.join(self.dir, "halt.json"))
        self.assertTrue(hs.state(self.dir)["unknown"])

    def test_a_long_reason_is_cut(self):
        self.halted(why="x" * 1000)
        self.assertEqual(len(hs.state(self.dir)["why"]), hs.WHY_MAX)

    # ---------------------------------------------------------------- the spans
    def test_the_spans_are_the_finished_lines_and_the_open_halt(self):
        self.spans({"halted": "2026-12-09T10:00:00Z", "resumed": "2026-12-09T11:30:00Z", "why": "a", "now": False},
                   {"halted": "2026-12-08T22:00:00Z", "resumed": "2026-12-09T02:00:00Z", "why": None, "now": True})
        self.halted()
        got = hs.spans(self.dir, NOW)
        self.assertEqual([(s["from"], s["to"], s["open"]) for s in got], [
            (epoch(2026, 12, 8, 22), epoch(2026, 12, 9, 2), False),
            (epoch(2026, 12, 9, 10), epoch(2026, 12, 9, 11, 30), False),
            (epoch(2026, 12, 10, 12), NOW, True)])
        self.assertEqual([s["why"] for s in got], [None, "a", None])

    def test_a_bad_line_is_skipped_and_counted(self):
        self.write("spans.jsonl", "nonsense\n" + json.dumps({"halted": "2026-12-09T11:00:00Z",
                                                              "resumed": "2026-12-09T10:00:00Z"}) + "\n" +
                   json.dumps({"halted": "2026-12-09T10:00:00Z", "resumed": "2026-12-09T11:00:00Z", "why": None,
                               "now": False}) + "\n")
        got = hs.spans(self.dir, NOW)
        self.assertEqual(len(got), 1)
        self.assertEqual(hs.skipped(self.dir), 2)

    def test_an_open_halt_whose_start_is_unknown_runs_from_its_file_s_own_time(self):
        self.write("halt.json", "{")
        os.utime(os.path.join(self.dir, "halt.json"), (NOW - 600, NOW - 600))
        self.assertEqual([(s["from"], s["to"], s["open"]) for s in hs.spans(self.dir, NOW)], [(NOW - 600, NOW, True)])
        self.assertEqual(hs.held_since(self.dir, NOW), hs.spans(self.dir, NOW), "held from that time, no earlier")

    def test_a_halt_with_no_time_at_all_has_no_span_and_holds_nothing_by_its_start(self):
        self.assertEqual((hs.spans({"halt.json": "{"}, NOW), hs.held_since({"halt.json": "{"}, NOW)), ([], []))

    def test_overlap_and_inside(self):
        spans = [{"from": 100.0, "to": 200.0}, {"from": 300.0, "to": 400.0}]
        self.assertEqual(hs.overlap(spans, 0, 1000), 200)
        self.assertEqual(hs.overlap(spans, 150, 350), 100)
        self.assertEqual(hs.overlap(spans, 200, 300), 0)
        self.assertEqual(hs.overlap([], 0, 1000), 0)
        self.assertTrue(hs.inside(spans, 100) and hs.inside(spans, 399))
        self.assertFalse(hs.inside(spans, 200) or hs.inside(spans, 250))

    def test_waited_leaves_the_halted_spans_out(self):
        spans = [{"from": 100.0, "to": 200.0}]
        self.assertEqual(hs.waited(spans, 50, 300), 150)
        self.assertEqual(hs.waited(spans, 120, 150), 0)

    def test_minutes_halted_each_day_in_the_factory_s_zone(self):
        spans = [{"from": epoch(2026, 12, 9, 22), "to": epoch(2026, 12, 10, 7)}]    # 17:00 to 02:00 at UTC-5
        self.assertEqual(hs.minutes_by_day(spans, ZONE), {"2026-12-09": 420, "2026-12-10": 120})
        self.assertEqual(hs.minutes_by_day(spans, UTC), {"2026-12-09": 120, "2026-12-10": 420})

    # ---------------------------------------------------------------- H-13 of the halt review: overlaps merged
    def test_a_duplicated_line_counts_once(self):
        row = {"halted": "2026-12-09T00:00:00Z", "resumed": "2026-12-09T20:00:00Z", "why": None, "now": False}
        self.spans(row, row)
        got = hs.spans(self.dir, NOW)
        self.assertEqual([(s["from"], s["to"]) for s in got], [(epoch(2026, 12, 9), epoch(2026, 12, 9, 20))])
        self.assertEqual(hs.minutes_by_day(got, UTC), {"2026-12-09": 1200})

    def test_overlapping_spans_merge_as_the_kit_merges_them(self):
        self.spans({"halted": "2026-12-09T10:00:00Z", "resumed": "2026-12-09T12:00:00Z", "why": "a", "now": False},
                   {"halted": "2026-12-09T11:00:00Z", "resumed": "2026-12-09T13:00:00Z", "why": "b", "now": False},
                   {"halted": "2026-12-10T11:00:00Z", "resumed": "2026-12-10T12:30:00Z", "why": None, "now": False})
        self.halted(since="2026-12-10T12:00:00Z")
        got = hs.spans(self.dir, NOW)
        self.assertEqual([(s["from"], s["to"], s["open"]) for s in got], [
            (epoch(2026, 12, 9, 10), epoch(2026, 12, 9, 13), False), (epoch(2026, 12, 10, 11), NOW, True)])
        import halt as kit
        self.assertEqual([(a, b) for a, b in kit.spans(self.dir)],
                         [(s["from"], None if s["open"] else s["to"]) for s in got], "the kit's own merge")

    def test_the_helpers_merge_a_list_given_them(self):
        dup = [{"from": 0.0, "to": 20 * 3600.0}, {"from": 0.0, "to": 20 * 3600.0}]
        self.assertEqual(hs.minutes_by_day(dup, UTC), {"1970-01-01": 1200})
        self.assertEqual(hs.overlap(dup, 0, 24 * 3600), 20 * 3600)
        self.assertEqual(hs.waited(dup, 0, 24 * 3600), 4 * 3600)

    # ---------------------------------------------------------------- the interrupted sessions (ruling 6)
    def test_the_interrupted_sessions_names_and_counts_only(self):
        self.write("interrupted.json", json.dumps({"sessions": [
            {"agent": "builders", "order": "job-7", "uncommitted": 3, "at": "2026-12-10T12:10:00Z"},
            {"agent": "keeper", "order": None, "uncommitted": 0, "at": "2026-12-10T12:10:00Z"},
            {"agent": "../etc", "order": "job-1", "uncommitted": 1, "at": "2026-12-10T12:10:00Z"},
            {"agent": "gauges", "order": "job-2", "uncommitted": -1, "at": "2026-12-10T12:10:00Z"}]}))
        got = hs.interrupted(self.dir)
        self.assertEqual(got["sessions"], [
            {"agent": "builders", "order": "job-7", "uncommitted": 3, "at": epoch(2026, 12, 10, 12, 10)},
            {"agent": "keeper", "order": None, "uncommitted": 0, "at": epoch(2026, 12, 10, 12, 10)}])
        self.assertEqual(got["skipped"], 2)

    def test_an_unreadable_interrupted_record_says_so(self):
        self.write("interrupted.json", "{")
        self.assertEqual(hs.interrupted(self.dir), {"sessions": [], "skipped": 0, "unreadable": True})

    # ---------------------------------------------------------------- what is served
    def test_the_block_served(self):
        self.spans({"halted": "2026-12-09T10:00:00Z", "resumed": "2026-12-09T11:30:00Z", "why": "a", "now": False})
        self.halted(why="the update is built")
        self.write("interrupted.json", json.dumps({"sessions": [
            {"agent": "builders", "order": "job-7", "uncommitted": 3, "at": "2026-12-10T12:10:00Z"}]}))
        b = hs.block(self.dir, NOW, ZONE)
        self.assertEqual({k: b[k] for k in ("halted", "since", "why", "now", "unknown")},
                         {"halted": True, "since": "2026-12-10T07:00:00-05:00", "why": "the update is built",
                          "now": False, "unknown": False})
        self.assertEqual(b["spans"], [
            {"from": "2026-12-09T05:00:00-05:00", "to": "2026-12-09T06:30:00-05:00", "why": "a", "now": False},
            {"from": "2026-12-10T07:00:00-05:00", "to": None, "why": "the update is built", "now": False}])
        self.assertEqual(b["days"], {"2026-12-09": 90, "2026-12-10": 180})
        self.assertEqual(b["interrupted"]["sessions"], [{"agent": "builders", "order": "job-7", "uncommitted": 3,
                                                         "at": "2026-12-10T07:10:00-05:00"}])
        self.assertEqual(json.loads(json.dumps(b)), b)

    def test_never_halted_serves_an_empty_block(self):
        self.assertEqual(hs.block(self.dir, NOW, UTC), {"halted": False, "since": None, "why": None, "now": False,
                                                        "unknown": False, "spans": [], "days": {}, "interrupted": None,
                                                        "working": None})

    def test_the_folder_from_the_factory_s_settings(self):
        class Config:
            layout = {"tools_dir": "_tools"}

            def at_root(self, rel):
                return os.path.join("/factory", rel)
        self.assertEqual(hs.folder(Config()), os.path.join("/factory", "_tools", "halt"))
        self.assertIsNone(hs.folder(object()))
        self.assertEqual(factory_site.halt_path(Config()), os.path.join("/factory", "_tools", "halt"))

    def test_the_reader_writes_nothing(self):
        self.halted()
        before = sorted(os.listdir(self.dir))
        hs.block(self.dir, NOW, UTC)
        self.assertEqual(sorted(os.listdir(self.dir)), before)


if __name__ == "__main__":
    unittest.main()


class InMemory(unittest.TestCase):
    """The sample server builds its halted factory in memory (it writes no file): a record given as {name: text} reads
    exactly as the same files in the folder."""

    TEXTS = {"halt.json": json.dumps({"since": "2026-12-10T12:00:00Z", "why": "the update is built", "now": False}),
             "spans.jsonl": json.dumps({"halted": "2026-12-09T10:00:00Z", "resumed": "2026-12-09T11:30:00Z",
                                        "why": None, "now": False}) + "\nnot a span\n",
             "interrupted.json": json.dumps({"sessions": [{"agent": "builders", "order": "job-7", "uncommitted": 2,
                                                           "at": "2026-12-10T12:10:00Z"}]})}

    setUp = Record.setUp
    write = Record.write

    def test_a_record_in_memory_reads_as_the_folder(self):
        for name, text in self.TEXTS.items():
            self.write(name, text)
        self.assertEqual(hs.block(dict(self.TEXTS), NOW, ZONE), hs.block(self.dir, NOW, ZONE))
        self.assertEqual(hs.skipped(dict(self.TEXTS)), 1)

    def test_an_empty_record_in_memory_is_never_halted(self):
        self.assertEqual((hs.state({}), hs.spans({}, NOW), hs.interrupted({})), (None, [], None))

    def test_an_unreadable_halt_in_memory_fails_closed(self):
        self.assertEqual(hs.state({"halt.json": "{"}), hs.UNKNOWN)
