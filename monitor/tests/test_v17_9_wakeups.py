"""v17.9 (K3): wake-ups that did nothing (claude_code_dev's V17.9 brief).

  wake-up    a turn of an agent's main session that starts after it was idle: from idle to working, until idle again
  did        the plugin marks a tool call `did: true` when it wrote a file outside handled/, sent a letter or committed
             (monitor/mod/lib/activity.js); a turn did nothing when none of its calls (its subagents' included) did
  cost       the weighted tokens spent in a turn that did nothing (its subagents' included), and their share of the
             agent's (and the fleet's) weighted tokens; a row marked undercounted (v17.8) shows the counts, no cost
  Efficiency per agent and for the fleet; the "By release" table's share; the daily CSV wakeups-<day>.csv
"""
import csv
import datetime
import json
import os
import shutil
import tempfile
import unittest

from _collector_support import REPO, Clock, Tree, ev, hello

import base_export
import efficiency
import history_store as H
from test_collector_history import T0, agent, iso

UTC = datetime.timezone.utc


def toks(i, o=0):
    return {"input": i, "output": o, "cache_read": 0, "cache_write": 0}


class Store(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="flw-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.t = [T0]
        self.store = H.HistoryStore(os.path.join(self.dir, "h.sqlite3"), iso, clock=lambda: self.t[0], repo=REPO)
        self.addCleanup(self.store.close)
        self.used = {}

    def see(self, dt, aid="vault", **kw):
        self.t[0] = T0 + dt
        self.store.observe("agent", agent(aid, t=T0 + dt, **kw))

    def call(self, dt, aid="vault", did=False, activity="mail"):
        self.t[0] = T0 + dt
        self.store.observe("tool_call", dict({"id": aid, "t": iso(T0 + dt), "tool": "Edit", "activity": activity},
                                             **({"did": True} if did else {})))

    def turn(self, start, did, spend, aid="vault"):
        """One wake-up: idle before, working, a call (did or not), tokens spent, idle again."""
        self.see(start, aid, state="working", tokens=toks(self.used.get(aid, 0)))
        self.call(start + 10, aid, did=did)
        self.used[aid] = self.used.get(aid, 0) + spend
        self.see(start + 20, aid, state="working", tokens=toks(self.used[aid]))
        self.see(start + 30, aid, state="idle", tokens=toks(self.used[aid]))


class Turns(Store):
    def test_the_count_from_sample_turns_of_each_kind(self):
        self.see(0, state="idle", tokens=toks(0))
        self.turn(100, True, 1000)          # a reply sent
        self.turn(200, True, 1000)          # a file written, or a commit
        self.turn(300, False, 500)          # a read only
        self.turn(400, False, 700)          # a letter filed only
        self.store.flush()
        got = self.store.wakeups(UTC)
        day = datetime.datetime.fromtimestamp(T0, UTC).date().isoformat()
        self.assertEqual(got, [{"day": day, "agent": "vault", "wakeups": 4, "nothing": 2, "nothing_w": 1200 * 5}])

    def test_a_session_s_start_is_no_wake_up(self):
        self.see(0, state="working", tokens=toks(0))           # first seen working: not after idle
        self.call(10, did=False)
        self.see(30, state="idle", tokens=toks(100))
        self.store.flush()
        self.assertEqual(self.store.wakeups(UTC), [])

    def test_a_subagent_s_call_and_tokens_are_its_parent_s_turn(self):
        self.see(0, state="idle", tokens=toks(0))
        self.see(100, state="working", tokens=toks(0))
        self.store.observe("agent", agent("vault/reader~1", t=T0 + 110, kind="subagent", parent="vault", model="Sonnet",
                                          tokens=toks(0)))
        self.call(120, "vault/reader~1", did=True)
        self.store.observe("agent", agent("vault/reader~1", t=T0 + 130, kind="subagent", parent="vault", model="Sonnet",
                                          tokens=toks(100)))
        self.see(140, state="idle", tokens=toks(0))
        self.store.flush()
        got = self.store.wakeups(UTC)
        self.assertEqual([(r["wakeups"], r["nothing"]) for r in got], [(1, 0)])


class Ingested(unittest.TestCase):
    def test_the_flag_reaches_the_history(self):
        t = Tree()
        self.addCleanup(t.close)
        t.write_meter()
        clock = Clock(T0)
        store = H.HistoryStore(":memory:", iso, clock=clock)
        app = t.app(clock=clock, history=store)
        app.fleet.ingest([json.dumps(o).encode() for o in (hello("vault"), ev("state", state="idle"))])
        clock.t = T0 + 60
        app.fleet.ingest([json.dumps(o).encode() for o in (ev("state", state="working"), ev("tool", tool="Edit", did=True))])
        clock.t = T0 + 120
        app.fleet.ingest([json.dumps(ev("state", state="idle")).encode()])
        store.flush()
        self.assertEqual([(r["wakeups"], r["nothing"]) for r in store.wakeups(UTC)], [(1, 0)])


class Shown(Store):
    def rows(self):
        self.store.flush()
        return self.store.ledger_rows()

    def test_per_agent_and_fleet_with_the_cost_and_its_share(self):
        self.see(0, state="idle", tokens=toks(0))
        self.turn(100, True, 3000)
        self.turn(200, False, 1000)
        self.see(0, "builders", state="idle", tokens=toks(0))
        self.turn(300, False, 1000, aid="builders")
        rows = self.rows()
        wake = efficiency.wakeups(self.store.turns(), rows, agents={"vault": None, "builders": None})
        self.assertEqual(wake["agents"]["vault"], {"wakeups": 2, "nothing": 1, "cost": 5000, "share": 5000 / 20000})
        self.assertEqual(wake["agents"]["builders"]["nothing"], 1)
        self.assertEqual(wake["fleet"], {"wakeups": 3, "nothing": 2, "cost": 10000, "share": 10000 / 25000})

    def test_an_undercounted_agent_shows_the_counts_and_no_cost(self):
        self.see(0, state="idle", tokens=toks(0))
        self.turn(100, False, 1000)
        wake = efficiency.wakeups(self.store.turns(), self.rows(), agents={"vault": 0.5})
        self.assertEqual(wake["agents"]["vault"], {"wakeups": 1, "nothing": 1, "cost": None, "share": None})
        self.assertIsNone(wake["fleet"]["cost"])

    def test_the_release_table_gains_the_share(self):
        self.see(0, state="idle", tokens=toks(0))
        self.turn(100, True, 3000)
        self.turn(200, False, 1000)
        rows = self.rows()
        day = datetime.datetime.fromtimestamp(T0, UTC).date().isoformat()
        doc = efficiency.figures(rows, {}, [], dict(H.TOKEN_WEIGHT),
                                 dict({k.lower(): v for k, v in H.MODEL_WEIGHT.items()}, default=H.DEFAULT_MODEL_WEIGHT),
                                 now=T0 + 1000, tz=UTC, week_start=T0 - 86400,
                                 upgrades=[{"short": "v17.8", "d": day, "source": "install",
                                            "at": datetime.datetime.fromtimestamp(T0 - 60, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}],
                                 turns=self.store.turns())
        self.assertAlmostEqual(doc["releases"][0]["nothing_share"], 5000 / 20000)
        self.assertEqual(doc["wakeups"]["fleet"]["nothing"], 1)

    def test_the_daily_csv(self):
        self.see(0, state="idle", tokens=toks(0))
        self.turn(100, False, 1000)
        self.store.flush()
        out = os.path.join(self.dir, "export")
        day = datetime.datetime.fromtimestamp(T0, UTC).date().isoformat()
        base_export.write_csv(self.store, out, day, UTC)
        with open(os.path.join(out, "wakeups-%s.csv" % day)) as h:
            got = list(csv.DictReader(h))
        self.assertEqual(got, [{"day": day, "agent": "vault", "wakeups": "1", "nothing": "1", "nothing_weighted": "5000",
                                "day_weighted": "5000", "share": "1.0"}])
