"""v19.4 (K6): each subagent's run is recorded against the order it worked.

Beside the session's own figures on an order's row (v19.2's addendum, A5), the store keeps one entry for each subagent
run that began while its parent had the order picked: its name, its model, its calls, its tokens by the four kinds and
its start size (its context at its first reading). A subagent's tokens are its own: never the parent session's, and its
context never the parent's start size. The daily export's orders file carries them, and the data tools give them
(efficiency(group_by="order")).

    python3 -m unittest discover -s tests -p 'test_v19_4_subagent_costs.py'     (in monitor/)
"""
import csv
import datetime
import os
import sqlite3
import sys
import unittest

from _collector_support import REPO

import base_export
from test_v19_2_order_costs import Costs, UTC, WHO, T0

sys.path.insert(0, os.path.join(os.path.dirname(REPO), "factory_mcp"))


class Subagents(Costs):
    def sub_start(self, dt, sid, wire, name):
        self.send(dt, event="subagent_start", session=sid, subagent=wire, name=name)

    def sub_context(self, dt, sid, wire, i, o=0, ctx=10000):
        self.send(dt, event="context", session=sid, subagent=wire, context_tokens=ctx, context_limit=200000,
                  context_limit_kind="compaction", tokens={"input": i, "output": o, "cache_read": 0, "cache_write": 0})

    def sub_call(self, dt, sid, wire):
        self.send(dt, event="tool", session=sid, subagent=wire, tool="Read", activity="tests")

    def sub_stop(self, dt, sid, wire):
        self.send(dt, event="subagent_stop", session=sid, subagent=wire)

    def worked(self, names):
        """A session that picks an order and briefs a subagent for each name, one after another, then reports done."""
        self.hello(0, "s-1")
        self.context(5, "s-1", 100, 10, ctx=21000)              # the parent's first reading: its start size
        oid = self.order(10)
        self.pick(20, oid)
        t = 30
        for k, name in enumerate(names):
            wire = "w%d" % k
            self.sub_start(t, "s-1", wire, name)
            self.sub_context(t + 1, "s-1", wire, 500 + k, 50, ctx=12000 + k)
            self.sub_call(t + 2, "s-1", wire)
            self.sub_context(t + 3, "s-1", wire, 900 + k, 80, ctx=30000 + k)
            self.sub_stop(t + 4, "s-1", wire)
            t += 10
        self.context(t, "s-1", 1100, 60, 50000)
        self.done(t + 5, oid)
        return oid


class OnItsOrder(Subagents):
    def test_a_subagent_s_tokens_and_start_size_are_on_its_order_s_row(self):
        oid = self.worked(["test-maker"])
        r = self.rows()[oid]
        (s,) = r["subagents"]
        self.assertEqual((s["name"], s["model"], s["start_size"], s["calls"]), ("test-maker", "Sonnet", 12000, 1))
        self.assertEqual((s["input"], s["output"], s["cache_read"], s["cache_write"], s["tokens"]), (900, 80, 0, 0, 980))

    def test_and_not_on_its_parent_session_s(self):
        oid = self.worked(["test-maker"])
        r = self.rows()[oid]
        self.assertEqual((r["sessions"], r["start_sizes"]), (["s-1"], [21000]))
        self.assertEqual((r["input"], r["output"]), (1000, 50), "the parent's own tokens only")

    def test_an_order_worked_by_three_subagents_lists_three(self):
        oid = self.worked(["scout", "test-maker", "implementation"])
        subs = self.rows()[oid]["subagents"]
        self.assertEqual([s["name"] for s in subs], ["scout", "test-maker", "implementation"])
        self.assertEqual([s["start_size"] for s in subs], [12000, 12001, 12002])
        self.assertEqual([s["input"] for s in subs], [900, 901, 902])

    def test_a_subagent_with_no_order_picked_is_on_no_order_s_row(self):
        self.hello(0, "s-1")
        self.sub_start(5, "s-1", "w0", "triage")
        self.sub_context(6, "s-1", "w0", 300, 30)
        self.sub_stop(7, "s-1", "w0")
        oid = self.order(10)
        self.pick(20, oid)
        self.context(30, "s-1", 400, 40)
        self.done(40, oid)
        self.assertEqual(self.rows()[oid]["subagents"], [])


