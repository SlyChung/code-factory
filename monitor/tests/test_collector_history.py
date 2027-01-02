"""Collector history on disk (stage 3): the store's file rules, what it keeps (metadata only; titles behind a flag),
retention, restart recovery, the /api/history aggregation and the HTTP endpoint. Temp dirs only."""
import datetime
import json
import os
import sqlite3
import stat
import tempfile
import unittest

from _collector_support import REPO, Clock, Http, Tree, collector, factory_site

import history_store as H

T0 = 1760000000.0          # a whole minute (2025-10-09T08:53:20Z is not; we only need consistency)
T0 = T0 - T0 % 60


def iso(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).replace(microsecond=0).isoformat()


def agent(aid="vault", state="working", t=T0, kind="core", parent=None, model="Opus", **kw):
    a = {"id": aid, "name": aid.split("/")[-1], "kind": kind, "parent": parent, "model": model, "state": state,
         "last_update": iso(t), "state_since": iso(t), "tool": None, "tool_running": None, "task": None}
    a.update(kw)
    return a


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="fmh-")
        self.path = os.path.join(self.dir, "state", "history.sqlite3")
        self.t = [T0]
        self.store = self.make()

    def tearDown(self):
        try:
            self.store.close()
        except Exception:
            pass
        import shutil
        shutil.rmtree(self.dir, ignore_errors=True)

    def make(self, **kw):
        return H.HistoryStore(self.path, iso, clock=lambda: self.t[0], repo=REPO, **kw)

    def at(self, t):
        self.t[0] = t

    def dump(self, store=None):
        (store or self.store).flush()
        con = sqlite3.connect(self.path)
        try:
            return "\n".join(con.iterdump())
        finally:
            con.close()


class FileRules(Base):
    def test_the_file_is_0600_and_its_directory_0700(self):
        self.store.observe("agent", agent())
        self.store.flush()
        self.assertEqual(stat.S_IMODE(os.stat(self.path).st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.dirname(self.path)).st_mode), 0o700)
        for name in os.listdir(os.path.dirname(self.path)):     # no journal or other file is looser
            self.assertEqual(stat.S_IMODE(os.stat(os.path.join(os.path.dirname(self.path), name)).st_mode) & 0o077, 0, name)

    def test_a_path_inside_the_repository_is_refused(self):
        for p in (os.path.join(REPO, "history.sqlite3"), os.path.join(REPO, "tests", "x", "h.sqlite3")):
            with self.assertRaises(H.HistoryRefused):
                H.HistoryStore(p, iso, repo=REPO)
            self.assertFalse(os.path.exists(p))

    def test_a_group_readable_directory_is_refused(self):
        d = os.path.join(self.dir, "open")
        os.mkdir(d)
        os.chmod(d, 0o755)
        with self.assertRaises(H.HistoryRefused):
            H.HistoryStore(os.path.join(d, "h.sqlite3"), iso, repo=REPO)

    def test_a_symlink_or_directory_in_its_place_is_refused(self):
        d = os.path.join(self.dir, "state")
        target = os.path.join(self.dir, "elsewhere")
        open(target, "w").close()
        link = os.path.join(d, "link.sqlite3")
        os.symlink(target, link)
        with self.assertRaises(H.HistoryRefused):
            H.HistoryStore(link, iso, repo=REPO)
        os.mkdir(os.path.join(d, "dir.sqlite3"))
        with self.assertRaises(H.HistoryRefused):
            H.HistoryStore(os.path.join(d, "dir.sqlite3"), iso, repo=REPO)

    def test_an_existing_looser_file_is_tightened(self):
        p = os.path.join(self.dir, "state", "old.sqlite3")
        open(p, "w").close()
        os.chmod(p, 0o644)
        s = H.HistoryStore(p, iso, repo=REPO)
        s.close()
        self.assertEqual(stat.S_IMODE(os.stat(p).st_mode), 0o600)

    def test_the_default_path_is_under_the_state_directory(self):
        old = os.environ.get("XDG_STATE_HOME")
        os.environ["XDG_STATE_HOME"] = "/x/state"
        try:
            self.assertEqual(H.default_path(), "/x/state/factory-monitor/history.sqlite3")
        finally:
            if old is None:
                del os.environ["XDG_STATE_HOME"]
            else:
                os.environ["XDG_STATE_HOME"] = old


