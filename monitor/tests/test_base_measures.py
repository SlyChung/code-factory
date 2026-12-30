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
import unittest

from test_collector_history import iso
from test_efficiency_records import DAY, T0, UTC, Toy, day

import base_measures as B
import efficiency_records as R
import history_store as H


class FullList(unittest.TestCase):
    """v15 review: the rest of K8's list, from constructed records: requirements at each day's end and as changes that
    day, goals, work orders' stages, the inspector's tests accepted and merges rerun, mail words, the kit's release."""

    def setUp(self):
        t = lambda d, h=12: T0 + d * DAY + h * 3600  # noqa: E731
        self.t = t
        rec = {
            "requirements": {
                "t4-r1": [(t(0), "written"), (t(1), "tests accepted"), (t(2), "pending"), (t(3), "passing"),
                                (t(4), "replaced")],
                "t4-r2": [(t(0), "written"), (t(1), "tests accepted"), (t(2), "pending"), (t(3), "failing")],
                "t5-r1": [(t(1), "written"), (t(2), "tests accepted"), (t(3), "owner run")]},
            "proven": [{"day": day(3), "task": "p1-t4-builders", "agent": "builders", "n": 1}],
            "goals": {"p1-clock1": [(t(0), "planned"), (t(1), "working"), (t(4), "ready for review"), (t(5), "accomplished")],
                      "p1-clock2": [(t(0), "planned")]},
            "reviewed": [(t(5, 13), "p1-clock1")],
            "accepted": [(t(1), "p1-t4-builders"), (t(2), "p1-t5-builders")],
            "gaps": [(t(1), "p1-clock1", "build", "silent", False), (t(1, 15), "p1-clock1", "build", "silent", False),
                     (t(1), "p1-clock1", "review", "interface", False), (t(4), "p1-clock1", "build", "ruling", True),
                     (t(2), "p1-clock2", "build", "other", False)],
            "reruns": [(t(3, 9), "c1"), (t(3, 10), "c2"), (t(3, 11), "c1")],
            "letters": [
                L("builders", t(1), "orchestrator", "a work package: the tests stage", ["p1-t4-builders"], 120.4, "7"),
                L("builders", t(2), "orchestrator", "a work package: the code stage", ["p1-t4-builders"], 80.2, "7"),
                L("orchestrator", t(3), "builders", "a reply", ["p1-t4-builders"], 40.0),
                L("orchestrator", t(3, 15), "builders", "a reply", ["p1-t4-builders"], 10.0),
                L("builders", t(3, 16), "orchestrator", "a work package", ["p1-t5-builders"], 50.0, "8")],
        }
        ups = [{"d": day(0), "short": "v2.14.0", "status": ""}, {"d": day(3), "short": "v2.14.2", "status": ""},
               {"d": day(3), "short": "v2.14.1", "status": ""}, {"d": day(2), "short": "v2.15.0", "status": "proposed"}]
        self.got = B.days(rec, tz=UTC, upgrades=ups, today=day(5))

    def n(self, d, measure):
        return self.got.get(day(d), {}).get(measure, 0)

    def test_design_gaps_per_goal_and_day_by_found_and_kind(self):
        # v17.1 (K1): gaps.<found>.<kind>.<goal>, on the day the note was first filed; a backfilled one marked apart
        self.assertEqual(self.n(1, "gaps.build.silent.p1-clock1"), 2)
        self.assertEqual(self.n(1, "gaps.review.interface.p1-clock1"), 1)
        self.assertEqual(self.n(2, "gaps.build.other.p1-clock2"), 1)
        self.assertEqual((self.n(4, "gaps.build.ruling.p1-clock1"), self.n(4, "gaps.backfilled.p1-clock1")), (1, 1))
        self.assertEqual(self.n(1, "gaps.backfilled.p1-clock1"), 0)

    def test_a_requirement_s_states_at_each_day_s_end(self):
        want = {0: {"written": 2}, 1: {"written": 1, "tests accepted": 2}, 2: {"tests accepted": 1, "pending": 2},
                3: {"passing": 1, "failing": 1, "owner run": 1}, 4: {"replaced": 1, "failing": 1, "owner run": 1},
                5: {"replaced": 1, "failing": 1, "owner run": 1}}
        for d, states in want.items():
            got = {k[len("requirements.state."):]: v for k, v in self.got[day(d)].items()
                   if k.startswith("requirements.state.") and k != "requirements.state.proven"}
            self.assertEqual(got, states, day(d))

    def test_a_requirement_s_changes_that_day(self):
        for d, measure, n in ((0, "written", 2), (1, "written", 1), (1, "tests accepted", 2), (2, "tests accepted", 1),
                              (2, "pending", 2), (3, "passing", 1), (3, "failing", 1), (3, "owner run", 1),
                              (4, "replaced", 1), (3, "proven", 1)):
            with self.subTest(day=d, measure=measure):
                self.assertEqual(self.n(d, "requirements." + measure), n)
        self.assertEqual(self.n(4, "requirements.passing"), 0)
        self.assertEqual([self.n(d, "requirements.state.proven") for d in (2, 3, 4)], [0, 1, 1], "proven so far")

    def test_goals_reviewed_accomplished_and_by_state(self):
        self.assertEqual((self.n(5, "goals.reviewed"), self.n(5, "goals.accomplished")), (1, 1))
        self.assertEqual((self.n(0, "goals.state.planned"), self.n(1, "goals.state.planned"), self.n(1, "goals.state.working")),
                         (2, 1, 1))
        self.assertEqual((self.n(4, "goals.state.ready for review"), self.n(5, "goals.state.accomplished")), (1, 1))

    def test_work_orders_by_stage(self):
        self.assertEqual((self.n(1, "work orders.issued"), self.n(1, "work orders.tests stage released")), (1, 1))
        self.assertEqual((self.n(2, "work orders.issued"), self.n(2, "work orders.code stage released")), (0, 1))
        self.assertEqual(self.n(3, "work orders.reported done"), 1, "the trade's first letter after its code stage")
        self.assertEqual(self.n(3, "work orders.issued"), 1, "a work package with no stage named is issued")

    def test_the_inspector_s_tests_accepted_and_merges_rerun(self):
        self.assertEqual((self.n(1, "inspector.tests accepted"), self.n(2, "inspector.tests accepted")), (1, 1))
        self.assertEqual(self.n(3, "inspector.merges rerun"), 2, "one per commit the rows were read at")

    def test_mail_words_in_total_and_by_sender(self):
        self.assertEqual(self.n(1, "letters.words"), 120)
        self.assertEqual(self.n(3, "letters.words"), 100)
        self.assertEqual((self.n(3, "letters.words.sender.builders"), self.n(3, "letters.words.sender.orchestrator")), (50, 50))

    def test_the_kit_s_release_in_force_and_days_on_it(self):
        self.assertEqual([self.n(d, "kit.release.v2.14.0") for d in range(6)], [1, 1, 1, 0, 0, 0])
        self.assertEqual([self.n(d, "kit.release.v2.14.2") for d in range(6)], [0, 0, 0, 1, 1, 1],
                         "two on one day: the later release; a proposed one is not in force")
        self.assertEqual([self.n(d, "kit.days on release") for d in range(6)], [1, 2, 3, 1, 2, 3])
        self.assertFalse(any(k.startswith("kit.release.v2.15.0") or k == "kit.release.v2.14.1" for v in self.got.values() for k in v))


