#!/usr/bin/env python3
"""v22.3 (K7): closing a phase and rolling over what is left; and the whole of it once, an invented phase from its plan to
its close, with a punch list that goes over its limit on the way.

    python3 -m unittest discover -s bin/tests -p 'test_v22_3_closing.py'
"""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import phases as P  # noqa: E402
import test_v22_3_phase_check as C  # noqa: E402

NOW, MIN, HOUR, R1, R2 = P.NOW, P.MIN, P.HOUR, P.R1, P.R2


class Closing(C.Checking):
    def checked(self):
        """The phase's check, run and ended with no finding."""
        oid = self.under_way()
        self.ended(oid)
        self.follow(NOW + HOUR)

    def closes(self, n="5"):
        self.sign("close", n)
        return self.sign("close", n, "--confirm")


class EachRefusal(Closing):
    def left(self, words):
        return self.no(words, "owner", "sign", "5", "close")

    def test_it_names_what_is_left_until_nothing_is(self):
        self.left("2 must-finish tasks not confirmed: p5-t1001-smiths, p5-t1002-smiths")
        self.left("the phase check has not run")
        self.left("no goal of a later phase is named to receive p5-t1020-smiths, p5-t1021-smiths")
        self.cmd("owner", "list", "p5-t1002-smiths", "punch")
        self.left("a goal's requirement has no must-finish task: " + R2)
        self.cmd("planner", "list", "p5-t1002-smiths", "must", "--for", R2)
        self.write_config(P.CONFIG + "punch_limit = 1\n")
        self.follow()
        self.left("the punch list holds 2, over its limit of 1")
        self.write_config(P.CONFIG)
        self.checked()
        why = self.left("no goal of a later phase is named to receive")
        self.assertNotIn("check", why)
        self.assertIn("carry@5", self.jobs("list"))
        self.cmd("planner", "carry", "5", "--to", "p6-shop2")
        self.assertEqual(self.jobs("list"), [])
        self.closes()
        self.assertIsNotNone(self.p()["closed"])

    def test_with_no_later_goal_to_receive_it_nobody_is_asked_to_name_one(self):
        self.checked()
        jobs = lambda: [j["id"] for j in self.closing.planner_jobs(self.rec())]      # noqa: E731
        left = lambda: "; ".join(self.closing.left_to_close(self.rec(), self.p()))      # noqa: E731
        self.assertIn("carry@5", jobs())
        with mock.patch.object(self.closing, "_later", return_value=False):
            self.assertEqual(jobs(), [])
            with mock.patch.object(self.board, "aside", lambda rec, t: t == "p5-t1020-smiths"):
                self.assertEqual(jobs(), ["twice@5"], "one set aside is somebody's to finish or drop")
                self.assertIn("no later phase takes p5-t1020-smiths, set aside: write the orders that end it, or drop it",
                              self.closing.planner_jobs(self.rec())[0]["what"])
            self.assertIn("no later phase has an unfinished goal to receive p5-t1020-smiths, p5-t1021-smiths", left())
        self.assertIn("no goal of a later phase is named", left())

    def test_a_blocking_finding_and_an_order_under_way(self):
        oid = self.under_way()
        self.item(oid, "goal:p5-shop1", findings=[self.fault("blocks", breaks=R1)])
        self.ended(oid)
        self.cmd("planner", "carry", "5", "--to", "p6-shop2")
        self.left("1 must-finish task not confirmed: p5-t1306-smiths (the phase check found p5-t1306-smiths)")
        self.confirmed("p5-t1306-smiths")
        w = self.work(self.a, "smiths")
        self.board.pick(self.vault, w, "smiths", NOW)
        self.assertIn("carried: %s to p6-shop2; %s goes on (smiths)" % (self.a, w), self.sign("close", "5"))
        self.closes()
        self.assertEqual(self.o(w)["status"], "picked")
        self.rule(self.reported(w))
        self.board.derive(self.vault, NOW)
        self.assertTrue(self.closing.of(self.rec()).done(self.a))

    def test_the_receiver_is_an_unfinished_goal_of_a_later_phase(self):
        for goal in ("p5-shop1", "p1-clock1", "p5-shop9"):
            self.no("carry: --to names an unfinished goal", "planner", "carry", "5", "--to", goal)
        self.no("is not the", "keeper", "carry", "5", "--to", "p6-shop2")

    def test_only_the_owner_signs_and_he_reads_it_before_he_confirms(self):
        self.cmd("planner", "drop", self.b, "--why", "nobody will use it")
        self.add_task("planner", "p5-t1308-smiths", "add", "task", "p5-shop1", "a till", "--component", "gamma", "--owner", "smiths")
        self.cmd("planner", "move", "p5-t1308-smiths", "--to", "p6-t1009-smiths", "--why", "it covers it")
        self.checked()
        self.cmd("planner", "carry", "5", "--to", "p6-shop2")
        self.no("is not the planner's", "planner", "sign", "5", "close")
        before = self.snapshot()
        said = self.sign("close")
        self.assertEqual(self.snapshot(), before, "shown, and nothing signed")
        for words in ("carried: %s to p6-shop2" % self.a, "%s: dropped: nobody will use it" % self.b,
                      "p5-t1308-smiths: moved (p6-t1009-smiths): it covers it", "only by its tests: goal:p5-shop1",
                      "factory board sign 5 close --confirm"):
            self.assertIn(words, said)
        self.assertIn("5: close, signed by owner", self.sign("close", "5", "--confirm"))


