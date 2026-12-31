#!/usr/bin/env python3
"""v22.3 (K1, K3): the two lists of a phase, and the limit of the punch list.

K1  Every task of a phase is on one: must-finish (it names the goal's requirement that cannot be proven without it, or one
    of four exceptions) or punch list. The planner sets them, the owner approves them when he signs the phase open. What a
    must-finish task waits on is must-finish too. A task added later is on the punch list unless it says why not. A phase
    open before v22.3 has no lists, and nothing changes for it until the owner approves some.
K3  board.punch_limit, and the four ways off the list: done, merged, dropped, moved.

    python3 -m unittest discover -s bin/tests -p 'test_v22_3_lists.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import specpages  # noqa: E402
import phases as P  # noqa: E402

NOW, HOUR, R1, R2 = P.NOW, P.HOUR, P.R1, P.R2


class SettingThem(P.Phases):
    opened = False

    def test_signing_the_phase_open_approves_the_lists(self):
        self.task("p5-t1003-smiths", "gamma")
        self.no("1 task is on neither list (p5-t1003-smiths)", "owner", "sign", "5", "open")
        self.assertIn("punch list", self.cmd("planner", "list", "p5-t1003-smiths", "punch"))
        self.assertEqual(self.st().on, set())
        self.sign("open")
        self.assertEqual({t: self.st().kind(t) for t in ("p5-t1001-smiths", "p5-t1002-smiths", "p5-t1003-smiths")},
                         {"p5-t1001-smiths": "must", "p5-t1002-smiths": "must", "p5-t1003-smiths": "punch"})
        self.assertEqual(self.p()["lists"]["by"], "owner")
        self.assertEqual(self.p()["limit"], 10)

    def test_a_phase_the_planner_set_no_list_for_opens_without_any(self):
        self.assertIn("open, signed by owner", self.sign("open", "6"))
        self.assertIsNone(self.st().kind("p6-t1009-smiths"))
        self.assertEqual(self.st().on, set())

    def test_must_finish_names_a_requirement_of_a_goal_of_its_phase_or_an_exception(self):
        self.task("p5-t1003-smiths", "gamma")
        self.no("names the goal requirement", "planner", "list", "p5-t1003-smiths", "must")
        self.no("p6-shop2-r1 is no requirement of a goal of phase 5", "planner", "list", "p5-t1003-smiths", "must", "--for", "p6-shop2-r1")
        self.no("--because is one of loses data", "planner", "list", "p5-t1003-smiths", "must", "--because", "it is ugly")
        self.no("names no --for", "planner", "list", "p5-t1003-smiths", "punch", "--for", R1)
        for because in ("loses data", "records something false", "stops for good", "security hole"):
            self.cmd("planner", "list", "p5-t1003-smiths", "must", "--because", because)
            self.assertEqual(self.t("p5-t1003-smiths")["list"]["because"], because)
            self.assertIn(because.split()[0], self.t("p5-t1003-smiths")["log"][-1])
        self.cmd("planner", "list", "p5-t1003-smiths", "must", "--for", R1 + "," + R2)
        self.assertEqual(self.t("p5-t1003-smiths")["list"]["for"], [R1, R2])

    def test_only_the_planner_and_the_owner_set_a_list(self):
        for who in ("keeper", "builders", "inspector"):
            self.no("is not the", who, "list", "p5-t1001-smiths", "punch")
            self.no("is not the", who, "drop", "p5-t1001-smiths", "--why", "x")
        for who in ("keeper", "planner"):
            self.no("lists: approve is the owner's", who, "lists", "5", "approve")
            self.no("is not the", who, "points", "5", "3")
        self.assertIn("must finish · p5-t1001-smiths", self.cmd("builders", "lists", "5"))


class WhatWaits(P.Phases):
    def test_what_a_must_finish_task_waits_on_must_finish_too(self):
        a, b, c = self.punch(3)
        self.assertEqual(self.st().kind(a), "punch")
        self.cmd("planner", "set", "p5-t1001-smiths", 'waits_for=["[[%s]]"]' % a)
        self.cmd("planner", "set", a, 'waits_for=["[[%s]]"]' % b)
        st = self.st()
        self.assertEqual([st.kind(t) for t in (a, b, c)], ["must", "must", "punch"])
        self.assertEqual((self.t(b)["list"]["on"], st.added_by_kit(b)), ("punch", True), "worked out, never stored")
        self.assertIn("must finish · %s · planned · a must-finish task waits on it" % b, self.cmd("owner", "lists", "5"))
        self.cmd("planner", "set", "p5-t1001-smiths", "waits_for=[]")
        self.assertEqual([self.st().kind(t) for t in (a, b)], ["punch", "punch"])

    def test_an_order_that_comes_after_another_task_s_makes_that_one_must_finish(self):
        a, = self.punch(1)
        first = self.work(a, "smiths")
        self.assertEqual(self.st().kind(a), "punch")
        self.work("p5-t1001-smiths", "masons", after=[first])
        self.assertEqual(self.st().kind(a), "must")

    def test_a_later_phase_s_plan_makes_nothing_of_this_one_must_finish(self):
        a, = self.punch(1)
        self.cmd("planner", "list", "p6-t1009-smiths", "must", "--for", "p6-shop2-r1")
        self.cmd("planner", "set", "p6-t1009-smiths", 'waits_for=["[[%s]]"]' % a)
        self.assertEqual(self.st().kind(a), "punch")
        self.sign("open", "6")
        self.assertEqual(self.st().kind(a), "must", "an open phase's must-finish work waits on it now")


class AddedLater(P.Phases):
    def test_a_task_added_to_an_open_phase_goes_on_the_punch_list(self):
        self.task("p5-t1003-smiths", "gamma")
        self.assertEqual(self.t("p5-t1003-smiths")["list"]["on"], "punch")
        self.assertIn("added to the punch list", self.t("p5-t1003-smiths")["log"][-1])

    def test_unless_a_requirement_needs_it_or_an_exception_holds(self):
        self.task("p5-t1003-smiths", "gamma", needed=R1)
        self.assertEqual((self.st().kind("p5-t1003-smiths"), self.t("p5-t1003-smiths")["list"]["for"]), ("must", [R1]))
        for n, because in enumerate(self.closing.exceptions(), 4):
            self.task("p5-t10%02d-smiths" % n, "gamma", because=because)
            self.assertEqual(self.st().kind("p5-t10%02d-smiths" % n), "must")
            self.assertIn("must-finish list: it", self.t("p5-t10%02d-smiths" % n)["log"][-1])
        self.no("is one of", "planner", "add", "task", "p5-shop1", "x", "--owner", "smiths", "--component", "gamma", "--because", "it is late")

    def test_what_the_owner_approved_as_must_finish_leaves_that_list_only_by_him(self):
        self.no("only he takes it off", "planner", "list", "p5-t1001-smiths", "punch")
        self.cmd("owner", "list", "p5-t1001-smiths", "punch")
        self.assertEqual(self.st().kind("p5-t1001-smiths"), "punch")
        self.cmd("planner", "list", "p5-t1001-smiths", "must", "--for", R1)
        self.assertEqual(self.st().kind("p5-t1001-smiths"), "must")

    def test_a_requirement_with_no_must_finish_task_is_a_row_and_a_job(self):
        self.assertNotIn("no must-finish", self.cmd("owner", "unplanned"))
        self.cmd("owner", "list", "p5-t1002-smiths", "punch")
        self.assertIn("kit · goal · phase 5 · coverage · the planner's since - · holds p5-shop1 · %s: no must-finish task proves it" % R2,
                      self.cmd("owner", "unplanned"))
        self.assertEqual(self.jobs("list"), ["uncovered@5"])
        self.assertIn(R2, self.cmd("planner", "jobs", "planner"))
        self.cmd("owner", "met", R2, "--where", "store/bill.py:4")
        self.assertEqual(self.jobs("list"), [], "one the code meets already needs no task")

    def test_the_goal_is_met_by_its_must_finish_tasks(self):
        self.punch(2)
        self.board.derive(self.vault, NOW)
        self.assertEqual(self.rec().goals["p5-shop1"]["front"]["state"], "working")
        self.goals_met()
        self.board.derive(self.vault, NOW)
        self.assertEqual(self.rec().goals["p5-shop1"]["front"]["state"], "ready for review")

    def test_a_met_goal_s_punch_list_still_opens(self):
        self.goals_met()
        a, = self.punch(1)
        self.board.derive(self.vault, NOW)
        self.assertIn(a, self.floor.may_open(self.config()))
        self.cmd("owner", "set", "p5-shop1", "state=accomplished")
        self.assertIn(a, self.floor.may_open(self.config()))


class AnOpenPhaseWithNoLists(P.Phases):
    """A phase open at the install: nothing changes until the owner approves lists for it."""
    opened = False

    def setUp(self):
        super().setUp()
        with self.board.locked(self.vault):       # opened by v22.2: no list on any task
            rec = self.rec()
            for t in ("p5-t1001-smiths", "p5-t1002-smiths"):
                rec.tasks[t].pop("list")
                self.board._save(self.vault, rec, "tasks", rec.tasks[t], "test", NOW, "set", {})
        self.sign("open")

    def test_every_task_counts_as_must_finish_and_nothing_is_on(self):
        self.task("p5-t1003-smiths", "gamma")
        self.assertNotIn("list", self.t("p5-t1003-smiths"))
        st = self.st()
        self.assertEqual((st.on, st.kind("p5-t1003-smiths"), st.goal_work("p5-t1003-smiths")), (set(), None, True))
        self.assertIsNone(self.closing.demand(self.config(), self.rec()))
        self.assertEqual(self.follow(), [])
        self.assertEqual(self.jobs("list"), [])
        self.assertNotIn("no must-finish", self.cmd("owner", "unplanned"))
        oid = self.reported(self.work("p5-t1003-smiths", "smiths"))
        self.assertNotIn("list", self.o(oid))
        self.rule(oid, "deny")
        self.rule(self.reported(oid), "deny")
        self.assertEqual(self.o(oid)["status"], "stuck", "as v22.2: its replacement is the planner's")
        self.no("in a phase with no lists", "planner", "drop", "p5-t1002-smiths", "--why", "x")

    def test_the_owner_asks_the_planner_proposes_the_owner_approves(self):
        self.confirmed("p5-t1002-smiths")
        self.board.derive(self.vault, NOW)
        self.task("p5-t1003-smiths", "gamma")
        self.cmd("owner", "lists", "5", "propose")
        self.assertEqual(self.jobs("list"), ["lists@5"])
        self.assertIn("with no lists, and the owner asks for them", self.cmd("planner", "jobs", "planner"))
        self.no("2 tasks are on neither list", "owner", "lists", "5", "approve")
        self.cmd("planner", "list", "p5-t1001-smiths", "must", "--for", R1)
        self.cmd("planner", "list", "p5-t1003-smiths", "punch")
        self.assertEqual(self.st().on, set(), "proposed, not in effect")
        self.assertEqual(self.jobs("list"), [])
        self.cmd("owner", "lists", "5", "approve")
        st = self.st()
        self.assertEqual([st.kind(t) for t in ("p5-t1001-smiths", "p5-t1002-smiths", "p5-t1003-smiths")], ["must", "must", "punch"],
                         "a task done before the lists is must-finish")
        self.no("approved already", "owner", "lists", "5", "approve")

    def test_lists_are_not_approved_for_a_phase_that_is_not_open(self):
        self.no("signing it open approves its lists", "owner", "lists", "6", "approve")


class TheLimit(P.Phases):
    def test_the_default_is_ten_and_the_watcher_takes_up_a_change_with_its_day(self):
        self.follow()
        self.assertEqual(self.p()["limit"], 10)
        self.write_config(P.CONFIG + "punch_limit = 12\n")
        self.assertIn("phase 5: the punch list's limit 10 -> 12", self.follow(NOW + HOUR))
        change = self.p()["limits"][-1]
        self.assertEqual((change["was"], change["now"], change["at"]), (10, 12, NOW + HOUR))
        self.assertRegex(change["day"], r"^\d{4}-\d\d-\d\d$")
        head = self.board.git(self.vault, "rev-parse", "HEAD").stdout
        self.assertEqual(self.follow(NOW + 2 * HOUR), [])
        self.assertEqual(self.board.git(self.vault, "rev-parse", "HEAD").stdout, head, "a pass that moves nothing writes nothing")

    def test_a_limit_that_is_no_whole_number_is_refused(self):
        import factory_config
        for bad in ("-1", "2.5", '"ten"'):
            self.write_config(P.CONFIG + "punch_limit = %s\n" % bad)
            with self.assertRaises(factory_config.ConfigError, msg=bad):
                self.config()

    def test_it_counts_open_tasks_not_orders(self):
        a, b, c = self.punch(3)
        self.work(a, "smiths")
        self.work(a, "smiths")
        self.confirmed(b)
        self.assertEqual(self.st().punch("5"), [a, c])
        self.assertIn("punch list: 2 open, limit 10", self.cmd("owner", "lists", "5"))


class TheWaysOff(P.Phases):
    def setUp(self):
        super().setUp()
        self.a, self.b, self.c = self.punch(3)

    def test_done(self):
        self.confirmed(self.a)
        self.assertEqual(self.st().punch("5"), [self.b, self.c])

    def test_merged_the_other_carries_both_tasks_requirements(self):
        w = self.work(self.a, "smiths")
        self.no("--into names another task of phase 5", "planner", "merge", self.a, "--into", self.a, "--why", "x")
        self.no("--into names another task of phase 5", "planner", "merge", self.a, "--into", "p6-t1009-smiths", "--why", "x")
        self.no("one task works in one repository", "planner", "merge", self.a, "--into", "p5-t1002-smiths", "--why", "x")
        self.no("--why says why", "planner", "merge", self.a, "--into", self.b)
        self.cmd("planner", "merge", self.a, "--into", self.b, "--why", "the same cause")
        reqs = self.board.requirements(self.t(self.b))
        self.assertEqual([r["text"] for r in reqs], ["Piece 1 of %s holds" % self.b, "Piece 1 of %s holds" % self.a])
        self.assertEqual(len({r["id"] for r in reqs}), 2)
        self.assertEqual(self.st().punch("5"), [self.b, self.c], "the count after a merge")
        self.assertEqual(self.t(self.a)["left"]["how"], "merged")
        self.assertEqual((self.o(w)["status"], self.o(w)["ended"]), ("withdrawn", "its task was merged"))
        self.assertIn("orders@" + self.b, self.jobs("orders"))
        self.board.derive(self.vault, NOW)
        self.assertEqual(self.t(self.a)["front"]["state"], "done")

    def test_dropped_with_a_reason(self):
        self.no("--why says why", "planner", "drop", self.a)
        self.assertIn("dropped", self.cmd("planner", "drop", self.a, "--why", "nobody will use it"))
        self.assertEqual(self.t(self.a)["left"]["why"], "nobody will use it")
        self.assertEqual(self.st().punch("5"), [self.b, self.c])
        self.no("is done (dropped: nobody will use it)", "planner", "drop", self.a, "--why", "again")

    def test_a_requirement_of_the_spec_is_dropped_only_once_the_vault_agrees(self):
        specpages.put(self.vault, "bill-r3")
        self.cmd("planner", "add", "requirement", self.a, "--spec", "^bill-r3")
        self.no("nobody waits for the vault's word", "keeper", "agree", self.a)
        said = self.cmd("planner", "drop", self.a, "--why", "nobody asked for green")
        self.assertIn("dropped once the vault agrees", said)
        self.assertEqual(self.st().punch("5"), [self.a, self.b, self.c])
        q = self.rec().questions[self.t(self.a)["drop"]["question"]]
        self.assertEqual(q["to"], "keeper")
        self.assertIn("bill-r3 of the spec", q["asked"])
        self.no("waits for the vault's word", "planner", "drop", self.a, "--why", "now")
        self.no("is not the planner's", "planner", "agree", self.a)
        self.cmd("keeper", "agree", self.a)
        self.assertEqual(self.t(self.a)["left"]["why"], "nobody asked for green")
        self.assertEqual(self.t(self.a)["left"]["agreed"], "keeper")
        self.assertEqual(self.rec().questions[q["id"]]["answered_by"], "keeper")

    def test_the_vault_s_no_keeps_the_task(self):
        specpages.put(self.vault, "bill-r3")
        self.cmd("planner", "add", "requirement", self.a, "--spec", "^bill-r3")
        self.cmd("planner", "drop", self.a, "--why", "nobody asked for green")
        q = self.t(self.a)["drop"]["question"]
        self.cmd("keeper", "answer", q, "No: the owner asked for it.")
        self.assertIn(self.a, self.st().punch("5"))
        self.no("nobody waits for the vault's word", "keeper", "agree", self.a)

    def test_moved_to_a_later_phase_s_task_that_covers_it(self):
        self.no("no task of the board", "planner", "move", self.a, "--why", "later")
        self.no("no task of the board", "planner", "move", self.a, "--to", "p5-t1099-smiths", "--why", "later")
        self.no("not a later one", "planner", "move", self.a, "--to", self.b, "--why", "later")
        self.cmd("planner", "move", self.a, "--to", "p6-t1009-smiths", "--why", "it covers it")
        self.assertEqual(self.t(self.a)["left"]["to"], "p6-t1009-smiths")
        self.assertEqual(self.st().punch("5"), [self.b, self.c])

    def test_nothing_leaves_while_an_order_of_it_is_picked_or_reported(self):
        oid = self.work(self.a, "smiths")
        self.board.pick(self.vault, oid, "smiths", NOW)
        ways = (("merge", self.a, "--into", self.b), ("drop", self.a), ("move", self.a, "--to", "p6-t1009-smiths"))
        for way in ways:
            self.no("%s is picked by smiths" % oid, "planner", *way, "--why", "x")
        self.reported(oid)
        for way in ways:
            self.no("%s is reported by smiths" % oid, "planner", *way, "--why", "x")
        self.rule(oid, "deny")
        self.cmd("smiths", "ask", oid, "--to", "keeper", "--question", "Is it?", "--where", "here")
        self.no("%s is held by smiths" % oid, "planner", "drop", self.a, "--why", "x")

    def test_nothing_leaves_while_something_waits_on_it(self):
        self.cmd("planner", "set", self.b, 'waits_for=["[[%s]]"]' % self.a)
        self.no("%s waits on %s" % (self.b, self.a), "planner", "drop", self.a, "--why", "x")

    def test_a_must_finish_task_does_not_leave(self):
        self.no("p5-t1001-smiths is must-finish", "planner", "drop", "p5-t1001-smiths", "--why", "x")

    def test_no_order_is_written_for_one_that_left(self):
        self.cmd("planner", "drop", self.a, "--why", "nobody will use it")
        self.no("left the punch list, dropped", "planner", "add", "order", self.a, "store-the-piece")
        self.assertNotIn("orders@" + self.a, self.jobs())

    def test_what_moved_the_list_is_kept_by_day(self):
        self.follow()
        self.confirmed(self.a)
        self.cmd("planner", "drop", self.b, "--why", "nobody will use it")
        d, = self.punch(1, first=40)
        self.follow(NOW + HOUR)
        day = list(self.p()["days"].values())[-1]
        self.assertEqual((day["start"], day["open"]), (3, 2))
        self.assertEqual((day["done"], day["dropped"], day["added"]), ([self.a], [self.b], [d]))


if __name__ == "__main__":
    unittest.main()
