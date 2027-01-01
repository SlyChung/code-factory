#!/usr/bin/env python3
"""v22.3 (K6): the phase check. Once every must-finish task is confirmed and the punch list is within its limit, the kit
writes the inspector one check of the phase: its goals, its security, the joins, an item each, each a subagent's. While it
runs no punch-list order of the phase is picked. Its findings block the phase, go on the punch list, or are dropped. It
has a budget of the week's points, and does not start in a week with too little left.

    python3 -m unittest discover -s bin/tests -p 'test_v22_3_phase_check.py'
"""
import json
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import phases as P  # noqa: E402

NOW, MIN, HOUR, R1, R2 = P.NOW, P.MIN, P.HOUR, P.R1, P.R2
SECURITY = ["security:%s" % s for s in ("keys", "libraries", "reach", "secrets", "sign-in")]


class Checking(P.Phases):
    def setUp(self):
        super().setUp()
        self.a, self.b = self.punch(2)
        self.meter(5)

    def ready(self, now=NOW):
        """The goals met and the check written. -> its order."""
        self.goals_met()
        self.follow(now)
        self.follow(now)
        return self.p()["check"]["order"]

    def under_way(self):
        oid = self.ready()
        self.cmd("inspector", "pick", oid)
        self.cmd("inspector", "check", "plan", oid, "--join", "the till -> the books: a bill")
        return oid

    def answer(self, item, how="system tests", findings=(), rows=None, **more):
        doc = dict({"item": item, "how": how, "said": "ran what there is, and looked"}, **more)
        if item.startswith("goal:") and rows is None:
            broken = {f.get("breaks") for f in findings}
            rows = [{"requirement": r, "holds": r not in broken} for r in (R1, R2)]
        if rows:
            doc["rows"] = rows
        if findings:
            doc["findings"] = list(findings)
        path = os.path.join(self.root, "answer.json")
        with open(path, "w") as h:
            json.dump(doc, h)
        return path

    def item(self, oid, item, now=NOW, **kw):
        self.cmd("inspector", "brief", oid, "--item", item, now=now)
        return self.cmd("inspector", "check", "record", oid, item, "--answer", self.answer(item, **kw), now=now)

    def wrong(self, words, oid, item, **kw):
        self.no(words, "inspector", "check", "record", oid, item, "--answer", self.answer(item, **kw))

    def fault(self, weight="punch", **more):
        return dict({"weight": weight, "repository": "alpha", "where": "store/till.py:9", "what": "the till shows an old price"}, **more)

    def ended(self, oid):
        for item in ["goal:p5-shop1"] + SECURITY + ["join:1"]:
            if not self.p()["check"]["items"][item].get("answer"):
                self.item(oid, item)
        return self.cmd("inspector", "check", "end", oid)


class WhenItIsWritten(Checking):
    def test_once_and_only_when_the_goals_are_met_and_the_list_within_its_limit(self):
        self.write_config(P.CONFIG + "punch_limit = 1\n")
        self.follow()
        self.assertNotIn("check", self.p(), "the goals are not met")
        self.goals_met()
        self.follow()
        self.assertNotIn("check", self.p(), "the list is over its limit")
        self.write_config(P.CONFIG)
        said = self.follow()
        oid = self.p()["check"]["order"]
        self.assertEqual(said[-1:], ["phase 5: phase check %s written" % oid])
        o = self.o(oid)
        self.assertEqual((o["kind"], o["agent"], o["status"], o["of_phase"]), ("phase", "inspector", "open", "5"))
        self.assertEqual(sorted(self.p()["check"]["items"]), ["goal:p5-shop1"] + SECURITY)
        for n in range(3):
            self.follow(NOW + n * HOUR)
        self.assertEqual([x for x in self.rec().orders.values() if x.get("kind") == "phase"], [self.o(oid)])
        self.assertIn("check of phase 5", self.cmd("inspector", "jobs", "inspector"))

    def test_it_waits_for_the_orders_under_way_and_no_punch_list_order_is_picked_meanwhile(self):
        import theloop
        held, other = self.work(self.a, "smiths"), self.work(self.b, "builders")
        self.board.pick(self.vault, held, "smiths", NOW)
        self.goals_met()
        self.assertEqual(self.follow(), ["phase 5: the phase check waits for the orders under way"])
        self.give(3)
        self.assertEqual(self.offered(), {})
        self.assertIn("is being checked", theloop.pick_refused(self.config(), "builders", other, NOW))
        self.assertEqual(self.follow(), [])
        self.rule(self.reported(held))
        self.assertIn("written", " ".join(self.follow()))
        oid = self.p()["check"]["order"]
        self.assertIn("is being checked", theloop.pick_refused(self.config(), "builders", other, NOW))
        self.assertEqual(theloop.work_on_list(self.config(), self.rec(), "builders", NOW), [])
        self.cmd("inspector", "pick", oid)
        self.cmd("inspector", "check", "plan", oid, "--no-joins", "one part alone")
        self.ended_without_joins(oid)
        self.assertEqual(self.offered(), {"builders": [other]})

    def ended_without_joins(self, oid):
        for item in ["goal:p5-shop1"] + SECURITY:
            self.item(oid, item)
        self.cmd("inspector", "check", "end", oid)

    def test_a_task_added_before_it_is_written_calls_it_off(self):
        held = self.work(self.a, "smiths")
        self.board.pick(self.vault, held, "smiths", NOW)
        self.goals_met()
        self.follow()
        self.assertEqual(self.p()["check"]["state"], "settling")
        self.task("p5-t1060-smiths", "gamma", needed=R1)
        self.assertEqual(self.follow(), ["phase 5: the phase check waits again"])
        self.assertNotIn("check", self.p())

    def test_it_does_not_start_when_the_week_has_too_little_left(self):
        self.goals_met()
        self.meter(78)
        self.assertEqual(self.follow(), [])
        self.assertIn("the phase check waits: it may take 10 points and 78 of the week's 87 are used: it starts after the reset",
                      self.cmd("owner", "lists", "5"))
        self.meter(77)
        self.follow()
        self.follow()
        self.assertEqual(self.p()["check"]["state"], "open")


