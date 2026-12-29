"""v22.2 (K5): the Efficiency screen's inspections: each ruling the kit recorded, by day, light beside strict, with the
tokens of the subagents whose description names its order, and the faults found later in work that was confirmed.

    python3 -m unittest discover -s tests -p 'test_v22_2_efficiency.py'     (in monitor/)
"""
import datetime
import json
import os
import tempfile
import unittest

import _collector_support  # noqa: F401  (the collector's folder on the path)
import efficiency_source
import inspection_figures as F
from test_v19_4_subagent_costs import Subagents

UTC = datetime.timezone.utc
DAY = datetime.datetime(2026, 12, 24, 12, tzinfo=UTC).timestamp()
MIN = 60.0


def W(n):
    return "wo%d" % n


def ruling(n, verdict="confirm", risk="light", look=1, t=DAY, waited=2, took=5, **more):
    return dict({"what": "ruling", "t": t, "order": W(n), "verdict": verdict, "risk": risk, "look": look,
                 "reported": t - (waited + took) * MIN, "began": t - took * MIN, "waited": waited * MIN, "took": took * MIN,
                 "faults": [], "filed": []}, **more)


class Figures(unittest.TestCase):
    def test_a_day_light_beside_strict(self):
        lines = [ruling(1), ruling(2, "deny", took=9, faults=[{"question": "exercises"}, {"question": "can pass"}]),
                 ruling(2, look=2, took=1, filed=["p1-t1102-builders"]),
                 ruling(3, "deny", "strict", took=20, waited=10, faults=[{"question": "exercises"}]),
                 {"what": "found later", "t": DAY, "order": W(1), "risk": "light"},
                 {"what": "brief", "t": DAY, "order": W(9)}]
        got = F.figures(lines, [], UTC)
        self.assertEqual([d["day"] for d in got["days"]], ["2026-12-24"])
        day = got["days"][0]
        self.assertEqual((day["all"]["n"], day["all"]["denied"], day["all"]["first"], day["all"]["first_denied"]), (4, 2, 3, 2))
        self.assertEqual((day["light"]["took"], day["strict"]["took"], day["all"]["waited"]), (5.0, 20.0, 2.0))
        self.assertEqual((day["light"]["filed"], day["light"]["later"], day["strict"]["later"]), (1, 1, 0))
        self.assertEqual(got["questions"], [["exercises", 2], ["can pass", 1]])

    def test_what_was_not_measured_is_no_zero(self):
        got = F.figures([ruling(1, waited=0, took=0) | {"began": None, "waited": None, "took": None}], [], UTC)
        self.assertEqual([got["total"]["all"][k] for k in ("waited", "took", "tokens")], [None, None, None])

    def test_a_ruling_s_tokens_are_its_own_order_s_runs_while_it_was_ruled_on(self):
        runs = [(W(1), DAY - 5 * MIN - 3, 100), (W(1), DAY - MIN, 50), (W(1), DAY - 3600, 7), (W(2), DAY - MIN, 9)]
        self.assertEqual(F.figures([ruling(1)], runs, UTC)["total"]["light"]["tokens"], 150)

    def test_the_runs_are_gone_through_once_however_many_rulings(self):
        class Runs(list):
            times = 0

            def __iter__(self):
                Runs.times += 1
                return super().__iter__()
        runs = Runs((W(n), DAY - MIN, n) for n in range(1, 40))
        got = F.figures([ruling(n) for n in range(1, 40)], runs, UTC)
        self.assertEqual((Runs.times, got["total"]["all"]["tokens"]), (1, 20))

    def test_the_window(self):
        lines = [ruling(1, t=DAY - 86400), ruling(2)]
        self.assertEqual(F.figures(lines, [], UTC, frm=DAY - 3600)["total"]["all"]["n"], 1)
        self.assertEqual(F.figures(lines, [], UTC)["since"], DAY - 86400)

    def test_no_record_is_no_day_and_a_broken_line_is_left_out(self):
        self.assertEqual(F.figures(F.read("/nowhere/rulings.jsonl"), [], UTC)["days"], [])
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "rulings.jsonl")
            with open(path, "w") as h:
                h.write(json.dumps(ruling(1)) + "\n{broken\n[]\n")
            self.assertEqual(len(F.read(path)), 1)


class TheOrdersEnd(unittest.TestCase):
    def test_tests_accepted_once_it_was_freed_end_no_order(self):
        import types

        import order_costs
        for status, want in (("open", None), ("picked", None), ("done", "done")):
            log = [{"kind": "order", "id": W(1), "what": what, "t": n, "fields": {"status": s}} for n, (what, s) in enumerate(
                (("pick", "picked"), ("rule confirm", status)))]
            costs = order_costs.OrderCosts("/nowhere")
            costs._board = lambda log=log: types.SimpleNamespace(
                load_cached=lambda v: types.SimpleNamespace(orders={W(1): {"agent": "builders"}}), log_entries=lambda v: log)
            self.assertEqual(costs.info()[W(1)]["how"], want, status)


class TheTokens(Subagents):
    def test_the_collector_follows_as_many_as_the_cli_runs(self):
        import agent_ingest
        import factory_config
        self.assertGreaterEqual(agent_ingest.MAX_SUBAGENTS, factory_config.CLI_SUBAGENTS_NOW)
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mod", "lib", "controller.js")) as h:
            self.assertIn("MAX_SUBS = %d;" % agent_ingest.MAX_SUBAGENTS, h.read(), "the session's side sends as many")

    def test_a_run_is_kept_under_the_order_its_description_names(self):
        self.hello(0, "s-1")
        self.send(5, event="subagent_start", session="s-1", subagent="w1", name="order-inspector", task=W(7) + ": inspect")
        self.sub_context(6, "s-1", "w1", 500, 50)
        self.sub_context(7, "s-1", "w1", 900, 80)
        self.send(8, event="subagent_start", session="s-1", subagent="w2", name="scout", task="read the page")
        self.sub_context(9, "s-1", "w2", 500, 50)
        (run,) = self.store.about_runs({self.agent()})
        self.assertEqual((run[0], run[2]), (W(7), 980))
        self.assertEqual(self.store.about_runs({"another"}), [])

    def agent(self):
        return self.store.subagent_starts()[0]["agent"]

    def test_the_document_carries_them(self):
        path = os.path.join(tempfile.mkdtemp(), "rulings.jsonl")
        self.addCleanup(lambda: os.remove(path))
        with open(path, "w") as h:
            h.write(json.dumps(ruling(7)) + "\n")
        src = efficiency_source.EfficiencySource(self.vault, self.dir + "/mail", self.dir + "/runs", {"inspector": "inspector"}, None, {}, None, UTC,
                                                 self.store, clock=lambda: DAY + 60, rulings=path)
        self.assertEqual(src.doc("")[1]["inspections"]["total"]["light"]["n"], 1)


del Subagents

if __name__ == "__main__":
    unittest.main()
