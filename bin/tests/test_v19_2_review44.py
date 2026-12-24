#!/usr/bin/env python3
"""The review of #44 (v19.2), items 1 to 4: the loop types into a session only what it needs, and only when it can.

  1. After an idle registration the kit types `/clear` and nothing else: an idle agent's session is typed into again
     only with an order to name. An agent that obeys every line it is given registers idle once.
  2. On a single tests-and-code order (`board.tests_and_code = "one"`, and every order in flight at the install), the
     inspector's confirm of the tests is told as "tests accepted, code next", never as a denial; a real denial is.
  3. A clear waits for the session's turn to end (the monitor's lane reads idle), so a second form filed in the same
     turn is never cut off; once typed, the kit looks for it to take (a call since it, at a far smaller context). One
     that does not take is never typed again, and Health says so once.
  4. A freed order is told only to an idle agent, by starting it (or typing its line into its emptied session); a
     working agent is never told: it reads its list at its next clear.

    python3 -m unittest discover -s bin/tests -p 'test_v19_2_review44.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_2_loop as L  # noqa: E402

NOW, MIN = L.NOW, L.MIN
CONFIG = ('\n[agents.inspector]\ntype = "inspector"\ndir = "inspector"\n'
          '\n[board.may]\ntrade = ["pick", "done", "stuck", "ask", "run", "wait", "idle"]\ninspector = ["rule"]\n')


class Review(L.Loop):
    def setUp(self):
        super().setUp()
        self.lanes = {}

    def lane(self, stem, state="idle", ctx=90000, last_call=NOW):
        self.lanes[stem] = {"state": state, "context_tokens": ctx, "last_call": last_call, "subs_running": 0}

    def run_pass(self, now=NOW):
        lanes = {s: self.lanes.get(s, {"state": "idle", "context_tokens": 90000, "last_call": now - 600,
                                       "subs_running": 0}) for s in self.up}
        return self.loop.loop_pass(self.config(), now, send=lambda stem, keys: self.typed.append((stem, keys)),
                                   running=lambda stem: stem in self.up, lanes=lanes,
                                   start=lambda stem, line: self.launched.append((stem, line)), gate_shut=lambda: False)

    launched = None

    def typed_to(self, stem):
        return [k for s, k in self.typed if s == stem]


class IdleIsOnlyAClear(Review):
    def setUp(self):
        super().setUp()
        self.launched = []

    def test_after_an_idle_only_clear_is_typed(self):
        self.run_pass(NOW)                         # the second review of #44 (F10): no idle before the first run replayed
        self.assertEqual(self.run_board("idle", "readers", where="readers").returncode, 0)
        self.run_pass(NOW + MIN)
        self.assertEqual(self.typed_to("readers"), ["/clear"])

    def test_an_agent_that_obeys_every_line_registers_idle_once(self):
        idles = 0
        for k in range(1, 6):
            if k == 1 or any(k_ != "/clear" for k_ in self.typed_to("readers")[seen:]):
                self.assertEqual(self.run_board("idle", "readers", where="readers").returncode, 0)
                idles += 1
            seen = len(self.typed_to("readers"))
            self.run_pass(NOW + k * MIN)
        self.assertEqual(idles, 1, self.typed_to("readers"))


class TestsAcceptedIsNotADenial(Review):
    def setUp(self):
        super().setUp()
        self.launched = []
        self.write_config(CONFIG + '\n[board]\ntests_and_code = "one"\n')
        r = self.run_board("add", "order", "clock-t2", "readers", "--covers", "clock-t2-r1", where="planner")
        self.one = r.stdout.split()[0]
        self.board.settle(self.vault, NOW)
        self.assertEqual(self.run_board("pick", self.one, where="readers").returncode, 0)
        self.run_pass()                                            # the pass sees it picked

    def report(self):
        r = self.run_board("done", self.one, "--commit", "abc1234", "--test", "clock-t2-r1=test_one_commit",
                           where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.run_pass(NOW + MIN)                                  # the reporter waits for the verdict

    def test_a_confirm_of_the_tests_is_told_as_tests_accepted_code_next(self):
        self.report()
        self.assertEqual(self.run_board("rule", self.one, "confirm", where="inspector").returncode, 0)
        self.run_pass(NOW + 2 * MIN)
        said = " ".join(self.typed_to("readers"))
        self.assertIn("%s: tests accepted, code next" % self.one, said)
        self.assertNotIn("denied", said)

    def test_a_real_denial_is_still_told_as_one(self):
        self.report()
        self.assertEqual(self.run_board("rule", self.one, "deny", "--failed", "clock-t2-r1", "the tests pin setup", where="inspector").returncode, 0)
        self.run_pass(NOW + 2 * MIN)
        self.assertIn("%s was denied: failed clock-t2-r1: 1. clock-t2-r1, exercises, at store/x.py:1: the tests pin setup" % self.one, " ".join(self.typed_to("readers")))


class ClearsWaitAndAreChecked(Review):
    def setUp(self):
        super().setUp()
        self.launched = []

    def test_a_held_order_is_not_cleared_mid_turn(self):
        self.run_pass()
        self.b("wait", self.wo, "--on", self.other, "--where", "the parser")
        self.lane("builders", state="working")                    # a second form still to file, in the same turn
        self.run_pass(NOW + MIN)
        self.assertEqual(self.clears(), [], "not while its turn runs")
        self.lane("builders", state="idle", last_call=NOW + MIN)
        self.run_pass(NOW + 2 * MIN)
        self.assertEqual(self.clears(), ["/clear"], "at the turn's end")

    def test_a_clear_that_takes_is_quiet(self):
        self.run_pass()
        self.b("stuck", self.wo, "--where", "the build", "--why", "nothing to name")
        self.lane("builders", ctx=150000, last_call=NOW)
        self.run_pass(NOW + MIN)
        self.lane("builders", ctx=12000, last_call=NOW + 2 * MIN)     # a call since, at a far smaller context
        self.run_pass(NOW + 15 * MIN)
        import floor
        self.assertFalse([f for f in floor.findings(self.config()) if "did not take" in f["what"]])

    def test_a_clear_that_does_not_take_is_tried_once_more_then_never_again_and_health_says_so_once(self):
        self.run_pass()
        self.b("stuck", self.wo, "--where", "the build", "--why", "nothing to name")
        self.lane("builders", ctx=150000, last_call=NOW)
        self.run_pass(NOW + MIN)
        self.assertEqual(self.clears(), ["/clear"])
        self.lane("builders", ctx=151000, last_call=NOW + 3 * MIN)    # the old session went on
        self.run_pass(NOW + 15 * MIN)
        self.assertEqual(self.clears(), ["/clear", "/clear"], "the first-day faults brief (K3): tried once more")
        self.run_pass(NOW + 30 * MIN)
        self.run_pass(NOW + 45 * MIN)
        self.assertEqual(self.clears(), ["/clear", "/clear"], "never typed again")
        import floor
        said = [f for f in floor.findings(self.config()) if "did not take" in f["what"]]
        self.assertEqual(len(said), 1, floor.findings(self.config()))
        self.assertIn("builders", said[0]["what"])


class TellsGoOnlyToIdleAgents(Review):
    def setUp(self):
        super().setUp()
        self.launched = []
        self.b("ask", self.wo, "--to", "keeper", "--question", "Which clock?", "--where", "the store")
        self.run_pass()                                            # held: cleared
        rec = self.board.load(self.vault)
        self.q = rec.orders[self.wo]["links"][-1]["id"]

    def free(self, now):
        self.board.answer(self.vault, self.q, "The one clock.", "owner", now)

    def told(self):
        return [k for k in self.typed_to("builders") if "is free" in k] + [l for s, l in self.launched if "is free" in l]

    def test_a_working_agent_is_not_told(self):
        self.free(NOW + MIN)
        self.lane("builders", state="working", last_call=NOW + MIN)
        self.run_pass(NOW + 2 * MIN)
        self.run_pass(NOW + 3 * MIN)
        self.assertEqual(self.told(), [], self.typed_to("builders"))

    def test_an_idle_agent_is_told_by_its_line_once(self):
        # the second review of #44 (F3): idle is refused with an order open; builders' other order is readers' here
        self.board.change(self.vault, self.other, {"agent": "readers"}, who="kit", now=NOW)
        self.assertEqual(self.run_board("idle", "builders", where="builders").returncode, 0)
        self.run_pass(NOW + MIN)
        self.free(NOW + 2 * MIN)
        self.run_pass(NOW + 3 * MIN)
        self.run_pass(NOW + 4 * MIN)
        self.assertEqual(len(self.told()), 1, (self.typed, self.launched))


for _cls in (IdleIsOnlyAClear, TestsAcceptedIsNotADenial, ClearsWaitAndAreChecked, TellsGoOnlyToIdleAgents):
    for _name in dir(L.Loop):
        if _name.startswith("test_") and _name not in _cls.__dict__:
            setattr(_cls, _name, None)
del _cls


if __name__ == "__main__":
    unittest.main()
