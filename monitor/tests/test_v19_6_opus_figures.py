"""v19.6 (K4): the figures that decide the Opus question, on Efficiency.

- Each Opus seat's share of all the week's tokens (data decision 3, settled in v19.6: the ledger's weighted tokens, the
  owner-free fleet's whole week, not the orders' only), separately: the vault's own session, the planner's spec and
  phase jobs, the test-inspector subagent. The headline's shares by model are on the same base.
- An order's cost in points of the weekly limit, from the meter's movement while it ran: each rise between two
  readings of one week is shared by the weighted tokens spent in it (an order's: its agent's ledger rows while that
  agent had it picked), so it is an estimate, and says when another order shared a rise.
- Tests orders and code orders apart; a denied order's first pass and its second, split at its first denial.
- A day holding marked ledger rows is incomplete, not quiet.

    python3 -m unittest discover -s tests -p 'test_v19_6_opus_figures.py'     (in monitor/)
"""
import datetime
import unittest

from _collector_support import REPO  # noqa: F401

import board
import efficiency
import test_v19_5_work as V5
import work_source as WS
from test_v19_2_order_costs import Costs, T0
from test_v19_4_subagent_costs import Subagents

MW = {"opus": 5, "sonnet": 3, "default": 3}
TW = {"input": 1, "output": 5, "cache_read": 0.1, "cache_write_5m": 1.25, "cache_write_1h": 2}
NOW = 1_800_000_000.0           # a Friday; the week is the seven days to it
M0 = int((NOW - 3 * 86400) // 60)
SPEC = "spec@" + "ab12cd34"


def lrow(minute, agent, model, inp, sub=""):
    return {"minute": minute, "agent": agent, "sub": sub, "model": model, "activity": "code", "task": "",
            "input": inp, "output": 0, "cache_read": 0, "cache_write": 0, "calls": 1, "starts": 0,
            "weighted_only": 0, "w": 0, "estimated": 0, "no_usage": 0, "marked": 0}


def week():
    """vault 1000 Opus input, the planner 2000 Opus on the spec job, the inspector's test-inspector 500 Opus, the
    builders 3000 Sonnet on p1-t1-wo1-store-the-piece and 1000 Sonnet on p1-t1-wo2-store-the-piece, and 100 Sonnet the builders spent on no order."""
    ledger = [lrow(M0, "vault", "Opus", 1000),
              lrow(M0 + 10, "planner", "Opus", 2000),
              lrow(M0 + 20, "inspector", "Opus", 500, sub="test-inspector"),
              lrow(M0 + 30, "builders", "Sonnet", 3000),
              lrow(M0 + 31, "builders", "Sonnet", 1000, sub="scout"),       # its subagent, on the order it had
              lrow(M0 + 30, "others", "Sonnet", 1000),
              lrow(M0 + 50, "builders", "Sonnet", 100)]
    timeline = {"planner": [(M0 + 5, SPEC)], "builders": [(M0 + 29, "p1-t1-wo1-store-the-piece")],
                "others": [(M0 + 29, "p1-t1-wo2-store-the-piece")]}
    ends = {SPEC: None, "p1-t1-wo1-store-the-piece": (M0 + 40) * 60.0, "p1-t1-wo2-store-the-piece": (M0 + 40) * 60.0}
    return ledger, timeline, ends


def weighed(rows):
    return sum(efficiency.weigh(r, TW, MW) for r in rows)


class Seats(unittest.TestCase):
    def figures(self, ledger=None, samples=()):
        ledger_, timeline, ends = week()
        return WS.week_figures(ledger_ if ledger is None else ledger, timeline, ends, list(samples), NOW, "vault",
                               TW, MW)

    def test_each_opus_seat_s_share_is_of_all_the_week_s_tokens(self):
        f = self.figures()
        total = weighed(week()[0])
        seats = {s["seat"]: s for s in f["seats"]}
        self.assertEqual(list(seats), ["vault", "spec", "test-inspector"])
        self.assertAlmostEqual(seats["vault"]["share"], 1000 * 5 / total)
        self.assertAlmostEqual(seats["spec"]["share"], 2000 * 5 / total)
        self.assertAlmostEqual(seats["test-inspector"]["share"], 500 * 5 / total)
        self.assertEqual(seats["spec"]["models"], ["opus"])
        self.assertEqual(f["week_tokens"], total)

    def test_the_headline_s_shares_by_model_are_on_the_same_base(self):
        f = self.figures()
        total = weighed(week()[0])
        self.assertAlmostEqual(f["by_model"]["opus"], 3500 * 5 / total)
        self.assertAlmostEqual(f["by_model"]["sonnet"], 5100 * 3 / total)
        self.assertEqual(f["opus_share"], f["by_model"]["opus"])

    def test_a_week_with_no_work_shows_no_opus_share(self):
        f = self.figures(ledger=[])
        self.assertEqual((f["opus_share"], f["by_model"], f["week_tokens"]), (None, {}, 0))
        self.assertEqual([s["share"] for s in f["seats"]], [None, None, None])

    def test_rows_before_the_week_are_not_its(self):
        old = lrow(int((NOW - 8 * 86400) // 60), "vault", "Opus", 9999)
        self.assertEqual(self.figures(ledger=week()[0] + [old])["week_tokens"], weighed(week()[0]))


class Points(unittest.TestCase):
    def points(self, samples):
        ledger, timeline, ends = week()
        return WS.week_figures(ledger, timeline, ends, samples, NOW, "vault", TW, MW)["points"]

    def test_a_rise_is_shared_by_the_tokens_spent_in_it_and_says_so(self):
        t0, t1 = (M0 + 25) * 60.0, (M0 + 35) * 60.0       # p1-t1-wo1-store-the-piece (3000 + 1000 Sonnet) beside p1-t1-wo2-store-the-piece (1000 Sonnet)
        p = self.points([(t0, 10.0, 1.0), (t1, 12.0, 1.0)])
        self.assertAlmostEqual(p["p1-t1-wo1-store-the-piece"]["pct"], 2.0 * 4 / 5)
        self.assertAlmostEqual(p["p1-t1-wo2-store-the-piece"]["pct"], 2.0 * 1 / 5)
        self.assertEqual((p["p1-t1-wo1-store-the-piece"]["shared"], p["p1-t1-wo2-store-the-piece"]["shared"]), (1, 1))

    def test_an_order_alone_in_a_rise_takes_its_share_of_everything_spent(self):
        t0, t1 = (M0 + 5) * 60.0, (M0 + 15) * 60.0         # only the planner's spec job spent
        p = self.points([(t0, 10.0, 1.0), (t1, 11.5, 1.0)])
        self.assertAlmostEqual(p[SPEC]["pct"], 1.5)
        self.assertEqual(p[SPEC]["shared"], 0)

    def test_tokens_spent_on_no_order_take_their_part_of_a_rise(self):
        t0, t1 = (M0 - 5) * 60.0, (M0 + 15) * 60.0         # the vault's 5000 weighted beside the spec job's 10000
        p = self.points([(t0, 10.0, 1.0), (t1, 13.0, 1.0)])
        self.assertAlmostEqual(p[SPEC]["pct"], 3.0 * 10000 / 15000)

    def test_a_reset_or_a_fall_moves_nothing(self):
        t0, t1, t2 = (M0 + 25) * 60.0, (M0 + 35) * 60.0, (M0 + 36) * 60.0
        self.assertEqual(self.points([(t0, 50.0, 1.0), (t1, 2.0, 2.0)]), {})
        self.assertEqual(self.points([(t0, 50.0, 1.0), (t1, 49.0, 1.0)]), {})
        self.assertEqual(self.points([(t0, 50.0, 1.0), (t2, 52.0, 2.0)]), {})

    def test_after_its_end_an_agent_s_tokens_are_no_longer_the_order_s(self):
        t0, t1 = (M0 + 41) * 60.0, (M0 + 60) * 60.0        # p1-t1-wo1-store-the-piece ended at M0 + 40; the builders' 100 are no order's
        self.assertEqual(self.points([(t0, 10.0, 1.0), (t1, 11.0, 1.0)]), {})


class Attribution(unittest.TestCase):
    def test_a_row_is_the_order_its_agent_last_had_picked(self):
        _, timeline, ends = week()
        at = lambda agent, m: WS.order_at(timeline, ends, agent, m)     # noqa: E731
        self.assertEqual([at("builders", M0 + 28), at("builders", M0 + 31), at("builders", M0 + 46),
                          at("planner", M0 + 9000), at("nobody", M0)], [None, "p1-t1-wo1-store-the-piece", None, SPEC, None])


def record(kinds, denied=()):
    rec = board.Record()
    for oid, kind in kinds.items():
        rulings = [{"verdict": "deny", "at": NOW - 3600, "by": "inspector"}] if oid in denied else []
        rec.orders[oid] = {"id": oid, "kind": kind, "status": "picked", "since": NOW - 7200, "agent": "builders",
                           "rulings": rulings}
    return rec


def crow(oid, inp, picked=NOW - 7200, ended=NOW - 600):
    return {"order": oid, "agent": "builders", "type": "trade", "model": "Sonnet", "sessions": ["s-" + oid],
            "start_sizes": [1], "picked": picked, "ended": ended, "how": "done", "input": inp, "output": 0,
            "cache_read": 0, "cache_write": 0, "subagents": []}


class Kinds(unittest.TestCase):
    def test_tests_orders_and_code_orders_are_shown_apart(self):
        rec = record({"p1-t1-wo1-store-the-piece": "tests", "p1-t1-wo2-store-the-piece": "code", "p1-t1501-wo3-store-the-piece-tests": "code", "p1-t1501-wo4-store-the-piece": "merge"})
        costs = [crow("p1-t1-wo1-store-the-piece", 1000), crow("p1-t1-wo2-store-the-piece", 2000), crow("p1-t1501-wo3-store-the-piece-tests", 4000), crow("p1-t1501-wo4-store-the-piece", 8000)]
        k = WS.spend_doc(rec, costs, NOW, {"confirmed": 0, "denied": 0}, None, TW, MW)["figures"]["kinds"]
        self.assertEqual(sorted(k), ["code", "tests"])
        self.assertEqual((k["tests"]["orders"], k["tests"]["weighted"]), (1, 3000))
        self.assertEqual((k["code"]["orders"], k["code"]["weighted"], k["code"]["median"]), (2, 18000, 9000))

    def test_a_denied_order_s_first_pass_and_second(self):
        rec = record({"p1-t1-wo1-store-the-piece": "code", "p1-t1-wo2-store-the-piece": "code"}, denied={"p1-t1-wo1-store-the-piece"})
        passes = {"p1-t1-wo1-store-the-piece": {"first": dict(crow("p1-t1-wo1-store-the-piece", 1000), subagents=[{"name": "scout", "model": "Sonnet",
                                                                             "input": 100, "output": 0,
                                                                             "cache_read": 0, "cache_write": 0}]),
                            "second": crow("p1-t1-wo1-store-the-piece", 500)}}
        f = WS.spend_doc(rec, [crow("p1-t1-wo1-store-the-piece", 1500), crow("p1-t1-wo2-store-the-piece", 10)], NOW, {"confirmed": 0, "denied": 1}, None, TW,
                         MW, passes=passes)["figures"]
        (d,) = f["denied_passes"]
        self.assertEqual((d["order"], d["first"], d["second"]), ("p1-t1-wo1-store-the-piece", 3300, 1500))


class Marked(unittest.TestCase):
    def test_a_day_holding_marked_rows_is_incomplete(self):
        day = datetime.datetime.fromtimestamp(M0 * 60, datetime.timezone.utc).strftime("%Y-%m-%d")
        ledger, timeline, ends = week()
        f = WS.week_figures(ledger, timeline, ends, [], NOW, "vault", TW, MW, marked=[M0 + 3, M0 + 4])
        self.assertEqual(f["incomplete_days"], [day])
        f = WS.week_figures(ledger, timeline, ends, [], NOW, "vault", TW, MW,
                            marked=[int((NOW - 9 * 86400) // 60)])
        self.assertEqual(f["incomplete_days"], [], "a marked day outside the week is not this week's")


class Wired(unittest.TestCase):
    """The work source reads the week from the store (ledger rows, the order timeline, the meter's readings, the marked
    minutes, a denied order's passes) and the document carries the figures and each order's estimate."""
    setUp = V5.Source.setUp

    def doc(self, calls):
        import work_source
        now = V5.NOW
        m = int((now - 1800) // 60)

        class Store:
            def order_rows(self):
                return V5.WS.costs()

            def ledger_rows(self, frm=None, to=None, marked=False):
                calls.append(("ledger", frm, to))
                return [lrow(int((now - 3600) // 60), "keeper", "Opus", 1000), lrow(m, "builders", "Sonnet", 2000)]

            def order_timeline(self, frm, to):
                return {"builders": [(int((now - 10800) // 60), "p1-t1501-wo4-store-the-piece")]}

            def meter_samples(self):
                return [(now - 2400, 10.0, 1.0), (now - 600, 12.0, 1.0)]

            def marked_minutes(self):
                return [m - 5]

            def order_passes(self, cuts):
                calls.append(("passes", sorted(cuts)))
                return {}
        return work_source.WorkSource(self.config, store=Store(), agents=lambda: V5.AGENTS, clock=lambda: now).doc()

    def test_the_document_carries_the_seats_the_points_and_the_incomplete_days(self):
        calls = []
        code, doc = self.doc(calls)
        self.assertEqual(code, 200, doc)
        f = doc["spend"]["figures"]
        vault = f["seats"][0]
        self.assertEqual((vault["seat"], vault["weighted"]), ("vault", 5000))
        self.assertAlmostEqual(vault["share"], 5000 / 11000)
        self.assertAlmostEqual(f["opus_share"], 5000 / 11000)
        job4 = {o["id"]: o for o in doc["orders"]}["p1-t1501-wo4-store-the-piece"]
        self.assertEqual(job4["cost"]["points"], {"pct": 2.0, "shared": 0, "partial": False})
        self.assertEqual(f["kinds"]["code"]["points"], 2.0)
        self.assertEqual(len(f["incomplete_days"]), 1)
        (_, frm, to), = [c for c in calls if c[0] == "ledger"]
        self.assertEqual(to, V5.NOW)
        self.assertLessEqual(frm, V5.NOW - 7 * 86400, "the ledger is read from before the week, for orders begun then")


class Store(Subagents):
    def test_the_timeline_holds_each_minute_s_order_and_each_subagent_run_s_start(self):
        oid = self.worked(["scout"])
        tl = self.store.order_timeline(T0 - 3600, T0 + 3600)
        self.assertIn((int((T0 + 30) // 60), oid), tl["pipeworks"])
        self.assertTrue(all(isinstance(m, int) for m, _ in tl["pipeworks"]))
        self.assertEqual(tl["pipeworks"], sorted(tl["pipeworks"]))


class Passes(Costs):
    def test_a_denied_order_s_tokens_split_at_its_first_denial(self):
        self.hello(0, "s-1")
        self.context(5, "s-1", 50, 5, ctx=19000)
        oid = self.order(10)
        self.pick(20, oid)
        self.context(120, "s-1", 1050, 15)
        self.done(200, oid)
        rec = board.load(self.vault)
        board.rule(self.vault, oid, "deny", "the test pins setup", "inspector", T0 + 300, reopen=True,
                   failed=board.coverable(rec, rec.orders[oid])[:1])
        self.pick(400, oid)
        self.context(500, "s-1", 1550, 25)
        self.done(600, oid)
        self.rows()
        p = self.store.order_passes({oid: T0 + 300})[oid]
        self.assertEqual((p["first"]["input"], p["first"]["output"]), (1000, 10))
        self.assertEqual((p["second"]["input"], p["second"]["output"]), (500, 10))


if __name__ == "__main__":
    unittest.main()
