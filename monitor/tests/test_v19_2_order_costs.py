"""v19.2 addendum, A5: each order's cost, and each session's start size, are recorded.

For every order that reaches a form the monitor's store holds one row: the order, its agent and type, the model, the id
of each session that worked it (the monitor's own session ids: a /clear starts a new one), when it was picked and when
it ended, how it ended (done, held, stuck or denied), the calls and the tokens by the four kinds. For every main session
it holds the start size, the context reading at its first call. Tokens of a session working no order are counted under
no order, never dropped: a day's order rows and no-order rows add up to that day's ledger (its main sessions' rows;
subagents are outside this item). The daily export gains orders-<day>.csv. Nothing acts on the figures.

How a token finds its order: when it arrives, the order its agent has picked in the board's record (bin/board.py), if
any. A token after the form (the order no longer picked) is no order's, though its session has not been cleared yet.

    python3 -m unittest discover -s tests -p 'test_v19_2_order_costs.py'     (in monitor/)
"""
import csv
import datetime
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

from _collector_support import REPO

import agent_ingest
import base_export
import history_store as H
import order_costs
from test_collector_history import T0, iso

sys.path.insert(0, os.path.join(os.path.dirname(REPO), "bin", "tests"))
import test_v19_1_record as R  # noqa: E402
board = R.board
UTC = datetime.timezone.utc
WHO = "pipeworks"


