#!/usr/bin/env python3
"""v22.3: what its ninth review and those after it found, a test each. Each failed on the code before its fix.

    python3 -m unittest discover -s bin/tests -p 'test_v22_3_reviews_last.py'
"""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "monitor", "collector"))
import phases as P  # noqa: E402
import test_v22_3_phase_check as C  # noqa: E402

NOW, MIN = P.NOW, P.MIN


class TheLists(P.Phases):
    def test_a_chore_s_first_order_covers_its_own_requirements_and_what_a_merge_gave_it(self):
        import theloop
        for t in ("p5-t1060-keeper", "p5-t1061-keeper"):
            self.add_task("owner", t, "add", "task", "p5-shop1", "a page", "--component", "vault", "--chore")
            self.cmd("owner", "add", "requirement", t, "It is written.")
            self.cmd("owner", "set", t, "state=open")
        self.cmd("planner", "merge", "p5-t1061-keeper", "--into", "p5-t1060-keeper", "--why", "one cause")
        self.board.derive(self.vault, NOW)
        theloop.vault_orders(self.config(), self.rec(), NOW, NOW)
        got, = [o for o in self.rec().orders.values() if o.get("task") == "p5-t1060-keeper"]
        self.assertEqual(got["covers"], [r["id"] for r in self.board.requirements(self.t("p5-t1060-keeper"))])
        self.assertEqual(len(got["covers"]), 2)

    def test_a_task_whose_order_is_begun_and_back_on_its_list_stays(self):
        a, = self.punch(1)
        oid = self.work(a, "smiths")
        self.board.pick(self.vault, oid, "smiths", NOW)
        self.cmd("smiths", "ask", oid, "--to", "keeper", "--where", "store/till.py:9", "--default", "the first",
                 "--question", "Which of the two?")
        self.cmd("keeper", "answer", "q1", "The first.")
        self.board.settle(self.vault, NOW)
        self.assertEqual(self.o(oid)["status"], "open")
        self.no("stays until the order ends", "planner", "drop", a, "--why", "not wanted")

    def step(self):
        """A goal has an owner's step, and the first punch-list task waits on it. -> the two tasks."""
        a, b = self.punch(2)
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.goals["p5-shop1"]["body"].insert(0, {"text": ["", "setup::", "  - owner: an account for the shop · shop-account", ""]})
            self.board._save(self.vault, rec, "goals", rec.goals["p5-shop1"], "test", NOW, "set", {})
            rec = self.rec()
            rec.tasks[a]["front"].update(waits_for=["setup:shop-account"], state="planned")
            self.board._save(self.vault, rec, "tasks", rec.tasks[a], "test", NOW, "set", {})
        self.assertIn("shop-account", self.floor.owner_steps(self.config()))
        return a, b

    def test_a_task_that_leaves_waits_on_no_step_of_the_owner_s(self):
        a, _ = self.step()
        self.cmd("planner", "drop", a, "--why", "not wanted")
        self.assertEqual(self.t(a)["front"]["waits_for"], [])

    def test_a_merge_takes_the_wait_on_the_owner_s_step_along(self):
        a, b = self.step()
        self.cmd("planner", "merge", a, "--into", b, "--why", "one cause")
        front = self.t(b)["front"]
        self.assertEqual((front["waits_for"], front["state"]), (["setup:shop-account"], "planned"))

    def test_nothing_with_orders_gains_a_step_that_is_not_done(self):
        a, b = self.step()
        self.work(b, "smiths")
        self.no("waits on a step of the owner's", "planner", "merge", a, "--into", b, "--why", "one cause")

    def test_an_open_gap_follows_a_merge_and_keeps_a_task_from_being_dropped(self):
        a, b, c = self.punch(3)
        self.cmd("planner", "gap", "add", "5", "task", "which of the two?", "--holds", a)
        self.no("nobody has settled it", "planner", "drop", a, "--why", "not wanted")
        self.cmd("planner", "merge", a, "--into", b, "--why", "one cause")
        self.assertEqual(self.gap(1)["holds"], [b])
        self.assertNotIn("orders@" + b, self.jobs())
        self.cmd("planner", "drop", c, "--why", "not wanted")

    def test_a_gap_moved_with_its_task_is_the_later_phase_s(self):
        a, b = self.punch(2)
        self.cmd("planner", "gap", "add", "5", "task", "which of the two?", "--holds", a)
        self.cmd("planner", "gap", "add", "5", "task", "and this one?", "--holds", a + "," + b)
        self.cmd("planner", "move", a, "--to", "p6-t1009-smiths", "--why", "the same")
        self.assertEqual([(self.gap(n)["phase"], self.gap(n)["holds"]) for n in (1, 2)], [("6", ["p6-t1009-smiths"]), ("5", ["p6-t1009-smiths", b])])

    def test_the_install_s_own_gap_keeps_no_task(self):
        a, = self.punch(1)
        with self.board.locked(self.vault):
            self.board._save(self.vault, self.rec(), "gaps", {"id": "gap1", "phase": "5", "level": "order", "missing": "no work orders",
                                                              "holds": [a], "closed": None, "filed_by": "kit"}, "kit", NOW, "add", {})
        self.cmd("planner", "drop", a, "--why", "not wanted")
        self.assertTrue(self.gap(1)["closed"])

    def test_what_a_closed_phase_left_waits_behind_goal_work_until_the_next_is_open(self):
        a, = self.punch(1)
        oid = self.work(a, "smiths")
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks[a]["carried"] = [{"from": "p5-shop1", "to": "p6-shop2", "phase": "5", "at": NOW}]
            rec.tasks[a]["list"] = {"on": "punch", "for": [], "because": None, "by": "planner", "at": NOW}
            rec.goals["p5-shop1"]["body"].append({"text": [
                "carried forward:: [[%s]] - left on the punch list when phase 5 closed · to [[p6-shop2]]" % a]})
            rec.phases["p5"]["closed"] = NOW
            rec.phases["p6"]["opened"] = None
            self.board._save_many(self.vault, rec, [("tasks", rec.tasks[a]), ("goals", rec.goals["p5-shop1"]), ("phases", rec.phases["p5"]),
                                                    ("phases", rec.phases["p6"])], "test", NOW, "set", {})
        rec = self.rec()
        self.assertEqual(self.closing.of(rec).phase(a), "6")
        self.assertEqual((self.closing.tier(rec, rec.orders[oid]), self.closing.demand(self.config(), rec)), (1, 0))
        rec.phases["p6"]["opened"] = NOW
        rec._standing = None
        self.assertEqual(self.closing.tier(rec, rec.orders[oid]), 0)

    def test_every_skill_the_release_changed_is_installed(self):
        import tomllib
        with open(os.path.join(os.path.dirname(os.path.dirname(HERE)), "upgrades", "v22.3.toml"), "rb") as h:
            got = {c["expect"] for c in tomllib.load(h)["change"] if c["check"] == "same_as"}
        self.assertEqual(got, {"agents/planner/skills/plan-a-phase/SKILL.md", "agents/planner/skills/write-a-tasks-orders/SKILL.md",
                               "agents/inspector/phase-checker.md"})

    def test_the_questions_to_the_vault_take_no_lock_when_there_is_none_to_ask(self):
        for t in self.punch(3):
            self.work(t, "smiths")
        with mock.patch.object(self.board, "locked", side_effect=AssertionError("locked")):
            self.assertEqual(self.closing.questions(self.config(), NOW), [])


