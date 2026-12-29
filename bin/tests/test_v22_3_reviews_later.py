#!/usr/bin/env python3
"""v22.3: what its fourth review and those after it found, a test each. Each failed on the code before its fix.

    python3 -m unittest discover -s bin/tests -p 'test_v22_3_reviews_later.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import phases as P  # noqa: E402
import test_v22_3_closing as K  # noqa: E402
import test_v22_3_phase_check as C  # noqa: E402

NOW, MIN, R1, R2 = P.NOW, P.MIN, P.R1, P.R2


class Leaving(P.Phases):
    def setUp(self):
        super().setUp()
        self.a, self.b, self.c = self.punch(3)

    def spec(self, tid):
        with self.board.locked(self.vault):
            rec = self.rec()
            self.board.requirements(rec.tasks[tid])[0]["lines"] = ["  spec:: ^bills-%s" % tid]
            self.board._save(self.vault, rec, "tasks", rec.tasks[tid], "test", NOW, "set", {})

    def later(self, times=0):
        """p6-t1009-smiths on phase 6's punch list, the phase open; self.a carried this many times."""
        self.cmd("planner", "list", "p6-t1009-smiths", "punch")
        self.cmd("planner", "met", "p6-shop2-r1", "--where", "a.py:1")
        if times:
            with self.board.locked(self.vault):
                rec = self.rec()
                rec.tasks[self.a]["carried"] = [{"from": "x", "to": "y"}] * times
                self.board._save(self.vault, rec, "tasks", rec.tasks[self.a], "test", NOW, "set", {})

    def test_an_order_waiting_through_a_replacement_ends_with_it(self):
        first = self.work(self.a, "smiths")
        after = self.work(self.b, "smiths", after=[first])
        new = self.work(self.a, "smiths")
        self.cmd("planner", "withdraw", first, "--replaced-by", new)
        self.denied_out(new)
        self.assertEqual(self.o(after)["status"], "withdrawn")

    def test_a_requirement_moved_then_merged_is_dropped_only_with_the_vault(self):
        self.spec(self.a)
        self.later()
        self.sign("open", "6")
        self.cmd("planner", "move", self.a, "--to", "p6-t1009-smiths", "--why", "it covers it")
        self.task("p6-t1099-smiths", "alpha", goal="p6-shop2")
        self.cmd("planner", "merge", "p6-t1009-smiths", "--into", "p6-t1099-smiths", "--why", "one cause")
        self.assertIn("the vault is asked", self.cmd("planner", "drop", "p6-t1099-smiths", "--why", "nobody needs it"))

    def test_the_vault_agrees_to_what_it_was_asked(self):
        self.spec(self.a)
        self.spec(self.b)
        self.cmd("planner", "drop", self.a, "--why", "nobody needs it")
        self.no("not until it has answered", "planner", "merge", self.b, "--into", self.a, "--why", "one cause")
        self.cmd("planner", "add", "requirement", self.a, "And a third thing.")
        with self.board.locked(self.vault):
            rec = self.rec()
            self.board.requirements(rec.tasks[self.a])[-1]["lines"] = ["  spec:: ^bills-9"]
            self.board._save(self.vault, rec, "tasks", rec.tasks[self.a], "test", NOW, "set", {})
        self.no("too since it was asked", "keeper", "agree", self.a)

    def test_what_was_carried_twice_is_not_put_off_by_a_move(self):
        self.later(times=2)
        self.no("carried 2 times already", "planner", "move", self.a, "--to", "p6-t1009-smiths", "--why", "it covers it")

    def test_one_carried_twice_and_set_aside_is_somebody_s_job(self):
        self.later(times=2)
        self.denied_out(self.work(self.a, "smiths"))
        self.assertEqual(self.jobs("list"), [])
        self.goals_met()
        self.assertEqual(self.jobs("list"), ["twice@5"])
        self.assertIn(self.a + " was carried twice", self.cmd("planner", "jobs", "planner"))
        self.board.add_requirement(self.vault, self.a, "It is green", "planner", NOW, spec="bill-r3")
        self.cmd("planner", "drop", self.a, "--why", "nobody needs it")
        self.assertEqual(self.jobs("list"), [], "nor while the vault is asked")
        self.cmd("keeper", "agree", self.a)
        self.assertEqual(self.jobs("list"), [])

    def test_a_must_finish_fault_that_is_none_is_put_to_the_owner(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks[self.a]["from_order"] = "x"
            self.board._save(self.vault, rec, "tasks", rec.tasks[self.a], "test", NOW, "set", {})
        self.cmd("planner", "list", self.a, "must", "--because", "loses data")
        why = self.no("only the owner takes it off", "planner", "set", self.a, "state=done", "why=no fault")
        self.assertNotIn("board drop", why)
        self.cmd("planner", "gap", "add", "5", "task", "it is no fault", "--holds", self.a)
        self.assertNotIn("orders@" + self.a, self.jobs())

    def test_one_that_leaves_never_turns_must_finish(self):
        self.board.add_requirement(self.vault, self.a, "And another piece", "planner", NOW)
        first, _ = [self.board.add_order(self.vault, self.a, "smiths", NOW, who="planner", covers=[P.rq(self.a, r)],
                                         extra={"kind": "code"}) for r in (1, 2)]
        self.board.settle(self.vault, NOW)
        self.rule(self.reported(first))
        self.work("p5-t1001-smiths", "masons", after=[first])
        self.cmd("planner", "drop", self.a, "--why", "nobody needs the rest")
        self.assertEqual(self.st().kind(self.a), "punch")

    def test_a_task_of_the_vault_s_that_gets_no_order_is_its_own_to_close(self):
        self.add_task("planner", "p5-t1050-keeper", "add", "task", "p5-shop1", "the page on bills", "--component", "vault", "--for", R1)
        self.no("must finish: a confirmed order", "planner", "set", "p5-t1050-keeper", "state=done")
        self.no("only the owner sets its `component`", "planner", "set", self.a, "component=vault")
        self.cmd("keeper", "set", "p5-t1050-keeper", "state=done")
        self.assertTrue(self.st().done("p5-t1050-keeper"))

    def test_a_chore_of_the_vault_s_gets_an_order_for_what_a_merge_gave_it(self):
        import theloop
        for t in ("p5-t1060-keeper", "p5-t1061-keeper"):
            self.add_task("owner", t, "add", "task", "p5-shop1", "a page", "--component", "vault", "--chore")
            self.cmd("owner", "add", "requirement", t, "It is written.")
            self.cmd("owner", "set", t, "state=open")
        orders = lambda: [w.split()[2].rstrip(":") for _, w in theloop.vault_orders(self.config(), self.rec(), NOW, NOW) if "chore" in w]  # noqa: E731,E501
        self.board.derive(self.vault, NOW)
        first = [o for o in orders() if self.o(o)["task"] == "p5-t1060-keeper"][0]
        self.board.settle(self.vault, NOW)
        self.cmd("planner", "merge", "p5-t1061-keeper", "--into", "p5-t1060-keeper", "--why", "one cause")
        self.assertEqual(orders(), [], "its own order first")
        self.rule(self.reported(first))
        self.board.derive(self.vault, NOW)
        new, = orders()
        self.assertEqual(self.o(new)["covers"], self.t("p5-t1060-keeper")["gained"])

    def test_a_fault_that_is_none_is_dropped_where_the_owner_reads_it(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks[self.a]["from_order"] = "x"
            self.board._save(self.vault, rec, "tasks", rec.tasks[self.a], "test", NOW, "set", {})
        self.no("factory board drop " + self.a, "planner", "set", self.a, "state=done", "why=no fault")


class Lists(P.Phases):
    def test_an_order_that_is_done_pulls_nothing_in(self):
        a, = self.punch(1)
        self.board.add_requirement(self.vault, a, "And another piece", "planner", NOW)
        done = self.board.add_order(self.vault, a, "smiths", NOW, who="planner", covers=[P.rq(a, 1)], extra={"kind": "code"})
        self.board.settle(self.vault, NOW)
        self.rule(self.reported(done))
        rest = self.board.add_order(self.vault, a, "smiths", NOW, who="planner", covers=[P.rq(a, 2)], extra={"kind": "code"})
        self.board.settle(self.vault, NOW)
        self.work("p5-t1001-smiths", "masons", after=[done])
        self.assertEqual(self.st().kind(a), "punch")
        self.work("p5-t1002-smiths", "masons", after=[rest])
        self.assertEqual(self.st().kind(a), "must")
        self.rule(self.reported(rest))
        self.assertEqual((self.st().done(a), self.st().kind(a)), (True, "must"), "so what is proven never leaves the count")

    def test_what_was_begun_goes_on_past_the_line(self):
        a, b = self.punch(2)
        begun = self.work(a, "smiths")
        self.board.pick(self.vault, begun, "smiths", NOW)
        self.board.change(self.vault, begun, {"status": "open"}, "test", NOW)
        new = self.work(b, "smiths")
        self.work(self.task("p5-t1030-smiths", "beta"), "masons", after=[new])        # so the new one scores higher
        import score
        self.assertEqual(score.higher(self.config(), self.rec(), "smiths", begun, NOW), new)
        line = self.closing.over_line
        self.addCleanup(setattr, self.closing, "over_line", line)
        self.closing.over_line = lambda config, rec, now=None: True
        self.assertIsNone(score.higher(self.config(), self.rec(), "smiths", begun, NOW))
        self.assertIsNone(self.places.refusal(self.config(), self.rec(), "smiths", begun, 3, NOW))

    def test_a_check_order_the_kit_writes_keeps_its_list(self):
        a, = self.punch(1)
        self.cmd("planner", "met", P.rq(a, 1), "--where", "store/till.py:4")
        self.cmd("owner", "set", a, "state=open")
        (oid, _), = self.floor.met_pass(self.config(), NOW)
        self.assertEqual(self.o(oid)["list"], "punch")


class BeforeTheLists(P.Phases):
    opened = False

    def test_an_order_picked_before_them_is_never_given_one(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            for t in ("p5-t1001-smiths", "p5-t1002-smiths"):
                rec.tasks[t].pop("list")
                self.board._save(self.vault, rec, "tasks", rec.tasks[t], "test", NOW, "set", {})
        self.sign("open")
        oid = self.work("p5-t1001-smiths", "masons")
        self.board.pick(self.vault, oid, "masons", NOW)
        for t, r in (("p5-t1001-smiths", R1), ("p5-t1002-smiths", R2)):
            self.cmd("planner", "list", t, "must", "--for", r)
        self.cmd("owner", "lists", "5", "approve")
        self.board.change(self.vault, oid, {"status": "open"}, "test", NOW)
        self.board.pick(self.vault, oid, "masons", NOW)
        self.assertNotIn("list", self.o(oid))


class TheCheck(C.Checking):
    def test_a_fault_in_an_earlier_phase_s_part_is_filed_there(self):
        self.task("p6-t1070-smiths", "delta", goal="p6-shop2")
        oid = self.under_way()
        self.item(oid, "security:keys", findings=[self.fault(repository="delta")])
        self.assertEqual(self.rec().find("t1306")[1]["front"]["component"], "delta")
        self.cmd("inspector", "brief", oid, "--item", "security:reach")
        self.wrong("names the repository it is in", oid, "security:reach", findings=[self.fault(repository="nowhere")])

    def test_a_key_in_an_address_is_a_secret_and_a_path_is_none(self):
        key = "Ab1" + "cD2eF3gH4" * 4
        for text in ("it posts to https://host/hook/%s/run" % key, "https://host/%s.json" % key, "the key %s." % key, "x/%s/y" % key,
                     "store/conf.py:4:" + key, "conf/live.env:3:%s," % key, "host.example/hook/%s/run.json" % key,
                     "conf holds redis://:s3cretpw9@localhost:6379/0", "PASSWORD=ab.cdefgh",
                     "the value is " + "aB3/" * 10, "the value is " + "aB3/" * 7 + "aa=="):
            self.assertTrue(self.closing.reads_as_secret(text), text)
        for text in ("web/%s/index.ts:9" % key, "see web/%s.ts, line 4" % key, "tests/%s.py::Till:4" % key):
            self.assertFalse(self.closing.reads_as_secret(text), text)


    def test_a_fault_in_the_vault_is_filed_there_with_no_chore_before_it(self):
        oid = self.under_way()
        self.item(oid, "security:secrets", findings=[self.fault("blocks", repository="vault", because="security hole")])
        self.no("must finish: a confirmed order ends it", "planner", "set", "p5-t1306-keeper", "state=done")
        self.no("must finish: a confirmed order ends it", "keeper", "set", "p5-t1306-keeper", "state=done")

    def test_the_line_to_an_inspector_that_stopped_names_the_check_s_own_ending(self):
        """Told `done` or `stuck`, as for a trade's order, it would file the check stuck, and its answers be refused."""
        import theloop
        oid, sent = self.under_way(), []
        send = lambda stem, line: sent.append(line) or "sent"                                # noqa: E731
        lanes = {"inspector": {"state": "idle", "session": "s1", "session_t0": NOW}}
        state = {}
        for at in (NOW, NOW + 60 * MIN):
            theloop.stopped_agents(self.config(), self.rec(), state, lanes, lambda stem: stem == "inspector", lambda: False,
                                   send, (), 5 * MIN, at, set())
        self.assertEqual(len(sent), 1)
        self.assertIn("factory board check end " + oid, sent[0])
        self.assertNotIn("stuck", sent[0])


    def test_it_waits_for_work_that_is_held_or_back_on_its_list_and_lets_it_finish(self):
        oid = self.work(self.a, "smiths")
        self.board.pick(self.vault, oid, "smiths", NOW)
        self.cmd("smiths", "ask", oid, "--to", "keeper", "--where", "store/till.py:9", "--default", "the first",
                 "--question", "Which of the two?")
        self.goals_met()
        self.follow()
        self.follow()
        self.assertEqual(self.p()["check"]["state"], "settling")
        self.cmd("keeper", "answer", "q1", "The first.")
        self.board.settle(self.vault, NOW)
        self.assertEqual(self.o(oid)["status"], "open")
        self.assertIsNone(self.closing.waits(self.config(), self.rec(), self.o(oid), NOW))
        self.assertIn(oid, [o["id"] for o in self.places.pickable(self.rec(), "smiths")])
        self.follow()
        self.assertEqual(self.p()["check"]["state"], "settling")
        self.rule(self.reported(oid))
        self.follow()
        self.assertEqual(self.p()["check"]["state"], "open")

    def test_points_start_it_again_only_when_it_may(self):
        oid = self.under_way()
        self.item(oid, "goal:p5-shop1")
        self.meter(20)
        self.follow(NOW + MIN)
        self.cmd("inspector", "check", "end", oid, now=NOW + MIN)
        w = self.work(self.a, "smiths", at=NOW + MIN)
        self.board.pick(self.vault, w, "smiths", NOW + MIN)
        self.cmd("owner", "points", "5", "5", now=NOW + MIN)
        self.assertEqual(self.p()["check"]["state"], "waits")
        self.assertIn("goes on once", self.cmd("owner", "lists", "5", now=NOW + MIN))
        self.follow(NOW + MIN)
        self.assertEqual(self.p()["check"]["state"], "settling")
        self.meter(88, NOW + 2 * MIN)
        self.follow(NOW + 2 * MIN)
        self.assertEqual(self.p()["check"]["state"], "waits", "no room in the week")
        self.assertIn("after the reset", self.closing.check_waits(self.config(), self.rec(), self.p(), NOW + 2 * MIN))
        self.meter(20, NOW + 3 * MIN)
        self.rule(self.reported(w, NOW + 3 * MIN), at=NOW + 3 * MIN)
        self.follow(NOW + 3 * MIN)
        c = self.p()["check"]
        self.assertEqual((c["state"], self.o(c["order"])["status"]), ("open", "open"))
        self.assertNotEqual(c["order"], oid)
        self.assertTrue(c["items"]["goal:p5-shop1"]["answer"], "what is recorded stays")

    def test_the_owner_reads_what_was_only_read(self):
        oid = self.under_way()
        self.item(oid, "goal:p5-shop1", how="read")
        self.ended(oid)
        self.cmd("planner", "carry", "5", "--to", "p6-shop2")
        said = self.cmd("owner", "sign", "5", "close")
        self.assertIn("only read, nothing was run: goal:p5-shop1", said)
        self.assertNotIn("only by its tests", said)

    def test_one_report_beside_it_is_told(self):
        import theloop
        self.under_way()
        lanes, sent = {"inspector": {"state": "idle", "session": "s1", "session_t0": NOW}}, []

        def tell():
            theloop.several_tells(self.config(), self.rec(), {}, lanes, lambda stem: stem == "inspector", lambda: False,
                                  lambda: False, lambda stem, line: sent.append(line) or "sent", (), set(), NOW + MIN, {})
        tell()
        self.assertEqual(sent, [])
        one = self.reported(self.work(self.task("p5-t1070-smiths", "delta", needed=R1), "masons"))
        tell()
        self.assertEqual(len(sent), 1)
        self.assertIn(one, sent[0])


class ToldRight(P.Phases):
    def test_the_owner_s_letter_counts_from_when_the_list_held_the_phase(self):
        self.punch(11)
        self.follow()
        self.goals_met()
        self.follow(NOW + MIN)
        p = self.p()
        day = self.closing.today(self.config(), NOW + MIN)
        self.assertEqual(self.closing.moved_since(p, day, p["held"][-1]["before"]).get("added") or [], [])
        self.task("p5-t1060-smiths", "gamma")
        self.follow(NOW + 2 * MIN)
        p = self.p()
        self.assertEqual(self.closing.moved_since(p, day, p["held"][-1]["before"])["added"], ["p5-t1060-smiths"])


class TheClose(K.Closing):
    def test_health_asks_nobody_to_open_a_goal_that_is_finished(self):
        self.board.derive(self.vault, NOW)
        for t in (self.a, self.b):
            self.cmd("owner", "set", t, "state=open")
        self.checked()
        self.cmd("planner", "carry", "5", "--to", "p6-shop2")
        self.closes()
        found, real = [], self.floor.find
        self.addCleanup(setattr, self.floor, "find", real)
        self.floor.find = lambda config, about, what, *a, **kw: found.append(what)
        self.floor.planner_jobs(self.config(), now=NOW)
        self.assertEqual([w for w in found if "shop-" in w], [], "phase 6 is not open yet")
        self.sign("open", "6")
        self.floor.planner_jobs(self.config(), now=NOW)
        self.assertEqual([w for w in found if "p5-shop1" in w], [])

    def test_a_goal_whose_work_was_all_carried_on_is_ready_for_review(self):
        self.board.add_goal(self.vault, "p5-shop8", "The shop, tidied", "planner", NOW, phase="5")
        self.task("p5-t1080-smiths", "gamma", goal="p5-shop8")
        oid = self.under_way()
        self.item(oid, "goal:p5-shop8", rows=[])
        self.ended(oid)
        self.follow()
        self.cmd("planner", "carry", "5", "--to", "p6-shop2")
        self.closes()
        self.board.derive(self.vault, NOW)
        self.assertEqual(self.rec().goals["p5-shop8"]["front"]["state"], "ready for review")


if __name__ == "__main__":
    unittest.main()