class TheOrder(Checking):
    def test_the_inspector_plans_first_then_goals_and_security_then_the_joins(self):
        oid = self.ready()
        self.no("pick it first", "inspector", "check", "plan", oid, "--join", "a -> b: c")
        self.cmd("inspector", "pick", oid)
        self.assertIn("first: name the joins", self.cmd("inspector", "brief", oid))
        self.no("not planned yet", "inspector", "brief", oid, "--item", "goal:p5-shop1")
        self.no("name each join", "inspector", "check", "plan", oid)
        said = self.cmd("inspector", "check", "plan", oid, "--join", "the till -> the books: a bill", "--join", "the books -> the post: an address")
        self.assertIn("goal:p5-shop1; security:keys", said)
        self.assertNotIn("join:1", said)
        self.no("planned already", "inspector", "check", "plan", oid, "--join", "a -> b: c")
        self.no("the goals and security come first", "inspector", "brief", oid, "--item", "join:1")
        for item in ["goal:p5-shop1"] + SECURITY:
            self.item(oid, item)
        self.assertIn("join:1; join:2", self.cmd("inspector", "brief", oid))
        self.no("still to check: join:1, join:2", "inspector", "check", "end", oid)
        self.item(oid, "join:1")
        self.item(oid, "join:2")
        self.cmd("inspector", "check", "end", oid)
        self.assertEqual((self.o(oid)["status"], self.p()["check"]["state"]), ("done", "ended"))
        self.follow(NOW + HOUR)
        self.assertEqual(self.p()["check"]["order"], oid, "it runs once")

    def test_items_run_side_by_side_in_the_places_that_are_open_security_on_the_strongest_model(self):
        self.write_config(P.CONFIG + "\n[agents.planner.subagent_models]\nspec-reader = \"fable\"\n")
        oid = self.under_way()
        self.give(0)
        self.assertIn("now, up to 2 at once", self.cmd("inspector", "brief", oid), "the inspection's own")
        self.give(3)
        said = self.cmd("inspector", "brief", oid)
        self.assertIn("now, up to 3 at once, a phase-checker each: goal:p5-shop1; security:keys on model fable", said)
        with mock.patch.object(self.closing, "lent", lambda *_: 0):
            self.assertEqual(self.closing.demand(self.config(), self.rec()), 4, "six items to run, on the two places of its own")
        self.assertEqual(self.closing.demand(self.config(), self.rec()), 0, "the four rooms have nothing to do: theirs are lent to it")

    def test_what_an_item_s_subagent_is_given(self):
        oid = self.under_way()
        said = self.cmd("inspector", "brief", oid, "--item", "goal:p5-shop1")
        for words in ("^%s A customer buys a clock" % R1, "no place is set to try the running product", "never quote a secret",
                      "Do not inspect finished orders again", "loses data, records something false, stops for good, security hole"):
            self.assertIn(words, said)
        self.write_config(P.CONFIG + 'phase_check_where = "the test shop on this machine"\n')
        said = self.cmd("inspector", "brief", oid, "--item", "goal:p5-shop1")
        self.assertIn("try each on the running product: the test shop on this machine. Never on the owner's data", said)

    def test_another_order_of_the_inspector_s_is_picked_beside_it(self):
        import theloop
        oid = self.under_way()
        self.board.add_mail_order(self.vault, "inspector", "inspector/x.md", "wo90", NOW)
        self.assertIsNone(theloop.pick_refused(self.config(), "inspector", "wo90", NOW))
        self.assertEqual(self.o(oid)["status"], "picked")

    def test_a_session_that_dies_halfway_goes_on_from_what_is_recorded(self):
        import theloop
        oid = self.under_way()
        self.item(oid, "goal:p5-shop1")
        self.cmd("inspector", "brief", oid, "--item", "security:keys")      # begun; then its session is gone
        self.assertEqual([o["id"] for o in theloop.work_on_list(self.config(), self.rec(), "inspector", NOW)], [oid])
        said = self.cmd("inspector", "brief", oid)
        self.assertIn("goal:p5-shop1: system tests; no fault", said)
        self.assertIn("security:keys: begun, no answer yet", said)
        self.assertIn("begun, no answer yet: security:keys on model", said)
        self.ended(oid)
        self.assertEqual(self.p()["check"]["state"], "ended")


