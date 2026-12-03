#!/usr/bin/env python3
"""The second review of #44 (v19.2), each finding red first, each through the watcher's own pass (bin/tests/watched.py).

  F1  the watcher runs the loop: after the floor pass, under the usage gate, and in `factory watch --once`
  F12 (A1) board.denials_before_stuck, a setting (default 1): that many denials go back to the agent, the next makes
      the order stuck; a whole number of 1 or more, refused otherwise; the count starts again after the owner's `free`
  F5  an order in flight at the install (no kind, a floor stage) is one order of two phases, its phase from its stage:
      the confirm of its tests is "tests accepted, code next", never done
  F6  in a converted vault the mail pass and its notice batches type nothing into an agent that works orders: its
      letters are mail orders on its list (K7), and a notice waits for its housekeeping (A3)

    python3 -m unittest discover -s bin/tests -p 'test_v19_2_review44_second.py'
"""
import contextlib
import io
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import watched as Wd  # noqa: E402

NOW, MIN = Wd.NOW, Wd.MIN


class F1TheWatcherRunsTheLoop(Wd.Watched):
    def ask(self):
        self.b("ask", self.wo, "--to", "keeper", "--question", "Which clock?", "--where", "the store")
        rec = self.board.load(self.vault)
        return rec.orders[self.wo]["links"][-1]["id"]

    def test_one_watch_once_frees_an_order_whose_question_was_answered(self):
        q = self.ask()
        self.board.answer(self.vault, q, "The one clock.", "keeper", NOW)
        config = self.config()
        with open(self.tmux_up, "w") as h:
            h.write("")
        fw = self.fleetwatch
        saved = fw.lib
        self.addCleanup(setattr, fw, "lib", saved)
        fw.lib = lambda: type("L", (), {"config": staticmethod(lambda: config), "letter_date": saved().letter_date})
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(fw.main(["--once"]), 0)
        self.assertEqual(self.status(self.wo), "open", out.getvalue())

    def test_the_loop_runs_after_the_floor_pass(self):
        got = self.turn()
        self.assertEqual(list(got), ["runs", "floor", "loop", "mail", "open", "morning"])

    def test_one_turn_frees_an_order_whose_question_was_answered(self):
        q = self.ask()
        self.turn(NOW)
        self.board.answer(self.vault, q, "The one clock.", "keeper", NOW + MIN)
        self.turn(NOW + 2 * MIN)
        self.assertEqual(self.status(self.wo), "open")

    def test_nothing_runs_while_the_gate_is_shut(self):
        q = self.ask()
        self.board.answer(self.vault, q, "The one clock.", "keeper", NOW)
        self.gate = True
        self.assertEqual(self.turn(NOW), {})
        self.assertEqual(self.status(self.wo), "held")


