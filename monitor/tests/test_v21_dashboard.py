"""v21 (K8): the dashboard loads, and shows the kit's whole history.

  Kept       a document built on a thread of its own: a request waits for a build at most the wait, then gets the last
             document with its age; before the first, an answer that says how long the read has run; one build at a time
  Bound      every screen fed by the board answers first inside BOUND on a board of 2,000 orders and a log of 5,000
             lines; a build slower than the bound never holds a request
  Upgrades   (repair p3) the Roadmap's upgrades carry the fields the page reads, oldest first, a day's in release order,
             with the releases each install carried
  Ledger     (repair p4) the History timeline's model changes read the whole ledger once per CACHE_SECONDS
  History    the Roadmap's history from a record with a catch-up install, a point release the same day and a verify run
             a day late (bin/tests/test_v21_install_day.py: the line carries the install's day)

    python3 -m unittest discover -s tests -p 'test_v21_dashboard.py'     (from monitor/)
"""
import datetime
import json
import os
import shutil
import tempfile
import threading
import time
import types
import unittest

from _collector_support import factory_site  # noqa: F401  (collector/ on sys.path)

import collector
import efficiency_source
import health_source as hs
import kept
import work_source

BOUND = 3.0          # the brief's: every screen's first content within 3 seconds


class Gate:
    """A build that waits for the test to let it finish; counts its runs."""

    def __init__(self, value="doc"):
        self.go, self.runs, self.value = threading.Event(), 0, value

    def __call__(self):
        self.runs += 1
        self.go.wait(10)
        return "%s-%d" % (self.value, self.runs)


class Kept(unittest.TestCase):
    def setUp(self):
        self.t = [1000.0]
        self.gate = Gate()
        self.k = kept.Kept(self.gate, max_age=10, wait=0.2, clock=lambda: self.t[0])
        self.addCleanup(self.gate.go.set)

    def timed(self):
        t0 = time.monotonic()
        got = self.k.get()
        return got, time.monotonic() - t0

    def test_before_the_first_build_the_answer_says_how_long_the_read_has_run(self):
        (value, info), took = self.timed()
        self.assertIsNone(value)
        self.assertLess(took, 1.0)
        self.t[0] += 4
        code, doc = kept.pending(self.k.get()[1], "the board", lambda: self.t[0])
        self.assertEqual((code, doc["pending"], doc["reading_for"]), (503, True, 4))
        self.assertIn("the board is being read: the read began 4 seconds ago", doc["error"])
        self.assertEqual(self.gate.runs, 1, "one build, however many ask")

    def test_an_old_document_is_served_at_once_with_its_age_while_the_next_is_built(self):
        self.gate.go.set()
        self.k.poll()
        self.assertEqual(self.k.get()[0], "doc-1")
        self.gate.go.clear()
        self.t[0] += 25
        (value, info), took = self.timed()
        self.assertEqual(value, "doc-1")
        self.assertLess(took, 1.0)
        self.assertEqual((info["age"], info["reading_since"]), (25, 1025.0))
        served = kept.stamp({"a": 1}, info)
        self.assertEqual(served["kept"]["age_seconds"], 25)
        self.assertEqual(served["kept"]["as_of"], "1970-01-01T00:16:40+00:00")
        self.gate.go.set()
        for _ in range(100):
            if self.k.last() == "doc-2":
                break
            time.sleep(0.02)
        self.assertEqual(self.k.get()[0], "doc-2")

    def test_wait_none_builds_inside_the_request_as_before(self):
        self.gate.go.set()
        k = kept.Kept(self.gate, max_age=0, wait=None, clock=lambda: self.t[0])
        self.assertEqual(k.get()[0], "doc-1")
        self.assertEqual(k.get()[0], "doc-2", "max_age 0: every request builds")

    def test_a_failed_build_is_told_and_raised_to_the_collector_s_poll(self):
        def broken():
            raise OSError("the record cannot be read")
        k = kept.Kept(broken, max_age=10, wait=0.5, clock=lambda: self.t[0])
        value, info = k.get()
        self.assertIsNone(value)
        self.assertIn("the record cannot be read", info["error"])
        self.assertIn("could not be read", kept.pending(info, "the board")[1]["error"])
        with self.assertRaises(OSError):
            k.poll()


