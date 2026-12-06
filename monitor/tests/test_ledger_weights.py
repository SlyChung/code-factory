"""v16.7 (K2): the ledger counts every call, and `w` is filled (claude_code_dev's V16.7-BRIEF).

  Weight    every ledger row carries `w`, its weighted tokens from the price ratios (cache read 0.1, cache write 1.25,
            input 1, output 5; the model's weight, Opus 5 to Sonnet's 3), never left at 0: the live ledger never wrote
            it, so the owner's three days read w = 0 on every row. A row is marked estimated (`estimated` 1) until the meter's
            fit covers its time; Efficiency then marks it fitted and says how many are which
  No usage  a request the plugin saw with no usage reaches the ledger as such (`no_usage`), never as a call with zero
            tokens; Health shows "calls without tokens" per agent per day
  Export    the daily CSV carries `w`, `estimated` and `no_usage`
"""
import csv
import datetime
import os
import sqlite3
import tempfile
import unittest

from _collector_support import REPO, Clock, Http, Tree

import base_export
import history_store as H
from test_collector_history import T0, agent, iso


def toks(i, o, cr=0, cw=0):
    return {"input": i, "output": o, "cache_read": cr, "cache_write": cw}


class Store(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="flw-")
        self.path = os.path.join(self.dir, "state", "history.sqlite3")
        self.t = [T0]
        self.store = H.HistoryStore(self.path, iso, clock=lambda: self.t[0], repo=REPO)
        self.addCleanup(self.close)

    def close(self):
        try:
            self.store.close()
        except Exception:
            pass
        import shutil
        shutil.rmtree(self.dir, ignore_errors=True)

    def see(self, dt, aid="vault", **kw):
        self.t[0] = T0 + dt
        self.store.observe("agent", agent(aid, t=T0 + dt, **kw))

    def call(self, dt, activity="code", aid="vault"):
        self.t[0] = T0 + dt
        self.store.observe("tool_call", {"id": aid, "t": iso(T0 + dt), "tool": "Edit", "activity": activity})

    def rows(self, cols):
        self.store.flush()
        con = sqlite3.connect(self.path)
        try:
            return con.execute("SELECT %s FROM ledger ORDER BY minute, agent, activity" % cols).fetchall()
        finally:
            con.close()


class Weight(Store):
    def test_a_day_with_no_meter_samples_still_has_w_from_the_price_ratios_marked_estimated(self):
        self.see(0, tokens=toks(0, 0))
        self.call(10)
        self.see(20, tokens=toks(100, 10, 1000, 40))     # Opus: (100 + 50 + 100 + 80) x 5 (v19.6: a 1h write, 2)
        self.call(70, aid="parcels")
        self.see(80, aid="parcels", model="Sonnet", tokens=toks(0, 0))
        self.see(90, aid="parcels", model="Sonnet", tokens=toks(10, 2))   # Sonnet: (10 + 10) x 3
        got = {(a, act): (w, estimated) for a, act, w, estimated in self.rows("agent, activity, w, estimated") if w}
        self.assertEqual(got[("vault", "code")], (1650, 1))
        self.assertEqual(got[("parcels", "code")], (60, 1))
        self.assertEqual(self.store.meter_samples(), [], "no meter sample at all")

    def test_a_row_the_meter_s_fit_covers_is_marked_fitted(self):
        self.see(0, tokens=toks(0, 0))
        self.call(10)
        self.see(20, tokens=toks(100, 10))
        self.call(4000)
        self.see(4010, tokens=toks(200, 20))
        self.store.flush()
        self.store.mark_fitted(T0, T0 + 3600)
        estimated = {m * 60 - T0 < 3600: e for m, e in self.rows("minute, estimated")}
        self.assertEqual(estimated, {True: 0, False: 1}, "fitted inside the fit's span, estimated after it")


