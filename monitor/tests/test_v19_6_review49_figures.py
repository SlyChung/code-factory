"""The first review of #49, its figures half, each red first.

  SubagentModel  (blocking 1) a subagent's row takes its running trial's or override's model, else its definition's
                 own `model:` line, else its parent's; for every type, not trades only
  MovedModel     (blocking 2) the moved-model line compares like with like, ignores case, stands a day, once a move
  Unavailable    (3) a store that cannot answer, or none, says why instead of "no tokens this week"
  Partial        (5) an order whose minutes the meter did not read across is a partial estimate
  SampleFigures  (10c) the sample shows every figure v19.6 added: a denied order's passes, the subagent days, and
                 Health's pace, moved model and subagent definitions

The second review of #49 (v20), its figures half, each red first: a definition's model is recorded as its family
(SubagentModel, 7); the owner's own planner session is its own lane (MovedModel, 2); the subagent days say when they
could not be read (Unavailable, 5); a seat carries its Opus part (SeatParts, 1); a kind holding a partial order is
partial (Partial, 4); and a direct run runs SampleFigures (8).

    python3 -m unittest discover -s tests -p 'test_v19_6_review49_figures.py'     (in monitor/)
"""
import json
import os
import shutil
import tempfile
import types
import unittest

from _collector_support import REPO  # noqa: F401

import agent_ingest
import collector
import history_store as H
import work_source as WS
from test_collector_history import T0, iso


def config(root, agents):
    return types.SimpleNamespace(agents=agents, layout={"tools_dir": "tools"},
                                 at_root=lambda p: os.path.join(root, p))