class Findings(Checking):
    def test_each_is_one_of_three(self):
        oid = self.under_way()
        said = self.item(oid, "goal:p5-shop1", findings=[
            self.fault("blocks", breaks=R1), self.fault("punch", repository="beta"), self.fault("dropped", why="a comment's spelling")])
        self.assertIn("filed: p5-t1306-smiths (must finish), p5-t1307-smiths (punch list)", said)
        t = self.t("p5-t1306-smiths")
        self.assertEqual((t["list"]["on"], t["list"]["for"], t["front"]["component"], t["from_check"]), ("must", [R1], "alpha", oid))
        self.assertEqual((self.st().kind("p5-t1307-smiths"), self.t("p5-t1307-smiths")["front"]["goal"]), ("punch", "[[p5-shop1]]"))
        self.assertEqual(self.p()["check"]["blocks"], ["p5-t1306-smiths"])
        self.assertIn("(the phase check found p5-t1306-smiths)", self.cmd("owner", "lists", "5"))
        self.board.derive(self.vault, NOW)
        self.assertEqual(self.rec().goals["p5-shop1"]["front"]["state"], "working", "its goal has a task to finish again")
        self.assertIn("orders@p5-t1306-smiths", self.jobs())

    def test_only_a_broken_requirement_or_an_exception_blocks(self):
        oid = self.under_way()
        self.item(oid, "goal:p5-shop1")
        self.wrong("any other is for the punch list", oid, "security:keys", findings=[self.fault("blocks")])
        self.wrong("p6-shop2-r1, which is no requirement of a goal of phase 5", oid, "security:keys", findings=[self.fault("blocks", breaks="p6-shop2-r1")])
        self.wrong("dropped with a reason", oid, "security:keys", findings=[self.fault("dropped")])
        self.wrong("names the repository it is in", oid, "security:keys", findings=[self.fault(repository="nowhere")])
        self.item(oid, "security:keys", findings=[self.fault("blocks", because="security hole")])
        self.assertEqual(self.t("p5-t1306-smiths")["list"]["because"], "security hole")

    def test_an_answer_out_of_the_form_records_nothing(self):
        oid = self.under_way()
        self.cmd("inspector", "brief", oid, "--item", "goal:p5-shop1")
        self.wrong("one row for each requirement", oid, "goal:p5-shop1", rows=[{"requirement": R1, "holds": True}])
        self.wrong("no finding that blocks names it", oid, "goal:p5-shop1", rows=[
            {"requirement": R1, "holds": False}, {"requirement": R2, "holds": True}])
        self.wrong("names no place to try the running product", oid, "goal:p5-shop1", how="running")
        self.wrong("`said` is missing", oid, "goal:p5-shop1", said=" ")
        self.wrong("was not begun", oid, "security:keys")
        self.no("it is the answer for", "inspector", "check", "record", oid, "goal:p5-shop1", "--answer", self.answer("security:keys"))
        self.item(oid, "goal:p5-shop1")
        self.wrong("recorded already", oid, "goal:p5-shop1")

    def test_a_finding_never_quotes_a_secret_or_a_personal_value(self):
        oid = self.under_way()
        self.item(oid, "goal:p5-shop1")
        self.cmd("inspector", "brief", oid, "--item", "security:secrets")
        for value in ("password = hunter2222", "the key AKIA" + "ABCDEFGHIJKLMNOP", "ann@shop.example", "-----BEGIN RSA PRIVATE KEY-----"):
            self.wrong("never the value", oid, "security:secrets", findings=[self.fault(what="git holds " + value)])
        self.item(oid, "security:secrets", findings=[self.fault(what="git holds a password in the clear, at commit abc1234")])

    def test_findings_that_push_the_list_back_over_its_limit(self):
        self.write_config(P.CONFIG + "punch_limit = 2\n")
        oid = self.under_way()
        self.item(oid, "goal:p5-shop1", findings=[self.fault()])
        self.assertEqual(self.st().held, set(), "while it runs, the check is what holds the phase")
        self.assertTrue(self.st().still(self.a), "the code still holds still")
        self.ended(oid)
        self.assertEqual(self.st().held, {"5"})
        self.assertIn("phase 5 is held by its punch list: 3 open, limit 2", self.follow(NOW + HOUR))
        self.assertIn("the punch list holds 3, over its limit of 2", self.cmd("owner", "lists", "5"))
        self.cmd("planner", "drop", self.a, "--why", "nobody will use it")
        self.follow(NOW + 2 * HOUR)
        self.assertEqual(self.p()["check"]["order"], oid, "no second check: only the fixes are inspected")


