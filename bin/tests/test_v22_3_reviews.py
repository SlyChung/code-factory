#!/usr/bin/env python3
"""v22.3: what its reviews found, a test each. Each failed on the code before its fix.

    python3 -m unittest discover -s bin/tests -p 'test_v22_3_reviews.py'
"""
import fcntl
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import phases as P  # noqa: E402
import test_v22_3_closing as K  # noqa: E402
import test_v22_3_phase_check as C  # noqa: E402

NOW, R1, R2 = P.NOW, P.R1, P.R2


class TheCheck(C.Checking):
    def test_its_number_is_taken_before_the_board_s_lock(self):
        """Every other writer takes the orders' lock first: the other way round, two of them wait for each other for ever."""
        real, free = self.floor.reserve_number, []

        def reserve(config):
            with open(self.board._private(self.vault, "board.lock"), "a") as h:
                try:
                    fcntl.flock(h, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    free.append(True)
                except OSError:
                    free.append(False)
            return real(config)
        self.floor.reserve_number = reserve
        self.addCleanup(setattr, self.floor, "reserve_number", real)
        self.follow()
        self.assertEqual(free, [], "no number is taken for a check that is not written")
        self.ready()
        self.assertEqual(free, [True])

    def test_a_secret_is_refused_wherever_the_answer_holds_it(self):
        oid = self.under_way()
        self.cmd("inspector", "brief", oid, "--item", "goal:shop-g1")
        rows = [{"requirement": R1, "holds": True}, {"requirement": R2, "holds": True}]
        self.wrong("nothing else", oid, "goal:shop-g1", rows=[dict(rows[0], note="password = hunter2222"), rows[1]])
        self.wrong("is words", oid, "goal:shop-g1", findings=[self.fault("dropped", why="known", because=["password = hunter2222"])])
        for field in ("breaks", "because", "repository"):
            self.wrong("never the value", oid, "goal:shop-g1", rows=rows,
                       findings=[self.fault("dropped", why="known", **{field: "password = hunter2222"})])

    def test_what_it_finds_in_a_goal_signed_off_is_worked(self):
        oid = self.under_way()
        self.board.derive(self.vault, NOW)
        self.cmd("owner", "set", "shop-g1", "state=accomplished")
        self.item(oid, "goal:shop-g1", findings=[self.fault("blocks", breaks=R1)])
        self.assertEqual(self.st().kind("shop-t22"), "must")
        self.assertIn("shop-t22", self.floor.may_open(self.config()))


class TheLists(P.Phases):
    def test_a_task_done_before_them_is_named_for_what_it_proves(self):
        self.confirmed("shop-t1")
        self.board.derive(self.vault, NOW)
        self.cmd("owner", "list", "shop-t2", "punch")
        self.assertEqual(self.jobs("list"), ["uncovered@5"])
        self.cmd("planner", "list", "shop-t1", "must", "--for", R1 + "," + R2)
        self.assertEqual(self.jobs("list"), [])
        self.no("shop-t1 is done", "planner", "list", "shop-t1", "must", "--because", "loses data")
        self.no("shop-t1 is done", "owner", "list", "shop-t1", "punch")
        a, = self.punch(1)
        self.cmd("planner", "drop", a, "--why", "nobody needs it")
        self.no("no longer worked", "planner", "list", a, "must", "--for", R1)

    def test_set_takes_nothing_off_them(self):
        a, = self.punch(1)
        for t in ("shop-t1", a):
            self.no("stays in phase 5", "planner", "set", t, 'goal="[[shop-g2]]"')
        self.no("stays in phase 5", "planner", "set", "shop-g1", "phase=6")
        self.cmd("planner", "set", "shop-t9", 'goal="[[shop-g1]]"')
        self.assertEqual(self.st().kind("shop-t9"), "punch", "one that comes in is on the punch list")
        self.cmd("owner", "set", a, 'goal="[[shop-g2]]"')
        self.assertEqual(self.st().phase(a), "6")

    def test_what_a_merge_gave_a_task_is_built_before_it_is_done(self):
        a, b = self.punch(2)
        oid = self.reported(self.work(b, "smiths"))
        self.cmd("planner", "merge", a, "--into", b, "--why", "one cause")
        self.assertIn("orders@" + b, self.jobs("orders"))
        self.rule(oid)
        self.board.derive(self.vault, NOW)
        self.assertEqual((self.t(b)["front"]["state"], self.st().punch("5")), ("open", [b]))
        gained = self.t(b)["gained"]
        new = self.board.add_order(self.vault, b, "smiths", NOW, who="planner", covers=gained, extra={"kind": "code"})
        self.assertNotIn("orders@" + b, self.jobs("orders"))
        self.board.settle(self.vault, NOW)
        self.rule(self.reported(new))
        self.board.derive(self.vault, NOW)
        self.assertEqual((self.t(b)["front"]["state"], self.st().punch("5")), ("done", []))


class SetAside(P.Phases):
    def met(self):
        """A punch-list task whose requirement the planner says the code meets, denied by the inspector past the setting."""
        a, = self.punch(1)
        self.cmd("planner", "met", a + "-r1", "--where", "store/till.py:4")
        self.cmd("owner", "set", a, "state=open")
        (oid, _), = self.floor.met_pass(self.config(), NOW)
        self.rule(oid, "deny")
        return a, oid

    def test_a_met_order_denied_is_not_written_again(self):
        a, oid = self.met()
        self.assertEqual(self.o(oid)["status"], "withdrawn")
        self.assertTrue(self.board.aside(self.rec(), a))
        self.assertEqual(self.floor.met_pass(self.config(), NOW), [])

    def test_once_the_list_holds_the_phase_its_order_is_the_planner_s(self):
        a, _ = self.met()
        self.assertNotIn("orders@" + a, self.jobs("orders"))
        self.write_config(P.CONFIG + "punch_limit = 0\n")
        self.goals_met()
        self.follow()
        self.assertIn("orders@" + a, self.jobs("orders"))

    def test_the_vault_s_chore_is_ordered_again_once_the_list_holds_the_phase(self):
        import theloop
        self.cmd("owner", "add", "task", "shop-t30", "shop-g1", "the page on bills", "--component", "vault")
        with self.board.locked(self.vault):
            rec = self.rec()
            t = rec.tasks["shop-t30"]
            t["front"].update(type="chore", tags=["chore"], state="open")
            self.board._save(self.vault, rec, "tasks", t, "test", NOW, "set", {})
        self.board.derive(self.vault, NOW)
        keeper = next(s for s, a in self.config().agents.items() if a["type"] == "vault")
        chores = lambda: [w for _, w in theloop.vault_orders(self.config(), self.rec(), NOW, NOW) if "shop-t30" in w]   # noqa: E731
        first, = chores()
        oid = first.split()[2].rstrip(":")
        self.board.settle(self.vault, NOW)
        self.assertEqual(self.o(oid)["agent"], keeper)
        self.denied_out(oid)
        self.assertEqual(chores(), [])
        self.write_config(P.CONFIG + "punch_limit = 0\n")
        self.goals_met()
        self.follow()
        self.assertEqual(len(chores()), 1)


class Carried(K.Closing):
    def setUp(self):
        super().setUp()
        self.board.add_phase(self.vault, "7", "owner", NOW)
        self.board.add_goal(self.vault, "shop-g3", "The shop, part 7", "planner", NOW, phase="7")
        self.board.add_requirement(self.vault, "shop-g3", "A clock comes back", "planner", NOW)
        self.checked()
        self.cmd("planner", "carry", "5", "--to", "shop-g3")
        self.closes()

    def test_one_carried_in_is_no_plan_for_the_goal(self):
        self.assertIn("phase@7", self.jobs("phase"))
        import unplanned
        self.assertIn("it has no tasks", unplanned.why_not(self.rec(), "shop-g3"))

    def test_what_a_ruling_on_it_finds_is_the_receiving_goal_s(self):
        import inspections
        fault = {"what": "the sum is short", "requirement": None, "question": "not built", "where": "a.py:1"}
        item = inspections._task_for(self.rec(), {"id": "x", "task": self.a}, fault, [])
        self.assertEqual(item["front"]["goal"], "[[shop-g3]]")

    def test_the_install_reads_it_where_it_is_worked(self):
        import plannerinstall
        self.assertEqual(plannerinstall.phase_of(self.rec(), self.a), "7")
        self.assertNotIn(self.a, plannerinstall.tasks_to_gap(self.rec()))


class TheVaultsCheck(P.Phases):
    def failing(self):
        import fleetcheck
        return [f["found"] for f in fleetcheck.check_vault(self.config(), None) if f["rule"] == "board.accomplished"
                and "shop-g1" in f["path"]]

    def test_a_goal_signed_off_with_its_punch_list_open(self):
        a, = self.punch(1)
        self.goals_met()
        self.board.derive(self.vault, NOW)
        self.cmd("owner", "set", "shop-g1", "state=accomplished")
        self.assertEqual(self.failing(), [])

    def test_a_must_finish_task_of_it_not_done_still_fails(self):
        self.goals_met()
        self.board.derive(self.vault, NOW)
        self.cmd("owner", "set", "shop-g1", "state=accomplished")
        self.task("shop-t3", "gamma", needed=R1)
        self.assertIn("shop-t3", self.failing()[0])


if __name__ == "__main__":
    unittest.main()