class RolledOver(Closing):
    def setUp(self):
        super().setUp()
        self.cmd("planner", "list", "p6-t1009-smiths", "must", "--for", "p6-shop2-r1")
        self.board.add_phase(self.vault, "7", "owner", NOW)
        self.board.add_goal(self.vault, "p7-shop3", "The shop, part 7", "planner", NOW, phase="7")
        self.board.add_requirement(self.vault, "p7-shop3", "A clock comes back", "planner", NOW)
        self.task("p7-t1008-smiths", "beta", goal="p7-shop3", needed="p7-shop3-r1")

    def test_a_carried_task_is_its_receiving_goal_s_everywhere(self):
        self.checked()
        self.cmd("planner", "carry", "5", "--to", "p6-shop2")
        self.cmd("planner", "carry", self.b, "--to", "p7-shop3")
        self.closes()
        line = "carried forward:: [[%s]] - left on the punch list when phase 5 closed · to [[p6-shop2]]" % self.a
        with open(os.path.join(self.vault, self.rec().goals["p5-shop1"]["note"])) as h:
            self.assertIn(line, h.read())
        self.assertEqual(self.floor.carried_home(self.config()), {self.a: "p6-shop2", self.b: "p7-shop3"})
        self.assertNotIn("orders@" + self.a, self.jobs(), "its new phase is not open")
        self.sign("open", "6")
        self.assertEqual(self.st().punch("6"), [self.a], "it counts toward the next phase's limit")
        self.assertIn("orders@" + self.a, self.jobs(), "with no orders, it reaches the planner after the close")
        self.board.derive(self.vault, NOW)
        self.assertIn(self.a, self.floor.may_open(self.config()))
        self.assertIn("carried to p6-shop2 at the close of phase 5", self.t(self.a)["log"][-1])

    def test_carried_twice_it_is_done_or_dropped_before_the_next_close(self):
        self.checked()
        self.cmd("planner", "carry", "5", "--to", "p6-shop2")
        self.closes()
        with self.board.locked(self.vault):       # and once more, by a close before this one
            rec = self.rec()
            t = rec.tasks[self.a]
            t["carried"].append(dict(t["carried"][0]))
            self.board._save(self.vault, rec, "tasks", t, "test", NOW, "set", {})
        self.sign("open", "6")
        self.no("carried twice already, so done or dropped first: " + self.a, "owner", "sign", "6", "close")
        self.cmd("planner", "drop", self.a, "--why", "nobody will use it")
        with self.assertRaises(self.board.Refused) as e:
            self.sign("close", "6")
        self.assertNotIn("carried twice", str(e.exception))

    def test_a_merge_starts_no_count_again(self):
        self.checked()
        self.cmd("planner", "carry", "5", "--to", "p6-shop2")
        self.closes()
        self.sign("open", "6")
        new = self.task("p6-t1050-smiths", "gamma", goal="p6-shop2")
        self.cmd("planner", "merge", self.a, "--into", new, "--why", "one cause")
        self.assertEqual(len(self.t(new)["carried"]), 1)

    def test_a_phase_with_no_lists_closes_as_before(self):
        self.board.add_phase(self.vault, "8", "owner", NOW)
        self.sign("open", "8")
        self.assertIn("8: close, signed by owner", self.sign("close", "8"))