class DataRule(Base):
    CANARY = "CANARY-TITLE-7f3a"

    def feed(self, store):
        task = {"title": self.CANARY, "done": 1, "total": 3}
        store.observe("agent", agent(task=task, tool="SecretToolName", tokens={"input": 10, "output": 1}))
        store.observe("tool_call", {"id": "vault", "t": iso(T0), "tool": "SecretToolName"})
        store.observe("agent", agent("pipeworks/Explore", kind="subagent", parent="pipeworks", task=task,
                                     tool="SecretToolName"))
        self.at(T0 + 30)
        store.observe("agent", agent(task=task, tool="SecretToolName", tokens={"input": 2010, "output": 101}, t=T0 + 30))

    def test_metadata_only_by_default(self):
        self.feed(self.store)
        d = self.dump()
        self.assertNotIn(self.CANARY, d, "task titles stay off disk unless the flag is set")
        # v15 (K8): a tool's NAME is kept in the ledger's calls by tool, and nowhere else
        self.assertNotIn("SecretToolName", "\n".join(l for l in d.splitlines() if "ledger_tools" not in l),
                         "tool names are kept only as the ledger's calls by tool")
        self.assertIn("pipeworks/Explore", d)
        self.assertIn("vault", d)

    def test_task_titles_only_with_the_flag(self):
        self.store.close()
        os.unlink(self.path)
        self.store = self.make(keep_titles=True)
        self.feed(self.store)
        d = self.dump()
        self.assertIn(self.CANARY, d)
        self.assertNotIn("SecretToolName", "\n".join(l for l in d.splitlines() if "ledger_tools" not in l))

    def test_the_schema_has_no_place_for_content(self):
        con = sqlite3.connect(self.path)
        cols = {t: [r[1] for r in con.execute("PRAGMA table_info(%s)" % t)]
                for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        con.close()
        self.assertEqual(cols, {
            "meta": ["k", "v"], "agents": ["id", "kind", "parent", "name", "model"],
            "segments": ["agent", "state", "t0", "t1"], "calls": ["minute", "agent", "n"], "usage": ["minute", "agent", "w", "marked"],
            "runs": ["key", "row", "parent", "name", "t0", "t1", "calls", "w", "outcome", "title", "marked"],
            "tasks": ["t", "agent", "title", "done", "total"],
            "usage_samples": ["t", "used_pct", "source", "resets_at"],
            "owed": ["agent", "recipient", "t0", "t1"],
            "mail_open": ["day", "open", "oldest"],                 # mail health: two numbers a day
        "goal_days": ["day", "goal", "done", "total"],         # the board (v11): a goal's ID and two numbers a day
            # v15 (K8): the ledger, counts and names only (an agent stem, a subagent type, a model, an activity, a task ID)
            "ledger": ["minute", "agent", "sub", "model", "activity", "task", "input", "output", "cache_read", "cache_write",
                       "calls", "starts", "weighted_only", "w", "no_usage", "estimated",     # v16.7 (K2): two counts
                       "marked",                    # v19.2 (A8): a row the ledger fault wrote, left out of every figure
                       "effort"],                   # v19.6 (K3): the effort level the agent's settings gave, a word
            "ledger_tools": ["minute", "agent", "sub", "tool", "n"],
            # v15 (K8): a day's count of a named measure (base_measures.py)
            "base_days": ["day", "measure", "n", "backfilled"],
            # v16.7 (K3): each lane now, for `factory fresh`: an agent's name, kind, parent, state, a count and two times
            "lanes_now": ["id", "kind", "parent", "state", "context_tokens", "last_call", "t",
                          "session", "session_t0",      # v19.2 (A6): the newest session's id and start: an id, a time
                          "own_state",                  # v21.5: that session's own loop: a word
                          "in_call"],                   # v2.0.0 (part 4, K6): a tool call is under way: 0 or 1
            # v19.2 (A5): a main session's tokens by minute and the order its agent had picked (ids, a model, counts);
            # each session's start and start size; each order's row (ids, a type, times, how it ended, counts)
            "session_minutes": ["minute", "agent", "session", "model", "ord", "input", "output", "cache_read",
                                "cache_write", "calls"],
            "sessions": ["session", "agent", "t0", "start_size", "effort"],     # v19.6 (K3): a level, a word
            "orders": ["ord", "agent", "type", "model", "sessions", "start_sizes", "picked", "ended", "how", "on_record",
                       "calls", "input", "output", "cache_read", "cache_write",
                       "subagents",      # v19.4 (K6): its subagent runs, as below (names, a model, counts), JSON
                       "effort"],        # v19.6 (K3): its last session's effort level, a word
            # v19.4 (K6): each subagent run against the order its parent had picked: a key, ids, a type, a model, a time,
            # counts
            "subagent_runs": ["key", "ord", "agent", "name", "model", "t0", "start_size", "calls", "input", "output",
                              "cache_read", "cache_write",
                              "probe",      # v19.6 (K2): 1 when the run was the probe's, a flag
                              "effort",     # v19.6 (K3): the level the definition gave, a word
                              "about"],     # v22.2 (K5): the work order its description names, a number, never the words
            # v19.2 (A6): a reading the ledger did not add: a time, an agent, a session id, a kind, a count
            "ledger_anomalies": ["t", "agent", "session", "kind", "tokens"],
            # v17.9 (K1): a main session's context over time, for a compaction's before and after: a name, a time, a count
            "context_samples": ["agent", "t", "tokens"],
            # v17.9 (K3): a wake-up: an agent's name, two times, whether it did anything, a count, its weighted tokens
            "turns": ["agent", "t0", "t1", "did", "calls", "w", "marked"]})


class Retention(Base):
    def test_rows_older_than_the_retention_are_deleted(self):
        self.store.close()
        self.store = self.make(retention_days=7)                   # v15: a number of days prunes (the default keeps all)
        self.store.observe("agent", agent())
        self.store.observe("tool_call", {"id": "vault", "t": iso(T0)})
        self.at(T0 + 60)
        self.store.observe("agent", agent(state="idle", t=T0 + 60))
        self.at(T0 + 7 * 86400 + 120)
        self.store.prune()
        self.store.flush()
        con = sqlite3.connect(self.path)
        self.assertEqual(con.execute("SELECT COUNT(*) FROM calls").fetchone()[0], 0)
        self.assertEqual(con.execute("SELECT state FROM segments").fetchall(), [("idle",)], "the open segment is kept")
        con.close()

    def test_the_retention_is_configurable_and_0_keeps_everything(self):
        s = H.HistoryStore(":memory:", iso, retention_days=2)
        self.assertEqual(s.retention, 2 * 86400)
        self.assertIsNone(H.HistoryStore(":memory:", iso, retention_days=0).retention, "v15: 0 keeps everything")
        with self.assertRaises(ValueError):
            H.HistoryStore(":memory:", iso, retention_days=-1)
        self.assertEqual(H.DEFAULT_RETENTION_DAYS, 0, "v15: the owner keeps all of it")


class Restart(Base):
    def test_a_restart_closes_what_was_left_open_at_the_last_flush(self):
        self.store.observe("agent", agent())
        self.store.observe("agent", agent("pipeworks/Explore", kind="subagent", parent="pipeworks"))
        self.at(T0 + 40)
        self.store.flush()
        self.store.close()
        self.at(T0 + 3600)
        s = self.make()
        s.close()
        con = sqlite3.connect(self.path)
        self.assertEqual(con.execute("SELECT COUNT(*) FROM segments WHERE t1 IS NULL").fetchone()[0], 0)
        self.assertEqual(con.execute("SELECT t1, outcome FROM runs").fetchall(), [(T0 + 40, "unknown")])
        con.close()
        self.store = self.make()


class Query(Base):
    def q(self, frm, to, b):
        return self.store.query(frm, to, b)

    def test_bins_per_span_as_spec_5_4_and_5_7(self):
        now = T0 + 37
        for span, b, n in ((3600, 1, 60), (6 * 3600, 5, 72), (86400, 15, 96), (7 * 86400, 60, 168)):
            d = self.q(now - span, now, b)
            self.assertEqual(len(d["bins"]), n, span)
            self.assertEqual(d["to"], iso(T0 + 60), "the window ends on the minute at or after `to`")

    def test_a_span_that_is_not_whole_bins_starts_at_its_start(self):
        """Since reset: the bins start at the reset, so a bin boundary is the reset; the last bin may reach
        past now (the reference reads Thu 08 Oct 19:00-20:00 from a 05:00 reset)."""
        reset = T0 - 50 * 3600 - 7 * 60          # 50 h 7 min ago, on a whole minute
        now = T0 + 25
        d = self.q(reset, now, 60)
        self.assertEqual(len(d["bins"]), 51)
        self.assertEqual(d["from"], iso(reset))
        self.assertEqual(d["to"], iso(reset + 51 * 3600))

    def test_calls_land_in_their_bin(self):
        self.store.observe("agent", agent())
        for dt in (0, 10, 61, 299, 300):
            self.store.observe("tool_call", {"id": "vault", "t": iso(T0 + dt)})
        self.at(T0 + 600)
        d = self.q(T0, T0 + 600, 5)
        self.assertEqual(d["agents"][0]["calls"], [4, 1])
        d = self.q(T0, T0 + 600, 1)
        self.assertEqual(sum(d["agents"][0]["calls"]), 5)
        self.assertEqual(d["agents"][0]["calls"][:2], [2, 1])

    def test_flags_take_the_highest_state_in_the_bin(self):
        s = self.store
        s.observe("agent", agent())                                     # working
        self.at(T0 + 61)
        s.tick()                                                          # silent 61 s: stale
        self.at(T0 + 120)
        s.observe("agent", agent(state="waiting", t=T0 + 120))           # waiting
        self.at(T0 + 200)
        s.observe("agent", agent(state="offline", t=T0 + 200))
        self.at(T0 + 300)
        d = self.q(T0, T0 + 300, 1)
        self.assertEqual(d["agents"][0]["flags"], ["", "stale", "wait", "wait", "off"])
        states = [x["state"] for x in d["agents"][0]["segments"]]
        self.assertEqual(states, ["working", "stale", "waiting", "offline"])
        self.assertIsNone(d["agents"][0]["segments"][-1]["to"])

    def test_a_window_past_now_leaves_the_bins_after_now_empty(self):
        # v14.2, K2: This week runs to the next reset; an agent still waiting flags only up to now
        s = self.store
        s.observe("agent", agent(state="waiting"))
        s.observe("tool_call", {"id": "vault", "t": iso(T0 + 30)})
        self.at(T0 + 150)
        d = self.q(T0, T0 + 600, 1)                      # 10 bins; now is in the third
        self.assertEqual(len(d["bins"]), 10)
        self.assertEqual(d["agents"][0]["flags"], ["wait", "wait", "wait"] + [""] * 7)
        self.assertEqual(d["agents"][0]["calls"], [1] + [0] * 9)

    def test_a_tool_call_in_flight_is_not_stale(self):
        self.store.observe("agent", agent(tool_running={"tool": "Bash", "since": iso(T0), "calls": 1}))
        self.at(T0 + 500)
        self.store.tick()
        d = self.q(T0, T0 + 500, 1)
        self.assertEqual(set(d["agents"][0]["flags"]), {""})

    def test_roster_order_and_identity(self):
        for a in ("graph", "pipeworks", "vault"):
            self.store.observe("agent", agent(a, kind="room" if a == "pipeworks" else "core", model="Sonnet"))
        d = self.q(T0, T0 + 60, 1)
        self.assertEqual([a["id"] for a in d["agents"]], ["vault", "pipeworks", "graph"])
        self.assertEqual(d["agents"][1]["kind"], "room")
        self.assertEqual(d["agents"][1]["model"], "Sonnet")

    def test_specialists_group_by_parent_and_name_and_live_rows_start_at_spawn(self):
        s = self.store
        sub = lambda aid, t: agent(aid, kind="subagent", parent="pipeworks", model="Haiku", t=t)
        s.observe("agent", sub("pipeworks/Explore", T0))
        s.observe("tool_call", {"id": "pipeworks/Explore", "t": iso(T0)})
        self.at(T0 + 120)
        s.observe("agent_removed", {"id": "pipeworks/Explore"})
        self.at(T0 + 300)
        s.observe("agent", sub("pipeworks/Explore", T0 + 300))            # a second run, same type
        s.observe("agent", sub("pipeworks/Explore~2", T0 + 300))          # and a parallel one
        for t in (T0 + 310, T0 + 320):
            s.observe("tool_call", {"id": "pipeworks/Explore", "t": iso(t)})
        s.observe("tool_call", {"id": "pipeworks/Explore~2", "t": iso(T0 + 330)})
        self.at(T0 + 600)
        d = self.q(T0, T0 + 600, 5)
        self.assertEqual(len(d["specialists"]), 2, "Explore and Explore~2 rows")
        ex = [g for g in d["specialists"] if g["name"] == "Explore"][0]
        self.assertEqual((ex["parent"], ex["runs"], ex["calls"]), ("pipeworks", 2, [1, 2]))
        self.assertEqual([(r["outcome"], r["calls"]) for r in ex["run_list"]], [("done", 1), ("live", 2)])
        live = {r["id"]: r for r in d["live"]}
        self.assertEqual(sorted(live), ["pipeworks/Explore", "pipeworks/Explore~2"])
        self.assertEqual(live["pipeworks/Explore"]["calls"], [0, 2], "only its own run: from its spawn")
        self.assertEqual(live["pipeworks/Explore"]["since"], iso(T0 + 300))

    def test_weighted_tokens(self):
        s = self.store
        s.observe("agent", agent(tokens={"input": 1000, "output": 100}))                # the first figure: a baseline
        self.at(T0 + 30)
        s.observe("agent", agent(tokens={"input": 3000, "output": 300}, t=T0 + 30))      # +2000 in, +200 out, Opus x5
        self.at(T0 + 90)
        s.observe("agent", agent(tokens={"input": 500, "output": 10}, t=T0 + 90))        # a drop with no new session
        d = self.q(T0, T0 + 120, 1)
        # v19.2 (A6): a dip is never a new session; it adds nothing (it was counted whole, which is how one agent's
        # minute came to hold billions); a new session is known by its id and its start (test_v19_2_ledger_sessions)
        self.assertEqual(d["agents"][0]["weighted_tokens"], (2000 + 5 * 200) * 5)

    def test_weighted_tokens_v1_4_weigh_each_kind(self):
        # v15, K1: a v1.4 session sends cache reads and writes apart; each kind has its weight (input 1, output 5,
        # cache read 0.1, cache write 1.25), times the model's (Sonnet 3)
        s = self.store
        s.observe("agent", agent(model="Sonnet", tokens={"input": 0, "output": 0, "cache_read": 0, "cache_write": 0}))
        self.at(T0 + 30)
        s.observe("agent", agent(model="Sonnet", t=T0 + 30,
                                 tokens={"input": 100, "output": 20, "cache_read": 1000, "cache_write": 40}))
        d = self.q(T0, T0 + 60, 1)
        # v19.6 (K4): an agent's own session writes its cache for an hour, weighed 2
        self.assertEqual(d["agents"][0]["weighted_tokens"], (100 + 5 * 20 + 0.1 * 1000 + 2 * 40) * 3)

    def test_daily_bins_for_the_long_spans(self):
        # v15, K9: 4 weeks and All at daily bins; the store's first record is where All starts
        s = self.store
        s.observe("agent", agent())
        s.observe("tool_call", {"id": "vault", "t": iso(T0)})
        self.at(T0 + 400 * 86400)
        d = self.q(T0 - 86400, T0 + 400 * 86400, 1440)
        self.assertEqual(d["bin_minutes"], 1440)
        self.assertEqual(sum(d["agents"][0]["calls"]), 1)
        self.assertEqual(len(self.q(T0, T0 + 28 * 86400, 1440)["bins"]), 28)
        self.assertEqual(s.earliest(), T0)

    def test_limits(self):
        for frm, to, b in ((T0, T0 + 60, 2), (T0, T0, 1), (T0, T0 - 60, 1), (T0, T0 + 11 * 86400, 60),
                           (T0, T0 + 3 * 86400, 1), (float("nan"), T0, 1)):
            with self.assertRaises(ValueError):
                self.q(frm, to, b)


class Endpoint(unittest.TestCase):
    def setUp(self):
        self.tree = Tree()
        self.addCleanup(self.tree.close)
        self.tree.write_meter()
        self.clock = Clock()
        self.hist = H.HistoryStore(":memory:", iso, clock=self.clock)
        self.app = self.tree.app(clock=self.clock, history=self.hist)
        self.http = Http(self.app)
        self.addCleanup(self.http.close)

    def url(self, frm, to, b):
        from urllib.parse import quote
        return "/api/history?from=%s&to=%s&bin=%d" % (quote(iso(frm)), quote(iso(to)), b)

    def test_the_efficiency_route(self):
        # v15 (K5): the route answers 503 while the screen's source is off, and the source's document once it is on
        st, d = self.http.get_json("/api/efficiency")
        self.assertEqual((st, d), (503, {"error": "efficiency is off"}))

        class Fake:
            def doc(self, query):
                return 200, {"query": query}
        self.app.efficiency = Fake()
        self.assertEqual(self.http.get_json("/api/efficiency?from=2026-11-01")[1], {"query": "from=2026-11-01"})

    def test_the_ledger_and_base_routes(self):
        # v15 (K8): the exports for a design session, while the history is on
        st, d = self.http.get_json("/api/base?from=2026-11-01&to=2026-11-02")
        self.assertEqual((st, d), (200, {"rows": []}))
        st, d = self.http.get_json("/api/ledger")
        self.assertEqual(st, 200)
        self.assertIn("activity", d["columns"])
        self.assertEqual(self.http.get_json("/api/base?from=nope")[0], 400)

    def test_shape_per_spec_3_6(self):
        now = self.clock() + 1      # the roster was seeded at the clock: include that instant
        st, d = self.http.get_json(self.url(now - 3600, now, 1))
        self.assertEqual(st, 200)
        self.assertEqual(set(d), {"from", "to", "now", "bin_minutes", "bins", "week", "usage", "share_basis", "agents",
                                  "specialists", "live", "retention_days", "owed"})
        self.assertIsNone(d["retention_days"], "v15: kept whole, so stepping back has no floor")
        self.assertEqual(set(d["usage"]), {"points", "burn_pts", "burn_pct_per_h_3h", "used_pts"})
        self.assertEqual(len(d["bins"]), 60)
        self.assertEqual(set(d["week"]), {"start", "reset_at", "target_pct"})
        ids = [a["id"] for a in d["agents"]]
        self.assertEqual(ids, list(factory_site.SITE.roster), "the seeded roster is in the history from the start")
        self.assertEqual(set(d["agents"][0]), {"id", "kind", "model", "calls", "flags", "weighted_tokens", "usage_pts", "segments"})
        self.assertEqual(d["agents"][0]["segments"][0]["state"], "offline")

    def test_fleet_events_reach_the_history(self):
        from _collector_support import ev, hello
        self.app.fleet.ingest([json.dumps(o).encode() for o in (hello("vault"), ev("state", state="working"),
                                                                ev("tool", tool="Bash"))])
        now = self.clock() + 1      # the call is in the minute that starts at the clock; [from, to) is half-open
        st, d = self.http.get_json(self.url(now - 600, now, 1))
        vault = d["agents"][0]
        self.assertEqual(sum(vault["calls"]), 1)
        self.assertEqual(vault["segments"][-1]["state"], "working")

    def test_bad_requests(self):
        for q in ("/api/history", "/api/history?from=x&to=y&bin=1", self.url(0, 60, 7),
                  "/api/history?from=2026-10-09T09:00:00&to=2026-10-09T10:00:00&bin=1"):
            st, d = self.http.get_json(q)
            self.assertEqual(st, 400, q)
            self.assertIn("error", d)

    def test_a_plus_offset_survives_unencoded(self):
        st, _ = self.http.get_json("/api/history?from=2026-10-09T09:00:00+02:00&to=2026-10-09T10:00:00+02:00&bin=1")
        self.assertEqual(st, 200)

    def test_needs_the_cookie(self):
        st, _, _ = self.http.request("GET", self.url(0, 3600, 1), auth=False)
        self.assertEqual(st, 401)

    def test_503_when_history_is_off(self):
        app = self.tree.app(clock=self.clock)
        h = Http(app)
        self.addCleanup(h.close)
        st, d = h.get_json(self.url(0, 3600, 1))
        self.assertEqual((st, d), (503, {"error": "history is off"}))


class Cli(unittest.TestCase):
    def test_flags_and_defaults(self):
        ap = collector.build_parser()
        a = ap.parse_args([])
        self.assertEqual((a.history_db, a.history_retention_days, a.history_task_titles, a.no_history), (None, None, False, False))
        # v15 (K8): with no flag, the factory's settings: 0 (everything) unless they say otherwise; the ledger's its own
        self.assertEqual(collector.retention_of(a, {}), (0.0, 0.0))
        self.assertEqual(collector.retention_of(a, {"history_retention_days": 30, "ledger_retention_days": 400}), (30.0, 400.0))
        self.assertEqual(collector.retention_of(ap.parse_args(["--history-retention-days", "3"]), {"history_retention_days": 30}),
                         (3.0, 0.0), "the flag wins")
        self.assertEqual(collector.retention_of(a, {"history_retention_days": -1})[0], None)
        self.assertEqual(collector.retention_of(a, {"ledger_retention_days": "a week"})[1], None)
        a = ap.parse_args(["--history-db", "/x/h.sqlite3", "--history-retention-days", "3", "--history-task-titles"])
        self.assertEqual((a.history_db, a.history_retention_days, a.history_task_titles), ("/x/h.sqlite3", 3.0, True))


class Heartbeat(Base):
    """The fourth review of #44 (5): the collector stamps meta `beat` every tick, whether or not anything was flushed,
    so the loop can tell a stopped monitor from a quiet one (bin/fleetfresh.read_lanes)."""

    def beat(self):
        con = sqlite3.connect(self.path)
        try:
            row = con.execute("SELECT v FROM meta WHERE k = 'beat'").fetchone()
        finally:
            con.close()
        return float(row[0]) if row else None

    def test_every_tick_stamps_the_beat_with_nothing_to_flush(self):
        self.store.tick()
        self.assertEqual(self.beat(), T0)
        self.at(T0 + 15)
        self.store.tick()
        self.assertEqual(self.beat(), T0 + 15)


if __name__ == "__main__":
    unittest.main()
