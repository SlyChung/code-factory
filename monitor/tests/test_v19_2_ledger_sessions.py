"""v19.2 addendum, A6: the ledger counts each session's own increase, and nothing else.

What the first factory saw: the ledger kept one running total per agent row, and a figure lower than the last one was
read as a new session whose whole total was this minute's use. With two sessions of one agent reporting (a restart or a
clear, the old one still sending), the row flipped between them, and every flip added a whole session's total: one
agent's minute held 18.5 billion cache reads.

  Per session   totals are kept per session id; a new session's first figure is its own, from nothing
  A dip         within one session a counter lower than the last reading adds nothing; it is counted as an anomaly
  The lane      once a newer session of an agent has started, an older one's late report moves neither the lane's
                context reading nor anything already counted; lanes_now names the newest session and its start
  The bound     one session's tokens for one minute above monitor.ledger_minute_bound (times the minutes since its last
                reading) is an anomaly, not added
  no_usage      the same rule
  Health        the anomalies, per day, agent and kind (dip, bound); nothing else reads them, nothing is woken

    python3 -m unittest discover -s tests -p 'test_v19_2_ledger_sessions.py'     (in monitor/)
"""
import json
import os
import sqlite3
import tempfile
import unittest

from _collector_support import REPO

import agent_ingest
import history_store as H
from test_collector_history import T0, iso


class Sessions(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="fm-a6-")
        self.path = os.path.join(self.dir, "state", "history.sqlite3")
        self.t = [T0]
        self.store = H.HistoryStore(self.path, iso, clock=lambda: self.t[0], repo=REPO)
        self.fleet = agent_ingest.Fleet(lambda e, d: self.store.observe(e, json.loads(json.dumps(d))), iso,
                                        clock=lambda: self.t[0])

    def tearDown(self):
        try:
            self.store.close()
        except Exception:
            pass
        import shutil
        shutil.rmtree(self.dir, ignore_errors=True)

    def at(self, dt):
        self.t[0] = T0 + dt

    def send(self, dt, **line):
        self.at(dt)
        line.setdefault("v", 1)
        self.assertEqual(self.fleet.ingest([json.dumps(line).encode("utf-8")]), "ok", line)

    def hello(self, dt, sid, agent="vault", start=True):
        self.send(dt, event="hello", session=sid, agent=agent, model="Opus", **({"start": True} if start else {}))

    def context(self, dt, sid, i, o=0, cr=0, cw=0, ctx=None, no_usage=None):
        extra = {"context_tokens": ctx, "context_limit": 400000, "context_limit_kind": "compaction"} if ctx else {
            "context_pct": 10}
        if no_usage is not None:
            extra["no_usage"] = no_usage
        self.send(dt, event="context", session=sid, tokens={"input": i, "output": o, "cache_read": cr, "cache_write": cw},
                  **extra)

    def total(self, col="input + output + cache_read + cache_write", agent="vault"):
        self.store.flush()
        con = sqlite3.connect(self.path)
        try:
            return con.execute("SELECT COALESCE(SUM(%s), 0) FROM ledger WHERE agent = ?" % col, (agent,)).fetchone()[0]
        finally:
            con.close()

    def lane(self, agent="vault"):
        self.store.flush()
        con = sqlite3.connect(self.path)
        try:
            return con.execute("SELECT context_tokens, session, session_t0 FROM lanes_now WHERE id = ?", (agent,)).fetchone()
        finally:
            con.close()


class TwoSessionsInTurn(Sessions):
    def test_each_session_adds_its_own_increase_only(self):
        self.hello(0, "s-old", start=False)                              # a long-running session: its figure a baseline
        self.context(1, "s-old", 1000, 10, 600000000)
        self.hello(60, "s-new")                                          # a restart, the old session still sending
        self.context(61, "s-new", 200, 5, 30000)
        for k in range(1, 4):                                            # they report in turn, each a little more
            self.context(60 + 20 * k, "s-old", 1000 + k, 10, 600000000 + 1000 * k)
            self.context(70 + 20 * k, "s-new", 200 + 10 * k, 5, 30000 + 500 * k)
        own_old = 3 + 3000                                               # +1 input and +1000 cache reads, three times
        own_new = 200 + 5 + 30000 + 30 + 1500
        self.assertEqual(self.total(), own_old + own_new)

    def test_an_older_session_moves_neither_the_lane_nor_the_count(self):
        self.hello(0, "s-old")
        self.context(1, "s-old", 100, 1, 5000000, ctx=380000)
        self.hello(60, "s-new")
        self.context(61, "s-new", 50, 1, 20000, ctx=21000)
        before = self.total()
        self.context(65, "s-old", 100, 1, 5000000, ctx=380000)          # a late repeat of the old session's figures
        self.assertEqual(self.total(), before)
        ctx, sid, t0 = self.lane()
        self.assertEqual((ctx, sid), (21000, "s-new"))
        self.assertAlmostEqual(t0, T0 + 60)