class Bound(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import _big_board
        cls.before = factory_site.SITE
        cls.root, cls.config = _big_board.factory()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)
        factory_site.use(cls.before)

    def board(self, **kw):
        import board_sample
        import board_source
        return board_source.BoardSource(os.path.join(self.root, "vault"), board_sample.TZ,
                                        queue=os.path.join(self.root, "correspondence", "runs"), config=self.config,
                                        crew=board_sample.CREW, wait=kept.REQUEST_WAIT, **kw)

    def first(self, call):
        t0 = time.monotonic()
        code, doc = call()
        took = time.monotonic() - t0
        self.assertLess(took, BOUND)
        self.assertTrue(code == 200 or doc.get("pending"), (code, doc.get("error")))
        return code, doc

    def eventually(self, call):
        for _ in range(300):
            code, doc = call()
            if code == 200:
                return doc
            time.sleep(0.05)
        self.fail("never built: %s" % doc)

    def test_the_fixture_is_the_brief_s_size(self):
        import board
        vault = os.path.join(self.root, "vault")
        self.assertEqual((len(board.load(vault).orders), len(board.log_entries(vault))), (2000, 5000))

    def test_each_screen_s_first_answer_is_inside_the_bound(self):
        src = self.board()
        for call in (src.board_doc, src.roadmap_doc, src.design_doc):
            self.first(call)
        self.assertEqual(sorted(self.eventually(src.roadmap_doc)["sources"]), ["board"])
        work = work_source.WorkSource(self.config, wait=kept.REQUEST_WAIT)
        self.first(work.doc)
        self.assertGreaterEqual(len(self.eventually(work.doc)["orders"]), 1)

    def test_a_build_slower_than_the_bound_never_holds_a_request(self):
        src = self.board()
        real, gate = src.build, threading.Event()
        self.addCleanup(gate.set)

        def slow():
            gate.wait(10)
            return real()
        src.build = slow
        code, doc = self.first(src.board_doc)
        self.assertEqual(code, 503)
        self.assertRegex(doc["error"], r"^the board is being read: the read began \d+ seconds? ago")
        gate.set()
        self.eventually(src.board_doc)
        gate.clear()
        t = [time.time() + 60]
        src.clock = src._kept.clock = lambda: t[0]          # a minute on: the document is old
        code, doc = self.first(src.roadmap_doc)
        self.assertEqual(code, 200, "the last roadmap, not a wait")
        self.assertGreater(doc["kept"]["age_seconds"], 50)
        self.assertIsNotNone(doc["kept"]["reading_since"])

    def test_the_collector_gives_its_sources_the_request_wait(self):
        app = types.SimpleNamespace(board=None, snapshot=lambda: {}, usage_src=None)
        self.assertEqual(collector.work_of(types.SimpleNamespace(agents={}), None, app)._kept.wait, kept.REQUEST_WAIT)
        with open(collector.__file__) as h:
            text = h.read()
        self.assertIn('decisions=config.vault["decisions"], wait=kept.REQUEST_WAIT)', text)
        self.assertIn("        wait=kept.REQUEST_WAIT)", text, "the Efficiency source's too")


class Upgrades(unittest.TestCase):
    """Repair p3 (the millwright's, 2026-12-19): Health's upgrades carry short and d; the Roadmap's page reads version
    and day, and drew every install as "kit undefined, day not recorded"."""

    def work_of(self, ups):
        board = types.SimpleNamespace(roadmap_doc=lambda: (200, {"upgrades": ups}))
        app = types.SimpleNamespace(board=board, snapshot=lambda: {}, usage_src=None)
        return collector.work_of(types.SimpleNamespace(agents={}), None, app).upgrades()

    def test_the_page_s_names(self):
        got = self.work_of([{"d": "2026-12-18", "short": "v2.20.6", "name": "kit v2.20.6", "carried": []}])
        self.assertEqual(got, [{"version": "v2.20.6", "day": "2026-12-18", "carried": []}])

    def test_oldest_first_and_a_day_s_in_release_order_with_what_each_carried(self):
        ups = [{"d": "2026-12-14", "short": "v2.20.3", "carried": []},
               {"d": "2026-12-14", "short": "v2.20.2", "carried": [{"release": "v2.20.1", "title": "x"}]},
               {"d": "2026-12-10", "short": "v2.20.0", "carried": []}]
        self.assertEqual(self.work_of(ups), [
            {"version": "v2.20.0", "day": "2026-12-10", "carried": []},
            {"version": "v2.20.2", "day": "2026-12-14", "carried": ["v2.20.1"]},
            {"version": "v2.20.3", "day": "2026-12-14", "carried": []}])

    def test_no_roadmap_no_upgrades(self):
        board = types.SimpleNamespace(roadmap_doc=lambda: (503, {"error": "no vault folder"}))
        app = types.SimpleNamespace(board=board, snapshot=lambda: {}, usage_src=None)
        self.assertEqual(collector.work_of(types.SimpleNamespace(agents={}), None, app).upgrades(), [])


