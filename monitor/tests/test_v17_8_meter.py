"""v17.8 (K1, items 2 to 5): the meter counts every session, and says when it cannot (claude_code_dev's V17.8 brief).

  Dropped       a line the plugin could not send is counted there; the count (`dropped`, cumulative per session) rides
                the next line it sends, on any event; the agent carries it and Health lists it
  Not counted   a session with tool calls in the last hour and no token change in that hour (its first call there at
                least NOT_COUNTED_GRACE old); Health lists each with the time its last usage arrived; it clears when
                usage returns
  Undercounted  the Efficiency view's agent row and the "By release" row, where the window holds tool calls in an hour
                of that agent's with no tokens, carry the share of calls that had none
  No backfill   nothing is invented for the missing hours: the rows stay as recorded and marked
"""
import datetime
import json
import os
import shutil
import tempfile
import unittest

from _collector_support import REPO, Clock, Http, Tree, ev, hello

import agent_ingest
import efficiency
import history_store as H
from test_collector_history import T0, agent, iso

UTC = datetime.timezone.utc


def toks(i, o, cr=0, cw=0):
    return {"input": i, "output": o, "cache_read": cr, "cache_write": cw}


class Store(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="flw-")
        self.t = [T0]
        self.store = H.HistoryStore(os.path.join(self.dir, "h.sqlite3"), iso, clock=lambda: self.t[0], repo=REPO)
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.addCleanup(self.store.close)

    def see(self, dt, aid="vault", **kw):
        self.t[0] = T0 + dt
        self.store.observe("agent", agent(aid, t=T0 + dt, **kw))

    def call(self, dt, aid="vault"):
        self.t[0] = T0 + dt
        self.store.observe("tool_call", {"id": aid, "t": iso(T0 + dt), "tool": "Edit", "activity": "code"})

    def at(self, dt):
        self.t[0] = T0 + dt
        return self.store.not_counted(UTC)


class NotCounted(Store):
    def blind_hour(self):
        """The vault's usage last changed at +60 s (its totals then passed what the plugin sent); then an hour of calls."""
        self.see(0, tokens=toks(0, 0))
        self.call(30)
        self.see(60, tokens=toks(100, 10))
        for m in range(5, 75, 5):
            self.call(m * 60)
            self.see(m * 60 + 5, tokens=toks(100, 10))      # the same totals: no change

    def test_an_hour_of_calls_with_no_token_change_is_not_counted(self):
        self.blind_hour()
        got = self.at(75 * 60)
        self.assertEqual([(r["agent"], r["sub"]) for r in got], [("vault", "")])
        self.assertEqual(got[0]["last_usage"], datetime.datetime.fromtimestamp(T0 + 60, UTC).strftime("%Y-%m-%dT%H:%M"))
        self.assertEqual(got[0]["calls"], 12, "the calls of the last hour")

    def test_it_clears_when_usage_returns(self):
        self.blind_hour()
        self.call(76 * 60)
        self.see(76 * 60 + 5, tokens=toks(200, 20))
        self.assertEqual(self.at(77 * 60), [])

    def test_an_agent_whose_usage_arrives_is_never_listed(self):
        self.see(0, aid="parcels", tokens=toks(0, 0))
        for m in range(5, 75, 5):
            self.call(m * 60, aid="parcels")
            self.see(m * 60 + 5, aid="parcels", tokens=toks(m, m))
        self.assertEqual(self.at(75 * 60), [])

    def test_a_first_call_moments_ago_is_not_yet_a_gap(self):
        self.see(0, tokens=toks(100, 10))
        self.see(30, tokens=toks(100, 10))
        self.call(4 * 3600)                                  # a call after hours idle; its usage not yet arrived
        self.assertEqual(self.at(4 * 3600 + 60), [])

    def test_a_session_never_counted_says_never(self):
        for m in range(0, 70, 5):
            self.call(m * 60)
        got = self.at(70 * 60)
        self.assertEqual([(r["agent"], r["last_usage"]) for r in got], [("vault", None)])


