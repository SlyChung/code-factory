"""The ledger (v15, K8): the plugin's stream kept whole, one row per agent or subagent per minute per activity, never
pruned by the history's retention, and the history kept as long as the factory says (default: everything).

  Attribution  a session's tokens go to the activity of its last call before them (K2), `startup` before its first
               call, `other` for a subagent that has made none; a turn's `orientation` moves to the turn's edit when one
               lands in it; calls counted by activity and by tool name; token kinds unweighted
  Rows         a subagent's under its parent, by its type; the model it ran on
  Retention    the history's tables pruned by history_retention_days, never the ledger; 0 keeps everything; the ledger's
               own ledger_retention_days; a restart finds History and the ledger as they were
"""
import json
import os
import sqlite3
import tempfile
import unittest

from _collector_support import REPO

import history_store as H
from test_collector_history import T0, agent, iso


def toks(i, o, cr=0, cw=0):
    return {"input": i, "output": o, "cache_read": cr, "cache_write": cw}


class Ledger(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="fml-")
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

    def at(self, dt):
        self.t[0] = T0 + dt

    def see(self, dt, aid="vault", **kw):
        self.at(dt)
        self.store.observe("agent", agent(aid, t=T0 + dt, **kw))

    def call(self, dt, activity, aid="vault", tool="Read"):
        self.at(dt)
        self.store.observe("tool_call", {"id": aid, "t": iso(T0 + dt), "tool": tool, "activity": activity})

    def start(self, dt, aid="vault", real=True):
        self.at(dt)
        self.store.observe("session_start", {"id": aid, "t": iso(T0 + dt), "start": real})

    def rows(self, cols="agent, sub, activity, input, output, cache_read, cache_write, calls, starts"):
        self.store.flush()
        con = sqlite3.connect(self.path)
        try:
            return con.execute("SELECT %s FROM ledger ORDER BY minute, agent, sub, activity" % cols).fetchall()
        finally:
            con.close()

    def by_activity(self, aid="vault"):
        out = {}
        for agent_, sub, act, i, o, cr, cw, calls, starts in self.rows():
            if (agent_ + ("/" + sub if sub else "")) == aid or (agent_ == aid and not sub):
                v = out.setdefault(act, [0, 0, 0, 0, 0, 0])
                for k, x in enumerate((i, o, cr, cw, calls, starts)):
                    v[k] += x
        return out

    # ------------------------------------------------------------------ attribution
    def test_tokens_go_to_the_activity_of_the_call_before_them_unweighted(self):
        self.start(0)
        self.see(1, tokens=toks(0, 0))
        self.see(2, tokens=toks(100, 10, 5000, 50))                   # before any call: startup
        self.call(3, "code", tool="Edit")
        self.see(4, tokens=toks(130, 30, 9000, 50))                   # +30 in, +20 out, +4000 cache read: code
        self.call(5, "mail", tool="Write")
        self.call(6, "mail", tool="Write")
        self.see(7, tokens=toks(131, 40, 9000, 60))                   # mail
        got = self.by_activity()
        self.assertEqual(got["startup"], [100, 10, 5000, 50, 0, 1], "the first figure of a session counts whole")
        self.assertEqual(got["code"], [30, 20, 4000, 0, 1, 0])
        self.assertEqual(got["mail"], [1, 10, 0, 10, 2, 0])
        self.assertEqual(set(got), {"startup", "code", "mail"})

    def test_a_new_session_is_startup_again_and_counts_a_start(self):
        self.start(0)
        self.see(1, tokens=toks(0, 0))
        self.call(2, "code")
        self.see(3, tokens=toks(10, 1))
        self.start(4)                                                  # a restart: totals start again
        self.see(5, tokens=toks(7, 2))
        got = self.by_activity()
        self.assertEqual(got["startup"][:2], [7, 2])
        self.assertEqual(got["startup"][5], 2, "two session starts")
        self.assertEqual(got["code"][:2], [10, 1])

    def test_a_subagent_s_tokens_are_its_own_under_its_parent_by_type(self):
        sub = "pipeworks/review"
        self.see(0, aid="pipeworks", kind="trade", model="Sonnet", tokens=toks(0, 0))
        self.see(1, aid=sub, kind="subagent", parent="pipeworks", model="Sonnet", tokens=toks(0, 0))
        self.see(2, aid=sub, kind="subagent", parent="pipeworks", model="Sonnet", tokens=toks(40, 4))   # no call yet: other
        self.call(3, "review", aid=sub, tool="Grep")
        self.see(4, aid=sub, kind="subagent", parent="pipeworks", model="Sonnet", tokens=toks(100, 14))
        rows = self.rows("agent, sub, model, activity, input, output, calls")
        self.assertEqual(rows, [("pipeworks", "review", "Sonnet", "other", 40, 4, 0),
                                ("pipeworks", "review", "Sonnet", "review", 60, 10, 1)])

    def test_a_turn_s_orientation_moves_to_its_edit(self):
        self.start(0)
        self.see(1, tokens=toks(0, 0), state="working")
        self.call(2, "orientation")
        self.see(3, tokens=toks(50, 5), state="working")              # reading the repository
        self.call(4, "tests", tool="Edit")
        self.see(5, tokens=toks(80, 9), state="working")
        self.see(6, tokens=toks(80, 9), state="idle")                  # the turn ends with an edit in it: tests
        self.call(7, "orientation")                                     # the next turn reads only
        self.see(8, tokens=toks(90, 10), state="working")
        self.see(9, tokens=toks(90, 10), state="idle")
        got = self.by_activity()
        self.assertEqual(got["tests"][:2], [80, 9], "the turn's orientation became its edit's")
        self.assertEqual(got["tests"][4], 2, "and its calls with it")
        self.assertEqual(got["orientation"][:2], [10, 1], "a turn with no edit stays orientation")

    def test_orientation_still_open_is_settled_at_a_flush_after_the_turn_only(self):
        self.start(0)
        self.see(1, tokens=toks(0, 0), state="working")
        self.call(2, "orientation")
        self.see(3, tokens=toks(50, 5), state="working")
        self.assertEqual(self.by_activity().get("orientation"), None, "held while the turn runs")
        self.store.observe("agent_removed", {"id": "vault"})
        self.assertEqual(self.by_activity()["orientation"][:2], [50, 5], "a row that ends settles what it held")

    def test_a_collector_restart_never_counts_a_running_session_twice(self):
        # the store starts empty; the roster is primed without tokens; the mod's hello after the restart is a "new" session
        self.store.prime([agent()])
        self.start(1)
        self.see(2, tokens=toks(2000000, 90000))                      # the running session's totals: a baseline
        self.call(3, "code")
        self.see(4, tokens=toks(2000010, 90001))
        got = self.by_activity()
        self.assertEqual(got["code"][:2], [10, 1])
        self.assertEqual(got.get("startup", [0] * 6)[:2], [0, 0])

    def test_a_collector_restart_with_three_agents_running_adds_no_starts(self):
        # v15 review: the collector restarts while three agents run; their plugins re-send hello after the 409, without
        # `start`. No start is counted, no token twice, and tokens before their next call are not startup
        import agent_ingest
        clock = [T0]
        fleet = agent_ingest.Fleet(lambda e, d: self.store.observe(e, json.loads(json.dumps(d))), iso, clock=lambda: clock[0])
        line = lambda o: json.dumps(o).encode("utf-8")  # noqa: E731
        names = ["vault", "orchestrator", "pipeworks"]
        for n in names + ["inspector"]:
            self.assertEqual(fleet.ingest([line({"v": 1, "event": "hello", "session": "s-" + n, "agent": n,
                                                       "model": "Opus"})]), "ok")
        for k, (i, o) in enumerate(((5000000, 90000), (5000040, 90004), (5000100, 90010))):
            clock[0] = T0 + 60 * (k + 1)
            self.at(60 * (k + 1))
            for n in names + ["inspector"]:
                fleet.ingest([line({"v": 1, "event": "context", "session": "s-" + n, "context_pct": 10,
                                          "tokens": {"input": i, "output": o}})])
            if k == 0:
                for n in names:
                    fleet.ingest([line({"v": 1, "event": "tool", "session": "s-" + n, "tool": "Read",
                                              "activity": "code"})])
        rows = self.rows("agent, activity, input, output, starts")
        self.assertEqual(sum(r[4] for r in rows), 0, "a collector restart is no session start")
        self.assertEqual({(r[0], r[1]) for r in rows if r[2] or r[3]}, {(n, "code") for n in names} | {("inspector", "other")},
                         "tokens before a re-learned session's next call are not startup")
        self.assertEqual(sum(r[2] for r in rows), 4 * 100, "each running session's totals were a baseline")
        self.assertNotIn("startup", {r[1] for r in rows})
        fleet.ingest([line({"v": 1, "event": "hello", "session": "s-new", "agent": "parcels", "start": True})])
        self.assertEqual(sum(r[4] for r in self.rows("agent, activity, input, output, starts")), 1, "a real start counts")

    def test_a_re_learned_session_keeps_its_totals(self):
        # the collector forgets a session (no heartbeat) but the store keeps the row: the hello without `start` is no
        # new session, so its totals do not start again from nothing (the next figure is not counted whole)
        self.start(0)
        self.see(1, tokens=toks(0, 0))
        self.call(2, "code")
        self.see(3, tokens=toks(100, 10))
        self.start(4, real=False)
        self.see(5, tokens=toks(130, 12))
        got = self.by_activity()
        self.assertEqual(got["code"][:2], [130, 12])
        self.assertEqual(got["startup"][5], 1)

    def test_a_subagent_row_takes_the_model_it_ran_on(self):
        # v15, K3/K6: the collector's subagent row carries its parent's model; the definition's model wins (subagent_models,
        # or a trial), `inherit` keeps the parent's
        import collector
        model_of = collector.subagent_model_of(lambda parent, name: {"review": "haiku", "triage": "inherit"}.get(name))
        self.assertEqual(model_of({"kind": "subagent", "parent": "pipeworks", "name": "review", "model": "Sonnet"}), "Haiku")
        self.assertIsNone(model_of({"kind": "subagent", "parent": "pipeworks", "name": "triage", "model": "Sonnet"}))
        self.assertIsNone(model_of({"kind": "subagent", "parent": "pipeworks", "name": "Explore", "model": "Sonnet"}))
        self.assertIsNone(model_of({"kind": "trade", "name": "pipeworks", "model": "Sonnet"}))
        self.store.model_of = model_of
        sub = "pipeworks/review"
        self.see(0, aid=sub, kind="subagent", parent="pipeworks", model="Sonnet", tokens=toks(0, 0))
        self.call(1, "review", aid=sub, tool="Grep")
        self.see(2, aid=sub, kind="subagent", parent="pipeworks", model="Sonnet", tokens=toks(10, 1))
        self.assertEqual(self.rows("sub, model, activity"), [("review", "Haiku", "review")])

    def test_calls_by_tool_name(self):
        self.call(1, "code", tool="Edit")
        self.call(2, "code", tool="Edit")
        self.call(3, "tests", tool="Bash")
        self.store.flush()
        con = sqlite3.connect(self.path)
        try:
            got = con.execute("SELECT agent, sub, tool, n FROM ledger_tools ORDER BY tool").fetchall()
        finally:
            con.close()
        self.assertEqual(got, [("vault", "", "Bash", 1), ("vault", "", "Edit", 2)])

    def test_a_v1_3_session_keeps_its_two_kinds(self):
        self.see(0, tokens={"input": 0, "output": 0})
        self.call(1, "other")
        self.see(2, tokens={"input": 500, "output": 50})
        self.assertEqual(self.by_activity()["other"][:4], [500, 50, 0, 0])

    def test_the_ledger_holds_counts_and_names_only(self):
        self.see(0, tokens=toks(0, 0), task={"title": "CANARY title", "done": 1, "total": 2})
        self.call(1, "code", tool="Edit")
        self.see(2, tokens=toks(5, 5), task={"title": "CANARY title", "done": 1, "total": 2})
        self.store.flush()
        con = sqlite3.connect(self.path)
        try:
            dump = "\n".join(l for l in con.iterdump() if "ledger" in l)
        finally:
            con.close()
        self.assertNotIn("CANARY", dump)
        self.assertIn("ledger", dump)

    # ------------------------------------------------------------------ retention and restart
    def test_retention_0_keeps_everything_and_a_number_prunes_the_history_never_the_ledger(self):
        self.store.close()
        self.store = self.make(retention_days=0)
        self.see(0, tokens=toks(0, 0))
        self.call(1, "code")
        self.see(2, tokens=toks(10, 1))
        self.at(400 * 86400)
        self.store.prune()
        con = sqlite3.connect(self.path)
        self.assertEqual(con.execute("SELECT COUNT(*) FROM calls").fetchone()[0], 1, "0 keeps the history whole")
        con.close()
        self.store.close()
        self.store = self.make(retention_days=1)
        self.store.prune()
        con = sqlite3.connect(self.path)
        try:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM calls").fetchone()[0], 0, "a number prunes the history")
            self.assertEqual(con.execute("SELECT COUNT(*) FROM ledger").fetchone()[0], 1, "never the ledger")
        finally:
            con.close()
        with self.assertRaises(ValueError):
            self.make(retention_days=-1)

    def test_the_ledger_s_own_retention(self):
        self.store.close()
        self.store = self.make(retention_days=1, ledger_retention_days=30)
        self.see(0, tokens=toks(0, 0))
        self.call(1, "code")
        self.see(2, tokens=toks(10, 1))
        self.at(31 * 86400)
        self.store.prune()
        self.assertEqual(self.rows(), [])

    def test_a_restart_finds_history_and_the_ledger_as_they_were(self):
        self.store.close()
        self.store = self.make(retention_days=0)
        self.see(0, tokens=toks(0, 0))
        self.call(1, "code", tool="Edit")
        self.see(2, tokens=toks(10, 1))
        before = self.rows()
        hist = self.store.query(T0, T0 + 60, 1)
        self.store.close()
        self.at(30 * 86400)                                               # a month later
        self.store = self.make(retention_days=0)
        self.assertEqual(self.rows(), before)
        again = self.store.query(T0, T0 + 60, 1)
        self.assertEqual([a["calls"] for a in again["agents"]], [a["calls"] for a in hist["agents"]])
        self.assertEqual([a["weighted_tokens"] for a in again["agents"]], [a["weighted_tokens"] for a in hist["agents"]])


if __name__ == "__main__":
    unittest.main()
