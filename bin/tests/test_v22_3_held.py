#!/usr/bin/env python3
"""v22.3 (K4, K5): orders that keep coming back, and a phase its punch list alone holds.

K4  A punch-list order denied past the setting ends with no replacement; its task is set aside, and no order is asked for
    it until the list holds the phase. A must-finish order replaced twice is not replaced again: its requirement is a
    question to the vault.
K5  Every must-finish task confirmed and the list over its limit: the phase is held by its punch list, which counts for
    places from then on. Not shrunk in 24 hours of work, the owner is told once.

    python3 -m unittest discover -s bin/tests -p 'test_v22_3_held.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import phases as P  # noqa: E402

NOW, MIN, HOUR, R1 = P.NOW, P.MIN, P.HOUR, P.R1


class PunchListOrders(P.Phases):
    def setUp(self):
        super().setUp()
        self.a, self.b = self.punch(2)

    def test_denied_past_the_setting_it_ends_with_no_replacement(self):
        oid = self.reported(self.work(self.a, "smiths"))
        self.rule(oid, "deny")
        self.assertEqual(self.o(oid)["status"], "picked", "the first goes back to its agent")
        self.rule(self.reported(oid), "deny")
        o = self.o(oid)
        self.assertEqual((o["status"], o["ended"]), ("withdrawn", "denied 2 times: it does not hold"))
        self.assertNotIn("replaced_by", o)
        self.assertEqual(self.jobs("stuck"), [])
        self.assertIn(self.a, self.st().punch("5"), "its task stays on the list")
        self.assertTrue(self.board.aside(self.rec(), self.a))
        self.assertNotIn("orders@" + self.a, self.jobs())
        self.assertIn("orders@" + self.b, self.jobs(), "the others are asked for as ever")
        self.assertIn("set aside: %s ended" % oid, self.cmd("owner", "lists", "5"))

    def test_the_orders_that_come_after_it_are_not_left_waiting(self):
        first = self.work(self.a, "smiths", kind="tests")
        second = self.work(self.a, "smiths", after=[first])
        third = self.work(self.b, "smiths", after=[second])
        self.board.derive(self.vault, NOW)
        self.denied_out(first)
        self.assertEqual([self.o(i)["status"] for i in (first, second, third)], ["withdrawn"] * 3)
        self.assertEqual(self.o(third)["ended"], "it comes after %s, which ended" % second)
        self.assertTrue(self.board.aside(self.rec(), self.b))
        self.board.derive(self.vault, NOW)
        self.assertEqual(self.t(self.a)["front"]["state"], "open")
        self.assertNotIn("coverage", self.cmd("owner", "unplanned"), "no order is asked for what is set aside")

    def test_confirmed_tests_whose_code_ended_leave_the_task_open(self):
        tests = self.work(self.a, "smiths", kind="tests")
        code = self.work(self.a, "smiths", after=[tests])
        self.rule(self.reported(tests))
        self.board.settle(self.vault, NOW)
        self.denied_out(code)
        self.board.derive(self.vault, NOW)
        self.assertEqual(self.t(self.a)["front"]["state"], "open")
        self.assertIn(self.a, self.st().punch("5"))

    def test_once_the_list_holds_the_phase_the_planner_is_asked_again_and_a_new_order_ends_it(self):
        self.denied_out(self.work(self.a, "smiths"))
        self.write_config(P.CONFIG + "punch_limit = 1\n")
        self.goals_met()
        self.follow()
        self.assertEqual(self.st().held, {"5"})
        self.assertIn("orders@" + self.a, self.jobs())
        self.work(self.a, "smiths")
        self.assertFalse(self.board.aside(self.rec(), self.a))
        self.assertNotIn("orders@" + self.a, self.jobs())

    def test_while_the_list_holds_the_phase_a_denied_order_is_replaced_as_any(self):
        self.write_config(P.CONFIG + "punch_limit = 1\n")
        self.goals_met()
        self.follow()
        oid = self.denied_out(self.work(self.a, "smiths"))
        self.assertEqual(self.o(oid)["status"], "stuck")
        self.assertEqual(self.jobs("stuck"), ["stuck@" + oid])

    def test_the_trade_s_session_is_cleared_for_it_as_for_any_ending(self):
        for extra in (P.CONFIG, P.CONFIG.replace("extra_places_max = 3\n", "")):
            self.write_config(extra)
            oid = self.work(self.b, "smiths")
            self.up.add("smiths")
            self.lane("smiths", ctx=20000)
            self.give(3)
            self.board.pick(self.vault, oid, "smiths", NOW)
            self.turn(NOW + MIN)
            before = self.typed_to("smiths").count("/clear")
            self.denied_out_reporting(oid)
            self.turn(NOW + 2 * MIN)
            self.assertEqual(self.typed_to("smiths").count("/clear"), before + 1, extra)

    def denied_out_reporting(self, oid):
        for _ in range(2):
            self.board.report_done(self.vault, oid, "abc1234", {}, "smiths", NOW + MIN)
            self.rule(oid, "deny", NOW + MIN)


class MustFinishOrders(P.Phases):
    def replaced(self, times):
        """p5-t1001-smiths's order denied out and replaced `times` times, the last denied out too. -> it."""
        oid = self.denied_out(self.work("p5-t1001-smiths", "masons"))
        for _ in range(times):
            new = self.work("p5-t1001-smiths", "masons")
            self.cmd("planner", "withdraw", oid, "--replaced-by", new)
            oid = self.denied_out(new)
        return oid

    def test_replaced_twice_it_is_a_question_to_the_vault(self):
        oid = self.replaced(1)
        self.assertEqual(self.jobs("stuck"), ["stuck@" + oid], "once: replaced again")
        new = self.work("p5-t1001-smiths", "masons")
        self.cmd("planner", "withdraw", oid, "--replaced-by", new)
        oid = self.denied_out(new)
        self.assertEqual(self.jobs("stuck"), [], "twice: no longer the planner's")
        self.assertIn("its requirement is a question to the vault: p5-t1001-q", " ".join(self.follow()))
        q = self.rec().questions[self.o(oid)["asked"]]
        self.assertEqual((q["to"], q["answer"]), ("keeper", None))
        self.assertIn("t1001-r1", q["asked"])
        self.assertIn("the 2 orders before it", q["asked"])
        self.assertEqual(self.follow(NOW + HOUR), [], "asked once")
        again = self.work("p5-t1001-smiths", "masons")
        self.no("a question to the vault (%s)" % q["id"], "planner", "withdraw", oid, "--replaced-by", again)
        self.cmd("keeper", "answer", q["id"], "It said one thing and meant another: it is put right.")
        self.assertEqual(self.jobs("stuck"), ["stuck@" + oid])
        self.cmd("planner", "withdraw", oid, "--replaced-by", again)
        self.denied_out(again)
        self.assertEqual(self.jobs("stuck"), ["stuck@" + again], "counted afresh from the answer")

    def test_the_setting(self):
        self.write_config(P.CONFIG + "replacements_before_question = 0\n")
        self.follow()
        self.replaced(0)
        self.assertEqual(self.jobs("stuck"), [])
        self.assertIn("a question to the vault", " ".join(self.follow()))