class SubagentModel(unittest.TestCase):
    AGENTS = {"inspector": {"type": "inspector", "model": "Sonnet"}, "vault": {"type": "vault", "model": "Opus"},
              "builders": {"type": "trade", "model": "Sonnet", "subagent_models": {"review": "haiku"}}}

    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="r49-")
        self.addCleanup(shutil.rmtree, self.d, True)
        self.config = config(self.d, json.loads(json.dumps(self.AGENTS)))

    def test_the_lookup_takes_the_definition_s_model_for_every_type(self):
        look = collector.subagent_lookup(self.config)
        self.assertEqual(look("inspector", "test-inspector"), "opus")
        self.assertEqual(look("vault", "mail-clerk"), "haiku")
        self.assertEqual(look("vault", "scribe"), "sonnet")
        self.assertEqual(look("inspector", "scout"), "haiku", "the inspector's scout is the trade's file")
        self.assertEqual(look("builders", "review"), "haiku", "subagent_models first")
        self.assertIsNone(look("builders", "implementation"), "inherit: the parent's")
        self.assertIsNone(look("builders", "no-such-subagent"))
        self.assertIsNone(look("nobody", "scout"))

    def test_a_running_trial_comes_before_the_definition(self):
        os.makedirs(os.path.join(self.d, "tools", "fleet"))
        with open(os.path.join(self.d, "tools", "fleet", "trials.json"), "w") as h:
            json.dump({"trials": [{"agent": "inspector", "sub": "test-inspector", "during": "sonnet",
                                   "end": 4_000_000_000}]}, h)
        self.assertEqual(collector.subagent_lookup(self.config)("inspector", "test-inspector"), "sonnet")

    def test_a_definition_s_full_id_or_quoted_alias_is_recorded_as_its_family(self):
        # the second review of #49 (figures 7): `model: claude-opus-4-5` was recorded "Claude-opus-4-5", weighed as the
        # default and left out of Opus's share; `model: "haiku"` as '"haiku"'. A scratch agents/ folder holds them.
        import fleetmodels
        from unittest import mock
        kit = os.path.join(self.d, "kit")
        for folder, name, line in (("vault", "scribe", "model: claude-opus-4-5"), ("vault", "reader", 'model: "haiku"'),
                                   ("inspector", "test-runner", "model: 'Sonnet'"),
                                   ("vault", "mail-clerk", 'model: "inherit"'), ("vault", "clerk-2", "model: default")):
            os.makedirs(os.path.join(kit, "agents", folder), exist_ok=True)
            with open(os.path.join(kit, "agents", folder, name + ".md"), "w") as h:
                h.write("---\nname: %s\n%s\n---\nAn invented definition.\n" % (name, line))
        model_of = collector.subagent_model_of(collector.subagent_lookup(self.config))
        with mock.patch.object(fleetmodels, "__file__", os.path.join(kit, "bin", "fleetmodels.py")):
            got = {(p, n): model_of({"kind": "subagent", "parent": p, "name": n}) for p, n in (
                ("vault", "scribe"), ("vault", "reader"), ("inspector", "test-runner"), ("vault", "mail-clerk"),
                ("vault", "clerk-2"))}
        self.assertEqual(got, {("vault", "scribe"): "Opus", ("vault", "reader"): "Haiku",
                               ("inspector", "test-runner"): "Sonnet", ("vault", "mail-clerk"): None,
                               ("vault", "clerk-2"): None})
        stub = collector.subagent_model_of(lambda parent, name: {"a": "claude-sonnet-4-5-20250929", "b": "FABLE",
                                                                  "c": "opus"}.get(name))
        self.assertEqual([stub({"kind": "subagent", "parent": "x", "name": n}) for n in "abcd"],
                         ["Sonnet", "Fable", "Opus", None])

    def test_the_rows_and_the_opus_seats_take_the_subagent_s_own_model(self):
        # r1: an inspector on Sonnet runs its test-inspector (opus); the vault on Opus runs its mail-clerk (haiku)
        t = [T0]
        store = H.HistoryStore(os.path.join(self.d, "h.sqlite3"), iso, clock=lambda: t[0], repo=REPO)
        self.addCleanup(store.close)
        store.model_of = collector.subagent_model_of(collector.subagent_lookup(self.config))
        fleet = agent_ingest.Fleet(lambda e, dd: store.observe(e, json.loads(json.dumps(dd))), iso, clock=lambda: t[0])

        def send(dt, **line):
            t[0] = T0 + dt
            line.setdefault("v", 1)
            self.assertEqual(fleet.ingest([json.dumps(line).encode()]), "ok", line)

        def tok(i):
            return {"input": i, "output": 0, "cache_read": 0, "cache_write": 0}
        for sid, agent, model, sub, wire in (("s-i", "inspector", "Sonnet", "test-inspector", "w1"),
                                             ("s-v", "vault", "Opus", "mail-clerk", "w2")):
            send(0, event="hello", session=sid, agent=agent, model=model, start=True)
            send(5, event="context", session=sid, tokens=tok(100), context_tokens=20000, context_limit=400000,
                 context_limit_kind="compaction")
            send(10, event="subagent_start", session=sid, subagent=wire, name=sub)
            send(11, event="context", session=sid, subagent=wire, tokens=tok(1000), context_tokens=10000,
                 context_limit=200000, context_limit_kind="compaction")
            send(70, event="context", session=sid, subagent=wire, tokens=tok(101000), context_tokens=10000,
                 context_limit=200000, context_limit_kind="compaction")
            send(75, event="subagent_stop", session=sid, subagent=wire)
        store.flush()
        rows = store.ledger_rows(T0 - 3600, T0 + 3600)
        self.assertEqual({(r["agent"], r["sub"]): r["model"] for r in rows if r["sub"]},
                         {("inspector", "test-inspector"): "Opus", ("vault", "mail-clerk"): "Haiku"})
        f = WS.week_figures(rows, {}, {}, [], T0 + 3600, "vault", WS.TOKEN_WEIGHTS, WS.MODEL_WEIGHTS)
        seat = {s["seat"]: s for s in f["seats"]}
        ti = next(s for k, s in seat.items() if "test-inspector" in k)
        self.assertEqual(ti["models"], ["opus"])
        self.assertGreater(f["by_model"].get("haiku", 0), 0, "the mail-clerk's tokens are Haiku's, not the headline's")
        self.assertGreater(f["by_model"]["opus"], f["by_model"]["haiku"])


def srow(sid, agent, t0, model, order=""):
    return {"session": sid, "agent": agent, "t0": t0, "model": model, "order": order}