class TheCheck(C.Checking):
    def test_what_an_order_under_way_waits_on_goes_on_and_nothing_else_does(self):
        held, first, other = (self.work(t, "smiths") for t in (self.a, self.b, self.task("p5-t1070-smiths", "delta")))
        self.board.pick(self.vault, held, "smiths", NOW)
        self.cmd("smiths", "wait", held, "--on", first, "--where", "store/till.py:9")
        self.goals_met()
        self.follow()
        self.assertEqual(self.p()["check"]["state"], "settling")
        self.assertEqual([o["id"] for o in self.places.pickable(self.rec(), "smiths")], [first])
        self.assertIsNone(self.closing.waits(self.config(), self.rec(), self.o(first), NOW))
        self.assertIn("being checked", self.closing.waits(self.config(), self.rec(), self.o(other), NOW))

    def ran_out(self):
        oid = self.under_way()
        self.item(oid, "goal:p5-shop1")
        self.meter(20)
        self.follow(NOW + MIN)
        self.cmd("inspector", "check", "end", oid, now=NOW + MIN)
        return oid

    def test_the_screens_and_lists_say_why_one_given_points_waits(self):
        import work_lists
        self.ran_out()
        self.cmd("owner", "points", "5", "5", now=NOW + MIN)

        def shown(at):
            rec = self.rec()
            return work_lists.of_phase(self.closing.of(rec), "5", [], [], [], {}, {}, at, config=self.config())["check"]
        self.assertEqual(shown(NOW + MIN), {"state": "waits", "why": "it goes on once the goals are met and no order of the phase "
                                                                    "is under way"})
        self.meter(88, NOW + 2 * MIN)
        self.assertIn("after the reset", shown(NOW + 2 * MIN)["why"])
        self.assertIn("after the reset", self.cmd("owner", "lists", "5", now=NOW + 2 * MIN))

    def test_more_points_than_a_week_has_are_refused(self):
        self.ran_out()
        self.no("it would hardly ever go on; add 77 at most", "owner", "points", "5", "78", now=NOW + MIN)
        self.assertEqual(self.p()["check"]["state"], "ended")

    def test_the_owner_ends_one_that_waits_to_go_on(self):
        oid = self.ran_out()
        before = self.p()["check"]["left_out"]
        self.cmd("owner", "points", "5", "5", now=NOW + MIN)
        self.assertIn("is ended", self.cmd("owner", "points", "5", "0", now=NOW + MIN))
        c = self.p()["check"]
        self.assertEqual((c["state"], sorted(c["left_out"]), c["order"]), ("ended", sorted(before), oid))
        self.no("0 ends a check that waits", "owner", "points", "5", "0", now=NOW + MIN)

    def test_at_its_limit_what_is_begun_is_recorded_first(self):
        oid = self.under_way()
        self.cmd("inspector", "brief", oid, "--item", "goal:p5-shop1")
        self.meter(20)
        said = self.cmd("inspector", "brief", oid, now=NOW + MIN)
        self.assertIn("first: record the answer of each item begun as it comes: goal:p5-shop1", said)

    def test_what_replaced_an_order_waited_on_goes_on_too(self):
        held, first = (self.work(t, "smiths") for t in (self.a, self.b))
        self.board.pick(self.vault, held, "smiths", NOW)
        self.cmd("smiths", "wait", held, "--on", first, "--where", "store/till.py:9")
        new = self.work(self.b, "smiths")
        self.cmd("planner", "withdraw", first, "--replaced-by", new)
        self.goals_met()
        self.follow()
        self.assertEqual(self.p()["check"]["state"], "settling")
        self.assertEqual([o["id"] for o in self.places.pickable(self.rec(), "smiths")], [new])

    def test_the_check_waits_for_no_order(self):
        oid = self.under_way()
        other = self.work(self.a, "smiths")
        self.no("it waits for no order", "inspector", "wait", oid, "--on", other, "--where", "the till")
        self.assertEqual(self.o(oid)["status"], "picked")

    def test_while_the_check_runs_the_list_is_not_what_holds_the_phase(self):
        self.under_way()
        for i in range(70, 80):
            self.task("p5-t10%02d-smiths" % i, "delta")
        self.follow(NOW + MIN)
        self.assertGreater(len(self.closing.of(self.rec()).punch("5")), self.config().board["punch_limit"])
        self.assertFalse(self.p().get("held"))
        self.assertNotIn("punch@5", self.jobs("list"))

    def test_the_letter_names_what_the_check_put_on_the_list(self):
        import theloop
        oid = self.under_way()
        self.write_config(P.CONFIG + "punch_limit = 2\n")
        self.item(oid, "goal:p5-shop1", findings=[self.fault("punch"), self.fault("punch")])
        self.ended(oid)
        letters, at = [], NOW + MIN
        with mock.patch.object(theloop, "owner_letter", lambda config, slug, subject, body, now: letters.append(body) or True), \
                mock.patch.object(self.places, "GAP", 3600):
            for _ in range(27):
                self.follow(at)
                at += 3600
        self.assertEqual(len(letters), 1)
        self.assertIn("the phase check had put 2 on it before", letters[0])

    def test_a_threshold_the_gate_reads_as_its_own_default_is_read_so_here(self):
        for bad in ('"87%"', "0"):
            self.write_config(P.CONFIG.replace("[gate]", "[gate]\nthreshold = " + bad) if "[gate]" in P.CONFIG else
                              P.CONFIG + "\n[gate]\nthreshold = %s\n" % bad)
            self.assertEqual(self.closing.budget(self.config()), 10, bad)

    def test_with_no_extra_places_too_it_is_told_of_a_report(self):
        import theloop
        self.write_config(P.CONFIG.replace("extra_places_max", "#extra_places_max"))
        self.under_way()
        self.assertFalse(self.places.multi(self.config(), "inspector"))
        one, sent = self.reported(self.work(self.task("p5-t1070-smiths", "delta", needed=P.R1), "masons")), []
        theloop.several_tells(self.config(), self.rec(), {}, {"inspector": {"state": "idle", "session": "s1", "session_t0": NOW}},
                              lambda stem: stem == "inspector", lambda: False, lambda: False,
                              lambda stem, line: sent.append(line) or "sent", (), set(), NOW + MIN, {})
        self.assertEqual(len(sent), 1)
        self.assertIn(one, sent[0])

    def test_a_budget_no_week_could_give_is_cut_to_what_it_can(self):
        self.write_config(P.CONFIG + "phase_check_points = 90\n")
        self.assertEqual(self.closing.budget(self.config()), 77)
        self.assertTrue(self.ready())

    def test_an_item_begun_is_not_offered_again(self):
        oid = self.under_way()
        self.give(2)
        self.cmd("inspector", "brief", oid, "--item", "goal:p5-shop1")
        self.cmd("inspector", "brief", oid, "--item", "security:keys")
        said = self.cmd("inspector", "brief", oid)
        self.assertIn("begun, no answer yet: goal:p5-shop1; security:keys on model %s: start one again only if its phase-checker is gone" %
                      self.closing.strongest(self.config()), said)
        offered = next(l for l in said.splitlines() if "a phase-checker each" in l)
        self.assertIn("now, up to 1 more at once", offered)
        self.assertNotIn("security:keys", offered)
        self.assertIn("security:reach", offered)


if __name__ == "__main__":
    unittest.main()
