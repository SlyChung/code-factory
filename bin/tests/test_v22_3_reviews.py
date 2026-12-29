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

        def reserve(config, what):
            with open(self.board._private(self.vault, "board.lock"), "a") as h:
                try:
                    fcntl.flock(h, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    free.append(True)
                except OSError:
                    free.append(False)
            return real(config, what)
        self.floor.reserve_number = reserve
        self.addCleanup(setattr, self.floor, "reserve_number", real)
        self.follow()
        self.assertEqual(free, [], "no number is taken for a check that is not written")
        self.ready()
        self.assertEqual(free, [True])

    def test_a_secret_is_refused_wherever_the_answer_holds_it(self):
        oid = self.under_way()
        self.cmd("inspector", "brief", oid, "--item", "goal:p5-shop1")
        rows = [{"requirement": R1, "holds": True}, {"requirement": R2, "holds": True}]
        self.wrong("nothing else", oid, "goal:p5-shop1", rows=[dict(rows[0], note="password = hunter2222"), rows[1]])
        self.wrong("is words", oid, "goal:p5-shop1", findings=[self.fault("dropped", why="known", because=["password = hunter2222"])])
        for field in ("breaks", "because", "repository"):
            self.wrong("never the value", oid, "goal:p5-shop1", rows=rows,
                       findings=[self.fault("dropped", why="known", **{field: "password = hunter2222"})])

    def test_a_secret_in_the_forms_files_write_it(self):
        for text in ("SHOP_DB_PASSWORD=hunter2222", "DB_PASSWORD: hunter2222", '"password": "hunter2222"',
                     "STRIPE_API_KEY=aaaa1111aaaa",
                     "SECRET_KEY_BASE = abcd1234", "postgres://shop:hunter2@db/shop", "`token`: abcdef12"):
            self.assertTrue(self.closing.SECRET_RE.search("git holds " + text), text)
        for text in ("the password is kept in the clear at store/a.py:9", "security: no token is checked", "tests pass: all of them"):
            self.assertIsNone(self.closing.SECRET_RE.search(text), text)

    def test_a_file_s_long_name_is_no_secret(self):
        oid = self.under_way()
        self.item(oid, "goal:p5-shop1", findings=[self.fault(where="tests/test_S3UploadRetriesWhenBucketMissing.py:4",
                                                            what="web/CustomerSubscriptionRenewalHandler2.ts bills twice")])
        self.cmd("inspector", "brief", oid, "--item", "security:keys")
        self.wrong("never the value", oid, "security:keys", findings=[self.fault(what="git holds Ab1" + "cD2eF3gH4" * 4)])

    def test_points_added_past_the_budget_buy_what_they_say(self):
        oid = self.under_way()
        self.meter(20)
        self.follow(NOW + P.MIN)
        self.cmd("inspector", "check", "end", oid, now=NOW + P.MIN)
        self.assertEqual(self.p()["check"]["spent"], 15)
        self.cmd("owner", "points", "5", "4", now=NOW + P.MIN)
        self.assertEqual(self.p()["check"]["budget"], 19)

    def test_the_vault_s_chore_on_the_punch_list_waits_for_it_too(self):
        import theloop
        self.add_task("owner", "p5-t1030-keeper", "add", "task", "p5-shop1", "the page on bills", "--component", "vault")
        order = self.board.add_order(self.vault, "p5-t1030-keeper", "keeper", NOW, who="kit", covers=[])
        self.board.settle(self.vault, NOW)
        self.assertIsNone(theloop.pick_refused(self.config(), "keeper", order, NOW))
        self.under_way()
        self.assertIn("it waits for the check to end", theloop.pick_refused(self.config(), "keeper", order, NOW) or "")

    def test_what_a_finding_breaks_is_a_requirement_of_the_phase(self):
        oid = self.under_way()
        self.cmd("inspector", "brief", oid, "--item", "security:keys")
        for weight in ("blocks", "punch"):
            self.wrong("is no requirement of a goal of phase 5", oid, "security:keys",
                       findings=[self.fault(weight, breaks="nonsense-r9", because="security hole")])

    def test_a_finding_in_the_vault_is_its_chore_and_none_is_the_owner_s(self):
        self.add_task("owner", "p5-t1030-keeper", "add", "task", "p5-shop1", "the page on bills", "--component", "vault")
        self.add_task("owner", "p5-t1031-owner", "add", "task", "p5-shop1", "pay for the domain", "--component", "owner")
        oid = self.under_way()
        self.cmd("inspector", "brief", oid, "--item", "security:keys")
        self.wrong("names the repository it is in (alpha", oid, "security:keys",
                   findings=[self.fault(repository="owner")])
        self.item(oid, "security:keys", findings=[self.fault("blocks", repository="vault", because="records something false")])
        f = self.t("p5-t1306-keeper")["front"]
        self.assertEqual((f["type"], f["component"], f["state"]), ("chore", "vault", "open"))
        import theloop
        self.assertIn("p5-t1306-keeper", " ".join(w for _, w in theloop.vault_orders(self.config(), self.rec(), NOW, NOW)))

    def test_what_it_waits_for_is_said(self):
        self.meter(80)
        self.goals_met()
        self.follow()
        why = self.closing.check_waits(self.config(), self.rec(), self.p(), NOW)
        self.assertIn("it starts after the reset", why)
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "monitor", "collector"))
        import work_lists
        got = lambda: work_lists.of_phase(self.st(), "5", [], [], [], {}, {}, NOW, config=self.config())["check"]   # noqa: E731
        self.assertEqual(got(), {"state": "waits", "why": why})
        self.meter(5)
        self.assertIsNone(got())

    def test_what_it_finds_in_a_goal_signed_off_is_worked(self):
        oid = self.under_way()
        self.board.derive(self.vault, NOW)
        self.cmd("owner", "set", "p5-shop1", "state=accomplished")
        self.item(oid, "goal:p5-shop1", findings=[self.fault("blocks", breaks=R1)])
        self.assertEqual(self.st().kind("p5-t1306-smiths"), "must")
        self.assertIn("p5-t1306-smiths", self.floor.may_open(self.config()))


