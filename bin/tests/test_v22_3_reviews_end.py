#!/usr/bin/env python3
"""v22.3: what its thirteenth review and those after it found, a test each. Each failed on the code before its fix.

    python3 -m unittest discover -s bin/tests -p 'test_v22_3_reviews_end.py'
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "monitor", "collector"))
import phases as P  # noqa: E402
import test_v22_3_phase_check as C  # noqa: E402

NOW, MIN, R1 = P.NOW, P.MIN, P.R1


class TheCheck(C.Checking):
    def test_with_no_extra_places_each_report_that_comes_in_beside_it_is_told(self):
        self.write_config(P.CONFIG.replace("extra_places_max", "#extra_places_max"))
        self.under_way()
        self.lane("inspector", ctx=20000)
        self.turn(NOW)
        told = []
        for n, (task, repo, trade) in enumerate((("shop-t70", "delta", "masons"), ("shop-t71", "gamma", "smiths"))):
            at = NOW + (n * 10 + 5) * MIN
            oid = self.reported(self.work(self.task(task, repo, needed=R1), trade, at=at), at)
            self.lane("inspector", ctx=20000)
            self.turn(at + MIN)
            self.turn(at + 2 * MIN)                   # a line saying its check is still picked may go first
            told.append(oid in "\n".join(self.typed_to("inspector")))
            self.rule(oid, at=at + 3 * MIN)
            self.turn(at + 4 * MIN)
        self.assertEqual(told, [True, True])
        self.assertNotIn("/clear", self.typed_to("inspector"), "its check goes on in the session it has")

    def test_with_no_extra_places_a_merge_order_is_picked_beside_it(self):
        import theloop
        self.write_config(P.CONFIG.replace("extra_places_max", "#extra_places_max"))
        self.under_way()
        n = self.floor.reserve_number(self.config())
        self.board.add_merge_order(self.vault, "inspector", "alpha", "abc1234", None, n, NOW)
        self.assertIsNone(theloop.pick_refused(self.config(), "inspector", n, NOW))
        self.lane("inspector", ctx=20000)
        self.turn(NOW)                                # the loop's own state: a ruling since its last pass
        self.rule(self.reported(self.work(self.task("shop-t70", "delta", needed=R1), "masons")))
        self.assertIsNone(theloop.pick_refused(self.config(), "inspector", n, NOW), "nor after a ruling: no clear is coming")

    def test_stopped_with_another_order_picked_too_each_is_told_its_own_ending(self):
        merge, = self.beside("alpha")
        self.board.pick(self.vault, merge, "inspector", NOW + MIN)
        for i in range(2, 60, 5):
            self.lane("inspector", ctx=20000)
            self.turn(NOW + i * MIN)
        line = next(l for l in self.typed_to("inspector") if "is still picked" in l and merge in l)
        self.assertIn("check end " + self.p()["check"]["order"], line)
        self.assertNotIn("any of them", line)

    def beside(self, *repos):
        """The check under way with no extra places, the loop's state its own, and a merge order for each repository."""
        self.write_config(P.CONFIG.replace("extra_places_max", "#extra_places_max"))
        self.under_way()
        self.lane("inspector", ctx=20000)
        self.turn(NOW)
        got = []
        for r in repos:
            got.append(self.floor.reserve_number(self.config()))
            self.board.add_merge_order(self.vault, "inspector", r, "abc1234", None, got[-1], NOW + MIN)
        return got

    def lines(self, oid):
        return len([l for l in self.typed_to("inspector") if oid in l])

    def test_one_order_ended_beside_it_does_not_keep_the_next_from_being_picked(self):
        import theloop
        first, second = self.beside("alpha", "beta")
        self.board.pick(self.vault, first, "inspector", NOW + MIN)
        self.turn(NOW + 2 * MIN)
        self.cmd("inspector", "checked", first, "abc1234", now=NOW + 3 * MIN)
        self.assertEqual(self.o(first)["status"], "done")
        self.assertIsNone(theloop.pick_refused(self.config(), "inspector", second, NOW + 3 * MIN))
        self.turn(NOW + 4 * MIN)
        self.assertIsNone(theloop.pick_refused(self.config(), "inspector", second, NOW + 4 * MIN))

    def test_a_pace_hold_keeps_none_of_it_from_being_told(self):
        import fleetwatch
        from unittest import mock
        merge, = self.beside("alpha")
        report = self.reported(self.work(self.task("shop-t70", "delta", needed=R1), "masons"), NOW + MIN)
        with mock.patch.object(fleetwatch, "pace_holds", lambda *a, **k: True):
            for i in range(2, 7):
                self.turn(NOW + i * MIN)
        self.assertEqual((self.lines(merge), self.lines(report)), (1, 1))

    def test_one_held_and_back_on_the_list_is_told_again(self):
        merge, = self.beside("alpha")
        self.turn(NOW + 2 * MIN)
        self.board.pick(self.vault, merge, "inspector", NOW + 3 * MIN)
        self.cmd("inspector", "ask", merge, "--to", "keeper", "--where", "store/till.py:9", "--default", "the first",
                 "--question", "Which of the two?", now=NOW + 3 * MIN)
        self.turn(NOW + 4 * MIN)
        self.cmd("keeper", "answer", "q-1", "The first.", now=NOW + 5 * MIN)
        for i in range(6, 10):
            self.turn(NOW + i * MIN)
        self.assertEqual(self.lines(merge), 2)

    def test_a_merge_order_that_comes_in_beside_it_is_told_once(self):
        for places in ("extra_places_max", "#extra_places_max"):
            with self.subTest(places):
                self.write_config(P.CONFIG.replace("extra_places_max", places))
                if places[0] != "#":
                    self.under_way()
                    self.lane("inspector", ctx=20000)
                    self.turn(NOW)
                n, at = self.floor.reserve_number(self.config()), NOW + (20 if places[0] == "#" else 5) * MIN
                self.board.add_merge_order(self.vault, "inspector", "alpha", "abc1234", None, n, at)
                for i in range(4):
                    self.turn(at + i * MIN)
                self.assertEqual(len([l for l in self.typed_to("inspector") if n in l]), 1)