class F12DenialsBeforeStuck(Wd.Watched):
    def setting(self, value):
        self.write_config(Wd.CONFIG + "\n[board]\ndenials_before_stuck = %s\n" % value)

    def report(self):
        self.b("done", self.wo, "--commit", "abc1234", "--test", "clock-t2-r1=test_one_commit")

    def deny(self, notes):
        r = self.run_board("rule", self.wo, "deny", notes, where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_the_default_is_one_the_second_denial_makes_it_stuck(self):
        self.assertEqual(self.config().board["denials_before_stuck"], 1)
        self.report()
        self.deny("the test pins setup")
        self.assertEqual(self.status(self.wo), "picked")
        self.report()
        self.deny("still pins setup")
        self.assertEqual(self.status(self.wo), "stuck")
        self.assertIn("denied twice", self.order()["stuck"])

    def test_three_denials_go_back_to_the_agent_through_the_watcher_the_fourth_makes_it_stuck(self):
        self.setting(3)
        self.turn(NOW)
        for n in range(1, 4):
            self.report()
            self.turn(NOW + (3 * n - 2) * MIN)
            self.deny("not yet, round %d" % n)
            self.turn(NOW + (3 * n - 1) * MIN)
            self.assertEqual(self.status(self.wo), "picked", "denial %d goes back" % n)
            self.assertIn("%s was denied: not yet, round %d" % (self.wo, n), " ".join(self.typed_to("builders")))
        self.report()
        self.deny("not yet, round 4")
        self.assertEqual(self.status(self.wo), "stuck")
        self.assertIn("denied 4 times: not yet, round 4", self.order()["stuck"])

    def test_a_value_that_is_not_a_whole_number_of_1_or_more_is_refused(self):
        import factory_config
        for value in ('"x"', "0", "true", "1.5"):
            self.setting(value)
            with self.assertRaises(factory_config.ConfigError) as caught:
                self.config()
            self.assertIn("board.denials_before_stuck", str(caught.exception))

    def test_the_count_starts_again_after_the_owner_frees_it(self):
        self.report()
        self.deny("one")
        self.report()
        self.deny("two")
        self.assertEqual(self.status(self.wo), "stuck")
        r = self.run_board("free", self.wo, session=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.b("pick", self.wo)
        self.report()
        self.deny("three, the first since it was freed")
        self.assertEqual(self.status(self.wo), "picked")


class F5InFlightOrdersAreOne(Wd.Watched):
    def rule(self, oid, verdict, *notes):
        r = self.run_board("rule", oid, verdict, *notes, where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_the_confirm_of_a_converted_tests_order_is_tests_accepted_code_next(self):
        wo = self.converted(40, "readers", "tests with the inspector", commits={"tests": "abc1234"})
        o = self.order(wo)
        self.assertEqual((o["status"], o.get("kind"), o.get("phase")), ("reported", None, None), "as converted")
        self.turn(NOW)
        self.rule(wo, "confirm")
        self.turn(NOW + MIN)
        o = self.order(wo)
        self.assertEqual((o["status"], o.get("phase")), ("picked", "code"))
        self.assertEqual(o["frozen"]["commit"], "abc1234", "its tests frozen at the commit they were inspected at")
        said = " ".join(self.typed_to("readers"))
        self.assertIn("%s: tests accepted, code next" % wo, said)
        self.assertNotIn("denied", said)
        r = self.run_board("done", wo, "--commit", "def5678", where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.rule(wo, "confirm")
        self.assertEqual(self.status(wo), "done", "the code confirmed: done")

    def test_a_converted_code_order_confirmed_is_done(self):
        wo = self.converted(41, "readers", "code done", commits={"tests": "abc1234", "code": "def5678"})
        self.turn(NOW)
        self.rule(wo, "confirm")
        self.turn(NOW + MIN)
        self.assertEqual(self.status(wo), "done")

    def test_a_converted_order_at_code_out_reports_code_with_no_tests(self):
        wo = self.converted(42, "readers", "code out", commits={"tests": "abc1234"})
        self.assertEqual(self.status(wo), "picked")
        r = self.run_board("done", wo, "--commit", "def5678", where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.status(wo), "reported")


class F6NoMailPokesForListTypes(Wd.Watched):
    def setUp(self):
        super().setUp()
        self.up.add("orchestrator")
        self.letter("readers", "the-parser-moved", 120, sender="builders", ask="awareness, no action")
        self.letter("readers", "which-parser", 120, sender="builders", ask="a reply: which parser?")
        self.letter("orchestrator", "a-plan", 120, sender="keeper", ask="a reply: which task first?")

    def pokes(self):
        import fleetwatch
        return [(e.get("agent"), e.get("kind")) for e in fleetwatch.read_log(self.config(), NOW + 3 * 3600)
                if e.get("kind") in ("poke", "notice_batch", "probe")]

    def test_the_mail_pass_types_nothing_into_a_list_working_agent(self):
        for k in range(3):
            got = self.turn(NOW + k * 3600)
            self.assertEqual([o for o in got["mail"] if o[0] == "readers" and not o[1].startswith("not:")], [], got["mail"])
        said = self.typed_to("readers")
        self.assertFalse([k for k in said if "unread letter" in k or "notice" in k], said)
        self.assertNotIn("readers", [a for a, _ in self.pokes()])

    def test_an_agent_that_works_no_orders_is_still_poked(self):
        self.turn(NOW)
        self.assertIn("1 unread letter: a-plan", self.typed_to("orchestrator"))


for _cls in (F1TheWatcherRunsTheLoop, F12DenialsBeforeStuck, F5InFlightOrdersAreOne, F6NoMailPokesForListTypes):
    for _name in dir(Wd.L.Loop):
        if _name.startswith("test_") and _name not in _cls.__dict__:
            setattr(_cls, _name, None)
del _cls


if __name__ == "__main__":
    unittest.main()