class TheLists(P.Phases):
    def test_a_task_done_before_them_is_named_for_what_it_proves(self):
        self.confirmed("p5-t1001-smiths")
        self.board.derive(self.vault, NOW)
        self.cmd("owner", "list", "p5-t1002-smiths", "punch")
        self.assertEqual(self.jobs("list"), ["uncovered@5"])
        self.cmd("planner", "list", "p5-t1001-smiths", "must", "--for", R1 + "," + R2)
        self.assertEqual(self.jobs("list"), [])
        self.no("p5-t1001-smiths is done", "planner", "list", "p5-t1001-smiths", "must", "--because", "loses data")
        self.no("p5-t1001-smiths is done", "owner", "list", "p5-t1001-smiths", "punch")
        a, = self.punch(1)
        self.cmd("planner", "drop", a, "--why", "nobody needs it")
        self.no("no longer worked", "planner", "list", a, "must", "--for", R1)

    def test_set_takes_nothing_off_them(self):
        a, = self.punch(1)
        for t in ("p5-t1001-smiths", a):
            self.no("stays in phase 5", "planner", "set", t, 'goal="[[p6-shop2]]"')
        self.no("stays in phase 5", "planner", "set", "p5-shop1", "phase=6")
        self.cmd("planner", "set", "p6-t1009-smiths", 'goal="[[p5-shop1]]"')
        self.assertEqual(self.st().kind("p6-t1009-smiths"), "punch", "one that comes in is on the punch list")
        self.cmd("owner", "set", a, 'goal="[[p6-shop2]]"')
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


    def test_and_a_task_that_left_owes_nothing(self):
        a, b = self.punch(2)
        oid = self.reported(self.work(b, "smiths"))
        self.cmd("planner", "merge", a, "--into", b, "--why", "one cause")
        self.rule(oid)
        self.board.derive(self.vault, NOW)
        self.cmd("planner", "drop", b, "--why", "nobody needs the rest")
        self.board.derive(self.vault, NOW)
        self.assertEqual((self.t(b)["front"]["state"], self.st().punch("5")), ("done", []))

    def test_a_must_finish_task_that_is_done_waits_on_nothing_more(self):
        a, = self.punch(1)
        first = self.work(a, "smiths")
        self.work(a, "smiths")
        mine = self.work("p5-t1001-smiths", "masons", after=[first])
        self.assertEqual(self.st().kind(a), "must")
        self.rule(self.reported(first))
        self.board.settle(self.vault, NOW)
        self.rule(self.reported(mine))
        self.confirmed("p5-t1002-smiths")
        self.board.derive(self.vault, NOW)
        self.assertEqual((self.st().kind(a), self.st().met("5")), ("punch", True))

    def test_an_order_its_agent_calls_stuck_is_no_question_about_the_requirement(self):
        self.write_config(P.CONFIG + "replacements_before_question = 0\n")
        self.follow()
        oid = self.work("p5-t1001-smiths", "masons")
        self.board.pick(self.vault, oid, "masons", NOW)
        self.cmd("masons", "stuck", oid, "--where", "store/till.py:9", "--why", "the disk is full")
        self.assertEqual(self.o(oid)["status"], "stuck")
        self.assertEqual(self.follow(), [])
        self.assertEqual(self.rec().questions, {})

    def test_a_goal_with_nothing_but_a_punch_list_is_met_by_its_requirements(self):
        self.board.add_goal(self.vault, "p5-shop4", "The shop's sign", "planner", NOW, phase="5")
        self.board.add_requirement(self.vault, "p5-shop4", "The sign is lit", "planner", NOW)
        self.task("p5-t1040-smiths", "gamma", goal="p5-shop4")
        state = lambda: self.rec().goals["p5-shop4"]["front"]["state"]       # noqa: E731
        self.board.derive(self.vault, NOW)
        self.assertEqual(state(), "working")
        self.cmd("planner", "list", "p5-t1002-smiths", "must", "--for", R2 + ",p5-shop4-r1")
        self.board.derive(self.vault, NOW)
        self.assertEqual(state(), "working", "what proves it is not done")
        self.confirmed("p5-t1002-smiths")
        self.board.derive(self.vault, NOW)
        self.assertEqual(state(), "ready for review")


    def test_a_phase_whose_requirements_the_code_meets_can_be_checked_and_closed(self):
        self.board.add_phase(self.vault, "4", "owner", NOW)
        self.board.add_goal(self.vault, "p4-shop0", "The shop as it is", "planner", NOW, phase="4")
        self.board.add_requirement(self.vault, "p4-shop0", "A price is shown", "planner", NOW)
        self.cmd("planner", "met", "p4-shop0-r1", "--where", "store/price.py:3")
        self.task("p4-t1060-smiths", "alpha", goal="p4-shop0")
        self.cmd("planner", "list", "p4-t1060-smiths", "punch")
        self.sign("open", "4")
        self.assertTrue(self.st().met("4"))
        self.assertIn("phase check", " ".join(self.follow()))

    def test_a_gap_that_holds_the_goal_keeps_its_requirement_off_the_planner_s_list(self):
        self.cmd("owner", "list", "p5-t1002-smiths", "punch")
        self.assertEqual(self.jobs("list"), ["uncovered@5"])
        self.cmd("planner", "gap", "add", "5", "task", "it cannot be tested as written", "--holds", "p5-shop1")
        self.assertEqual(self.jobs("list"), [])
        self.cmd("owner", "gap", "close", "gap1", "--by", "p5-shop1")
        self.assertEqual(self.jobs("list"), ["uncovered@5"])

    def test_no_order_is_written_after_one_that_ended_for_good(self):
        a, = self.punch(1)
        oid = self.denied_out(self.work(a, "smiths"))
        with self.assertRaises(self.board.Refused) as e:
            self.work("p5-t1001-smiths", "masons", after=[oid])
        self.assertIn("ended with no replacement (denied 2 times", str(e.exception))