class Closing(C.Checking):
    def test_a_fault_an_inspection_filed_is_carried_with_its_list(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks[self.a].pop("list", None)
            self.board._save(self.vault, rec, "tasks", rec.tasks[self.a], "test", NOW, "set", {})
        self.assertIsNone(self.t(self.a).get("list"))
        self.ended(self.under_way())
        self.cmd("planner", "carry", "5", "--to", "shop-g2")
        self.cmd("owner", "sign", "5", "close", "--confirm")
        self.assertEqual(self.t(self.a)["list"]["on"], "punch")
        self.assertNotIn(self.a, self.closing.of(self.rec()).unlisted("6"))

    def test_a_line_written_by_hand_carries_nothing_out_of_an_open_phase(self):
        new = "carried forward:: [[shop-t2]] - later · to [[shop-g2]]\n## Requirements"
        self.no("shop-t2 stays in phase 5", "keeper", "edit", "shop-g1", "## Requirements", new)
        self.assertEqual(self.closing.of(self.rec()).phase("shop-t2"), "5")
        self.cmd("owner", "edit", "shop-g1", "## Requirements", new)
        self.assertEqual(self.closing.of(self.rec()).phase("shop-t2"), "6")

    def test_what_the_check_s_finding_waits_on_fails_no_goal_signed_off(self):
        import fleetcheck
        oid = self.under_way()
        self.item(oid, "goal:shop-g1", findings=[self.fault("blocks", breaks=R1)])
        self.ended(oid)
        found = next(t for t, x in self.rec().tasks.items() if x.get("from_check"))
        self.cmd("owner", "set", "shop-g1", "state=accomplished")
        self.cmd("planner", "set", found, "waits_for=[%s]" % self.a)
        self.assertTrue(self.closing.of(self.rec()).added_by_kit(self.a))
        self.assertEqual([f["found"] for f in fleetcheck.check_vault(self.config(), None) if f["rule"] == "board.accomplished"
                          and "shop-g1" in f["path"]], [])

    def test_a_drop_asked_before_the_close_is_agreed_after_it(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            self.board.requirements(rec.tasks[self.a])[0]["lines"] = ["  spec:: ^bills-a"]
            self.board._save(self.vault, rec, "tasks", rec.tasks[self.a], "test", NOW, "set", {})
        self.cmd("planner", "drop", self.a, "--why", "nobody will use it")
        self.ended(self.under_way())
        self.cmd("planner", "carry", "5", "--to", "shop-g2")
        self.cmd("owner", "sign", "5", "close", "--confirm")
        self.cmd("keeper", "agree", self.a)
        self.assertEqual(self.t(self.a)["left"]["how"], "dropped")

    def test_a_task_carried_twice_is_followed_from_its_own_goal(self):
        import vaultnotes
        line = lambda to: [{"task": "shop-t1", "requirement": None, "to": to, "why": "left", "line": 1}]      # noqa: E731
        goals = {"shop-g9": {"after": [], "carried": line("shop-g10")}, "shop-g10": {"after": [], "carried": line("shop-g11")},
                 "shop-g11": {"after": [], "carried": []}}
        for own in ({"shop-t1": "shop-g9"}, None):
            chain = vaultnotes.carried_chain(goals, own)["shop-t1"]
            self.assertEqual([(a, b) for a, b, _ in chain], [("shop-g9", "shop-g10"), ("shop-g10", "shop-g11")])

    def test_a_fault_found_on_what_was_carried_is_brought_along_as_that_was(self):
        import inspections
        oid = self.closed_with_a_gap()
        fault = {"requirement": None, "question": "exercises", "where": "a.py:1", "what": "it checks the name only"}
        item = inspections._task_for(self.rec(), self.o(oid), fault, [])
        with self.board.locked(self.vault):
            self.board._save(self.vault, self.rec(), "tasks", item, "test", NOW, "add", {})
        rec = self.rec()
        self.assertEqual(self.closing.of(rec).phase(item["id"]), "6")
        self.assertNotIn(item["id"], self.closing.of(rec).unlisted("6"))
        import unplanned
        self.assertEqual([r for r in unplanned.coverage_rows(rec) if "must-finish" in json.dumps(r) and "shop-g2" in json.dumps(r)], [])
        for t in [t for t, x in rec.tasks.items() if self.board._goal_of(x) == "shop-g2" and t != item["id"]]:
            rec.tasks.pop(t)                          # a goal nobody has planned: the fault is no plan for it
        self.assertIn(("6", "shop-g2"), self.floor.taskless_goals(rec))
        with self.board.locked(self.vault):           # and nobody has listed the phase: it opens as it did before v22.3
            fresh = self.rec()
            fresh.tasks["shop-t9"].pop("list", None)
            self.board._save(self.vault, fresh, "tasks", fresh.tasks["shop-t9"], "test", NOW, "set", {})
        self.cmd("owner", "sign", "6", "open")
        self.assertFalse(self.p("6").get("lists"))

    def test_what_is_carried_in_is_a_plan_once_the_planner_lists_it_there(self):
        import work_source
        self.closed_with_a_gap()
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks["shop-t9"]["front"]["goal"] = "[[shop-g1]]"        # shop-g2 has no task of its own
            self.board._save(self.vault, rec, "tasks", rec.tasks["shop-t9"], "test", NOW, "set", {})

        def written():
            doc = work_source.work(self.rec(), [], NOW, owners=("owner",), vault="keeper", agents={}, costs={})
            return next(p for p in doc["phases"] if p["number"] == "6")["steps"]["tasks"]
        self.assertEqual(written(), {"done": 0, "of": 1})
        self.assertIn(("6", "shop-g2"), self.floor.taskless_goals(self.rec()))
        self.cmd("planner", "list", self.a, "punch", now=NOW + MIN)
        self.assertNotIn(("6", "shop-g2"), self.floor.taskless_goals(self.rec()), "on either list")
        for t in (self.a, self.b):
            self.cmd("planner", "list", t, "must", "--for", "shop-g2-r1", now=NOW + 2 * MIN)
        self.assertEqual(written(), {"done": 1, "of": 1})
        self.assertNotIn(("6", "shop-g2"), self.floor.taskless_goals(self.rec()))
        self.cmd("owner", "sign", "6", "open", now=NOW + MIN)
        self.assertTrue(self.p("6").get("lists"))

    def test_one_carried_by_hand_is_no_plan_and_no_list_until_it_is_listed_there(self):
        import unplanned
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks["shop-t9"]["front"]["goal"] = "[[shop-g1]]"        # shop-g2 has no task of its own
            rec.phases["phase-5"]["lists"] = None                        # and nobody approved phase 5's
            self.board._save_many(self.vault, rec, [("tasks", rec.tasks["shop-t9"]), ("phases", rec.phases["phase-5"])], "test", NOW, "set", {})
        self.assertIn(("6", "shop-g2"), self.floor.taskless_goals(self.rec()))
        self.cmd("keeper", "edit", "shop-g1", "## Requirements", "carried forward:: [[shop-t2]] - later · to [[shop-g2]]\n## Requirements",
                 now=NOW + MIN)
        self.assertEqual(self.closing.of(self.rec()).phase("shop-t2"), "6")
        self.assertIn(("6", "shop-g2"), self.floor.taskless_goals(self.rec()))
        self.assertIn("it has no tasks", unplanned.why_not(self.rec(), "shop-g2"))
        self.assertFalse(self.closing.listed(self.t("shop-t2")))
        self.assertIn("shop-t2", self.closing.of(self.rec()).unlisted("6"), "the owner is told of it before he opens the phase")
        self.assertIn(("shop-g1", P.R2), self.closing.of(self.rec()).uncovered("5"), "and what it was to prove is covered by nothing")
        self.assertTrue(self.closing.of(self.rec()).brought("shop-t2"))
        self.cmd("planner", "list", "shop-t2", "must", "--for", "shop-g2-r1", now=NOW + 2 * MIN)
        self.assertNotIn(("6", "shop-g2"), self.floor.taskless_goals(self.rec()))

    def test_what_a_task_was_to_prove_is_uncovered_once_the_owner_moves_it(self):
        self.assertEqual(self.closing.of(self.rec()).uncovered("5"), [])
        self.cmd("owner", "set", "shop-t2", "goal=shop-g2")
        self.assertNotIn("list", self.t("shop-t2"))
        self.assertEqual(self.closing.of(self.rec()).uncovered("5"), [("shop-g1", P.R2)])

    def by_hand(self, lists):
        """shop-t2 sent by a line with no goal named to shop-g2, the one that comes after shop-g1."""
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.goals["shop-g2"]["front"]["after"] = ["[[shop-g1]]"]
            for g in [g for g in rec.goals if g != "shop-g2"]:
                rec.goals[g]["front"]["after"] = [a for a in rec.goals[g]["front"].get("after") or [] if "shop-g1" not in str(a)]
            rec.goals["shop-g1"]["body"].append({"text": ["carried forward:: [[shop-t2]] - later"]})
            rec.tasks["shop-t2"]["list"] = {"on": "must", "for": [], "because": "loses data", "by": "planner", "at": NOW}
            if not lists:
                rec.tasks["shop-t2"].pop("list")
            rec.phases["phase-6"].update(opened="2026-12-01", lists=lists)
            self.board._save_many(self.vault, rec, [("goals", g) for g in rec.goals.values()] + [
                ("tasks", rec.tasks["shop-t2"]), ("phases", rec.phases["phase-6"])], "test", NOW, "set", {})
        self.assertEqual(self.closing.of(self.rec()).phase("shop-t2"), "6")

    def test_a_task_come_by_hand_keeps_to_the_phase_it_is_worked_in(self):
        self.by_hand({"by": "owner", "at": NOW})
        self.no("stays in phase 6", "planner", "set", "shop-t2", "goal=clock-g1")
        with self.board.locked(self.vault):
            rec = self.rec()
            g = json.loads(json.dumps(rec.goals["shop-g2"]))
            g.update(id="shop-g4", note="Board/Goals/shop-g4.md")
            g["front"].update(id="shop-g4", after=[])
            self.board._save(self.vault, rec, "goals", g, "test", NOW, "add", {})
        self.cmd("owner", "set", "shop-t2", "goal=shop-g4")
        self.assertEqual(self.t("shop-t2")["list"]["on"], "must", "the same phase before and after")

    def test_in_a_phase_with_no_lists_one_come_by_hand_is_as_any_other(self):
        import inspections
        self.by_hand(None)
        self.no("in a phase with no lists", "planner", "drop", "shop-t2", "--why", "not wanted")
        fault = {"requirement": None, "question": "exercises", "where": "a.py:1", "what": "it checks the name only"}
        item = inspections._task_for(self.rec(), {"id": "x", "task": "shop-t2"}, fault, [])
        self.assertNotIn("list", item, "the planner is asked to list it")

    def test_a_carried_task_is_not_moved_by_its_goal_s_name(self):
        self.closed_with_a_gap()
        self.no("is worked there, so its `goal` moves nothing", "planner", "set", self.a, "goal=clock-g1")
        self.no("factory board edit shop-g1", "owner", "set", self.a, "goal=clock-g1")

    def test_what_left_the_list_is_no_task_done_on_efficiency(self):
        import efficiency_records
        self.cmd("planner", "drop", self.a, "--why", "nobody will use it")
        self.assertEqual(self.t(self.a)["front"]["state"], "done")
        got = efficiency_records.read(self.vault, os.path.join(self.root, "mail"), os.path.join(self.root, "runs"), {},
                                      "owner", {})
        done = [x["task"] for x in got["tasks_done"]]
        self.assertNotIn(self.a, done)

    def closed_with_a_gap(self):
        self.cmd("planner", "gap", "add", "5", "task", "which of the two?", "--holds", self.b)
        oid = self.work(self.a, "smiths")
        self.ended(self.under_way())
        self.cmd("planner", "carry", "5", "--to", "shop-g2")
        self.cmd("owner", "sign", "5", "close", "--confirm")
        return oid

    def test_a_question_on_what_is_carried_goes_along_and_keeps_no_goal_shut(self):
        import unplanned
        self.closed_with_a_gap()
        self.assertEqual(self.rec().gaps["gap-1"]["phase"], "6")
        self.assertEqual(unplanned.holding(self.rec(), "shop-g2"), [])
        self.assertIn("gap-1", self.cmd("owner", "unplanned", "--phase", "6"))
        rec = self.rec()                              # and none once the next phase is open with no lists
        rec.phases["phase-6"].update(opened=NOW, lists=None)
        self.assertEqual(unplanned.holding(rec, "shop-g2"), [])

    def test_what_is_picked_before_the_next_phase_opens_is_punch_list_work(self):
        oid = self.closed_with_a_gap()
        self.board.pick(self.vault, oid, "smiths", NOW)
        self.assertEqual(self.o(oid).get("list"), "punch")


if __name__ == "__main__":
    unittest.main()