class Undercounted(unittest.TestCase):
    TW = dict(H.TOKEN_WEIGHT)
    MW = dict({k.lower(): v for k, v in H.MODEL_WEIGHT.items()}, default=H.DEFAULT_MODEL_WEIGHT)

    def row(self, minute, agent_, calls=0, i=0, o=0, cr=0, sub=""):
        return {"minute": minute, "agent": agent_, "sub": sub, "model": "Opus", "activity": "code", "task": "",
                "input": i, "output": o, "cache_read": cr, "cache_write": 0, "calls": calls, "starts": 0,
                "weighted_only": 0, "w": 0, "estimated": 1, "no_usage": 0}

    def sample_day(self):
        """A sample day: the vault counted for its first hour (10 calls with tokens), then three hours of calls with
        none (30 calls); a trade counted throughout."""
        base = int(T0 // 3600) * 60                     # a whole hour, in minutes
        rows = []
        for h in range(4):
            for m in range(0, 60, 6):
                rows.append(self.row(base + h * 60 + m, "vault", calls=1, **({"i": 5, "o": 1} if h == 0 else {})))
                rows.append(self.row(base + h * 60 + m + 1, "parcels", calls=1, i=3, o=1))
        return base, rows

    def figures(self, rows, upgrades=()):
        now = (rows[-1]["minute"] + 1) * 60.0
        return efficiency.figures(rows, {}, [], self.TW, self.MW, now=now, tz=UTC, week_start=now - 7 * 86400,
                                  upgrades=upgrades)

    def test_the_agent_row_carries_the_share_of_calls_without_tokens(self):
        base, rows = self.sample_day()
        doc = self.figures(rows)
        by = {a["agent"]: a for a in doc["agents"]}
        self.assertAlmostEqual(by["vault"]["undercounted"], 30 / 40)
        self.assertIsNone(by["parcels"]["undercounted"], "a counted agent carries no mark")

    def test_the_release_row_carries_it_too(self):
        base, rows = self.sample_day()
        day = datetime.datetime.fromtimestamp(base * 60, UTC).date().isoformat()
        doc = self.figures(rows, upgrades=[{"short": "v17.7", "d": day, "source": "install",
                                            "at": datetime.datetime.fromtimestamp(base * 60 - 60, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}])
        rel = doc["releases"][0]
        self.assertAlmostEqual(rel["undercounted"], 30 / 80)
        self.assertAlmostEqual({a["agent"]: a["undercounted"] for a in rel["by_agent"]}["vault"], 30 / 40)

    def test_nothing_is_backfilled(self):
        base, rows = self.sample_day()
        doc = self.figures(rows)
        vault = {a["agent"]: a for a in doc["agents"]}["vault"]
        self.assertEqual(vault["weighted"], sum(efficiency.weigh(r, self.TW, self.MW) for r in rows if r["agent"] == "vault"),
                         "the missing hours add nothing")


class Ingest(unittest.TestCase):
    def setUp(self):
        self.tree = Tree()
        self.addCleanup(self.tree.close)
        self.tree.write_meter()

    def test_dropped_is_taken_on_any_event_and_reaches_the_agent(self):
        app = self.tree.app(clock=Clock(T0))
        app.fleet.ingest([json.dumps(o).encode() for o in (
            hello("vault"), ev("tool", tool="Read", dropped=3))])
        a = next(x for x in app.snapshot()["agents"] if x["id"] == "vault")
        self.assertEqual(a["dropped"], 3)
        app.fleet.ingest([json.dumps(ev("ping", dropped=5)).encode()])
        a = next(x for x in app.snapshot()["agents"] if x["id"] == "vault")
        self.assertEqual(a["dropped"], 5, "the count is the session's, cumulative")

    def test_a_bad_count_is_dropped_never_the_line(self):
        ev_, fields = agent_ingest.parse_line(json.dumps(ev("tool", tool="Read", dropped=-1)).encode())
        self.assertEqual((ev_, "dropped" in fields), ("tool", False))

    def test_health_lists_dropped_lines_and_sessions_not_counted(self):
        clock = Clock(T0)
        store = H.HistoryStore(":memory:", iso, clock=clock)
        corr = tempfile.mkdtemp(prefix="flw-corr-")
        self.addCleanup(shutil.rmtree, corr, True)
        app = self.tree.app(clock=clock, history=store, health_dir=corr)
        app.fleet.ingest([json.dumps(o).encode() for o in (
            hello("vault"), ev("context", context_pct=5, tokens={"input": 1, "output": 1}),
            ev("context", context_pct=5, tokens={"input": 9, "output": 2}))])
        for m in range(5, 70, 5):
            clock.t = T0 + m * 60
            app.fleet.ingest([json.dumps(ev("tool", tool="Read", dropped=m // 5)).encode()])
        store.flush()
        h = Http(app)
        self.addCleanup(h.close)
        code, doc = h.get_json("/api/health")
        self.assertEqual(code, 200, doc)
        self.assertEqual(doc["meter_dropped"], [{"agent": "vault", "n": 13}])
        self.assertEqual([(r["agent"], r["sub"]) for r in doc["not_counted"]], [("vault", "")])


if __name__ == "__main__":
    unittest.main()