class NoUsage(Store):
    def test_requests_without_usage_reach_the_ledger_as_such(self):
        self.see(0, tokens=toks(0, 0))
        self.call(10)
        self.see(20, tokens=toks(0, 0), no_usage=2)
        self.see(30, tokens=toks(0, 0), no_usage=5)
        got = sum(n for (n,) in self.rows("no_usage"))
        self.assertEqual(got, 5, "each increase, from none")

    def test_a_first_figure_is_a_baseline_and_a_drop_adds_nothing(self):
        self.see(0, tokens=toks(0, 0), no_usage=4)        # may predate a collector restart: never counted twice
        self.see(10, tokens=toks(0, 0), no_usage=1)       # v19.2 (A6): a dip is never a new session; it adds nothing
        self.see(20, tokens=toks(0, 0), no_usage=6)       # and counting goes on past the high mark
        self.assertEqual(sum(n for (n,) in self.rows("no_usage")), 2)

    def test_a_day_s_calls_without_tokens_per_agent(self):
        self.see(0, tokens=toks(0, 0))
        self.call(10)
        self.see(20, tokens=toks(0, 0), no_usage=3)
        self.see(25, aid="inspector", tokens=toks(0, 0))
        self.see(30, aid="inspector", tokens=toks(0, 0), no_usage=1)
        self.store.flush()
        day = datetime.datetime.fromtimestamp(T0, datetime.timezone.utc).date().isoformat()
        self.assertEqual(self.store.calls_without_tokens(datetime.timezone.utc),
                         [{"day": day, "agent": "inspector", "n": 1}, {"day": day, "agent": "vault", "n": 3}])


class Export(Store):
    def test_the_csv_carries_w_the_estimate_s_mark_and_no_usage(self):
        self.see(0, tokens=toks(0, 0))
        self.call(10)
        self.see(20, tokens=toks(100, 10), no_usage=1)
        self.store.flush()
        out = os.path.join(self.dir, "export")
        day = datetime.datetime.fromtimestamp(T0, datetime.timezone.utc).date().isoformat()
        base_export.write_csv(self.store, out, day, datetime.timezone.utc)
        with open(os.path.join(out, "ledger-%s.csv" % day)) as h:
            rows = list(csv.DictReader(h))
        self.assertTrue({"w", "estimated", "no_usage"} <= set(rows[0]))
        coded = [r for r in rows if r["activity"] == "code"][0]
        self.assertEqual((coded["w"], coded["estimated"], coded["no_usage"]), ("750", "1", "1"))


class Ingest(unittest.TestCase):
    def test_a_context_line_s_no_usage_reaches_the_agent(self):
        import json
        from _collector_support import ev, hello
        t = Tree()
        self.addCleanup(t.close)
        t.write_meter()
        app = t.app(clock=Clock(T0))
        app.fleet.ingest([json.dumps(o).encode() for o in (
            hello("vault"), ev("context", context_pct=5, tokens={"input": 1, "output": 1}, no_usage=3))])
        a = next(x for x in app.snapshot()["agents"] if x["id"] == "vault")
        self.assertEqual(a["no_usage"], 3)


class Served(unittest.TestCase):
    def test_health_shows_calls_without_tokens_per_agent_per_day(self):
        import json
        from _collector_support import ev, hello
        t = Tree()
        self.addCleanup(t.close)
        t.write_meter()
        clock = Clock(T0)
        store = H.HistoryStore(":memory:", iso, clock=clock)
        corr = tempfile.mkdtemp(prefix="flw-corr-")
        self.addCleanup(__import__("shutil").rmtree, corr, True)
        app = t.app(clock=clock, history=store, health_dir=corr)
        app.fleet.ingest([json.dumps(o).encode() for o in (
            hello("vault"), ev("context", context_pct=5, tokens={"input": 0, "output": 0}),
            ev("context", context_pct=5, tokens={"input": 0, "output": 0}, no_usage=4))])
        store.flush()
        h = Http(app)
        self.addCleanup(h.close)
        code, doc = h.get_json("/api/health")
        self.assertEqual(code, 200, doc)
        self.assertEqual([(r["agent"], r["n"]) for r in doc["calls_without_tokens"]], [("vault", 4)])


if __name__ == "__main__":
    unittest.main()


