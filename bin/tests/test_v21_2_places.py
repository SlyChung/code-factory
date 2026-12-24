#!/usr/bin/env python3
"""v21.2 (K2, K3): a place travels with its order, and the measure says why an agent is idle.

K2  A work order holds one place from its pick to its verdict, never two: at the report the place is the inspector's to
    rule with, at the verdict it goes back to the trade. The inspector rules up to board.inspector_rulings (4) reports
    at once, one to a repository, the longest waiting first; past that a report queues. No ceiling: as v20.6.
K3  Every trade in exactly one class, in this order: working, waiting on a verdict, idle with an order it could pick,
    idle held behind another agent's order, idle held on a question or a run request, idle with no work.

    python3 -m unittest discover -s bin/tests -p 'test_v21_2_places.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import test_v21_2_score as S  # noqa: E402
import test_v21_several as V  # noqa: E402

NOW, MIN = V.NOW, V.MIN
W = S.W


class Travels(V.Several):
    def add_repo(self, name):
        tid = "%s-t1" % name
        r = self.run_board("add", "task", tid, "clock-g1", "a piece in %s" % name, "--component", name, where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.tasks[name] = tid

    def capped(self, n):
        self.write_config(V.Wd.CONFIG + V.EXTRA + "\n[board]\nextra_places_max = 3\ninspector_rulings = %d\n" % n)

    def as_smiths(self, *args):
        r = self.run_board(*args, where="smiths")
        self.assertEqual(r.returncode, 0, r.stderr)

    def reported_at(self, repo, agent, t):
        oid = self.order(repo, agent)
        self.board.pick(self.vault, oid, agent, t)
        self.board.report_done(self.vault, oid, "abc1234", {}, agent, t)
        return oid

    def test_a_trade_s_two_reports_in_two_repositories_hold_one_extra_place(self):
        self.give(3)
        self.reported_at("alpha", "smiths", NOW)
        self.reported_at("beta", "smiths", NOW)
        rec = self.board.load(self.vault)
        sh = self.places.share(self.config(), rec, now=NOW)
        self.assertEqual((sh["used"], sh["inspector"], sh["lent"]), (1, 0, 2), "v21 read 2 in use")
        view = self.places.lanes_view(self.config(), rec, now=NOW)
        self.assertEqual((view["used"], view["lent"]), (1, 2))

    def test_with_no_extra_place_free_the_inspector_is_told_to_rule_both(self):
        self.give(0)
        self.turn(NOW)
        a = self.reported_at("alpha", "readers", NOW)
        b = self.reported_at("beta", "masons", NOW + 1)
        self.turn(NOW + MIN)
        said = [l for l in self.typed_to("inspector") if "at once" in l]
        self.assertEqual(len(said), 1, self.typed_to("inspector"))
        self.assertIn("rule these 2 at once", said[0])
        self.assertIn("(%s, %s)" % (a, b), said[0])

    def test_five_reports_four_told_the_longest_waiting_first_the_fifth_queued(self):
        self.capped(4)                                             # v22.2 (K2): the owner's own number, no default now
        self.add_repo("epsilon")
        self.give(0)
        self.turn(NOW)
        got = {}
        for n, repo in enumerate(("epsilon", "delta", "gamma", "beta", "alpha")):
            got[repo] = self.reported_at(repo, "readers", NOW + n * MIN)
        self.turn(NOW + 10 * MIN)                                  # an idle inspector too is told every one
        said = [l for l in self.typed_to("inspector") if "at once" in l]
        self.assertEqual(len(said), 1, self.typed_to("inspector"))
        self.assertIn("5 reports wait for your verdict: rule these 4 at once", said[0])
        self.assertIn("(%s)" % ", ".join(got[r] for r in ("epsilon", "delta", "gamma", "beta")), said[0])
        self.assertNotIn(got["alpha"], said[0].split("(")[1].split(")")[0])
        rec = self.board.load(self.vault)
        line = self.places.why_idle(self.config(), rec, NOW + 10 * MIN)
        self.assertEqual((line["queued"], line["lent"], line["longest_wait"]), (1, 5, 10.0))

    def test_two_reports_of_one_repository_are_ruled_in_turn(self):
        self.give(0)
        self.turn(NOW)
        self.reported_at("alpha", "readers", NOW)
        self.reported_at("alpha", "masons", NOW)
        self.turn(NOW + MIN)
        self.assertEqual([l for l in self.typed_to("inspector") if "at once" in l], [])
        now, queued, rest = self.places.to_rule_now(self.config(), self.board.load(self.vault))
        self.assertEqual((len(now), queued, len(rest)), (1, 0, 1))

    def test_a_denied_order_is_back_in_work_on_its_place_and_a_new_pick_before_it_is_refused(self):
        self.give(1)
        first = self.order("alpha", "smiths")
        self.picked(first, "smiths")
        self.as_smiths("done", first, "--commit", "abc1234")
        second = self.order("beta", "smiths")
        self.board.rule(self.vault, first, "deny", "no", "inspector", NOW)
        self.assertEqual(self.status(first), "picked")
        rec = self.board.load(self.vault)
        self.assertEqual(self.places.share(self.config(), rec, now=NOW)["used"], 0, "on its own place")
        self.refused(second, "%s was denied and is back in work on its place" % first, stem="smiths")
        self.as_smiths("done", first, "--commit", "abc1235")
        self.picked(second, "smiths")

    def test_no_ceiling_the_lines_and_the_refusals_are_v20_6_s(self):
        self.write_config(V.Wd.CONFIG + V.EXTRA)
        self.turn(NOW)
        self.reported_at("alpha", "readers", NOW)
        self.reported_at("beta", "masons", NOW)
        self.turn(NOW + MIN)
        self.assertEqual([l for l in self.typed_to("inspector") if "at once" in l], [])
        self.assertEqual(self.places.rulings_limit(self.config()), 1)
        r = self.pick(self.order("gamma"))                       # builders has the toy board's order picked
        self.assertIn("one order a session", r.stderr)

    def test_holds_no_longer_speaks_of_places_held_by_reports(self):
        self.give(1)
        self.reported_at("alpha", "readers", NOW)
        self.reported_at("beta", "masons", NOW)
        rec = self.board.load(self.vault)
        words = self.places.holds(self.config(), rec, now=NOW)
        self.assertNotIn("reports", words)
        self.assertIn("held by trades' second orders", words)


class TheSubagentLimit(V.Several):
    def test_the_inspector_is_sized_for_four_rulings_never_over_the_cli_s_default(self):
        import factory_config
        import fleetsettings
        cli = factory_config.cli_subagents()
        limit = lambda stem: fleetsettings.desired(self.config(), stem)["env"]["CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS"]
        self.write_config(V.Wd.CONFIG + V.EXTRA + "\n[board]\nextra_places_max = 1\n")
        self.assertEqual({s: limit(s) for s in ("builders", "inspector")}, {"builders": "6", "inspector": str(cli)},
                         "v22.2 (K2): no cap of the owner's: every report the CLI has room for")
        self.write_config(V.Wd.CONFIG + V.EXTRA + "\n[board]\nextra_places_max = 1\ninspector_rulings = 4\n")
        self.assertEqual(limit("inspector"), "16", "v22.2: 1 + 3 for each of the four")
        self.write_config(V.Wd.CONFIG + V.EXTRA + "\n[board]\nextra_places_max = 1\ninspector_rulings = 99\n")
        self.assertEqual(limit("inspector"), str(cli), "never past the CLI's own")
        self.write_config(V.Wd.CONFIG + V.EXTRA)
        self.assertEqual(limit("inspector"), "4", "no ceiling: one order-inspector and its three (v22.2)")


class WhyIdle(unittest.TestCase):
    """K3: one board for each class, and an agent that fits two lands in the earlier."""

    def classes(self, b, **agents):
        import places
        cfg = S.config(dict({"t": "trade", "o": "trade"}, **agents))
        return places.trade_classes(cfg, b.rec)["t"]

    def test_one_board_for_each_class(self):
        b = S.Board()
        b.o(W(1), "t", "picked")
        self.assertEqual(self.classes(b), "working")
        b = S.Board()
        b.o(W(1), "t", "reported")
        self.assertEqual(self.classes(b), "verdict")
        b = S.Board()
        b.o(W(1), "t")
        self.assertEqual(self.classes(b), "can pick")
        b = S.Board()
        b.o(W(1), "o", "picked")
        b.o(W(2), "t", "held", after=[W(1)])
        self.assertEqual(self.classes(b), "behind")
        b = S.Board()
        b.o(W(2), "t", "held", links=[{"kind": "question", "id": "q-1"}])
        b.rec.questions["q-1"] = {"id": "q-1"}
        self.assertEqual(self.classes(b), "question")
        b = S.Board()
        b.o(W(2), "t", "held", links=[{"kind": "run", "id": "R-1"}])
        b.rec.runs["R-1"] = {"id": "R-1"}
        self.assertEqual(self.classes(b), "question")
        self.assertEqual(self.classes(S.Board()), "no work")

    def test_an_agent_that_fits_two_lands_in_the_earlier(self):
        b = S.Board()
        b.o(W(1), "t", "picked")
        b.o(W(2), "t", "reported", repo="r2")
        self.assertEqual(self.classes(b), "working", "a picked order beside a report")
        b = S.Board()
        b.o(W(1), "t", "reported")
        b.o(W(2), "t")
        self.assertEqual(self.classes(b), "verdict", "a report beside an order it could pick")
        b = S.Board()
        b.o(W(1), "t")
        b.o(W(9), "o", "picked")
        b.o(W(2), "t", "held", after=[W(9)])
        self.assertEqual(self.classes(b), "can pick")
        b = S.Board()
        b.o(W(9), "o", "picked")
        b.o(W(2), "t", "held", after=[W(9)])
        b.o(W(3), "t", "held", links=[{"kind": "question", "id": "q-1"}])
        b.rec.questions["q-1"] = {"id": "q-1"}
        self.assertEqual(self.classes(b), "behind", "behind another's order before held on a question")
        b = S.Board()
        b.o(W(8), "t", "held", links=[{"kind": "question", "id": "q-1"}])
        b.rec.questions["q-1"] = {"id": "q-1"}
        b.o(W(2), "t", "held", after=[W(8)])
        self.assertEqual(self.classes(b), "question", "held behind its own order, which waits on a question")


class TheRecord(V.Several):
    def test_the_capacity_line_carries_the_new_fields(self):
        self.give(1)
        self.reported_at = Travels.reported_at.__get__(self)
        self.reported_at("alpha", "readers", NOW)
        self.places.measure(self.config(), NOW + 5 * MIN, changed=True)
        line = self.places.read_lines(self.places.capacity_path(self.config()))[-1]
        for k in ("trades", "lent", "queued", "longest_wait", "ready", "ready_idle"):
            self.assertIn(k, line)
        self.assertEqual(sorted(line["trades"]), ["builders", "masons", "readers", "smiths"])
        self.assertEqual(line["trades"]["readers"], "verdict")
        self.assertEqual((line["lent"], line["longest_wait"]), (1, 5.0))
        self.assertEqual(sorted(line["ready"]), sorted(("finishes", "continues", "single", "starts")))

    def test_a_growing_wait_alone_writes_no_new_line(self):
        self.give(1)
        Travels.reported_at(self, "alpha", "readers", NOW)
        self.places.measure(self.config(), NOW, changed=True)
        n = len(self.places.read_lines(self.places.capacity_path(self.config())))
        self.places.measure(self.config(), NOW + 2 * MIN)
        self.assertEqual(len(self.places.read_lines(self.places.capacity_path(self.config()))), n)

    def test_status_carries_the_new_figures(self):
        self.give(1)
        Travels.reported_at(self, "alpha", "readers", NOW)
        line = self.places.status_line(self.config(), now=NOW + 3 * MIN)
        self.assertIn("1 lent to the inspector, 0 reports queued, the longest waiting 3.0 min", line)


if __name__ == "__main__":
    unittest.main()
