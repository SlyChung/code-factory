"""v21.7: the Places screen's document and the record behind it, as the collector serves and exports them.

  Served   GET /api/places and GET /api/places-record, to a signed-in owner only; 503 where the board is off
  Bound    the first answer on v21's board of 2,000 orders is inside v21's bound, and the kept document says its age
  Export   the day's capacity file's new columns, empty on a line from before them; place-events and place-hours
  Sample   the committed sample is what tools/places_sample.py writes

    python3 -m unittest discover -s tests -p 'test_v21_7_places_source.py'     (from monitor/)
"""
import csv
import datetime
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest

from _collector_support import Clock, Http, Tree, collector, factory_site

import base_export
import kept
import places_source

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import places_sample as PS  # noqa: E402

UTC = datetime.timezone.utc
BOUND = 3.0          # v21's, for every screen's first answer
NEW = ("places_own", "places_borrowed", "places_kept", "places_free", "in_line", "most", "target", "week_used", "week_landing", "pace_hold")
LO = datetime.datetime(2026, 12, 22, tzinfo=UTC).timestamp()


def v21_2_line(t):
    """A capacity line as v21.2 wrote it: none of v21.7's fields."""
    return {"t": t, "allowed": 3, "in_use": 2, "working": ["dyers", "weavers"],
            "idle_with_work": ["carders"], "idle_without": ["fullers"], "agents": {}, "open": 9,
            "ready": {"finishes": 1, "continues": 0, "single": 2, "starts": 3}, "queued": 0}


def orders_line(t):
    """A line of v21.7's, which counted orders: not measured now."""
    return dict(v21_2_line(t), places={"working": 2, "lent": 1, "could": 1, "free": 2, "own": 4, "extra": 2}, held={}, max=3, target=2)


def places_line(t, own=2, borrowed=1, kept=1, free=2):
    return dict(v21_2_line(t), places={"own": own, "borrowed": borrowed, "kept": kept, "free": free}, in_line=1,
                held={"weavers": {"own": own, "borrowed": borrowed}}, max=12, target=6, holding=False, week_used=41.5, week_landing=66.0)


def started(t, order, stem="weavers"):
    return {"t": t, "event": "started", "id": "s" + order, "agent": "a" + order, "stem": stem, "order": order}