class MovedModel(unittest.TestCase):
    TYPES = {"planner": "planner", "builders": "trade", "gauges": "trade"}
    NOW = 1_800_000_000.0

    def moved(self, rows, now=None):
        return WS.moved_models(rows, self.TYPES, self.NOW if now is None else now)

    def test_the_planner_s_jobs_on_their_two_models_raise_nothing(self):
        # (a): spec and phase jobs on spec_model, orders jobs on orders_model, by design
        n = self.NOW - 3600
        rows = [srow("s-1", "planner", n, "Opus", "spec@ab12cd34"), srow("s-2", "planner", n + 100, "Sonnet", "orders@t-1"),
                srow("s-3", "planner", n + 200, "Opus", "phase@3"), srow("s-4", "planner", n + 300, "Sonnet", "stuck@p1-t1501-wo4-store-the-piece")]
        rows.insert(0, srow("s-0", "planner", n - 100, "Opus", "sorting@40"))          # v2.0.0 (part 6, K4): on spec_model too
        self.assertEqual(self.moved(rows), [])
        rows.append(srow("s-5", "planner", n + 400, "Haiku", "spec@ef56ab78"))
        self.assertEqual([(m["agent"], m["from"], m["to"]) for m in self.moved(rows)], [("planner", "Opus", "Haiku")])

    def test_the_owner_s_own_planner_session_is_its_own_lane(self):
        # the second review of #49 (figures 2): a planner session with no kit job (the owner's own, floor.py) was put
        # in the orders lane, so Opus after a Sonnet orders job read as a move
        n = self.NOW - 3600
        self.assertEqual(self.moved([srow("s-1", "planner", n, "Sonnet", "orders@t"),
                                     srow("s-2", "planner", n + 10, "Opus", None)]), [])
        rows = [srow("s-1", "planner", n, "Sonnet", "orders@t"), srow("s-2", "planner", n + 10, "Opus", None),
                srow("s-3", "planner", n + 20, "Sonnet", "orders@t-2")]
        self.assertEqual(self.moved(rows), [], "nor the next orders job after it")
        rows.append(srow("s-4", "planner", n + 30, "Sonnet", ""))
        self.assertEqual([(m["agent"], m["from"], m["to"], m["session"]) for m in self.moved(rows)],
                         [("planner", "Opus", "Sonnet", "s-4")], "the owner's sessions against each other")

    def test_two_agents_of_a_type_on_different_models_raise_nothing(self):
        n = self.NOW - 3600
        rows = [srow("s-1", "builders", n, "Sonnet"), srow("s-2", "gauges", n + 10, "Haiku"),
                srow("s-3", "builders", n + 20, "Sonnet"), srow("s-4", "gauges", n + 30, "Haiku")]
        self.assertEqual(self.moved(rows), [])

    def test_names_differing_only_in_case_raise_nothing(self):
        n = self.NOW - 3600
        self.assertEqual(self.moved([srow("s-1", "builders", n, "Sonnet"), srow("s-2", "builders", n + 10, "sonnet")]), [])

    def test_a_real_move_stands_a_day_past_the_next_session_and_is_said_once(self):
        n = self.NOW - 3600
        rows = [srow("s-1", "builders", n, "Sonnet 4.5"), srow("s-2", "builders", n + 100, "Sonnet 5"),
                srow("s-3", "builders", n + 200, "Sonnet 5")]
        (line,) = self.moved(rows)
        self.assertEqual((line["from"], line["to"], line["session"], line["t"]), ("Sonnet 4.5", "Sonnet 5", "s-2", n + 100))
        self.assertEqual(self.moved(rows, now=n + 100 + 86400 + 1), [], "gone after a day")

    def test_the_store_gives_each_session_its_first_order(self):
        t = [T0]
        d = tempfile.mkdtemp(prefix="r49m-")
        self.addCleanup(shutil.rmtree, d, True)
        store = H.HistoryStore(os.path.join(d, "h.sqlite3"), iso, clock=lambda: t[0], repo=REPO)
        self.addCleanup(store.close)
        store.order_of = lambda agent: "p1-t1503-wo7-store-the-piece" if agent == "inspector" else ""     # a roster name of the toy site
        fleet = agent_ingest.Fleet(lambda e, dd: store.observe(e, json.loads(json.dumps(dd))), iso, clock=lambda: t[0])
        for dt, line in ((0, {"event": "hello", "session": "s-1", "agent": "inspector", "model": "Opus", "start": True}),
                         (5, {"event": "context", "session": "s-1", "tokens": {"input": 10, "output": 0, "cache_read": 0,
                              "cache_write": 0}, "context_tokens": 100, "context_limit": 400000,
                              "context_limit_kind": "compaction"})):
            t[0] = T0 + dt
            self.assertEqual(fleet.ingest([json.dumps(dict(line, v=1)).encode()]), "ok")
        self.assertEqual([(s["session"], s["order"]) for s in store.session_models()], [("s-1", "p1-t1503-wo7-store-the-piece")])