class Rehearsal(Closing):
    """An invented phase from its plan to its close."""
    opened = False

    def test_from_open_to_closed_with_a_list_that_goes_over_its_limit(self):
        self.write_config(P.CONFIG + "punch_limit = 3\n")
        for t in (self.a, self.b):
            self.cmd("planner", "list", t, "punch")
        self.cmd("planner", "list", "p6-t1009-smiths", "must", "--for", "p6-shop2-r1")
        self.sign("open")
        self.board.derive(self.vault, NOW)
        self.follow()
        # goal work first; punch-list work where nothing else is ready
        must, small = self.work("p5-t1001-smiths", "smiths"), self.work(self.a, "smiths")
        idle = self.work(self.b, "masons")
        self.assertEqual({s: ids[0] for s, ids in self.offered().items()}, {"smiths": must, "masons": idle})
        self.rule(self.reported(must))
        self.assertEqual(self.offered()["smiths"], [small])
        # what turns up goes on the list, one of it a must-finish by an exception
        found = [self.task("p5-t10%02d-smiths" % n, "delta") for n in (30, 31, 32)]
        self.task("p5-t1033-smiths", "beta", because="loses data")
        self.follow(NOW + HOUR)
        self.assertEqual(self.st().held, set(), "the goals still hold the phase")
        # the goals are met; five open on a list of three hold the phase alone
        self.confirmed("p5-t1033-smiths")
        self.confirmed("p5-t1002-smiths")
        self.assertIn("phase 5 is held by its punch list: 5 open, limit 3", self.follow(NOW + 2 * HOUR))
        self.assertIn("punch@5", self.jobs())
        self.no("over its limit of 3", "owner", "sign", "5", "close")
        # one done, one merged, one moved: within the limit, and the check is written
        self.rule(self.reported(small))
        self.cmd("planner", "merge", found[1], "--into", found[0], "--why", "one cause")
        self.cmd("planner", "move", found[2], "--to", "p6-t1009-smiths", "--why", "the next phase covers it")
        self.assertIn("phase 5: phase check", " ".join(self.follow(NOW + 3 * HOUR)))
        self.assertEqual(self.offered(), {}, "the code holds still")
        # the check: one finding blocks, one goes on the list
        oid = self.p()["check"]["order"]
        self.cmd("inspector", "pick", oid)
        self.cmd("inspector", "check", "plan", oid, "--join", "the till -> the books: a bill")
        self.item(oid, "goal:p5-shop1", findings=[self.fault("blocks", breaks=R2), self.fault()])
        self.ended(oid)
        fix = self.p()["check"]["blocks"][0]
        self.no("(the phase check found %s)" % fix, "owner", "sign", "5", "close")
        self.confirmed(fix)
        # the close: what is left goes to the next phase
        self.cmd("planner", "carry", "5", "--to", "p6-shop2")
        self.follow(NOW + 5 * HOUR)
        self.closes()
        self.sign("open", "6")
        left = self.st().punch("6")
        self.assertEqual(len(left), 3)
        self.assertEqual({self.t(t)["carried"][0]["phase"] for t in left}, {"5"})
        d = list(self.p()["days"].values())[-1]
        self.assertEqual([len(d[k]) for k in ("added", "done", "merged", "moved")], [4, 1, 1, 1])
        self.assertEqual(len(self.p()["held"]), 1)
        self.assertEqual(self.board.git(self.vault, "status", "--porcelain").stdout.strip(), "", "every step is committed")


if __name__ == "__main__":
    unittest.main()