def L(box, t, sender, ask, tasks, words, wo=None):
    return {"box": box, "sender": sender, "t": t, "ask": ask, "tasks": tasks, "supersedes": False, "correction": False,
            "verdict": None, "digest": False, "words": words, "wo": wo}


class LetterKinds(unittest.TestCase):
    """v17.3 (K2): letters.kind.notice, letters.kind.asks, letters.kind.unclassified per day (the kit's one notice test,
    bin/mailclosed.is_notice); letters.stem.* capped at the 20 most common a day, the rest summed as letters.stem.other."""

    def test_the_three_kinds(self):
        t = T0 + 3600
        rec = {"letters": [L("vault", t, "builders", "awareness, no action", [], 10),
                           L("vault", t, "builders", "for the record", [], 10),
                           L("vault", t, "builders", "a reply: which zone", [], 10),
                           L("vault", t, "builders", "awareness; the owner's decision on the zone", [], 10),
                           L("vault", t, "builders", "", [], 10)]}
        got = B.days(rec, tz=UTC)[day(0)]
        self.assertEqual((got["letters.kind.notice"], got["letters.kind.asks"], got["letters.kind.unclassified"]), (2, 2, 1))

    def test_the_stem_cap(self):
        t = T0 + 3600
        letters = []
        for i in range(25):
            for _ in range(25 - i):                     # stem-0 most common, stem-24 least
                letters.append(L("vault", t, "builders", "stem-%d: x" % i, [], 1))
        got = B.days({"letters": letters}, tz=UTC)[day(0)]
        stems = {k: v for k, v in got.items() if k.startswith("letters.stem.")}
        self.assertEqual(len(stems), 21, "the 20 most common, and other")
        self.assertEqual(stems["letters.stem.stem-0"], 25)
        self.assertNotIn("letters.stem.stem-20", stems)
        self.assertEqual(stems["letters.stem.other"], sum(25 - i for i in range(20, 25)))
        self.assertEqual(sum(stems.values()), len(letters))


class Measures(Toy):
    def setUp(self):
        super().setUp()
        self.got = B.days(self.rec, tz=UTC)

    def n(self, d, measure):
        return self.got.get(day(d), {}).get(measure, 0)

    def test_tasks_by_state_and_their_changes(self):
        self.assertEqual(self.n(0, "tasks.state.open"), 3)
        self.assertEqual(self.n(5, "tasks.state.held"), 1)
        self.assertEqual(self.n(5, "tasks.state.open"), 1, "p1-t2-builders still open; p1-t3-builders claimed")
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
        # v19.2 addendum (A8): each row says whether its day holds a row the ledger fault wrote (marked, left out)
        self.assertIn({"day": day(9), "measure": "tasks.done", "n": "1", "backfilled": "1", "incomplete": "0"}, base)
        with open(os.path.join(out, "ledger-%s.csv" % day(9))) as h:
            ledger = list(csv.DictReader(h))
        self.assertEqual([(r["agent"], r["activity"], r["calls"]) for r in ledger], [("builders", "code", "1")])
        code, doc = X.base_doc(self.store, "from=%s&to=%s" % (day(9), day(9)))
        self.assertEqual(code, 200)
        self.assertIn({"day": day(9), "measure": "tasks.done", "n": 1, "backfilled": True}, doc["rows"])
        code, doc = X.ledger_doc(self.store, "from=%s&to=%s" % (day(9), day(9)), tz=UTC)
        self.assertEqual((code, len(doc["rows"])), (200, 1))
        self.assertEqual(X.base_doc(self.store, "from=bad")[0], 400)