def write(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as h:
        h.writelines(json.dumps(r) + "\n" for r in rows)


class Served(unittest.TestCase):
    def setUp(self):
        self.t = Tree()
        self.addCleanup(self.t.close)
        self.t.write_meter()
        self.app = self.t.app(clock=Clock())
        self.http = Http(self.app, login=True)
        self.addCleanup(self.http.close)
        self.root = tempfile.mkdtemp(prefix="places-record-")
        self.addCleanup(shutil.rmtree, self.root, True)

    def get(self, path, **kw):
        st, _, body = self.http.request("GET", path, **kw)
        return st, json.loads(body or b"{}")

    def test_the_document_and_the_record_are_behind_the_login(self):
        for path in ("/api/places", "/api/places-record"):
            self.assertEqual(self.get(path, auth=False)[0], 401, path)

    def test_with_the_board_off_each_says_so(self):
        for path in ("/api/places", "/api/places-record"):
            self.assertEqual(self.get(path), (503, {"error": "the board is off"}), path)

    def test_the_document_is_the_source_s(self):
        self.app.places = type("Source", (), {"doc": lambda self: (200, {"counts": {"open": 14}})})()
        self.assertEqual(self.get("/api/places"), (200, {"counts": {"open": 14}}))

    def test_the_record_of_a_range(self):
        import placelog
        import places
        config = PS.config(self.root)
        write(places.capacity_path(config), [places_line(LO + n * 600) for n in range(6)])
        write(placelog.seats.count.log_path(config), [started(LO + 60, "wo1"), started(LO + 3 * 86400, "wo2")])
        self.app.places = places_source.PlacesSource(config)
        self.app.usage_src.tz = UTC
        st, doc = self.get("/api/places-record?from=2026-12-22&to=2026-12-22")
        self.assertEqual(st, 200, doc)
        self.assertEqual([dict(zip(doc["events"]["columns"], r))["order"] for r in doc["events"]["rows"]], ["wo1"])
        first = dict(zip(doc["hours"]["columns"], doc["hours"]["rows"][0]))
        self.assertEqual((first["agent"], first["open"], first["own"], first["borrowed"]), ("", 6, 2, 1))
        for wrong in ("from=yesterday", "from=0001-01-01", "from=2026-01-01&to=9999-12-31", "to=0001-01-02", "from=2026-12-22&to=2026-12-01"):
            self.assertEqual(self.get("/api/places-record?" + wrong)[0], 400, wrong)
        self.assertEqual(self.get("/api/places-record?from=2026-01-01&to=2026-12-31")[0], 200)

    def test_the_collector_reads_it_on_its_board_thread(self):
        polled = []
        self.app.places = type("Source", (), {"poll": lambda self: polled.append(1)})()
        self.app.poll_board()
        self.assertEqual(polled, [1])
        with open(collector.__file__) as h:
            self.assertIn("places_source.PlacesSource(config, tz=app.usage_src.tz, wait=kept.REQUEST_WAIT)", h.read())


class Bound(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import _big_board
        cls.before = factory_site.SITE
        cls.root, cls.config = _big_board.factory()
        import places
        write(places.capacity_path(cls.config), [])       # the floor folder: without it nothing says what runs

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)
        factory_site.use(cls.before)

    def test_the_first_answer_is_inside_the_bound_and_an_old_one_says_its_age(self):
        src = places_source.PlacesSource(self.config, wait=kept.REQUEST_WAIT)
        t0 = time.monotonic()
        code, doc = src.doc()
        self.assertLess(time.monotonic() - t0, BOUND)
        self.assertTrue(code == 200 or doc.get("pending"), (code, doc))
        for _ in range(400):
            code, doc = src.doc()
            if code == 200:
                break
            time.sleep(0.05)
        self.assertEqual(code, 200, doc)
        c = doc["counts"]
        self.assertEqual(c["open"], c["own"] + c["borrowed"] + c["kept"] + c["free"])
        real, gate = src.build, threading.Event()
        self.addCleanup(gate.set)
        src._kept.build = lambda: (gate.wait(10), real())[1]      # a read slower than a request waits
        src._kept.clock = lambda: time.time() + 60
        t0 = time.monotonic()
        code, doc = src.doc()
        self.assertLess(time.monotonic() - t0, BOUND)
        self.assertEqual(code, 200, "the last document, not a wait")
        self.assertGreater(doc["kept"]["age_seconds"], 50)

    def test_the_document_itself_is_built_inside_the_bound(self):
        src = places_source.PlacesSource(self.config)
        src.doc()
        took = []
        for _ in range(2):
            t0 = time.monotonic()
            self.assertEqual(src.build()[0], 200)
            took.append(time.monotonic() - t0)
        self.assertLess(min(took), BOUND)


class NoRecord(unittest.TestCase):
    def test_a_vault_without_the_record_is_told_and_never_a_crash(self):
        root = tempfile.mkdtemp(prefix="places-none-")
        self.addCleanup(shutil.rmtree, root, True)
        code, doc = places_source.PlacesSource(PS.config(root)).doc()
        self.assertEqual(code, 503)
        self.assertIn("no board record", doc["error"])


class Export(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="places-export-")
        self.addCleanup(shutil.rmtree, self.d, True)
        self.capacity = os.path.join(self.d, "floor", "capacity.jsonl")

    def files(self):
        class Store:
            def ledger_rows(self, lo, hi, marked=False):
                return []

            def base_rows(self, a, b):
                return []
        out = os.path.join(self.d, "out")
        base_export.write_csv(Store(), out, "2026-12-22", UTC, capacity=self.capacity)
        got = {}
        for name in os.listdir(out):
            with open(os.path.join(out, name)) as h:
                got[name] = list(csv.DictReader(h))
        return got

    def test_the_capacity_file_s_new_columns_and_an_old_line_s_are_empty_never_zero(self):
        self.assertEqual(base_export.CAPACITY_COLS[-len(NEW):], NEW)
        write(self.capacity, [v21_2_line(LO + 60), orders_line(LO + 400), places_line(LO + 700)])
        old, orders, new = self.files()["capacity-2026-12-22.csv"]
        self.assertEqual({k: old[k] for k in NEW}, dict.fromkeys(NEW, ""))
        self.assertEqual({orders[k] for k in NEW[:5]}, {""}, "a line that counted orders")
        self.assertEqual([new[k] for k in NEW], ["2", "1", "1", "2", "1", "12", "6", "41.5", "66.0", "0"])

    def test_the_day_s_events_and_place_hours(self):
        write(self.capacity, [places_line(LO + n * 600) for n in range(13)])
        entry = {"id": "swo1", "stem": "weavers", "order": "wo1", "type": "builder", "since": LO + 50}
        write(os.path.join(self.d, "floor", "subagents.jsonl"),
              [started(LO - 60, "wo2"), {"t": LO + 50, "event": "taken", "id": "swo1", "stem": "weavers", "order": "wo1", "entry": entry},
               started(LO + 60, "wo1"), {"t": LO + 90, "event": "refused", "stem": "dyers", "order": "wo3", "type": "scout", "why": "no place"}])
        got = self.files()
        self.assertEqual([(e["event"], e["agent"], e["order"], e["type"]) for e in got["place-events-2026-12-22.csv"]],
                         [("started", "weavers", "wo1", "builder"), ("refused", "dyers", "wo3", "scout")])
        hours = got["place-hours-2026-12-22.csv"]
        self.assertEqual({h["agent"] for h in hours}, {"", "weavers"})
        first = next(h for h in hours if h["agent"] == "")
        self.assertEqual((float(first["open"]), float(first["own"]), float(first["measured_minutes"])), (6, 2, 60))

    def test_a_day_s_floor_files_are_written_again_once_the_watcher_has_turned_after_it(self):
        import efficiency_source
        write(self.capacity, [])                             # v2.0.0: no halt yet, so no place-events.jsonl
        got = []
        old = base_export.write_csv
        self.addCleanup(lambda: setattr(base_export, "write_csv", old))
        base_export.write_csv = lambda store, out, day, tz, capacity=None, floor=False: got.append((day[5:], floor))
        src = efficiency_source.EfficiencySource.__new__(efficiency_source.EfficiencySource)
        src.store, src.export_dir, src.tz, src.capacity, src.turned_day = None, self.d, UTC, self.capacity, None

        def passed(now, turned):
            del got[:]
            if turned is not None:
                write(os.path.join(self.d, "floor", "place-log.json"), [{"t": turned}])
            src.export(now)
            return list(got)
        write(os.path.join(self.d, "floor", "place-log.json"), [{"t": LO - 100, "day_before": LO - 3 * 86400}])
        src.export(LO - 60)
        self.assertEqual(got, [("12-19", True), ("12-20", True), ("12-21", False)], "it stopped for days before that")
        for day in ("2026-12-17", "2026-12-18"):             # a monitor that was down for days: its own last day on
            write(os.path.join(self.d, "capacity-%s.csv" % day), [])
        src.turned_day = None
        del got[:]
        src.export(LO - 60)
        self.assertEqual([d for d, _ in got], ["12-18", "12-19", "12-20", "12-21"])
        for day in ("2026-12-17", "2026-12-18"):
            os.remove(os.path.join(self.d, "capacity-%s.csv" % day))
        os.remove(os.path.join(self.d, "floor", "place-log.json"))
        src.turned_day = None
        self.assertEqual(passed(LO - 120, None), [("12-21", False)], "no record of the places: as before")
        self.assertEqual(passed(LO - 60, LO - 100), [("12-20", True), ("12-21", False)], "at the monitor's start")
        self.assertEqual(passed(LO + 3600, None), [("12-22", False)], "a halt over midnight: nothing is late yet")
        self.assertEqual(passed(LO + 7200, LO + 7100), [("12-21", True), ("12-22", False)])
        self.assertEqual(passed(LO + 7300, LO + 7220), [("12-22", False)])
        src.turned_day = None                                # down for longer than it goes back: the newest days
        write(os.path.join(self.d, "capacity-2026-11-01.csv"), [])
        self.assertEqual([len(passed(LO + 60, LO + 30)), got[-2], got[0]],
                         [efficiency_source.LATE_DAYS + 1, ("12-21", True), ("11-21", True)])
        os.remove(os.path.join(self.d, "capacity-2026-11-01.csv"))
        self.assertEqual(passed(LO + 2 * 86400 + 60, LO + 2 * 86400), [("12-22", True), ("12-23", True), ("12-24", False)])

    def test_a_late_day_that_could_not_be_written_is_written_at_the_next_export(self):
        import efficiency_source
        for path in (self.capacity, os.path.join(self.d, "floor", "place-events.jsonl")):
            write(path, [])
        got, full = [], [True]
        old = base_export.write_csv
        self.addCleanup(lambda: setattr(base_export, "write_csv", old))

        def write_csv(store, out, day, tz, capacity=None, floor=False):
            if full[0]:
                raise OSError(28, "No space left on device")
            got.append((day[5:], floor))
        base_export.write_csv = write_csv
        src = efficiency_source.EfficiencySource.__new__(efficiency_source.EfficiencySource)
        src.store, src.export_dir, src.tz, src.capacity, src.turned_day = None, self.d, UTC, self.capacity, None
        write(os.path.join(self.d, "floor", "place-log.json"), [{"t": LO + 30}])
        src.export(LO + 60)
        full[0] = False
        src.export(LO + 120)
        src.export(LO + 180)
        self.assertEqual(got, [("12-21", True), ("12-22", False), ("12-22", False)])

    def test_a_record_moved_aside_leaves_a_finished_day_s_files_alone(self):
        import efficiency_source
        events = os.path.join(self.d, "floor", "place-events.jsonl")
        write(self.capacity, [places_line(LO + n * 600) for n in range(3)])
        write(events, [])
        write(os.path.join(self.d, "floor", "subagents.jsonl"), [started(LO + 60, "wo1")])
        before = self.files()
        out = os.path.join(self.d, "out")
        write(self.capacity, [places_line(LO + 86400 + 60)])  # begun again: nothing of the day before in it
        base_export.write_csv(None, out, "2026-12-22", UTC, capacity=self.capacity, floor=True)
        for name in ("capacity", "place-events", "place-hours"):
            with open(os.path.join(out, name + "-2026-12-22.csv")) as h:
                self.assertEqual(list(csv.DictReader(h)), before[name + "-2026-12-22.csv"])
        src = efficiency_source.EfficiencySource.__new__(efficiency_source.EfficiencySource)
        src.store, src.export_dir, src.tz, src.capacity, src.turned_day = None, out, UTC, self.capacity, None
        write(os.path.join(self.d, "floor", "place-log.json"), [{"t": LO + 86400 + 60}])
        os.remove(self.capacity)
        self.assertEqual(src.days_ended(), ([], None), "none to read: tried again at the next export")

    def test_the_day_before_s_second_writing_leaves_the_store_s_files_alone(self):
        """The store drops its ledger rows after its retention: a day's ledger is never written again from what is left."""
        write(self.capacity, [places_line(LO + 60)])
        self.files()
        out = os.path.join(self.d, "out")
        for name in os.listdir(out):
            os.unlink(os.path.join(out, name))
        base_export.write_csv(None, out, "2026-12-22", UTC, capacity=self.capacity, floor=True)
        self.assertEqual(sorted(os.listdir(out)), [n + "-2026-12-22.csv" for n in ("capacity", "place-events", "place-hours")])

    def test_a_day_of_23_or_25_hours_is_whole_and_none_is_twice(self):
        from zoneinfo import ZoneInfo
        tz = ZoneInfo("EST5EDT")
        for month, day, hours in ((3, 8, 23), (11, 1, 25), (12, 22, 24)):
            d = datetime.date(2026, month, day)
            lo, hi = base_export._bounds(d, d, tz)
            self.assertEqual((hi - lo) / 3600, hours, d)
            self.assertEqual(hi, base_export._bounds(d + datetime.timedelta(days=1), None, tz)[0])
        self.assertGreater(base_export._bounds(None, datetime.date(9999, 12, 31), UTC)[1], LO)

    def test_a_record_from_before_leaves_both_files_with_their_heads_alone(self):
        write(self.capacity, [v21_2_line(LO + 60)])
        got = self.files()
        self.assertEqual((got["place-events-2026-12-22.csv"], got["place-hours-2026-12-22.csv"]), ([], []))


class Sample(unittest.TestCase):
    def test_the_committed_sample_is_the_generator_s(self):
        with open(PS.PATH, encoding="utf-8") as h:
            self.assertEqual(h.read(), PS.text(), "run tools/places_sample.py --write")


if __name__ == "__main__":
    unittest.main()
