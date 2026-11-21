"""v17.9 (K1, K2): every compaction is counted, and marked (claude_code_dev's V17.9 brief).

  read       <tools_dir>/watch/compactions.jsonl (hooks/compact_record/record.py), beside the fresh pass's fresh.jsonl
  marks      idle: the session had been idle 50 minutes or more (the history's state segments); between jobs: the hook
             counted no letter waiting and no request running; mid-job: anything else
  sizes      the context before and after, from the plugin's readings the history keeps, where it has them
  Health     compactions per agent per day, split three ways, with its fresh starts beside them; an agent with a
             mid-job compaction named, with when; each agent's idle compaction as its settings render it (K2)
  Efficiency the compactions and the fresh starts beside each agent's row, over the window
"""
import datetime
import json
import os
import shutil
import tempfile
import unittest

from _collector_support import REPO, Clock, Http, Tree

import compactions
import history_store as H
from test_collector_history import T0, agent, iso

UTC = datetime.timezone.utc


def line(t, agent_="vault", trigger="auto", inbox=0, running=0, kind="vault"):
    return {"t": t, "agent": agent_, "type": kind, "trigger": trigger, "inbox": inbox, "running": running}


class Store(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="flw-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.t = [T0]
        self.store = H.HistoryStore(os.path.join(self.dir, "h.sqlite3"), iso, clock=lambda: self.t[0], repo=REPO)
        self.addCleanup(self.store.close)

    def see(self, dt, aid="vault", **kw):
        self.t[0] = T0 + dt
        self.store.observe("agent", agent(aid, t=T0 + dt, **kw))

    def write(self, name, lines):
        path = os.path.join(self.dir, name)
        with open(path, "w") as h:
            for l in lines:
                h.write((json.dumps(l) if isinstance(l, dict) else l) + "\n")
        return path


class Marks(Store):
    def test_the_three_marks(self):
        self.see(0, state="idle")                                    # idle from T0
        self.see(0, aid="builders", state="working", kind="core")
        self.t[0] = T0 + 7200
        self.store.flush()
        got = compactions.marked(self.store, [line(T0 + 3600, inbox=2),                       # idle an hour: idle
                                              line(T0 + 600, inbox=0),                        # idle 10 minutes, clear
                                              line(T0 + 700, "builders", inbox=0, running=0, kind="trade"),
                                              line(T0 + 800, "builders", inbox=1, kind="trade"),
                                              line(T0 + 900, "builders", running=1, kind="trade")])
        self.assertEqual([c["mark"] for c in got], ["idle", "between", "between", "mid", "mid"])

    def test_the_sizes_before_and_after(self):
        self.see(0, state="working", context_tokens=250000)
        self.see(30, state="working", context_tokens=251000)
        self.see(400, state="working", context_tokens=40000)
        self.store.flush()
        got = compactions.marked(self.store, [line(T0 + 100, inbox=1)])[0]
        self.assertEqual((got["before"], got["after"]), (251000, 40000))
        none = compactions.marked(self.store, [line(T0 + 100, "inspector", kind="inspector")])[0]
        self.assertEqual((none["before"], none["after"]), (None, None), "no reading: no size")

    def test_the_record_read_back_skips_what_is_not_a_line(self):
        path = self.write("compactions.jsonl", [line(T0), "not json", json.dumps([1]),
                                                json.dumps(dict(line(T0), trigger="other")), line(T0 + 1, trigger="manual")])
        self.assertEqual([r["trigger"] for r in compactions.read(path)], ["auto", "manual"])
        self.assertEqual(compactions.read(os.path.join(self.dir, "none.jsonl")), [])


class ByDay(Store):
    def test_per_agent_per_day_with_the_fresh_starts_beside(self):
        self.see(0, state="working", context_tokens=245000)
        self.see(200, state="working", context_tokens=30000)
        self.t[0] = T0 + 7200
        self.store.flush()
        recs = [line(T0 + 100, inbox=1), line(T0 + 300, inbox=0), line(T0 + 400, "builders", kind="trade", inbox=3)]
        fresh = [{"t": T0 + 500, "agent": "vault", "outcome": "restarted"},
                 {"t": T0 + 600, "agent": "vault", "outcome": "cancelled: no note"}]
        rows = compactions.days(self.store, recs, fresh, UTC, now=T0 + 7200)
        day = datetime.datetime.fromtimestamp(T0, UTC).date().isoformat()
        vault = next(r for r in rows if r["agent"] == "vault")
        self.assertEqual((vault["day"], vault["idle"], vault["between"], vault["mid"], vault["fresh"]),
                         (day, 0, 1, 1, 1))
        self.assertEqual(vault["mid_at"], [{"at": datetime.datetime.fromtimestamp(T0 + 100, UTC).strftime("%H:%M"),
                                            "before": 245000, "after": 30000}])
        builders = next(r for r in rows if r["agent"] == "builders")
        self.assertEqual((builders["mid"], builders["fresh"]), (1, 0))

    def test_an_agent_with_fresh_starts_and_no_compaction_is_listed_too(self):
        rows = compactions.days(self.store, [], [{"t": T0, "agent": "keeper", "outcome": "restarted"}], UTC, now=T0)
        self.assertEqual([(r["agent"], r["fresh"], r["idle"] + r["between"] + r["mid"]) for r in rows], [("keeper", 1, 0)])


class Served(unittest.TestCase):
    def test_health_and_efficiency(self):
        t = Tree()
        self.addCleanup(t.close)
        t.write_meter()
        clock = Clock(T0 + 3600)
        store = H.HistoryStore(":memory:", iso, clock=clock)
        corr = tempfile.mkdtemp(prefix="flw-corr-")
        self.addCleanup(shutil.rmtree, corr, True)
        app = t.app(clock=clock, history=store, health_dir=corr)
        import copy
        import factory_site as site
        before = site.SITE
        self.addCleanup(site.use, before)
        mine = copy.copy(before)
        mine.pokes = os.path.join(corr, "_tools", "watch", "pokes.jsonl")
        site.use(mine)
        watch = os.path.dirname(site.SITE.pokes)
        os.makedirs(watch, exist_ok=True)
        with open(os.path.join(watch, "compactions.jsonl"), "w") as h:
            h.write(json.dumps(line(T0 + 60, inbox=2)) + "\n")
        with open(os.path.join(watch, "fresh.jsonl"), "w") as h:
            h.write(json.dumps({"t": T0 + 120, "agent": "vault", "outcome": "restarted"}) + "\n")
        h = Http(app)
        self.addCleanup(h.close)
        code, doc = h.get_json("/api/health")
        self.assertEqual(code, 200, doc)
        self.assertEqual([(r["agent"], r["mid"], r["fresh"]) for r in doc["compactions"]], [("vault", 1, 1)])
        self.assertIn("idle_compaction", doc)


import test_efficiency_endpoint as E  # noqa: E402
from test_efficiency_records import Toy  # noqa: E402


class EfficiencyCount(Toy):
    store_path, at, spend = E.Endpoint.store_path, E.Endpoint.at, E.Endpoint.spend

    def setUp(self):
        Toy.setUp(self)
        import efficiency_source as ES
        from test_efficiency_records import DAY, T0 as TT, UTC as Z
        self.store_repo = self.store
        self.t = [TT + 2 * DAY]
        self.store = H.HistoryStore(":memory:", iso, clock=lambda: self.t[0])
        self.src = ES.EfficiencySource(vault=self.vault, mail=self.mail, runs=os.path.join(self.mail, "runs"),
                                       roster=self.roster, owner="amelia", crew={self.store_path(): "builders"},
                                       kit=self.kit, tz=Z, store=self.store, clock=lambda: self.t[0],
                                       week_start=lambda: TT + 2 * DAY)
        self.src.poll()

    def test_the_count_beside_each_agent_s_row(self):
        import copy
        import factory_site as site
        before = site.SITE
        self.addCleanup(site.use, before)
        mine = copy.copy(before)
        mine.pokes = os.path.join(self.mail, "_watch", "pokes.jsonl")
        site.use(mine)
        os.makedirs(os.path.dirname(mine.pokes))
        self.spend(1, "builders", 100)
        self.spend(1.1, "builders", 200)
        with open(os.path.join(os.path.dirname(mine.pokes), "compactions.jsonl"), "w") as h:
            h.write(json.dumps(line(self.t[0], "builders", kind="trade")) + "\n")
        with open(os.path.join(os.path.dirname(mine.pokes), "fresh.jsonl"), "w") as h:
            h.write(json.dumps({"t": self.t[0], "agent": "builders", "outcome": "restarted"}) + "\n")
        self.at(2)
        code, doc = self.src.doc("")
        self.assertEqual(code, 200, doc)
        row = next(a for a in doc["agents"] if a["agent"] == "builders")
        self.assertEqual((row["compactions"], row["fresh"]), (1, 1))


class IdleCompactionRow(unittest.TestCase):
    def test_each_agent_s_rendered_values(self):
        d = tempfile.mkdtemp(prefix="flw-set-")
        self.addCleanup(shutil.rmtree, d, True)
        files = {}
        for stem, data in (("keeper", {"idleCompaction": False}),
                           ("builders", {"env": {"CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS": "150000"}}),
                           ("orchestrator", {"env": {}})):
            files[stem] = os.path.join(d, stem + ".json")
            with open(files[stem], "w") as h:
                json.dump(data, h)
        files["inspector"] = os.path.join(d, "missing.json")
        rows = compactions.idle_settings(files)
        self.assertEqual(rows, [{"agent": "builders", "enabled": None, "min_tokens": 150000},
                                {"agent": "inspector", "enabled": None, "min_tokens": None, "unreadable": True},
                                {"agent": "keeper", "enabled": False, "min_tokens": None},
                                {"agent": "orchestrator", "enabled": None, "min_tokens": None}])
