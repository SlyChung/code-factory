#!/usr/bin/env python3
"""v22.3: a task worked in another phase than its own goal's: carried there by a close, or sent by hand. What its reviews found,
a test each; each failed on the code before its fix.

    python3 -m unittest discover -s bin/tests -p 'test_v22_3_carried.py'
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

NOW, MIN = P.NOW, P.MIN


class Carried(C.Checking):
    def closed_with_a_gap(self):
        self.cmd("planner", "gap", "add", "5", "task", "which of the two?", "--holds", self.b)
        oid = self.work(self.a, "smiths")
        self.ended(self.under_way())
        self.cmd("planner", "carry", "5", "--to", "p6-shop2")
        self.cmd("owner", "sign", "5", "close", "--confirm")
        return oid

    def test_what_is_carried_in_is_a_plan_once_the_planner_lists_it_there(self):
        import work_source
        self.closed_with_a_gap()
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks["p6-t1009-smiths"]["front"]["goal"] = "[[p5-shop1]]"        # p6-shop2 has no task of its own
            self.board._save(self.vault, rec, "tasks", rec.tasks["p6-t1009-smiths"], "test", NOW, "set", {})

        def written():
            doc = work_source.work(self.rec(), [], NOW, owners=("owner",), vault="keeper", agents={}, costs={})
            return next(p for p in doc["phases"] if p["number"] == "6")["steps"]["tasks"]
        self.assertEqual(written(), {"done": 0, "of": 1})
        self.assertIn(("6", "p6-shop2"), self.floor.taskless_goals(self.rec()))
        self.cmd("planner", "list", self.a, "punch", now=NOW + MIN)
        self.assertNotIn(("6", "p6-shop2"), self.floor.taskless_goals(self.rec()), "on either list")
        for t in (self.a, self.b):
            self.cmd("planner", "list", t, "must", "--for", "p6-shop2-r1", now=NOW + 2 * MIN)
        self.assertEqual(written(), {"done": 1, "of": 1})
        self.assertNotIn(("6", "p6-shop2"), self.floor.taskless_goals(self.rec()))
        self.cmd("owner", "sign", "6", "open", now=NOW + MIN)
        self.assertTrue(self.p("6").get("lists"))

    def test_one_carried_by_hand_is_no_plan_and_no_list_until_it_is_listed_there(self):
        import unplanned
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks["p6-t1009-smiths"]["front"]["goal"] = "[[p5-shop1]]"        # p6-shop2 has no task of its own
            rec.phases["p5"]["lists"] = None                        # and nobody approved phase 5's
            self.board._save_many(self.vault, rec, [("tasks", rec.tasks["p6-t1009-smiths"]), ("phases", rec.phases["p5"])], "test", NOW, "set", {})
        self.assertIn(("6", "p6-shop2"), self.floor.taskless_goals(self.rec()))
        self.cmd("keeper", "edit", "p5-shop1", "## Requirements", "carried forward:: [[p5-t1002-smiths]] - later · to [[p6-shop2]]\n## Requirements",
                 now=NOW + MIN)
        self.assertEqual(self.closing.of(self.rec()).phase("p5-t1002-smiths"), "5", "worked where it is while that goal works (v21.11)")
        self.accomplished("p5-shop1")
        self.assertEqual(self.closing.of(self.rec()).phase("p5-t1002-smiths"), "6")
        self.assertIn(("6", "p6-shop2"), self.floor.taskless_goals(self.rec()))
        self.assertIn("it has no tasks", unplanned.why_not(self.rec(), "p6-shop2"))
        self.assertFalse(self.closing.listed(self.t("p5-t1002-smiths")))
        self.assertIn("p5-t1002-smiths", self.closing.of(self.rec()).unlisted("6"), "the owner is told of it before he opens the phase")
        self.assertIn(("p5-shop1", P.R2), self.closing.of(self.rec()).uncovered("5"), "and what it was to prove is covered by nothing")
        self.assertTrue(self.closing.of(self.rec()).brought("p5-t1002-smiths"))
        self.cmd("planner", "list", "p5-t1002-smiths", "must", "--for", "p6-shop2-r1", now=NOW + 2 * MIN)
        self.assertNotIn(("6", "p6-shop2"), self.floor.taskless_goals(self.rec()))

    def test_what_a_task_was_to_prove_is_uncovered_once_the_owner_moves_it(self):
        self.assertEqual(self.closing.of(self.rec()).uncovered("5"), [])
        self.cmd("owner", "set", "p5-t1002-smiths", "goal=p6-shop2")
        self.assertNotIn("list", self.t("p5-t1002-smiths"))
        self.assertEqual(self.closing.of(self.rec()).uncovered("5"), [("p5-shop1", P.R2)])

    def by_hand(self, lists):
        """p5-t1002-smiths sent by a line with no goal named to p6-shop2, the one that comes after p5-shop1."""
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.goals["p6-shop2"]["front"]["after"] = ["[[p5-shop1]]"]
            for g in [g for g in rec.goals if g != "p6-shop2"]:
                rec.goals[g]["front"]["after"] = [a for a in rec.goals[g]["front"].get("after") or [] if "p5-shop1" not in str(a)]
            rec.goals["p5-shop1"]["body"].append({"text": ["carried forward:: [[p5-t1002-smiths]] - later"]})
            rec.tasks["p5-t1002-smiths"]["list"] = {"on": "must", "for": [], "because": "loses data", "by": "planner", "at": NOW}
            if not lists:
                rec.tasks["p5-t1002-smiths"].pop("list")
            rec.phases["p6"].update(opened="2026-12-01", lists=lists)
            self.board._save_many(self.vault, rec, [("goals", g) for g in rec.goals.values()] + [
                ("tasks", rec.tasks["p5-t1002-smiths"]), ("phases", rec.phases["p6"])], "test", NOW, "set", {})
        self.assertEqual(self.closing.of(self.rec()).phase("p5-t1002-smiths"), "6")

    def test_a_task_come_by_hand_keeps_to_the_phase_it_is_worked_in(self):
        self.by_hand({"by": "owner", "at": NOW})
        self.no("stays in phase 6", "planner", "set", "p5-t1002-smiths", "goal=p1-clock1")
        with self.board.locked(self.vault):
            rec = self.rec()
            g = json.loads(json.dumps(rec.goals["p6-shop2"]))
            g.update(id="p5-shop4", note="Board/Goals/p5-shop4.md")
            g["front"].update(id="p5-shop4", after=[])
            self.board._save(self.vault, rec, "goals", g, "test", NOW, "add", {})
        self.cmd("owner", "set", "p5-t1002-smiths", "goal=p5-shop4")
        self.assertEqual(self.t("p5-t1002-smiths")["list"]["on"], "must", "the same phase before and after")

    def test_another_goals_after_takes_no_task_out_of_an_open_phase(self):
        self.by_hand({"by": "owner", "at": NOW})
        self.no("p5-t1002-smiths stays in phase 6", "planner", "set", "p1-clock1", 'after=["[[p5-shop1]]"]')
        self.assertEqual(self.closing.of(self.rec()).phase("p5-t1002-smiths"), "6")
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks["p5-t1002-smiths"]["front"]["state"] = "done"
            self.board._save(self.vault, rec, "tasks", rec.tasks["p5-t1002-smiths"], "test", NOW, "set", {})
        self.cmd("planner", "set", "p1-clock1", 'after=["[[p5-shop1]]"]')
        self.assertEqual(self.closing.of(self.rec()).phase("p5-t1002-smiths"), "6", "built there, it stays there")
        self.assertEqual(self.t("p5-t1002-smiths")["list"]["on"], "must")

    def test_the_owner_s_after_may_take_it_out_and_off_its_list(self):
        self.by_hand({"by": "owner", "at": NOW})
        self.no('"carried forward:: [[p5-t1002-smiths]] - later · to [[p6-shop2]]"', "planner", "set", "p1-clock1", 'after=["[[p5-shop1]]"]')
        self.cmd("owner", "set", "p1-clock1", 'after=["[[p5-shop1]]"]')
        self.assertNotEqual(self.closing.of(self.rec()).phase("p5-t1002-smiths"), "6")
        self.assertNotIn("list", self.t("p5-t1002-smiths"), "the owner may, and it leaves the list it was on")

    def accomplished(self, goal):
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.goals[goal]["front"]["state"] = "working"
            self.board._save(self.vault, rec, "goals", rec.goals[goal], "test", NOW, "set", {})
        self.cmd("owner", "set", goal, "state=accomplished")

    def test_approving_the_lists_leaves_a_task_an_older_line_sends_on_where_it_was_listed(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.phases["p5"]["lists"] = None
            rec.goals["p5-shop1"]["body"].append({"text": ["carried forward:: [[p5-t1002-smiths]] - its last requirement · to [[p6-shop2]]"]})
            self.board._save_many(self.vault, rec, [("phases", rec.phases["p5"]), ("goals", rec.goals["p5-shop1"])], "test", NOW, "set", {})
        self.assertEqual(self.closing.of(self.rec()).phase("p5-t1002-smiths"), "5")
        self.cmd("owner", "lists", "5", "approve")
        self.assertEqual(self.closing.of(self.rec()).phase("p5-t1002-smiths"), "5", "the owner approved it here")
        self.assertEqual(self.t("p5-t1002-smiths")["list"]["on"], "must")

    def sent_on_before_the_lists(self):
        """p5-t1002-smiths not built, and an older line of p5-shop1 sends it to p6-shop2; then the owner approves phase 5's lists."""
        self.line = "carried forward:: [[p5-t1002-smiths]] - its last requirement \u00b7 to [[p6-shop2]]"
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.phases["p5"]["lists"] = None
            rec.goals["p5-shop1"]["body"].append({"text": [self.line]})
            self.board._save_many(self.vault, rec, [("phases", rec.phases["p5"]), ("goals", rec.goals["p5-shop1"])], "test", NOW, "set", {})
        self.cmd("owner", "lists", "5", "approve")

    def test_every_reader_has_it_where_it_is_worked(self):
        import board_source
        import fleetcheck
        self.sent_on_before_the_lists()
        self.assertNotIn(self.line, "\n".join(self.board.body_lines(self.rec().goals["p5-shop1"])))
        self.assertIn("p5-t1002-smiths stays", self.rec().goals["p5-shop1"]["log"][-1])
        d = board_source.Derive.__new__(board_source.Derive)
        d.v = board_source.read_vault(self.vault)
        self.assertEqual(d.home(d.v["tasks"]["p5-t1002-smiths"]), "p5-shop1")
        self.accomplished("p6-shop2")
        self.assertEqual([f for f in fleetcheck.check_vault(self.config(), None) if f["rule"] == "board.accomplished" and "p5-t1002-smiths" in str(f)], [])

    def test_the_monitor_shows_one_built_where_it_was_built(self):
        import board_source
        self.confirmed("p5-t1002-smiths")
        self.sent_on_before_the_lists()
        self.assertEqual(self.t("p5-t1002-smiths")["stays"], "p5-shop1")
        d = board_source.Derive.__new__(board_source.Derive)
        d.v = board_source.read_vault(self.vault)
        self.assertEqual(d.home(d.v["tasks"]["p5-t1002-smiths"]), "p5-shop1")

    def unsigned(self):
        """Phase 5 as it stands before it is signed open: its goals move until then (v2.0.0)."""
        with self.board.locked(self.vault):
            rec = self.rec()
            self.board._save(self.vault, rec, "phases", dict(rec.phases["p5"], opened=None), "test", NOW, "set", {})

    def test_a_line_written_after_the_lists_moves_it_at_once_where_it_says(self):
        self.sent_on_before_the_lists()
        with self.board.locked(self.vault):
            g = json.loads(json.dumps(self.rec().goals["p6-shop2"]))
            g.update(id="p7-shop3", note="Board/Goals/p7-shop3.md")
            g["front"].update(id="p7-shop3", after=[])
            self.board._save(self.vault, self.rec(), "goals", g, "test", NOW, "add", {})
        line = "carried forward:: [[p5-t1002-smiths]] - now \u00b7 to [[p7-shop3]]\n## Requirements"
        self.no("stays in phase 5", "planner", "edit", "p5-shop1", "## Requirements", line)
        self.cmd("owner", "edit", "p5-shop1", "## Requirements", line)
        self.assertEqual(self.closing.of(self.rec()).homes["p5-t1002-smiths"], "p7-shop3")
        self.assertNotIn("list", self.t("p5-t1002-smiths"), "phase 5's list is none of phase 6's")

    def test_it_is_given_on_as_any_other_once_its_goal_has_no_lists(self):
        self.sent_on_before_the_lists()
        self.cmd("owner", "edit", "p5-shop1", "## Requirements", self.line + "\n## Requirements")
        self.assertEqual(self.closing.of(self.rec()).homes["p5-t1002-smiths"], "p6-shop2")
        with self.board.locked(self.vault):
            rec = self.rec()
            eight = dict(rec.phases["p6"], id="p8", number="8")
            self.board._save_many(self.vault, rec, [("phases", eight)], "test", NOW, "set", {})
        self.unsigned()
        self.no("p5-t1002-smiths would come back", "owner", "set", "p5-shop1", "phase=8")
        self.cmd("owner", "edit", "p5-shop1", self.line, "Its last part goes with the shop.")
        self.cmd("owner", "set", "p5-t1002-smiths", "goal=p6-shop2")
        self.cmd("owner", "set", "p5-shop1", "phase=8")
        self.assertEqual(self.closing.of(self.rec()).homes["p5-t1002-smiths"], "p6-shop2")
        self.cmd("owner", "edit", "p6-shop2", "## Requirements", "carried forward:: [[p5-t1002-smiths]] - later \u00b7 to [[p1-clock1]]\n## Requirements")
        self.accomplished("p6-shop2")
        self.assertEqual(self.closing.of(self.rec()).homes["p5-t1002-smiths"], "p1-clock1")

    def test_a_phase_and_an_after_set_together_each_do_what_they_do(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            for g in rec.goals.values():
                g["front"]["after"] = []
            rec.goals["p5-shop1"]["front"]["state"] = "accomplished"
            rec.goals["p5-shop1"]["body"].append({"text": ["carried forward:: [[p5-t1002-smiths]] - later"]})
            seven = dict(rec.phases["p6"], id="p7", number="7")
            self.board._save_many(self.vault, rec, [("goals", g) for g in rec.goals.values()] + [("phases", seven)], "test", NOW, "set", {})
        self.cmd("owner", "set", "p6-shop2", "phase=7", 'after=["[[p5-shop1]]"]')
        self.assertEqual(self.closing.of(self.rec()).homes["p5-t1002-smiths"], "p7-shop2")
        self.assertNotIn("stays", self.t("p5-t1002-smiths"))

    def test_a_goal_moved_into_a_phase_with_lists_keeps_what_it_works_on(self):
        self.sent_on_before_the_lists()
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.phases["p5"]["lists"] = None
            rec.goals["p5-shop1"]["body"].append({"text": [self.line]})
            seven = dict(rec.phases["p6"], id="p7", number="7", opened="2026-12-01", lists={"by": "owner", "at": NOW})
            self.board._save_many(self.vault, rec, [("phases", rec.phases["p5"]), ("goals", rec.goals["p5-shop1"]), ("phases", seven)], "test", NOW, "set", {})
        self.assertEqual(self.closing.of(self.rec()).homes["p5-t1002-smiths"], "p5-shop1")
        self.unsigned()
        self.cmd("owner", "set", "p5-shop1", "phase=7")
        self.assertEqual(self.closing.of(self.rec()).homes["p5-t1002-smiths"], "p7-shop1")
        self.assertEqual(self.t("p5-t1002-smiths")["list"]["on"], "must")

    def test_a_goal_moved_and_signed_off_at_once_gives_on_what_its_lines_carry(self):
        self.sent_on_before_the_lists()
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.phases["p5"]["lists"] = None
            rec.goals["p5-shop1"]["front"]["state"] = "working"
            rec.goals["p5-shop1"]["body"].append({"text": [self.line]})
            seven = dict(rec.phases["p6"], id="p7", number="7", opened="2026-12-01", lists={"by": "owner", "at": NOW})
            self.board._save_many(self.vault, rec, [("phases", rec.phases["p5"]), ("goals", rec.goals["p5-shop1"]), ("phases", seven)], "test", NOW, "set", {})
        self.unsigned()
        self.cmd("owner", "set", "p5-shop1", "phase=7", "state=accomplished")
        self.assertEqual(self.closing.of(self.rec()).homes["p5-t1002-smiths"], "p6-shop2")

    def test_a_goal_moved_into_a_closed_phase_gives_on_what_its_lines_carry(self):
        self.sent_on_before_the_lists()
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.phases["p5"]["lists"] = None
            rec.goals["p5-shop1"]["body"].append({"text": [self.line]})
            four = dict(rec.phases["p6"], id="p4", number="4", opened="2026-12-01", closed="2026-12-02")
            self.board._save_many(self.vault, rec, [("phases", rec.phases["p5"]), ("goals", rec.goals["p5-shop1"]), ("phases", four)], "test", NOW, "set", {})
        self.assertEqual(self.closing.of(self.rec()).homes["p5-t1002-smiths"], "p5-shop1")
        self.unsigned()
        self.cmd("owner", "set", "p5-shop1", "phase=4")
        self.assertEqual(self.closing.of(self.rec()).homes["p5-t1002-smiths"], "p6-shop2")
        self.assertNotIn("list", self.t("p5-t1002-smiths"))

    def test_a_phase_closed_without_lists_gives_a_task_on_off_its_list(self):
        self.sent_on_before_the_lists()
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.phases["p5"]["lists"] = None                         # proposed by the planner, never approved
            rec.goals["p5-shop1"]["body"].append({"text": [self.line]})
            self.board._save_many(self.vault, rec, [("phases", rec.phases["p5"]), ("goals", rec.goals["p5-shop1"])], "test", NOW, "set", {})
        self.assertTrue(self.t("p5-t1002-smiths")["list"])
        self.cmd("owner", "sign", "5", "close")
        self.assertEqual(self.closing.of(self.rec()).phase("p5-t1002-smiths"), "6")
        self.assertNotIn("list", self.t("p5-t1002-smiths"))
        self.assertIn("p5-t1002-smiths", self.closing.of(self.rec()).unlisted("6"))

    def owner_run_carried(self, tid):
        """tid is built, and a line of p5-shop1 sends its owner's run to p6-shop2, in phase 6."""
        self.confirmed(tid)
        with self.board.locked(self.vault):
            rec = self.rec()
            at = next(l for b in rec.goals["p5-shop1"]["body"] for l in b.get("text") or [] if l.startswith("# "))
        self.cmd("planner", "edit", "p5-shop1", at, at + "\n\ncarried forward:: [[%s]] - `%s-r1` waits for the owner's run · to [[p6-shop2]]" % (tid, tid))

    def test_one_built_for_a_must_finish_task_stays_too(self):
        self.board.change(self.vault, "p5-t1002-smiths", {"waits_for": ["[[%s]]" % self.a]}, "planner", NOW)
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks[self.a].pop("list", None)
            self.board._save(self.vault, rec, "tasks", rec.tasks[self.a], "test", NOW, "set", {})
        self.owner_run_carried(self.a)
        self.assertEqual(self.closing.of(self.rec()).phase(self.a), "5")

    def test_one_built_and_carried_before_the_lists_is_named_for_what_it_proved(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.phases["p5"]["lists"] = None
            for t in rec.tasks.values():
                t.pop("list", None)
            self.board._save_many(self.vault, rec, [("phases", rec.phases["p5"])] + [("tasks", t) for t in rec.tasks.values()], "test", NOW, "set", {})
        self.owner_run_carried("p5-t1002-smiths")
        self.assertEqual(self.closing.of(self.rec()).phase("p5-t1002-smiths"), "5", "with no lists it goes once its goal is accomplished")
        self.accomplished("p5-shop1")
        self.assertEqual(self.closing.of(self.rec()).phase("p5-t1002-smiths"), "6")
        self.cmd("planner", "list", "p5-t1002-smiths", "must", "--for", P.R2)
        self.assertEqual(self.closing.of(self.rec()).phase("p5-t1002-smiths"), "5")
        self.assertNotIn(("p5-shop1", P.R2), self.closing.of(self.rec()).uncovered("5"))

    def no_lists_yet(self, lines, **goals):
        """Phase 5 with no lists; p5-t1002-smiths built; the goals' lines on it, and its own goal."""
        self.confirmed("p5-t1002-smiths")
        with self.board.locked(self.vault):
            rec = self.rec()
            for gid, n in goals.items():
                g = json.loads(json.dumps(rec.goals["p6-shop2"]))
                gid = "p%s-%s" % (n, gid.replace("_g", ""))
                g.update(id=gid, note="Board/Goals/%s.md" % gid, body=[{"text": ["", "# %s · another" % gid, "", "## Requirements"]}, {
                    "requirements": [{"id": gid + "-r1", "text": "It holds", "lines": []}]}])
                g["front"].update(id=gid, phase=n, after=[])
                rec.goals[gid] = g
            for giver, to in lines:
                rec.goals[giver]["body"].append({"text": ["carried forward:: [[p5-t1002-smiths]] - what is left · to [[%s]]" % to]})
                rec.goals[giver]["front"]["state"] = "accomplished"       # with no lists a goal gives on only then (v21.11)
            rec.phases["p5"]["lists"] = None
            rec.tasks["p5-t1002-smiths"]["front"]["goal"] = lines[0][0]
            rec.tasks["p5-t1002-smiths"].pop("list")
            self.board._save_many(self.vault, rec, [("phases", rec.phases["p5"]), ("tasks", rec.tasks["p5-t1002-smiths"])] + [
                ("goals", g) for g in rec.goals.values()], "test", NOW, "set", {})

    def test_naming_what_one_proved_leaves_it_under_the_goal_it_was_built_for(self):
        self.no_lists_yet([("p5-shop1", "p5-shop3")], shop_g3="5")
        self.cmd("planner", "list", "p5-t1002-smiths", "must", "--for", "p5-shop3-r1")
        self.assertEqual(self.closing.of(self.rec()).homes["p5-t1002-smiths"], "p5-shop3")

    def test_one_carried_in_and_then_on_is_named_for_the_phase_it_was_built_in(self):
        self.no_lists_yet([("p4-shop0", "p5-shop1"), ("p5-shop1", "p6-shop2")], shop_g0="4")
        self.assertEqual(self.closing.of(self.rec()).homes["p5-t1002-smiths"], "p6-shop2")
        self.cmd("planner", "list", "p5-t1002-smiths", "must", "--for", P.R2)
        self.assertEqual(self.closing.of(self.rec()).homes["p5-t1002-smiths"], "p5-shop1")

    def test_one_listed_for_an_open_phase_is_not_named_out_of_it(self):
        self.owner_run_carried("p5-t1002-smiths")
        before = self.t("p5-t1002-smiths")
        self.no("is no requirement of a goal of phase 5", "planner", "list", "p5-t1002-smiths", "must", "--for", "p6-shop2-r1")
        self.assertEqual(self.t("p5-t1002-smiths"), before)

    def test_one_the_kit_listed_where_it_was_sent_is_named_for_where_it_was_built(self):
        self.no_lists_yet([("p5-shop1", "p6-shop2")])
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks["p5-t1002-smiths"]["list"] = {"on": "must", "for": [], "because": None, "by": "kit", "at": NOW, "before": True}
            rec.phases["p6"].update(opened="2026-12-01", lists={"by": "owner", "at": NOW})
            self.board._save_many(self.vault, rec, [("tasks", rec.tasks["p5-t1002-smiths"]), ("phases", rec.phases["p6"])], "test", NOW, "set", {})
        self.cmd("planner", "list", "p5-t1002-smiths", "must", "--for", P.R2)
        self.assertEqual(self.closing.of(self.rec()).homes["p5-t1002-smiths"], "p5-shop1")
        self.no("is no requirement of a goal of phase 5", "planner", "list", "p5-t1002-smiths", "must", "--for", "p6-shop2-r1")

    def test_the_lists_proposed_are_read_as_they_will_be(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.phases["p5"]["lists"] = None
            rec.tasks[self.b].pop("list")
            self.board._save_many(self.vault, rec, [("phases", rec.phases["p5"]), ("tasks", rec.tasks[self.b])], "test", NOW, "set", {})
        self.cmd("owner", "lists", "5", "propose")
        said = self.cmd("owner", "lists", "5")
        self.assertIn("punch list · %s · planned" % self.a, said)
        self.assertIn("on neither list · %s · planned" % self.b, said)
        self.assertIn("must finish · p5-t1002-smiths · planned · for " + P.R2, said)
        self.cmd("planner", "list", self.b, "punch")
        def kinds(text):
            return [l for l in text.split("\n") if "-t10" in l and " · " in l]

        before = kinds(self.cmd("owner", "lists", "5"))
        self.cmd("owner", "lists", "5", "approve")
        self.assertEqual(kinds(self.cmd("owner", "lists", "5")), before)

    def test_with_nothing_proposed_what_a_close_brought_changes_no_word_of_the_lists(self):
        self.closed_with_a_gap()
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.phases["p6"].update(opened="2026-12-01")
            self.board._save(self.vault, rec, "phases", rec.phases["p6"], "test", NOW, "set", {})
        said = self.cmd("owner", "lists", "6")
        self.assertIn("every task counts as must-finish", said)
        self.assertIn("must finish · " + self.a, said)
        self.assertNotIn("on neither list", said)
        self.assertNotIn("waits on it", said)

    def test_a_punch_list_task_built_before_the_approval_is_shown_as_one(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.phases["p5"].update(lists=None, asked=NOW)
            rec.tasks[self.a]["front"]["state"] = "done"
            self.board._save_many(self.vault, rec, [("phases", rec.phases["p5"]), ("tasks", rec.tasks[self.a])], "test", NOW, "set", {})
        self.assertIn("punch list · %s · done" % self.a, self.cmd("owner", "lists", "5"))

    def test_gaps_for_each_requirement_count_the_punch_list_s_too(self):
        import work_source
        self.cmd("planner", "gap", "add", "5", "task", "which of the two?", "--holds", self.b)

        def per():
            doc = work_source.work(self.rec(), [], NOW, owners=("owner",), vault="keeper", agents={}, costs={})
            p = next(p for p in doc["phases"] if p["number"] == "5")
            return p["gaps"]["build_per_requirement"], p["requirements"]
        with_lists, counted = per()
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.phases["p5"]["lists"] = None
            self.board._save(self.vault, rec, "phases", rec.phases["p5"], "test", NOW, "set", {})
        none, every = per()
        self.assertGreater(every, counted)
        self.assertTrue(none)
        self.assertEqual(with_lists, none)

    def test_a_spec_change_names_the_task_that_carries_it_now(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            reqs = next(b["requirements"] for b in rec.tasks[self.a]["body"] if "requirements" in b)
            next(r for r in reqs if "id" in r).update(id="cart-r3", text="", spec=True)
            rec.tasks[self.a]["left"] = {"how": "moved", "to": "p6-t1009-smiths", "why": "x", "by": "planner", "at": NOW}
            self.assertEqual(self.floor.carriers(rec, ["cart-r3"]), {"cart-r3": ["p6-t1009-smiths"]})
            rec.tasks[self.a]["left"].update(how="dropped", to=None)
            self.assertEqual(self.floor.carriers(rec, ["cart-r3"]), {"cart-r3": []})

    def test_every_uncovered_requirement_is_told_of(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            reqs = next(b["requirements"] for b in rec.goals["p5-shop1"]["body"] if "requirements" in b)
            reqs += [{"id": "p5-shop1-r%d" % n, "text": "Another", "lines": []} for n in range(30, 45)]
            self.board._save(self.vault, rec, "goals", rec.goals["p5-shop1"], "test", NOW, "set", {})
        job = next(j for j in self.closing.planner_jobs(self.rec()) if j["about"] == "uncovered")
        self.assertIn("and 3 more (all: `factory board lists 5`)", job["what"])
        said = self.cmd("planner", "lists", "5")
        self.assertIn("p5-shop1-r44", said)

    def test_with_no_lists_a_goal_whose_built_tasks_are_all_sent_on_is_ready(self):
        for t in [t for t, x in self.rec().tasks.items() if self.board._goal_of(x) == "p5-shop1" and t != "p5-t1002-smiths"]:
            with self.board.locked(self.vault):
                rec = self.rec()
                rec.tasks[t]["front"]["goal"] = "p6-shop2"
                self.board._save(self.vault, rec, "tasks", rec.tasks[t], "test", NOW, "set", {})
        self.no_lists_yet([("p5-shop1", "p6-shop2")])
        self.assertEqual(self.closing.of(self.rec()).homes["p5-t1002-smiths"], "p6-shop2")
        self.assertTrue(self.closing.of(self.rec()).goal_met("p5-shop1"))

    def test_a_goal_written_as_a_link_is_refused_in_words(self):
        for who in ("planner", "owner"):
            self.no("goal: one value, not a list", who, "set", "p5-t1002-smiths", "goal=[[p5-shop1]]")

    def test_a_built_task_whose_owner_s_run_goes_to_a_later_goal_stays_where_it_was_built(self):
        self.confirmed("p5-t1002-smiths")
        before = self.closing.of(self.rec()).uncovered("5")
        goal = self.board.render(self.rec().goals["p5-shop1"]).split("\n")
        line = next(l for l in goal if l.startswith("- ") and l.endswith("^" + P.R1))
        self.cmd("planner", "edit", "p5-shop1", line, line + "\n\ncarried forward:: [[p5-t1002-smiths]] - `t1002-r1` waits for the owner's run · to [[p6-shop2]]")
        self.assertEqual(self.closing.of(self.rec()).uncovered("5"), before)
        self.assertEqual(self.closing.of(self.rec()).phase("p5-t1002-smiths"), "5")
        self.assertEqual(self.floor.carried_home(self.config()).get("p5-t1002-smiths"), "p6-shop2", "the vault check reads the line as before")

    def older_line(self, where="text", line="carried forward:: [[%s]] - later"):
        """A line in p5-shop1's note, above its requirements, below the last of them, or under one."""
        with self.board.locked(self.vault):
            rec = self.rec()
            for g in rec.goals:
                rec.goals[g]["front"]["after"] = [a for a in rec.goals[g]["front"].get("after") or [] if "p5-shop1" not in str(a)]
            body, line = rec.goals["p5-shop1"]["body"], line % self.a
            reqs = next(b["requirements"] for b in body if "requirements" in b)
            if where == "text":
                body.append({"text": [line, "a line that stays"]})
            elif where == "below":
                reqs += [{"raw": line}, {"raw": "a line that stays"}]
            else:
                next(r for r in reqs if "id" in r)["lines"] += ["  " + line, "  a line that stays"]
            self.board._save_many(self.vault, rec, [("goals", g) for g in rec.goals.values()], "test", NOW, "set", {})

    def read_alike(self, goal):
        """Where the record says the task is worked, and where the notes say it."""
        self.assertEqual(self.closing.of(self.rec()).homes[self.a], goal)
        self.assertEqual(self.floor.carried_home(self.config()).get(self.a), goal)

    def test_the_close_carries_a_task_an_older_line_sent_nowhere(self):
        self.older_line()
        self.closed_with_a_gap()
        self.read_alike("p6-shop2")
        text = json.dumps(self.rec().goals["p5-shop1"]["body"])
        self.assertNotIn("- later", text)
        self.assertIn("a line that stays", text)

    def test_the_close_carries_it_with_the_older_line_among_the_requirements(self):
        for where in ("below", "under"):
            self.older_line(where)
        self.closed_with_a_gap()
        self.read_alike("p6-shop2")
        text = json.dumps(self.rec().goals["p5-shop1"]["body"])
        self.assertNotIn("- later", text)
        self.assertEqual(text.count("a line that stays"), 2)

    def test_a_line_among_the_requirements_is_read_as_any_other(self):
        self.older_line("below", "carried forward:: [[%s]] - later · to [[p6-shop2]]")
        self.read_alike("p6-shop2")

    def test_an_after_refused_for_an_older_line_says_how_to_clear_it(self):
        self.older_line()
        line = "carried forward:: [[%s]] - later" % self.a
        self.no('take that line off first, `factory board edit p5-shop1 "%s" ""`' % line, "planner", "set", "p6-shop2", 'after=["[[p5-shop1]]"]')
        self.cmd("planner", "edit", "p5-shop1", line, "")
        self.cmd("planner", "set", "p6-shop2", 'after=["[[p5-shop1]]"]')

    def test_one_carried_and_made_must_finish_is_not_dropped(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks["p5-t1002-smiths"].update(carried=[{"from": "5", "at": NOW - 9}], list={
                "on": "must", "for": [P.R2], "because": None, "by": "planner", "at": NOW})
            rec.phases["p5"].update(lists=None)
            self.board._save_many(self.vault, rec, [("tasks", rec.tasks["p5-t1002-smiths"]), ("phases", rec.phases["p5"])], "test", NOW, "set", {})
        self.no("only a punch-list task", "planner", "drop", "p5-t1002-smiths", "--why", "not wanted")
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks["p5-t1002-smiths"]["left"] = {"how": "dropped", "to": None, "why": "x", "by": "planner", "at": NOW}
            self.board._save(self.vault, rec, "tasks", rec.tasks["p5-t1002-smiths"], "test", NOW, "set", {})
        self.assertIn(("p5-shop1", P.R2), self.closing.of(self.rec()).uncovered("5"), "what left the list proves nothing")

    def test_in_a_phase_with_no_lists_one_come_by_hand_is_as_any_other(self):
        import inspections
        self.by_hand(None)
        self.no("in a phase with no lists", "planner", "drop", "p5-t1002-smiths", "--why", "not wanted")
        fault = {"requirement": None, "question": "exercises", "where": "a.py:1", "what": "it checks the name only"}
        item = inspections._task_for(self.rec(), {"id": "x", "task": "p5-t1002-smiths"}, fault, [])
        self.assertNotIn("list", item, "the planner is asked to list it")

    def test_a_carried_task_is_not_moved_by_its_goal_s_name(self):
        self.closed_with_a_gap()
        self.no("is worked there, so its `goal` moves nothing", "planner", "set", self.a, "goal=p5-shop1")
        self.no("factory board edit p5-shop1", "owner", "set", self.a, "goal=p5-shop1")
        self.cmd("owner", "set", self.a, "goal=p1-clock1")            # no line of that goal sends it on
        self.assertEqual(self.closing.of(self.rec()).homes[self.a], "p1-clock1")

    def test_what_left_the_list_is_no_task_done_on_efficiency(self):
        import efficiency_records
        self.cmd("planner", "drop", self.a, "--why", "nobody will use it")
        self.assertEqual(self.t(self.a)["front"]["state"], "done")
        got = efficiency_records.read(self.vault, os.path.join(self.root, "mail"), os.path.join(self.root, "runs"), {},
                                      "owner", {})
        done = [x["task"] for x in got["tasks_done"]]
        self.assertNotIn(self.a, done)


if __name__ == "__main__":
    unittest.main()