class Unavailable(unittest.TestCase):
    """(3) a store that fails to answer read as a quiet week: "no tokens this week"."""

    def setUp(self):
        import test_v19_5_work as V5
        self.V5 = V5
        V5.Source.setUp(self)

    def spend(self, store):
        return WS.WorkSource(self.config, store=store, agents=lambda: self.V5.AGENTS, clock=lambda: self.V5.NOW).doc()[1]["spend"]

    def test_a_store_that_cannot_answer_says_so(self):
        V5 = self.V5

        class Store:
            def order_rows(self):
                return V5.WS.costs()

            def ledger_rows(self, frm=None, to=None, marked=False):
                raise OSError("database is locked")
        self.assertEqual(self.spend(Store())["figures"]["unavailable"], "the history store could not be read (database is locked)")

    def test_no_store_says_so(self):
        self.assertEqual(self.spend(None)["figures"]["unavailable"], "the monitor keeps no history store")

    def test_subagent_days_that_cannot_be_read_say_so(self):
        # the second review of #49 (figures 5): a failed read of the subagent days read as "No subagent run recorded"
        V5 = self.V5

        class Store:
            fail = True

            def order_rows(self):
                return V5.WS.costs()

            def subagent_starts(self):
                return []

            def subagent_days(self, tz, frm=None, to=None):
                if self.fail:
                    raise OSError("database is locked")
                return []
        store = Store()
        self.assertEqual(self.spend(store)["subagent_days_unavailable"],
                         "the history store could not be read (database is locked)")
        store.fail = False
        self.assertIsNone(self.spend(store)["subagent_days_unavailable"], "an empty fortnight is a quiet one")
        self.assertEqual(self.spend(None)["subagent_days_unavailable"], "the monitor keeps no history store")


class SeatParts(unittest.TestCase):
    """The second review of #49 (figures 1): with subagents on their own models the spec seat's models are always
    Haiku, Opus and Sonnet, and its words dropped Opus. A seat carries its Opus part and whether the rest of it is its
    subagents'."""

    def seats(self, extra):
        import test_v19_6_opus_figures as O
        ledger, timeline, ends = O.week()
        f = WS.week_figures(ledger + extra, timeline, ends, [], O.NOW, "vault", O.TW, O.MW)
        return {s["seat"]: s for s in f["seats"]}

    def test_a_seat_carries_its_opus_part_and_whose_the_rest_is(self):
        import test_v19_6_opus_figures as O
        s = self.seats([O.lrow(O.M0 + 11, "planner", "Haiku", 900, sub="spec-reader"),
                        O.lrow(O.M0 + 12, "planner", "Sonnet", 300, sub="second-reader")])
        self.assertEqual(s["spec"]["models"], ["haiku", "opus", "sonnet"])
        self.assertEqual((s["spec"]["opus"], s["spec"]["weighted"]), (2000 * 5, 2000 * 5 + 900 * 3 + 300 * 3))   # O.MW: Haiku the default 3
        self.assertTrue(s["spec"]["rest_subagents"], "the rest is its subagents'")
        self.assertEqual((s["vault"]["opus"], s["vault"]["rest_subagents"]), (5000, False))
        s = self.seats([O.lrow(O.M0 + 11, "planner", "Sonnet", 100)])
        self.assertFalse(s["spec"]["rest_subagents"], "the planner's own session on Sonnet is not a subagent's")
        s = self.seats([O.lrow(O.M0 + 21, "inspector", "Sonnet", 100, sub="test-inspector")])
        self.assertFalse(s["test-inspector"]["rest_subagents"], "the test-inspector's rows are the seat's own")