class Approving(P.Phases):
    opened = False

    def setUp(self):
        super().setUp()
        with self.board.locked(self.vault):       # a phase open since before the lists
            rec = self.rec()
            for t in ("p5-t1001-smiths", "p5-t1002-smiths"):
                rec.tasks[t].pop("list")
                self.board._save(self.vault, rec, "tasks", rec.tasks[t], "test", NOW, "set", {})
        self.sign("open")
        self.task("p5-t1003-smiths", "gamma")

    def test_every_task_is_put_on_one_by_somebody(self):
        self.cmd("owner", "lists", "5", "propose")
        self.cmd("planner", "list", "p5-t1003-smiths", "punch")
        self.assertEqual(self.jobs("list"), ["lists@5"], "two are on neither")
        self.no("(p5-t1001-smiths, p5-t1002-smiths)", "owner", "lists", "5", "approve")
        self.cmd("planner", "list", "p5-t1001-smiths", "must", "--for", R1 + "," + R2)
        self.cmd("planner", "set", "p5-t1001-smiths", 'waits_for=["[[p5-t1002-smiths]]"]')
        self.assertEqual(self.jobs("list"), [], "what a must-finish task waits on needs no word")
        self.cmd("owner", "lists", "5", "approve")
        self.assertEqual(self.st().kind("p5-t1002-smiths"), "must")

    def test_beside_a_phase_that_has_them(self):
        self.cmd("planner", "list", "p6-t1009-smiths", "must", "--for", "p6-shop2-r1")
        self.sign("open", "6")
        self.cmd("owner", "lists", "5", "propose")
        self.assertEqual(self.jobs("list"), ["lists@5"])