class Dips(Sessions):
    def test_a_counter_one_token_lower_adds_nothing_and_is_an_anomaly(self):
        self.hello(0, "s-1")
        self.context(1, "s-1", 500, 50, 4000000)
        before = self.total()
        self.context(30, "s-1", 500, 50, 3999999)                       # one counter dips by one token
        self.assertEqual(self.total(), before)
        self.context(40, "s-1", 510, 50, 4000100)                       # and later rises: only the rise past the high mark
        self.assertEqual(self.total(), before + 10 + 100)
        kinds = [(a["agent"], a["kind"], a["n"]) for a in self.store.anomalies(H.datetime.timezone.utc)]
        self.assertEqual(kinds, [("vault", "dip", 1)])

    def test_no_usage_follows_the_same_rule(self):
        self.hello(0, "s-1")
        self.context(1, "s-1", 10, 1, no_usage=3)
        self.context(20, "s-1", 11, 1, no_usage=2)                       # a dip: nothing
        self.context(30, "s-1", 12, 1, no_usage=4)
        self.assertEqual(self.total("no_usage"), 3 + 1)


class AClear(Sessions):
    def test_the_ledger_gains_the_new_session_and_none_of_the_old_again(self):
        self.hello(0, "s-1")
        self.context(1, "s-1", 100, 10, 2000000)
        self.context(30, "s-1", 150, 20, 2400000)
        old = self.total()
        self.send(40, event="bye", session="s-1")                       # the mod at a clear: the old session ends
        self.hello(41, "s-2")                                            # and a new one starts
        self.context(45, "s-2", 30, 3, 18000)
        self.assertEqual(self.total(), old + 30 + 3 + 18000)

    def test_a_clear_with_the_old_session_still_reporting(self):
        self.hello(0, "s-1")
        self.context(1, "s-1", 100, 10, 2000000, ctx=300000)
        self.hello(41, "s-2")
        self.context(45, "s-2", 30, 3, 18000, ctx=19000)
        self.context(50, "s-1", 100, 10, 2000000, ctx=300000)
        self.context(55, "s-2", 40, 3, 19000, ctx=20000)
        self.assertEqual(self.total(), 100 + 10 + 2000000 + 30 + 3 + 18000 + 10 + 1000)
        self.assertEqual(self.lane()[:2], (20000, "s-2"))


class TheBound(Sessions):
    def test_a_minute_above_the_bound_is_an_anomaly_not_added(self):
        self.store.minute_bound = 50000000
        self.hello(0, "s-1")
        self.context(1, "s-1", 100, 10, 1000000)
        before = self.total()
        self.context(50, "s-1", 100, 10, 1000000 + 18500000000)          # the first factory's shape: billions in a minute
        self.assertEqual(self.total(), before)
        self.assertIn(("vault", "bound"), [(a["agent"], a["kind"]) for a in self.store.anomalies(H.datetime.timezone.utc)])
        self.context(70, "s-1", 110, 10, 1000000 + 18500000000 + 5000)   # counting goes on from the new reading
        self.assertEqual(self.total(), before + 10 + 5000)

    def test_a_long_gap_earns_its_minutes(self):
        self.store.minute_bound = 1000000
        self.hello(0, "s-1")
        self.context(1, "s-1", 100, 10, 100000)
        before = self.total()
        self.context(1 + 600, "s-1", 100, 10, 100000 + 8000000)          # ten minutes since its last reading: 10 x bound
        self.assertEqual(self.total(), before + 8000000)

    def test_the_default_is_a_setting(self):
        self.assertEqual(H.LEDGER_MINUTE_BOUND, self.store.minute_bound)
        s = H.HistoryStore(":memory:", iso, clock=lambda: self.t[0], minute_bound=123)
        self.assertEqual(s.minute_bound, 123)
        s.close()


class Upgrade(Sessions):
    def test_a_running_factory_counts_no_live_session_s_total_on_the_first_poll(self):
        # the monitor restarts at the upgrade: its sessions re-send hello without `start`; their totals are baselines
        for n, sid in (("vault", "s-v"), ("orchestrator", "s-o")):
            self.hello(0, sid, agent=n, start=False)
            self.context(5, sid, 9000000, 400000, 800000000)
        self.assertEqual(self.total(agent="vault") + self.total(agent="orchestrator"), 0)
        self.context(70, "s-v", 9000010, 400001, 800000100)
        self.assertEqual(self.total(agent="vault"), 111)


if __name__ == "__main__":
    unittest.main()