class TheLedger(Subagents):
    """A subagent's first reading was a baseline, and its first request went uncounted in the ledger too."""

    def sub_ledger(self):
        self.store.flush()
        con = sqlite3.connect(self.path)
        try:
            return con.execute("SELECT COALESCE(SUM(input), 0) FROM ledger WHERE sub != ''").fetchone()[0]
        finally:
            con.close()

    def test_a_subagent_that_began_here_counts_its_first_reading(self):
        self.hello(0, "s-1")
        self.sub_start(5, "s-1", "w0", "scout")
        self.sub_context(6, "s-1", "w0", 300, 30)
        self.assertEqual(self.sub_ledger(), 300)

    def test_a_row_first_seen_with_tokens_is_still_a_baseline(self):
        sub = {"id": "%s/scout" % WHO, "name": "scout", "kind": "subagent", "parent": WHO, "model": "Haiku",
               "state": "working", "tokens": {"input": 5000, "output": 10}}
        self.store.observe("agent", sub)
        self.store.observe("agent", dict(sub, tokens={"input": 5200, "output": 10}))
        self.assertEqual(self.sub_ledger(), 200)


class TheDataTools(Subagents):
    def test_the_export_carries_them(self):
        oid = self.worked(["scout", "review"])
        self.rows()
        day = datetime.datetime.fromtimestamp(T0, UTC).date().isoformat()
        out = os.path.join(self.dir, "export")
        base_export.write_csv(self.store, out, day, UTC)
        with open(os.path.join(out, "orders-%s.csv" % day), newline="") as h:
            mine = [x for x in csv.DictReader(h) if x["order"] == oid]
        self.assertEqual(len(mine), 1)
        self.assertEqual(mine[0]["subagents"], "scout:Sonnet:980:12000 review:Sonnet:981:12001")

    def test_the_efficiency_tool_gives_them_by_order(self):
        oid = self.worked(["scout"])
        self.rows()                                     # the poll's refresh, as efficiency_source runs it
        rows = self.store.order_rows()
        import figures_tools
        doc = {"efficiency": {"orders": rows}, "taken": T0 + 100, "as_of": {"efficiency": T0 + 100}}
        got = figures_tools.efficiency(doc, group_by="order", now=T0 + 100)
        (r,) = [x for x in got["rows"] if x["order"] == oid]
        self.assertEqual(r["agent"], WHO)
        self.assertEqual([(s["name"], s["tokens"], s["start_size"]) for s in r["subagents"]], [("scout", 980, 12000)])
        self.assertEqual(r["start_sizes"], [21000])


from test_collector_history import agent, iso  # noqa: E402
import test_efficiency_endpoint as EE  # noqa: E402


class Served(EE.Endpoint):
    """GET /api/efficiency carries the orders table, each row with its subagents: the figures file's source."""

    def test_the_document_carries_the_order_rows(self):
        order = "wo-%d" % 7
        self.store.track_orders(lambda stem: order if stem == "trade-a" else None)
        self.at(2.1)
        self.store.observe("agent", agent("trade-a", kind="trade", t=self.t[0]))
        self.store.observe("agent", agent("trade-a/scout", kind="subagent", parent="trade-a", t=self.t[0],
                                          model="Haiku", context_tokens=9000))
        self.store.observe("tool_call", {"id": "trade-a/scout", "t": iso(self.t[0]), "tool": "Read"})
        self.store.observe("agent", agent("trade-a/scout", kind="subagent", parent="trade-a", t=self.t[0],
                                          model="Haiku", context_tokens=15000, tokens={"input": 300, "output": 20}))
        self.store.refresh_orders({order: {"agent": "trade-a", "type": "trade", "picked": self.t[0]}})
        code, doc = self.src.doc("")
        self.assertEqual(code, 200)
        (r,) = doc["orders"]
        self.assertEqual(r["order"], order)
        self.assertEqual([(s["name"], s["model"], s["start_size"], s["calls"], s["tokens"]) for s in r["subagents"]],
                         [("scout", "Haiku", 9000, 1, 320)])


for _name in dir(EE.Endpoint):
    if _name.startswith("test_"):
        setattr(Served, _name, None)

if __name__ == "__main__":
    unittest.main()