class Merging(P.Phases):
    def setUp(self):
        super().setUp()
        self.a, self.b = self.punch(2)

    def merge(self):
        return self.cmd("planner", "merge", self.a, "--into", self.b, "--why", "one cause")

    def test_what_it_waited_for_is_waited_for_still(self):
        self.cmd("planner", "set", self.a, 'waits_for=["[[p5-t1001-smiths]]"]')
        self.merge()
        self.assertEqual(self.t(self.b)["front"]["waits_for"], ["[[p5-t1001-smiths]]"])
        self.assertNotIn("orders@" + self.b, self.jobs("orders"))

    def test_a_loop_is_refused(self):
        c = self.task("p5-t1025-smiths", "gamma")
        self.cmd("planner", "set", self.a, 'waits_for=["[[%s]]"]' % c)
        self.cmd("planner", "set", c, 'waits_for=["[[%s]]"]' % self.b)
        self.no("merge them the other way round", "planner", "merge", self.a, "--into", self.b, "--why", "one cause")

    def test_what_was_built_already_is_not_built_again(self):
        self.board.add_requirement(self.vault, self.a, "And another piece", "planner", NOW)
        for r, done in ((1, True), (2, False)):
            oid = self.board.add_order(self.vault, self.a, "smiths", NOW, who="planner", covers=[P.rq(self.a, r)],
                                       extra={"kind": "code"})
            self.board.settle(self.vault, NOW)
            if done:
                self.rule(self.reported(oid))
        self.merge()
        self.assertEqual(self.board.owed(self.rec(), self.b), [P.rq(self.b, 3)])

    def test_a_task_that_answers_for_a_moved_one_is_dropped_only_with_the_vault(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            self.board.requirements(rec.tasks[self.a])[0]["lines"] = ["  spec:: ^bills-1"]
            self.board._save(self.vault, rec, "tasks", rec.tasks[self.a], "test", NOW, "set", {})
        self.cmd("planner", "list", "p6-t1009-smiths", "punch")
        self.cmd("planner", "move", self.a, "--to", "p6-t1009-smiths", "--why", "it covers it")
        self.cmd("owner", "add", "requirement", "p6-shop2", "x")
        self.cmd("planner", "met", "p6-shop2-r1", "--where", "a.py:1")
        self.sign("open", "6")
        self.assertIn("the vault is asked", self.cmd("planner", "drop", "p6-t1009-smiths", "--why", "nobody needs it"))


class ExtraPlaces(P.Phases):
    def test_a_punch_list_order_in_hand_takes_no_goal_order_s_place(self):
        a, b = self.punch(1) + [self.task("p5-t1030-smiths", "delta")]
        for t in (a, b):
            self.board.pick(self.vault, self.work(t, "smiths"), "smiths", NOW)
        self.board.pick(self.vault, self.work("p5-t1001-smiths", "masons"), "masons", NOW)
        self.work("p5-t1002-smiths", "masons")
        self.assertEqual(self.closing.demand(self.config(), self.rec()), 2)


class SetAside(P.Phases):
    def met(self):
        """A punch-list task whose requirement the planner says the code meets, denied by the inspector past the setting."""
        a, = self.punch(1)
        self.cmd("planner", "met", P.rq(a, 1), "--where", "store/till.py:4")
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
        self.add_task("owner", "p5-t1030-keeper", "add", "task", "p5-shop1", "the page on bills", "--component", "vault")
        with self.board.locked(self.vault):
            rec = self.rec()
            t = rec.tasks["p5-t1030-keeper"]
            t["front"].update(type="chore", tags=["chore"], state="open")
            self.board._save(self.vault, rec, "tasks", t, "test", NOW, "set", {})
        self.board.derive(self.vault, NOW)
        keeper = next(s for s, a in self.config().agents.items() if a["type"] == "vault")
        chores = lambda: [w for _, w in theloop.vault_orders(self.config(), self.rec(), NOW, NOW) if "p5-t1030-keeper" in w]   # noqa: E731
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


class TheClose(K.Closing):
    def test_its_last_figures_are_kept(self):
        """No pass of the kit comes by a closed phase: what moved since the last one, and the span its list held it, end there."""
        self.checked()
        self.cmd("planner", "carry", "5", "--to", "p6-shop2")
        with self.board.locked(self.vault):
            rec = self.rec()
            p = rec.phases["p5"]
            p["held"] = [{"from": NOW, "to": None, "count": 11}]
            self.board._save(self.vault, rec, "phases", p, "test", NOW, "set", {})
        self.cmd("planner", "drop", self.b, "--why", "nobody needs it")
        self.closes()
        p = self.p()
        self.assertEqual(p["held"], [{"from": NOW, "to": NOW, "count": 11}])
        day = p["days"][max(p["days"])]
        self.assertEqual((day["dropped"], day["carried"], day["open"]), ([self.b], [self.a], 0))

    def test_what_it_carries_sets_no_lists_for_a_phase_nobody_listed(self):
        self.checked()
        self.cmd("planner", "carry", "5", "--to", "p6-shop2")
        self.closes()
        self.assertIn("open, signed by owner", self.sign("open", "6"))
        self.assertNotIn("6", self.st().on)
        self.assertNotIn("no must-finish", self.cmd("owner", "unplanned"))


class Carried(K.Closing):
    def setUp(self):
        super().setUp()
        self.board.add_phase(self.vault, "7", "owner", NOW)
        self.board.add_goal(self.vault, "p7-shop3", "The shop, part 7", "planner", NOW, phase="7")
        self.board.add_requirement(self.vault, "p7-shop3", "A clock comes back", "planner", NOW)
        self.checked()
        self.cmd("planner", "carry", "5", "--to", "p7-shop3")
        self.closes()

    def test_one_carried_in_is_no_plan_for_the_goal(self):
        self.assertIn("phase@7", self.jobs("phase"))
        import unplanned
        self.assertIn("it has no tasks", unplanned.why_not(self.rec(), "p7-shop3"))

    def test_what_a_ruling_on_it_finds_is_the_receiving_goal_s(self):
        import inspections
        fault = {"what": "the sum is short", "requirement": None, "question": "not built", "where": "a.py:1"}
        item = inspections._task_for(self.rec(), {"id": "x", "task": self.a}, fault, [])
        self.assertEqual(item["front"]["goal"], "[[p7-shop3]]")

    def test_the_install_reads_it_where_it_is_worked(self):
        import plannerinstall
        self.assertEqual(plannerinstall.phase_of(self.rec(), self.a), "7")
        self.assertNotIn(self.a, plannerinstall.tasks_to_gap(self.rec()))


class TheVaultsCheck(P.Phases):
    def failing(self):
        import fleetcheck
        return [f["found"] for f in fleetcheck.check_vault(self.config(), None) if f["rule"] == "board.accomplished"
                and "p5-shop1" in f["path"]]

    def test_a_goal_signed_off_with_its_punch_list_open(self):
        a, = self.punch(1)
        self.goals_met()
        self.board.derive(self.vault, NOW)
        self.cmd("owner", "set", "p5-shop1", "state=accomplished")
        self.assertEqual(self.failing(), [])

    def test_a_must_finish_task_of_it_not_done_still_fails(self):
        self.goals_met()
        self.board.derive(self.vault, NOW)
        self.cmd("owner", "set", "p5-shop1", "state=accomplished")
        self.task("p5-t1003-smiths", "gamma", needed=R1)
        self.assertIn("p5-t1003-smiths", self.failing()[0])


if __name__ == "__main__":
    unittest.main()
