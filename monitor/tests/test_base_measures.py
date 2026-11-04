"""Base measures (v15, K8): a daily count of everything the records hold, kept, so a count over time is a lookup.
collector/base_measures.py on the toy factory of test_efficiency_records, and the store's base_days, exports and backfill.

  Days       tasks by state and their changes (opened, claimed, held, proposed done, done, parked, resumed, done not
             accepted), requirements proven, letters by stem / sender / recipient and corrections, run requests filed,
             run, failed and denied, commits and reverts per crew repository, session starts per agent, the meter
  Store      base_days kept whatever the retention; first start fills back as far as the records reach, each day marked
             backfilled; the ledger's first start copies the history's usage, marked weighted only
  Export     GET /api/ledger and /api/base, and a daily CSV of both in the factory's tools folder
  Privacy    counts and names only: no subject, path, title or body
"""
import csv
import json
import os
import sqlite3

from test_collector_history import iso
from test_efficiency_records import DAY, T0, UTC, Toy, day

import base_measures as B
import efficiency_records as R
import history_store as H


class Measures(Toy):
    def setUp(self):
        super().setUp()
        self.got = B.days(self.rec, tz=UTC)

    def n(self, d, measure):
        return self.got.get(day(d), {}).get(measure, 0)

    def test_tasks_by_state_and_their_changes(self):
        self.assertEqual(self.n(0, "tasks.state.open"), 3)
        self.assertEqual(self.n(5, "tasks.state.held"), 1)
        self.assertEqual(self.n(5, "tasks.state.open"), 1, "clock-t2 still open; clock-t3 claimed")
        self.assertEqual(self.n(9, "tasks.state.done"), 3)
        for d, measure in ((2, "tasks.claimed"), (3, "tasks.proposed done"), (4, "tasks.done not accepted"), (5, "tasks.parked"),
                           (6, "tasks.resumed"), (8, "tasks.done"), (9, "tasks.done")):
            with self.subTest(measure=measure, day=d):
                self.assertGreaterEqual(self.n(d, measure), 1)
        self.assertEqual(self.n(4, "tasks.opened"), 1, "back to open after done not accepted")

    def test_requirements_proven(self):
        self.assertEqual((self.n(7, "requirements.proven"), self.n(8, "requirements.proven"), self.n(9, "requirements.proven")),
                         (1, 2, 1))

    def test_letters_by_stem_sender_and_recipient_and_corrections(self):
        self.assertEqual(self.n(2, "letters.stem.a work package"), 1)
        self.assertEqual(self.n(3, "letters.sender.inspector"), 1)
        self.assertEqual(self.n(3, "letters.recipient.orchestrator"), 2)
        self.assertEqual(self.n(3, "inspector.inspections asked"), 1)
        self.assertEqual(self.n(3, "inspector.tests rejected"), 1)
        self.assertEqual(self.n(5, "letters.corrections"), 1)

    def test_run_requests(self):
        self.assertEqual((self.n(5, "runs.failed"), self.n(5, "runs.denied"), self.n(6, "runs.run")), (1, 1, 1))

    def test_commits_and_reverts_per_crew_repository(self):
        self.assertEqual((self.n(7, "commits.store"), self.n(7, "reverts.store")), (3, 1))

    def test_counts_and_names_only(self):
        text = json.dumps(self.got)
        for needle in ("CANARY", self.root, "one commit per tick"):
            self.assertNotIn(needle, text)


class Store(Toy):
    def setUp(self):
        super().setUp()
        self.path = os.path.join(self.root, "state", "history.sqlite3")
        self.t = [T0 + 10 * DAY]
        self.store = H.HistoryStore(self.path, iso, clock=lambda: self.t[0], retention_days=1)

    def tearDown(self):
        self.store.close()

    def rows(self, sql):
        self.store.flush()
        con = sqlite3.connect(self.path)
        try:
            return con.execute(sql).fetchall()
        finally:
            con.close()

    def test_the_first_fill_goes_back_as_far_as_the_records_and_is_marked(self):
        self.store.record_base(B.days(self.rec, tz=UTC), today=day(10))
        got = dict(((d, m), (n, bf)) for d, m, n, bf in self.rows("SELECT day, measure, n, backfilled FROM base_days"))
        self.assertEqual(got[(day(8), "tasks.done")], (1, 1), "a day before the first fill: backfilled")
        self.store.record_base(B.days(self.rec, tz=UTC), today=day(10))     # a later pass: today's counts rewritten
        self.assertEqual(self.rows("SELECT COUNT(*) FROM base_days WHERE day = '%s'" % day(8))[0][0],
                         self.rows("SELECT COUNT(DISTINCT measure) FROM base_days WHERE day = '%s'" % day(8))[0][0])

    def test_base_days_and_the_ledger_are_kept_whatever_the_retention(self):
        self.store.record_base(B.days(self.rec, tz=UTC), today=day(10))
        self.t[0] = T0 + 400 * DAY
        self.store.prune()
        self.assertGreater(self.rows("SELECT COUNT(*) FROM base_days")[0][0], 0)

    def test_the_ledger_s_first_start_copies_the_history_s_usage_weighted_only(self):
        self.store.close()
        con = sqlite3.connect(self.path)
        con.execute("INSERT INTO agents(id, kind, parent, name, model) VALUES ('pipeworks', 'trade', NULL, 'pipeworks', 'Sonnet')")
        con.execute("INSERT INTO usage(minute, agent, w) VALUES (?, 'pipeworks', 900)", (int((T0 + 9 * DAY) // 60),))
        con.execute("DELETE FROM meta WHERE k = 'ledger_backfilled'")
        con.commit()
        con.close()
        self.store = H.HistoryStore(self.path, iso, clock=lambda: self.t[0], retention_days=1)
        self.assertEqual(self.rows("SELECT agent, model, activity, weighted_only, w FROM ledger"),
                         [("pipeworks", "Sonnet", "other", 1, 900)])
        self.store.close()
        self.store = H.HistoryStore(self.path, iso, clock=lambda: self.t[0], retention_days=1)
        self.assertEqual(len(self.rows("SELECT * FROM ledger")), 1, "copied once")

    def test_the_export(self):
        import base_export as X
        self.store.record_base(B.days(self.rec, tz=UTC), today=day(10))
        self.store.observe("tool_call", {"id": "builders", "t": iso(T0 + 9 * DAY), "tool": "Edit", "activity": "code"})
        out = os.path.join(self.root, "_tools", "monitor", "export")
        X.write_csv(self.store, out, day(9), tz=UTC)
        with open(os.path.join(out, "base-%s.csv" % day(9))) as h:
            base = list(csv.DictReader(h))
        self.assertIn({"day": day(9), "measure": "tasks.done", "n": "1", "backfilled": "1"}, base)
        with open(os.path.join(out, "ledger-%s.csv" % day(9))) as h:
            ledger = list(csv.DictReader(h))
        self.assertEqual([(r["agent"], r["activity"], r["calls"]) for r in ledger], [("builders", "code", "1")])
        code, doc = X.base_doc(self.store, "from=%s&to=%s" % (day(9), day(9)))
        self.assertEqual(code, 200)
        self.assertIn({"day": day(9), "measure": "tasks.done", "n": 1, "backfilled": True}, doc["rows"])
        code, doc = X.ledger_doc(self.store, "from=%s&to=%s" % (day(9), day(9)), tz=UTC)
        self.assertEqual((code, len(doc["rows"])), (200, 1))
        self.assertEqual(X.base_doc(self.store, "from=bad")[0], 400)