class Efficiency(unittest.TestCase):
    """The Efficiency source marks fitted the rows its meter fit covers, and its document says how many rows are
    fitted and how many estimated."""

    def test_the_fit_s_rows_are_marked_fitted_and_counted(self):
        import efficiency_source as ES
        t = [T0]
        store = H.HistoryStore(":memory:", iso, clock=lambda: t[0])
        resets = T0 + 6 * 86400.0
        store.observe("agent", agent("vault", t=T0, tokens=toks(0, 0)))
        for i in range(12):                                     # an hour a reading; the fleet spends between them
            t[0] = T0 + i * 3600 + 60
            store.observe("tool_call", {"id": "vault", "t": iso(t[0]), "tool": "Edit", "activity": "code"})
            store.observe("agent", agent("vault", t=t[0], tokens=toks(1000 * (i + 1), 100 * (i + 1))))
            store.record_usage(T0 + (i + 1) * 3600, 1.0 + i * (0.5 + 0.01 * (i % 3)), "meter", resets)
        t[0] = T0 + 30 * 3600                                    # after the last reading: not covered
        store.observe("tool_call", {"id": "vault", "t": iso(t[0]), "tool": "Edit", "activity": "code"})
        store.observe("agent", agent("vault", t=t[0], tokens=toks(20000, 2000)))
        store.flush()
        src = ES.EfficiencySource(None, None, None, {"vault": "vault"}, None, {}, None, datetime.timezone.utc, store,
                                  clock=lambda: T0 + 31 * 3600, week_start=lambda: T0)
        src.records = {"active": {}, "rework_from": {}, "proven": [], "tasks_done": [], "mistakes": [], "history": {},
                       "done": {}}
        src.read_at = T0 + 31 * 3600
        code, doc = src.doc("")
        self.assertEqual(code, 200, doc)
        self.assertIsNotNone(doc["fit"]["slope"], doc["fit"])
        rows = store.ledger_rows()
        before = [r["estimated"] for r in rows if r["minute"] * 60 < T0 + 3600 and r["w"]]
        inside = [r["estimated"] for r in rows if T0 + 3600 <= r["minute"] * 60 < T0 + 12 * 3600 + 60 and r["w"]]
        after = [r["estimated"] for r in rows if r["minute"] * 60 >= T0 + 30 * 3600 and r["w"]]
        self.assertTrue(inside and set(inside) == {0}, inside)
        self.assertEqual(set(before), {1}, "spent before the first reading the fit read: estimated")
        self.assertEqual(set(after), {1}, "after the last: estimated")
        self.assertEqual(doc["weights_rows"], {"fitted": sum(1 for r in rows if r["estimated"] == 0),
                                               "estimated": sum(1 for r in rows if r["estimated"] == 1)})


class Upgrade(unittest.TestCase):
    def test_a_ledger_made_before_gains_the_columns_and_its_w_is_filled_once(self):
        d = tempfile.mkdtemp(prefix="flw-up-")
        self.addCleanup(__import__("shutil").rmtree, d, True)
        state = os.path.join(d, "state")
        os.makedirs(state, mode=0o700)
        path = os.path.join(state, "history.sqlite3")
        con = sqlite3.connect(path)
        con.executescript("""
            CREATE TABLE ledger(minute INTEGER NOT NULL, agent TEXT NOT NULL, sub TEXT NOT NULL,
                model TEXT NOT NULL, activity TEXT NOT NULL, task TEXT NOT NULL,
                input INTEGER NOT NULL DEFAULT 0, output INTEGER NOT NULL DEFAULT 0,
                cache_read INTEGER NOT NULL DEFAULT 0, cache_write INTEGER NOT NULL DEFAULT 0,
                calls INTEGER NOT NULL DEFAULT 0, starts INTEGER NOT NULL DEFAULT 0,
                weighted_only INTEGER NOT NULL DEFAULT 0, w INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY(minute, agent, sub, model, activity, task)) WITHOUT ROWID;
            INSERT INTO ledger(minute, agent, sub, model, activity, task, input, output, cache_read, cache_write, calls)
                VALUES (1000, 'vault', '', 'Sonnet', 'code', '', 10, 2, 100, 0, 3);
        """)
        con.commit()
        con.close()
        os.chmod(path, 0o600)
        store = H.HistoryStore(path, iso, clock=lambda: T0, repo=REPO)
        self.addCleanup(store.close)
        row = store.ledger_rows()[0]
        self.assertEqual((row["w"], row["estimated"], row["no_usage"]), (90, 1, 0), "(10 + 10 + 10) x 3")