class Partial(unittest.TestCase):
    """(5) an order whose span the meter's readings do not cover gets part of its cost, and is said to be partial."""

    def points(self, samples):
        import test_v19_6_opus_figures as O
        ledger, timeline, ends = O.week()
        return WS.week_figures(ledger, timeline, ends, samples, O.NOW, "vault", O.TW, O.MW)["points"]

    def test_covered_from_its_first_row_to_its_last_it_is_whole(self):
        import test_v19_6_opus_figures as O
        p = self.points([((O.M0 + 25) * 60.0, 10.0, 1.0), ((O.M0 + 35) * 60.0, 12.0, 1.0)])
        self.assertEqual((p["p1-t1-wo1-store-the-piece"]["partial"], p["p1-t1-wo2-store-the-piece"]["partial"]), (False, False))

    def test_no_reading_before_its_first_row_is_partial(self):
        import test_v19_6_opus_figures as O
        p = self.points([((O.M0 + 30.5) * 60.0, 10.0, 1.0), ((O.M0 + 35) * 60.0, 12.0, 1.0)])
        self.assertTrue(p["p1-t1-wo1-store-the-piece"]["partial"], "its 3000 at M0 + 30 fall before the first reading")

    def test_a_reset_in_the_middle_is_partial_and_a_flat_reading_is_not(self):
        import test_v19_6_opus_figures as O
        t = lambda m: (O.M0 + m) * 60.0  # noqa: E731
        p = self.points([(t(25), 10.0, 1.0), (t(30.5), 11.0, 1.0), (t(35), 0.5, 2.0)])
        self.assertTrue(p["p1-t1-wo1-store-the-piece"]["partial"])
        p = self.points([(t(25), 10.0, 1.0), (t(30.5), 11.0, 1.0), (t(35), 11.0, 1.0)])
        self.assertFalse(p["p1-t1-wo1-store-the-piece"]["partial"], "a reading that did not move still covers its minutes")

    def test_a_kind_holding_a_partial_order_is_partial(self):
        # the second review of #49 (figures 4): the tests/code line summed its orders' points and dropped `partial`
        import test_v19_6_opus_figures as O
        rec = O.record({"p1-t1-wo1-store-the-piece": "code", "p1-t1-wo2-store-the-piece": "code", "p1-t1501-wo3-store-the-piece-tests": "tests"})
        costs = [O.crow("p1-t1-wo1-store-the-piece", 1000), O.crow("p1-t1-wo2-store-the-piece", 2000), O.crow("p1-t1501-wo3-store-the-piece-tests", 4000)]
        fig = {"week_tokens": 7000, "by_model": {}, "opus_share": None, "seats": [], "incomplete_days": [],
               "points": {"p1-t1-wo1-store-the-piece": {"pct": 1.0, "shared": 0, "partial": False},
                          "p1-t1-wo2-store-the-piece": {"pct": 0.5, "shared": 0, "partial": True},
                          "p1-t1501-wo3-store-the-piece-tests": {"pct": 2.0, "shared": 0, "partial": False}}}
        k = WS.spend_doc(rec, costs, O.NOW, {"confirmed": 0, "denied": 0}, None, O.TW, O.MW, figures=fig)["figures"]["kinds"]
        self.assertEqual({n: (x["points"], x["partial"]) for n, x in k.items()},
                         {"code": (1.5, True), "tests": (2.0, False)})


class SampleFigures(unittest.TestCase):
    """(10c) The committed sample draws every new figure, and a denied verdict this week has its order's passes."""

    def setUp(self):
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
        import work_sample
        self.d = json.loads(work_sample.text())

    def test_a_denied_order_this_week_has_its_two_passes(self):
        f = self.d["spend"]["figures"]
        self.assertTrue(f["denied"]["denied"])
        self.assertTrue(f["denied_passes"], "verdicts denied this week, and no order denied")
        p = f["denied_passes"][0]
        self.assertGreater(p["first"], 0)
        self.assertGreater(p["second"], 0)

    def test_the_subagent_days_are_drawn(self):
        days = self.d["spend"]["subagent_days"]
        self.assertTrue(days)
        self.assertTrue(any(r["served"] for r in days) and any(not r["served"] for r in days))
        self.assertEqual(self.d["spend"]["subagent_today"], self.d["now"][:10])

    def test_health_has_its_pace_a_moved_model_and_the_subagent_definitions(self):
        h = self.d["health"]
        self.assertTrue(h["pace"]["words"])
        self.assertEqual(len(h["models"]), 1)
        self.assertTrue(h["subagents"]["unmeasured"])
        self.assertTrue(h["subagents"]["over"])


if __name__ == "__main__":
    unittest.main()
