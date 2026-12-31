#!/usr/bin/env python3
"""v22.2 (K2): reports are ruled on at once, one to a repository; v2.0.0 (part 4): as many as the inspection has places for.
`board.inspector_rulings` unset is no fixed limit, a number written there caps it, and the subagents Claude Code runs at once in one
session (each ruling's helpers counted) cap it always. Past the cap reports queue and the screens say why. A factory that counts no
subagents rules one at a time, as before.

    python3 -m unittest discover -s bin/tests -p 'test_v22_2_every_place.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v21_several as V  # noqa: E402

NOW, MIN = V.NOW, V.MIN
SIX = ("alpha", "beta", "gamma", "delta", "epsilon", "zeta")


class EveryPlace(V.Several):
    cli = 64

    def setUp(self):
        super().setUp()
        import factory_config
        old = factory_config.cli_subagents
        self.addCleanup(lambda: setattr(factory_config, "cli_subagents", old))
        factory_config.cli_subagents = lambda memory=None: self.cli
        for name in SIX[4:]:
            self.tasks[name] = self.new_task("a piece in " + name, component=name)

    def board_set(self, text):
        self.write_config(V.Wd.CONFIG + V.EXTRA + "\n[places]\nmost = 24\n\n[board]\n" + text)

    def six(self):
        self.board_set("")
        self.give(6)
        self.turn(NOW)
        out = []
        for n, repo in enumerate(SIX):
            oid = self.order(repo, "readers" if n % 2 else "smiths")
            self.board.pick(self.vault, oid, "readers" if n % 2 else "smiths", NOW)
            self.board.report_done(self.vault, oid, "abc1234", {}, "smiths", NOW + n)
            out.append(oid)
        return out

    def told(self):
        return [l for l in self.typed_to("inspector") if "at once" in l]

    def status_line(self, now=NOW + MIN):
        return self.places.status_line(self.config(), now=now)

    def test_six_reports_in_six_repositories_are_ruled_at_once(self):
        orders = self.six()
        self.turn(NOW + MIN)
        self.assertEqual(len(self.told()), 1, self.typed_to("inspector"))
        self.assertIn("6 reports wait for your verdict: rule these 6 at once", self.told()[0])
        self.assertIn("each through its own order-inspector (%s)" % ", ".join(orders), self.told()[0])
        self.assertIn("0 reports queued,", self.status_line())

    def test_one_line_a_pass_goes_to_the_inspector(self):
        """The twelfth review of v2.0.0 part 4, K3: told to rule a report, and in the same pass that a place is free for it, it started it twice."""
        import seats
        orders = self.six()
        with seats.count.locked(self.config()):
            state = seats.count.read(self.config())
            state["waiting"].append({"stem": "inspector", "order": self.places.naming.short(orders[0]), "since": NOW})
            seats.count.write(self.config(), state, [], NOW)
        self.turn(NOW + MIN)
        self.assertEqual((len(self.told()), [l for l in self.typed_to("inspector") if "A place is free" in l]), (1, []))

    def test_a_report_that_comes_in_while_others_are_inspected_is_told_at_once(self):
        self.board_set("")
        self.give(5)
        self.turn(NOW)

        def report(repo, n):
            oid = self.order(repo, "smiths")
            self.board.pick(self.vault, oid, "smiths", NOW + n * MIN)
            self.board.report_done(self.vault, oid, "abc1234", {}, "smiths", NOW + n * MIN)
            return oid
        a, b = report("alpha", 0), report("beta", 0)
        self.turn(NOW + MIN)
        self.assertEqual(len(self.told()), 1)
        c = report("gamma", 2)
        self.lane("inspector", state="working", own="working", subs=2)
        self.turn(NOW + 3 * MIN)
        self.assertEqual(len(self.told()), 1, "never in its own turn")
        self.lane("inspector", state="working", own="idle", subs=2, ctx=300000)
        self.turn(NOW + 3 * MIN + 30)
        self.assertEqual(len(self.told()), 1, "past its context's threshold: those it is on end, and it is cleared")
        self.lane("inspector", state="working", own="idle", subs=2)
        self.turn(NOW + 4 * MIN)
        self.assertEqual(len(self.told()), 2, self.typed_to("inspector"))
        self.assertIn("rule these 3 at once", self.told()[1])
        self.assertIn("(%s)" % ", ".join((a, b, c)), self.told()[1])
        self.assertIn("Those your order-inspectors are on go on as they are", self.told()[1])
        self.turn(NOW + 5 * MIN)
        self.board.rule(self.vault, a, "confirm", None, "inspector", NOW + 5 * MIN)
        self.turn(NOW + 6 * MIN)
        self.assertEqual(len(self.told()), 2, "told once, and no report left is new to it")

    def test_a_new_session_is_told_of_the_reports_its_last_one_was(self):
        self.sessions = True
        orders = self.six()
        self.lane("inspector", session="s1", session_t0=NOW)
        self.turn(NOW + MIN)
        self.lane("inspector", state="working", own="idle", subs=1, session="s1", session_t0=NOW)
        self.turn(NOW + 2 * MIN)
        self.assertEqual(len(self.told()), 1)
        self.lane("inspector", state="working", own="idle", subs=1, session="s2", session_t0=NOW + 3 * MIN)
        self.turn(NOW + 4 * MIN)
        self.turn(NOW + 5 * MIN)
        self.assertEqual(len(self.told()), 2, "cleared since: it knows of its list's top alone; told once")
        self.assertIn("(%s)" % ", ".join(orders), self.told()[1])

    def test_a_number_the_owner_wrote_still_caps_it_and_the_screen_says_so(self):
        orders = self.six()
        self.board_set("inspector_rulings = 4\n")
        self.turn(NOW + MIN)
        self.assertIn("rule these 4 at once", self.told()[0])
        self.assertIn("(%s)" % ", ".join(orders[:4]), self.told()[0])
        self.assertIn("2 reports queued (board.inspector_rulings is 4)", self.status_line())
        import placelog
        i = placelog.view(self.config(), self.board.load(self.vault), NOW + MIN)["reports"]
        self.assertEqual((i["ruling"], i["queued"], i["why"]), (4, 2, "board.inspector_rulings is 4"))

    def test_the_cli_s_own_limit_is_kept_its_helpers_counted(self):
        self.cli = 14                              # three at once, each an order-inspector and up to three helpers
        self.six()
        self.turn(NOW + MIN)
        self.assertIn("rule these 3 at once", self.told()[0])
        self.assertIn("3 reports queued (Claude Code runs 14 subagents at once here, and a ruling takes up to 4)",
                      self.status_line())
        self.board_set("inspector_rulings = 9\n")
        self.assertEqual(self.places.rulings_limit(self.config()), 3, "a written number never passes it")

    def test_with_the_inspector_down_its_next_session_is_told_every_one(self):
        self.six()
        self.up.discard("inspector") if isinstance(self.up, set) else self.up.remove("inspector")
        self.turn(NOW + MIN)
        self.assertEqual(self.told(), [])
        view = self.places.lanes_view(self.config(), now=NOW + MIN)
        self.assertEqual((view["waiting"], view["queued"]), (6, 0))
        self.up.add("inspector") if isinstance(self.up, set) else self.up.append("inspector")
        self.lane("inspector", ctx=20000)
        self.turn(NOW + 5 * MIN)
        self.assertEqual(len(self.told()), 1, self.typed_to("inspector"))
        self.assertIn("rule these 6 at once", self.told()[0])

    def test_none_counted_one_at_a_time_as_before(self):
        self.write_config(V.Wd.CONFIG + V.EXTRA)
        self.assertEqual(self.places.rulings_limit(self.config()), 1)

    def test_the_inspector_s_session_is_sized_for_its_rulings_and_one_layer_deeper(self):
        import fleetsettings
        env = lambda: fleetsettings.desired(self.config(), "inspector")["env"]
        got = lambda: (env()["CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS"], env()["CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH"])
        self.board_set("")
        import factory_config
        most = str(min(48, factory_config.cli_subagents()))
        self.assertEqual(got(), (most, "2"), "v2.0.0 (part 4): the most places there may be, and a helper on each")
        self.board_set("inspector_rulings = 4\n")
        self.assertEqual(got(), (most, "2"))
        self.write_config(V.Wd.CONFIG + V.EXTRA)
        self.assertEqual(got(), ("4", "2"), "none counted: one ruling and its three helpers")
        self.write_config(V.Wd.CONFIG + V.EXTRA + "\n[subagents]\ndepth = 1\n")
        self.assertEqual(got(), ("4", "1"), "the owner's own number")


class TheCliSLimit(unittest.TestCase):
    def test_by_the_machine_s_memory(self):
        import factory_config
        self.assertEqual([factory_config.cli_subagents(g * 1024 ** 3) for g in (2, 4, 8)], [32, 32, 64])


if __name__ == "__main__":
    unittest.main()