class Ledger(unittest.TestCase):
    """Repair p4: every History request read the whole ledger for the model changes, under the store's lock."""

    class Store:
        def __init__(self):
            self.reads = 0

        def ledger_rows(self, *a):
            self.reads += 1
            return []

        def size(self):
            return {"since": None}

        def marked_hours(self, since=None):
            return []

    def test_the_whole_ledger_is_read_once_per_cache(self):
        store, t = self.Store(), [5000.0]
        src = efficiency_source.EfficiencySource(None, None, None, {}, "owner", {}, None, datetime.timezone.utc, store,
                                                 clock=lambda: t[0])
        src.timeline()
        src.timeline()
        self.assertEqual(store.reads, 1)
        t[0] += efficiency_source.CACHE_SECONDS
        src.timeline()
        self.assertEqual(store.reads, 2)


CHANGELOG = """| Release | Tagged | Upgrade | Kind | Status |
|---|---|---|---|---|
| v2.20.4 | at the tag | Hooks under one python | monitor | proposed |
| v2.20.3 | at the tag | One sender | not mail | proposed |
| v2.20.2 | at the tag | The collector keeps running | monitor | proposed |
| v2.20.1 | at the tag | Board numbers | not mail | proposed |
| v2.20.0 | at the tag | The halt | not mail | proposed |
"""


class History(unittest.TestCase):
    """The record as the first factory's reads, invented: a backfilled start, a catch-up across a point release, a
    point release the same day, and an install whose verify ran the next day (its line carries the install's day)."""

    LINES = [
        {"at": "2026-12-10T09:00:00Z", "day": "2026-12-10", "from": None, "release": "v2.20.0", "releases": ["v2.20.0"],
         "commit": None, "downgrade": False, "backfilled": True, "dated": "note"},
        {"at": "2026-12-14T10:00:00Z", "day": "2026-12-14", "from": "v2.20.0", "release": "v2.20.2",
         "releases": ["v2.20.1", "v2.20.2"], "commit": "aaa", "downgrade": False},
        {"at": "2026-12-14T16:00:00Z", "day": "2026-12-14", "from": "v2.20.2", "release": "v2.20.3", "releases": ["v2.20.3"],
         "commit": "bbb", "downgrade": False},
        {"at": "2026-12-15T22:30:00Z", "day": "2026-12-15", "verified_day": "2026-12-16", "from": "v2.20.3",
         "release": "v2.20.4", "releases": ["v2.20.4"], "commit": "ccc", "downgrade": False},
    ]

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="roadmap-history-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.vault = os.path.join(self.tmp, "vault")
        os.makedirs(os.path.join(self.vault, "Decisions"))
        record = os.path.join(self.tmp, "_tools", "fleet", "installs.jsonl")
        os.makedirs(os.path.dirname(record))
        with open(record, "w") as h:
            h.write("".join(json.dumps(l) + "\n" for l in self.LINES))
        changelog = os.path.join(self.tmp, "CHANGELOG.md")
        with open(changelog, "w") as h:
            h.write(CHANGELOG)
        before = factory_site.SITE
        self.addCleanup(factory_site.use, before)
        factory_site.use(factory_site.Site(owner="amelia", installs=record, changelog=changelog))

    def test_every_install_on_its_day_with_what_it_carried(self):
        ups, src = hs.read_upgrades(self.vault)
        self.assertEqual(src["record_skipped"], 0)
        board = types.SimpleNamespace(roadmap_doc=lambda: (200, {"upgrades": ups}))
        app = types.SimpleNamespace(board=board, snapshot=lambda: {}, usage_src=None)
        got = collector.work_of(types.SimpleNamespace(agents={}), None, app).upgrades()
        self.assertEqual(got, [
            {"version": "v2.20.0", "day": "2026-12-10", "carried": []},
            {"version": "v2.20.2", "day": "2026-12-14", "carried": ["v2.20.1"]},
            {"version": "v2.20.3", "day": "2026-12-14", "carried": []},
            {"version": "v2.20.4", "day": "2026-12-15", "carried": []}])


if __name__ == "__main__":
    unittest.main()