class HeldByItsList(P.Phases):
    def setUp(self):
        super().setUp()
        self.tasks = self.punch(11)

    def test_entering_and_leaving(self):
        self.follow()
        self.assertEqual(self.st().held, set(), "the goals are not met")
        self.goals_met()
        said = self.follow(NOW + HOUR)
        self.assertIn("phase 5 is held by its punch list: 11 open, limit 10", said)
        self.assertEqual(self.p()["held"], [{"from": NOW + HOUR, "to": None, "count": 11, "before": {}}])
        self.assertTrue(self.st().goal_work(self.tasks[0]), "it counts for places as must-finish work does")
        self.assertIn("punch@5", self.jobs("list"))
        self.assertIn("left: the punch list holds 11, over its limit of 10", self.cmd("owner", "lists", "5"))
        self.cmd("planner", "drop", self.tasks[0], "--why", "nobody will use it")
        self.assertIn("phase 5 is no longer held by its punch list", self.follow(NOW + 2 * HOUR))
        self.assertEqual(self.p()["held"][0]["to"], NOW + 2 * HOUR)
        self.assertEqual(self.st().held, set())

    def test_the_limit_raised_while_the_phase_waits_on_it(self):
        self.goals_met()
        self.follow()
        self.write_config(P.CONFIG + "punch_limit = 11\n")
        said = self.follow(NOW + HOUR)
        self.assertIn("phase 5: the punch list's limit 10 -> 11", said)
        self.assertIn("phase 5 is no longer held by its punch list", said)

    def test_the_planner_looks_once_each_time_the_list_holds_it(self):
        self.goals_met()
        self.follow()
        self.closing.looked(self.vault, "5", NOW)
        self.assertNotIn("punch@5", self.jobs("list"))
        self.meter(85)                                # no room for the check, so it does not begin in between
        self.cmd("planner", "drop", self.tasks[0], "--why", "nobody will use it")
        self.follow(NOW + HOUR)
        self.punch(1, first=60)
        self.follow(NOW + 2 * HOUR)
        self.assertIn("punch@5", self.jobs("list"))