class TheBudget(Checking):
    def test_at_the_limit_it_stops_and_says_what_it_did_not_cover_and_points_carry_on(self):
        oid = self.under_way()
        self.item(oid, "goal:p5-shop1")
        self.item(oid, "security:keys")
        self.cmd("inspector", "brief", oid, "--item", "security:reach")
        self.meter(14.9, NOW + HOUR)
        self.cmd("inspector", "brief", oid, now=NOW + HOUR)
        self.item(oid, "security:secrets", now=NOW + HOUR)
        self.meter(15, NOW + 2 * HOUR)
        self.no("has used 10 of its 10 points: no further item starts", "inspector", "brief", oid, "--item", "security:sign-in", now=NOW + 2 * HOUR)
        self.cmd("inspector", "check", "record", oid, "security:reach", "--answer", self.answer("security:reach"), now=NOW + 2 * HOUR)
        said = self.cmd("inspector", "check", "end", oid, now=NOW + 2 * HOUR)
        self.assertIn("not covered: security:libraries, security:sign-in, join:1", said)
        c = self.p()["check"]
        self.assertEqual(c["spent"], 10)
        self.assertEqual(sorted(c["left_out"]), ["join:1", "security:libraries", "security:sign-in"])
        said = self.cmd("owner", "points", "5", "4", now=NOW + 3 * HOUR)
        self.assertIn("may use 14 points in all; it goes on as a new order once", said)
        self.follow(NOW + 3 * HOUR)
        c = self.p()["check"]
        self.assertNotEqual(c["order"], oid)
        self.assertEqual((c["state"], c["budget"], self.o(c["order"])["status"]), ("open", 14, "open"))
        self.meter(5, NOW + 3 * HOUR, resets=NOW + 11 * 86400.0)
        self.cmd("inspector", "pick", c["order"], now=NOW + 3 * HOUR)
        self.ended(c["order"])
        self.assertEqual(self.p()["check"]["left_out"], [])
        self.no("covered everything: it runs once", "owner", "points", "5", "4")

    def test_what_is_spent_counts_over_the_week_s_reset(self):
        oid = self.under_way()
        self.meter(80, NOW + HOUR)
        self.write_config(P.CONFIG + "phase_check_points = 80\n")
        self.cmd("inspector", "brief", oid, now=NOW + HOUR)
        week = NOW + 11 * 86400.0
        self.meter(2, NOW + 4 * 86400, resets=week)
        spent = self.closing.spent(self.config(), self.rec(), self.p(), NOW + 4 * 86400)
        self.assertEqual(spent, 77)

    def test_what_the_first_check_cost_is_kept(self):
        oid = self.under_way()
        self.meter(8.5, NOW)
        self.ended(oid)
        self.assertEqual(self.p()["check"]["spent"], 3.5)


if __name__ == "__main__":
    unittest.main()
