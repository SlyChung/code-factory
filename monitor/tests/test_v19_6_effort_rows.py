"""v19.6 (K3): the ledger and the order rows record the effort beside the model, the level factory.toml gave the
session when it started (the store's effort_of, read once per session: a change mid-session is the next session's);
and Health says, once, when the model a session reports differs from the last session of its type.

    python3 -m unittest discover -s tests -p 'test_v19_6_effort_rows.py'     (in monitor/)
"""
import sqlite3
import unittest

from _collector_support import REPO  # noqa: F401

import work_source
from test_v19_4_subagent_costs import Subagents
from test_v19_2_order_costs import WHO


class Recorded(Subagents):
    def setUp(self):
        super().setUp()
        self.levels = {"": "high", "scout": "low"}
        self.store.effort_of = lambda agent, sub: self.levels.get(sub, "medium") if agent == WHO else None

    def ledger(self):
        self.store.flush()
        con = sqlite3.connect(self.path)
        try:
            return sorted(set(con.execute("SELECT sub, model, effort FROM ledger").fetchall()))
        finally:
            con.close()

    def test_the_ledger_records_the_effort_beside_the_model(self):
        self.worked(["scout"])
        got = self.ledger()
        self.assertIn(("", "Sonnet", "high"), got)
        self.assertIn(("scout", "Sonnet", "low"), got)

    def test_an_order_s_row_and_its_subagents_carry_the_effort(self):
        oid = self.worked(["scout", "triage"])
        r = self.rows()[oid]
        self.assertEqual(r["effort"], "high")
        self.assertEqual([(s["name"], s["effort"]) for s in r["subagents"]], [("scout", "low"), ("triage", "medium")])
        self.assertEqual(self.store.order_rows()[0]["effort"], "high", "as the orders table keeps it")

    def test_the_level_is_the_one_at_the_session_s_start(self):
        self.hello(0, "s-1")
        self.context(5, "s-1", 100, 10)
        self.levels[""] = "xhigh"                    # factory.toml changed mid-session
        self.call(6, "s-1")
        self.context(7, "s-1", 300, 20)
        self.assertEqual({e for s, _, e in self.ledger() if s == ""}, {"high"})
        self.hello(100, "s-2")
        self.context(105, "s-2", 50, 5)
        self.assertEqual({e for s, _, e in self.ledger() if s == ""}, {"high", "xhigh"}, "the next session's")

    def test_without_a_source_the_effort_is_blank(self):
        self.store.effort_of = None
        self.worked(["scout"])
        self.assertEqual({e for _, _, e in self.ledger()}, {""})


class Moved(Subagents):
    def session(self, dt, sid, model):
        self.send(dt, event="hello", session=sid, agent=WHO, model=model, start=True)
        self.context(dt + 5, sid, 100, 10)

    def moved(self):
        return work_source.moved_models(self.store.session_models(), {WHO: "trade"}, self.store.session_models()[-1]["t0"])

    def test_a_changed_model_is_said_once_and_stands(self):
        self.session(0, "s-1", "Sonnet")
        self.session(100, "s-2", "Sonnet")
        self.assertEqual(self.moved(), [])
        self.session(200, "s-3", "Opus")
        (line,) = self.moved()
        self.assertEqual((line["type"], line["from"], line["to"], line["agent"]), ("trade", "Sonnet", "Opus", WHO))
        self.session(300, "s-4", "Opus")
        # the first review of #49 (figures 2): the move stands (a day), named at the session that moved, not raised again
        self.assertEqual([m["session"] for m in self.moved()], ["s-3"])

    def test_each_agent_against_its_own_last_session(self):
        # the first review of #49 (figures 2): two agents of a type may run on different models
        self.session(0, "s-1", "Sonnet")
        got = work_source.moved_models(self.store.session_models() + [
            {"session": "s-9", "agent": "other-trade", "t0": self.store.session_models()[0]["t0"] + 50,
             "model": "Haiku"}], {WHO: "trade", "other-trade": "trade"})
        self.assertEqual(got, [])

    def test_a_session_with_no_model_reported_is_skipped(self):
        self.session(0, "s-1", "Sonnet")
        rows = self.store.session_models() + [{"session": "s-2", "agent": WHO, "t0": 1e12, "model": None}]
        self.assertEqual(work_source.moved_models(rows, {WHO: "trade"}), [])


if __name__ == "__main__":
    unittest.main()