class Costs(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="fm-a5-")
        self.vault = R.toy_vault(self.dir)
        board.convert(self.vault, now=T0 - 86400)
        self.path = os.path.join(self.dir, "state", "history.sqlite3")
        self.t = [T0]
        self.store = H.HistoryStore(self.path, iso, clock=lambda: self.t[0], repo=REPO)
        self.fleet = agent_ingest.Fleet(lambda e, d: self.store.observe(e, json.loads(json.dumps(d))), iso,
                                        clock=lambda: self.t[0])
        self.costs = order_costs.OrderCosts(self.vault, types={WHO: "trade"})
        self.store.track_orders(self.costs.order_of)

    def tearDown(self):
        try:
            self.store.close()
        except Exception:
            pass
        shutil.rmtree(self.dir, ignore_errors=True)

    def at(self, dt):
        self.t[0] = T0 + dt

    def send(self, dt, **line):
        self.at(dt)
        line.setdefault("v", 1)
        self.assertEqual(self.fleet.ingest([json.dumps(line).encode("utf-8")]), "ok", line)

    def hello(self, dt, sid, start=True):
        self.send(dt, event="hello", session=sid, agent=WHO, model="Sonnet", **({"start": True} if start else {}))

    def context(self, dt, sid, i, o=0, cr=0, ctx=None):
        self.send(dt, event="context", session=sid, tokens={"input": i, "output": o, "cache_read": cr, "cache_write": 0},
                  context_tokens=ctx or 20000, context_limit=400000, context_limit_kind="compaction")

    def call(self, dt, sid):
        self.send(dt, event="tool", session=sid, tool="Bash", activity="code")

    def order(self, dt):
        oid = board.add_order(self.vault, "p1-t2-builders", WHO, now=T0 + dt, who="orchestrator")
        board.settle(self.vault, T0 + dt)
        return oid

    def pick(self, dt, oid):
        board.pick(self.vault, oid, WHO, T0 + dt)

    def done(self, dt, oid):
        board.report_done(self.vault, oid, "abc1234", {"t2-r1": "test_one"}, WHO, T0 + dt)

    def rows(self):
        return {r["order"]: r for r in self.store.refresh_orders(self.costs.info())}

    def ledger_main(self, day):
        self.store.flush()
        con = sqlite3.connect(self.path)
        try:
            lo = int(datetime.datetime.fromisoformat(day).replace(tzinfo=UTC).timestamp() // 60)
            return con.execute("SELECT COALESCE(SUM(input + output + cache_read + cache_write), 0) FROM ledger "
                               "WHERE sub = '' AND minute >= ? AND minute < ?", (lo, lo + 1440)).fetchone()[0]
        finally:
            con.close()


class TheAgentThatPicked(Costs):
    def test_an_order_given_to_another_agent_since_costs_the_one_that_worked_it(self):
        oid = self.order(0)
        self.pick(10, oid)
        with board.locked(self.vault):
            rec = board.load(self.vault)
            board._save_many(self.vault, rec, [("orders", dict(rec.orders[oid], agent="parcels", status="open"))], "kit", T0 + 20, "test")
        self.assertEqual((self.costs.info()[oid]["agent"], self.costs.info()[oid]["type"]), (WHO, "trade"))


class EachEvent(Costs):
    """v22.1, the fifth review: order_of is asked at every token and tool call, so it does not go over the board each time."""

    def looks(self, fn):
        seen, real = [], board._refresh
        with mock.patch.object(board, "_refresh", lambda vault: seen.append(1) or real(vault)):
            fn()
        return len(seen)

    def test_a_hundred_events_look_at_the_board_once(self):
        oid = self.order(0)
        self.pick(10, oid)
        self.costs.order_of(WHO)
        with mock.patch.object(order_costs.time, "monotonic", lambda: 1000.0):
            self.costs.order_of(WHO)
            self.assertEqual(self.looks(lambda: [self.assertEqual(self.costs.order_of(WHO), oid) for _ in range(100)]), 0)
            self.done(20, oid)                                      # any write of the kit's is seen at the next event
            self.assertIsNone(self.costs.order_of(WHO))

    def test_a_file_changed_with_no_line_in_the_log_is_seen_after_a_moment(self):
        oid = self.order(0)
        self.pick(10, oid)
        now = [1000.0]
        with mock.patch.object(order_costs.time, "monotonic", lambda: now[0]):
            self.assertEqual(self.costs.order_of(WHO), oid)
            path = os.path.join(self.vault, board.load(self.vault).rel[oid])
            with open(path) as h:
                item = json.load(h)
            with open(path, "w") as h:
                json.dump(dict(item, status="held"), h)
            now[0] += order_costs.AGAIN
            self.assertIsNone(self.costs.order_of(WHO))


class Since(Costs):
    def test_the_store_says_when_it_began_counting(self):
        # the review of #47 (data 4): what Efficiency's "counted since" reads, and it never moves
        self.assertEqual(self.store.orders_since(), T0)
        self.t[0] = T0 + 3600
        self.store.track_orders(self.costs.order_of)
        self.assertEqual(self.store.orders_since(), T0)


class OneOrder(Costs):
    def test_a_model_changed_mid_order_is_the_row_s_larger_model_never_a_mixed_key(self):
        # the review of #47 (data 10h): GROUP_CONCAT(DISTINCT model) gave "Sonnet,Opus", which no figure reads
        self.hello(0, "s-1")
        oid = self.order(10)
        self.pick(20, oid)
        self.context(31, "s-1", 1000, 10)
        self.send(35, event="hello", session="s-1", agent=WHO, model="Opus")
        self.context(41, "s-1", 9000, 90)
        self.done(50, oid)
        self.assertEqual(self.rows()[oid]["model"], "Opus")

    def test_picked_worked_and_reported_done_is_one_row(self):
        self.hello(0, "s-1")
        self.context(5, "s-1", 100, 10, ctx=21000)                       # the session's first call: its start size
        oid = self.order(10)
        self.pick(20, oid)
        self.call(30, "s-1")
        self.context(31, "s-1", 1100, 60, 50000)
        self.call(40, "s-1")
        self.context(41, "s-1", 1600, 90, 90000)
        self.done(50, oid)
        rows = self.rows()
        self.assertEqual(list(rows), [oid])
        r = rows[oid]
        self.assertEqual((r["agent"], r["type"], r["model"], r["sessions"], r["start_sizes"]),
                         (WHO, "trade", "Sonnet", ["s-1"], [21000]))
        self.assertEqual((r["input"], r["output"], r["cache_read"], r["cache_write"], r["calls"]), (1500, 80, 90000, 0, 2))
        self.assertEqual((r["picked"], r["ended"], r["how"], r["sessions_on_record"]), (T0 + 20, T0 + 50, "done", True))

    def test_tokens_after_the_form_before_the_clear_are_no_order_s(self):
        self.hello(0, "s-1")
        oid = self.order(10)
        self.pick(20, oid)
        self.context(31, "s-1", 1000, 10)
        self.done(50, oid)
        self.context(55, "s-1", 1300, 40)                                 # the reply after the form, before the clear
        r = self.rows()[oid]
        self.assertEqual((r["input"], r["output"]), (1000, 10))
        none = [x for x in self.store.order_day_rows(UTC) if x["order"] == ""]
        self.assertEqual(sum(x["input"] + x["output"] for x in none), 300 + 30)


class TwoSessions(Costs):
    def test_an_order_denied_after_its_session_was_cleared_has_both(self):
        self.hello(0, "s-1")
        self.context(5, "s-1", 50, 5, ctx=19000)
        oid = self.order(10)
        self.pick(20, oid)
        self.context(31, "s-1", 1050, 15)
        self.done(50, oid)
        self.send(60, event="bye", session="s-1")                       # the verdict wait ran out: cleared
        self.hello(61, "s-2")
        self.context(62, "s-2", 40, 4, ctx=18500)
        rec = board.load(self.vault)                                    # v19.4 (K3): a denial names what failed
        board.rule(self.vault, oid, "deny", "the test pins setup", "inspector", T0 + 70, reopen=True,
                   failed=board.coverable(rec, rec.orders[oid])[:1])
        self.pick(80, oid)
        self.context(90, "s-2", 540, 24)
        board.stuck(self.vault, oid, "nothing to name", WHO, T0 + 100)
        r = self.rows()[oid]
        self.assertEqual((r["sessions"], r["start_sizes"]), (["s-1", "s-2"], [19000, 18500]))
        self.assertEqual((r["input"], r["output"]), (1000 + 500, 10 + 20))
        self.assertEqual((r["picked"], r["ended"], r["how"]), (T0 + 20, T0 + 100, "stuck"))


class TheDay(Costs):
    def test_order_rows_and_no_order_rows_equal_the_day_s_ledger(self):
        self.hello(0, "s-1")
        self.context(5, "s-1", 100, 10, 3000)
        a = self.order(10)
        self.pick(20, a)
        self.context(31, "s-1", 900, 50, 40000)
        self.done(40, a)
        self.context(45, "s-1", 1000, 70, 41000)
        b = self.order(100)
        self.pick(110, b)
        self.context(130, "s-1", 1800, 90, 80000)
        board.ask(self.vault, b, "keeper", "Which clock?", WHO, T0 + 140)
        self.rows()
        day = datetime.datetime.fromtimestamp(T0, UTC).date().isoformat()
        got = self.store.order_day_rows(UTC)
        self.assertEqual({x["order"] for x in got}, {a, b, ""})
        total = sum(x["input"] + x["output"] + x["cache_read"] + x["cache_write"] for x in got)
        self.assertEqual(total, self.ledger_main(day))
        self.assertGreater(total, 0)
        out = os.path.join(self.dir, "export")
        base_export.write_csv(self.store, out, day, UTC)
        with open(os.path.join(out, "orders-%s.csv" % day), newline="") as h:
            lines = list(csv.DictReader(h))
        self.assertEqual(sum(int(x["input"]) + int(x["output"]) + int(x["cache_read"]) + int(x["cache_write"])
                             for x in lines), total)
        self.assertEqual({x["how"] for x in lines if x["order"] == b}, {"held"})


class FirstRun(Costs):
    def test_an_order_picked_before_the_install_says_so_and_one_ended_before_has_no_row(self):
        self.store.close()
        os.remove(self.path)
        old = self.order(-500)
        self.pick(-400, old)
        self.done(-300, old)                                              # ended before the install: no row
        inflight = self.order(-200)
        self.pick(-100, inflight)                                         # picked before it: no session on record
        self.store = H.HistoryStore(self.path, iso, clock=lambda: self.t[0], repo=REPO)
        self.fleet = agent_ingest.Fleet(lambda e, d: self.store.observe(e, json.loads(json.dumps(d))), iso,
                                        clock=lambda: self.t[0])
        self.store.track_orders(self.costs.order_of)
        self.hello(0, "s-1", start=False)
        self.context(5, "s-1", 9000, 900)
        self.context(20, "s-1", 9400, 930)
        rows = self.rows()
        self.assertEqual(list(rows), [inflight])
        self.assertFalse(rows[inflight]["sessions_on_record"])
        self.assertEqual(rows[inflight]["start_sizes"], [None], "a session re-learned has no start size")


if __name__ == "__main__":
    unittest.main()