class ToldOnce(P.Phases):
    """The list holds the phase and does not shrink: the clock counts the watcher's turns, no halt and no usage hold."""

    def setUp(self):
        super().setUp()
        import fleetwatch
        import theloop
        self.tasks = self.punch(11)
        self.goals_met()
        self.letters, self.hold = [], False
        gap = self.places.GAP
        self.addCleanup(lambda: setattr(self.places, "GAP", gap))
        self.places.GAP = HOUR                        # a turn an hour, so a test counts days in seconds
        old = theloop.owner_letter, fleetwatch.starts_held
        self.addCleanup(lambda: (setattr(theloop, "owner_letter", old[0]), setattr(fleetwatch, "starts_held", old[1])))
        theloop.owner_letter = lambda config, slug, subject, body, now: self.letters.append(body) or True
        fleetwatch.starts_held = lambda config, now=None: self.hold
        self.now = NOW
        self.follow(self.now)

    def hours(self, n):
        for _ in range(n):
            self.now += HOUR
            self.follow(self.now)

    def test_told_once_with_what_was_added_and_cleared(self):
        self.hours(10)
        self.task("p5-t1070-smiths", "gamma")
        self.hours(13)
        self.assertEqual(self.letters, [])
        self.hours(2)
        self.assertEqual(len(self.letters), 1)
        self.assertIn("in 24 hours of work it has not shrunk: 12 open, limit 10", self.letters[0])
        self.assertIn("1 added and 0 cleared; added by the planner: p5-t1070-smiths", self.letters[0])
        self.hours(30)
        self.assertEqual(len(self.letters), 1, "once")
        found = [f for f in self.floor.findings(self.config()) if (f.get("cause") or {}).get("kind") == "punch list"]
        self.assertEqual(len(found), 1)
        self.assertTrue(self.floor.cause_stands(self.config(), found[0]))
        self.cmd("planner", "drop", self.tasks[1], "--why", "x")
        self.cmd("planner", "drop", self.tasks[2], "--why", "x")
        self.follow(self.now + MIN)
        self.assertFalse(self.floor.cause_stands(self.config(), found[0]))

    def test_a_halt_and_a_usage_hold_add_nothing(self):
        self.hours(20)
        self.now += 30 * HOUR                         # the watcher took no turn: halted, or down
        self.follow(self.now)
        self.assertEqual(self.letters, [])
        self.hold = True
        self.hours(30)
        self.assertEqual(self.letters, [])
        self.hold = False
        self.hours(3)
        self.assertEqual(self.letters, [])
        self.hours(2)
        self.assertEqual(len(self.letters), 1)

    def test_a_list_that_shrinks_starts_the_clock_again(self):
        self.hours(20)
        self.task("p5-t1070-smiths", "gamma")
        self.follow(self.now)
        self.cmd("planner", "drop", self.tasks[0], "--why", "x")
        self.hours(1)
        self.assertEqual(len(self.st().punch("5")), 11, "no smaller than it was")
        self.cmd("planner", "drop", "p5-t1070-smiths", "--why", "x")
        self.write_config(P.CONFIG + "punch_limit = 9\n")
        self.hours(20)
        self.assertEqual(self.letters, [])
        self.hours(5)
        self.assertEqual(len(self.letters), 1)


if __name__ == "__main__":
    unittest.main()
