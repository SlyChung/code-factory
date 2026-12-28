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
        self.cmd("planner", "carry", "5", "--to", "shop-g2")
        self.cmd("owner", "sign", "5", "close", "--confirm")
        return oid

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
        self.assertEqual(self.closing.of(self.rec()).phase("shop-t2"), "5", "worked where it is while that goal works (v21.11)")
        self.accomplished("shop-g1")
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

    def test_another_goals_after_takes_no_task_out_of_an_open_phase(self):
        self.by_hand({"by": "owner", "at": NOW})
        self.no("shop-t2 stays in phase 6", "planner", "set", "clock-g1", 'after=["[[shop-g1]]"]')
        self.assertEqual(self.closing.of(self.rec()).phase("shop-t2"), "6")
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks["shop-t2"]["front"]["state"] = "done"
            self.board._save(self.vault, rec, "tasks", rec.tasks["shop-t2"], "test", NOW, "set", {})
        self.cmd("planner", "set", "clock-g1", 'after=["[[shop-g1]]"]')
        self.assertEqual(self.closing.of(self.rec()).phase("shop-t2"), "6", "built there, it stays there")
        self.assertEqual(self.t("shop-t2")["list"]["on"], "must")

    def test_the_owner_s_after_may_take_it_out_and_off_its_list(self):
        self.by_hand({"by": "owner", "at": NOW})
        self.no('"carried forward:: [[shop-t2]] - later · to [[shop-g2]]"', "planner", "set", "clock-g1", 'after=["[[shop-g1]]"]')
        self.cmd("owner", "set", "clock-g1", 'after=["[[shop-g1]]"]')
        self.assertNotEqual(self.closing.of(self.rec()).phase("shop-t2"), "6")
        self.assertNotIn("list", self.t("shop-t2"), "the owner may, and it leaves the list it was on")

    def accomplished(self, goal):
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.goals[goal]["front"]["state"] = "working"
            self.board._save(self.vault, rec, "goals", rec.goals[goal], "test", NOW, "set", {})
        self.cmd("owner", "set", goal, "state=accomplished")

    def test_approving_the_lists_leaves_a_task_an_older_line_sends_on_where_it_was_listed(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.phases["phase-5"]["lists"] = None
            rec.goals["shop-g1"]["body"].append({"text": ["carried forward:: [[shop-t2]] - its last requirement · to [[shop-g2]]"]})
            self.board._save_many(self.vault, rec, [("phases", rec.phases["phase-5"]), ("goals", rec.goals["shop-g1"])], "test", NOW, "set", {})
        self.assertEqual(self.closing.of(self.rec()).phase("shop-t2"), "5")
        self.cmd("owner", "lists", "5", "approve")
        self.assertEqual(self.closing.of(self.rec()).phase("shop-t2"), "5", "the owner approved it here")
        self.assertEqual(self.t("shop-t2")["list"]["on"], "must")

    def sent_on_before_the_lists(self):
        """shop-t2 not built, and an older line of shop-g1 sends it to shop-g2; then the owner approves phase 5's lists."""
        self.line = "carried forward:: [[shop-t2]] - its last requirement \u00b7 to [[shop-g2]]"
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.phases["phase-5"]["lists"] = None
            rec.goals["shop-g1"]["body"].append({"text": [self.line]})
            self.board._save_many(self.vault, rec, [("phases", rec.phases["phase-5"]), ("goals", rec.goals["shop-g1"])], "test", NOW, "set", {})
        self.cmd("owner", "lists", "5", "approve")

    def test_every_reader_has_it_where_it_is_worked(self):
        import board_source
        import fleetcheck
        self.sent_on_before_the_lists()
        self.assertNotIn(self.line, "\n".join(self.board.body_lines(self.rec().goals["shop-g1"])))
        self.assertIn("shop-t2 stays", self.rec().goals["shop-g1"]["log"][-1])
        d = board_source.Derive.__new__(board_source.Derive)
        d.v = board_source.read_vault(self.vault)
        self.assertEqual(d.home(d.v["tasks"]["shop-t2"]), "shop-g1")
        self.accomplished("shop-g2")
        self.assertEqual([f for f in fleetcheck.check_vault(self.config(), None) if f["rule"] == "board.accomplished" and "shop-t2" in str(f)], [])

    def test_the_monitor_shows_one_built_where_it_was_built(self):
        import board_source
        self.confirmed("shop-t2")
        self.sent_on_before_the_lists()
        self.assertEqual(self.t("shop-t2")["stays"], "shop-g1")
        d = board_source.Derive.__new__(board_source.Derive)
        d.v = board_source.read_vault(self.vault)
        self.assertEqual(d.home(d.v["tasks"]["shop-t2"]), "shop-g1")

    def test_a_line_written_after_the_lists_moves_it_at_once_where_it_says(self):
        self.sent_on_before_the_lists()
        with self.board.locked(self.vault):
            g = json.loads(json.dumps(self.rec().goals["shop-g2"]))
            g.update(id="shop-g3", note="Board/Goals/shop-g3.md")
            g["front"].update(id="shop-g3", after=[])
            self.board._save(self.vault, self.rec(), "goals", g, "test", NOW, "add", {})
        line = "carried forward:: [[shop-t2]] - now \u00b7 to [[shop-g3]]\n## Requirements"
        self.no("stays in phase 5", "planner", "edit", "shop-g1", "## Requirements", line)
        self.cmd("owner", "edit", "shop-g1", "## Requirements", line)
        self.assertEqual(self.closing.of(self.rec()).homes["shop-t2"], "shop-g3")
        self.assertNotIn("list", self.t("shop-t2"), "phase 5's list is none of phase 6's")

    def test_it_is_given_on_as_any_other_once_its_goal_has_no_lists(self):
        self.sent_on_before_the_lists()
        self.cmd("owner", "edit", "shop-g1", "## Requirements", self.line + "\n## Requirements")
        self.assertEqual(self.closing.of(self.rec()).homes["shop-t2"], "shop-g2")
        with self.board.locked(self.vault):
            rec = self.rec()
            eight = dict(rec.phases["phase-6"], id="phase-8", number="8", order=8.0)
            self.board._save_many(self.vault, rec, [("phases", eight)], "test", NOW, "set", {})
        self.no("shop-t2 would come back", "owner", "set", "shop-g1", "phase=8")
        self.cmd("owner", "edit", "shop-g1", self.line, "Its last part goes with the shop.")
        self.cmd("owner", "set", "shop-t2", "goal=shop-g2")
        self.cmd("owner", "set", "shop-g1", "phase=8")
        self.assertEqual(self.closing.of(self.rec()).homes["shop-t2"], "shop-g2")
        self.cmd("owner", "edit", "shop-g2", "## Requirements", "carried forward:: [[shop-t2]] - later \u00b7 to [[clock-g1]]\n## Requirements")
        self.accomplished("shop-g2")
        self.assertEqual(self.closing.of(self.rec()).homes["shop-t2"], "clock-g1")

    def test_a_phase_and_an_after_set_together_each_do_what_they_do(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            for g in rec.goals.values():
                g["front"]["after"] = []
            rec.goals["shop-g1"]["front"]["state"] = "accomplished"
            rec.goals["shop-g1"]["body"].append({"text": ["carried forward:: [[shop-t2]] - later"]})
            seven = dict(rec.phases["phase-6"], id="phase-7", number="7", order=7.0)
            self.board._save_many(self.vault, rec, [("goals", g) for g in rec.goals.values()] + [("phases", seven)], "test", NOW, "set", {})
        self.cmd("owner", "set", "shop-g2", "phase=7", 'after=["[[shop-g1]]"]')
        self.assertEqual(self.closing.of(self.rec()).homes["shop-t2"], "shop-g2")
        self.assertNotIn("stays", self.t("shop-t2"))

    def test_a_goal_moved_into_a_phase_with_lists_keeps_what_it_works_on(self):
        self.sent_on_before_the_lists()
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.phases["phase-5"]["lists"] = None
            rec.goals["shop-g1"]["body"].append({"text": [self.line]})
            seven = dict(rec.phases["phase-6"], id="phase-7", number="7", order=7.0, opened="2026-12-01", lists={"by": "owner", "at": NOW})
            self.board._save_many(self.vault, rec, [("phases", rec.phases["phase-5"]), ("goals", rec.goals["shop-g1"]), ("phases", seven)], "test", NOW, "set", {})
        self.assertEqual(self.closing.of(self.rec()).homes["shop-t2"], "shop-g1")
        self.cmd("owner", "set", "shop-g1", "phase=7")
        self.assertEqual(self.closing.of(self.rec()).homes["shop-t2"], "shop-g1")
        self.assertEqual(self.t("shop-t2")["list"]["on"], "must")

    def test_a_goal_moved_and_signed_off_at_once_gives_on_what_its_lines_carry(self):
        self.sent_on_before_the_lists()
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.phases["phase-5"]["lists"] = None
            rec.goals["shop-g1"]["front"]["state"] = "working"
            rec.goals["shop-g1"]["body"].append({"text": [self.line]})
            seven = dict(rec.phases["phase-6"], id="phase-7", number="7", order=7.0, opened="2026-12-01", lists={"by": "owner", "at": NOW})
            self.board._save_many(self.vault, rec, [("phases", rec.phases["phase-5"]), ("goals", rec.goals["shop-g1"]), ("phases", seven)], "test", NOW, "set", {})
        self.cmd("owner", "set", "shop-g1", "phase=7", "state=accomplished")
        self.assertEqual(self.closing.of(self.rec()).homes["shop-t2"], "shop-g2")

    def test_a_goal_moved_into_a_closed_phase_gives_on_what_its_lines_carry(self):
        self.sent_on_before_the_lists()
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.phases["phase-5"]["lists"] = None
            rec.goals["shop-g1"]["body"].append({"text": [self.line]})
            four = dict(rec.phases["phase-6"], id="phase-4", number="4", order=4.0, opened="2026-12-01", closed="2026-12-02")
            self.board._save_many(self.vault, rec, [("phases", rec.phases["phase-5"]), ("goals", rec.goals["shop-g1"]), ("phases", four)], "test", NOW, "set", {})
        self.assertEqual(self.closing.of(self.rec()).homes["shop-t2"], "shop-g1")
        self.cmd("owner", "set", "shop-g1", "phase=4")
        self.assertEqual(self.closing.of(self.rec()).homes["shop-t2"], "shop-g2")
        self.assertNotIn("list", self.t("shop-t2"))

    def test_a_phase_closed_without_lists_gives_a_task_on_off_its_list(self):
        self.sent_on_before_the_lists()
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.phases["phase-5"]["lists"] = None                         # proposed by the planner, never approved
            rec.goals["shop-g1"]["body"].append({"text": [self.line]})
            self.board._save_many(self.vault, rec, [("phases", rec.phases["phase-5"]), ("goals", rec.goals["shop-g1"])], "test", NOW, "set", {})
        self.assertTrue(self.t("shop-t2")["list"])
        self.cmd("owner", "sign", "5", "close")
        self.assertEqual(self.closing.of(self.rec()).phase("shop-t2"), "6")
        self.assertNotIn("list", self.t("shop-t2"))
        self.assertIn("shop-t2", self.closing.of(self.rec()).unlisted("6"))

    def owner_run_carried(self, tid):
        """tid is built, and a line of shop-g1 sends its owner's run to shop-g2, in phase 6."""
        self.confirmed(tid)
        with self.board.locked(self.vault):
            rec = self.rec()
            at = next(l for b in rec.goals["shop-g1"]["body"] for l in b.get("text") or [] if l.startswith("# "))
        self.cmd("planner", "edit", "shop-g1", at, at + "\n\ncarried forward:: [[%s]] - `%s-r1` waits for the owner's run · to [[shop-g2]]" % (tid, tid))

    def test_one_built_for_a_must_finish_task_stays_too(self):
        self.board.change(self.vault, "shop-t2", {"waits_for": ["[[%s]]" % self.a]}, "planner", NOW)
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks[self.a].pop("list", None)
            self.board._save(self.vault, rec, "tasks", rec.tasks[self.a], "test", NOW, "set", {})
        self.owner_run_carried(self.a)
        self.assertEqual(self.closing.of(self.rec()).phase(self.a), "5")

    def test_one_built_and_carried_before_the_lists_is_named_for_what_it_proved(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.phases["phase-5"]["lists"] = None
            for t in rec.tasks.values():
                t.pop("list", None)
            self.board._save_many(self.vault, rec, [("phases", rec.phases["phase-5"])] + [("tasks", t) for t in rec.tasks.values()], "test", NOW, "set", {})
        self.owner_run_carried("shop-t2")
        self.assertEqual(self.closing.of(self.rec()).phase("shop-t2"), "5", "with no lists it goes once its goal is accomplished")
        self.accomplished("shop-g1")
        self.assertEqual(self.closing.of(self.rec()).phase("shop-t2"), "6")
        self.cmd("planner", "list", "shop-t2", "must", "--for", P.R2)
        self.assertEqual(self.closing.of(self.rec()).phase("shop-t2"), "5")
        self.assertNotIn(("shop-g1", P.R2), self.closing.of(self.rec()).uncovered("5"))

    def no_lists_yet(self, lines, **goals):
        """Phase 5 with no lists; shop-t2 built; the goals' lines on it, and its own goal."""
        self.confirmed("shop-t2")
        with self.board.locked(self.vault):
            rec = self.rec()
            for gid, n in goals.items():
                g = json.loads(json.dumps(rec.goals["shop-g2"]))
                gid = gid.replace("_", "-")
                g.update(id=gid, note="Board/Goals/%s.md" % gid, body=[{"text": ["", "# %s · another" % gid, "", "## Requirements"]}, {
                    "requirements": [{"id": gid + "-r1", "text": "It holds", "lines": []}]}])
                g["front"].update(id=gid, phase=n, after=[])
                rec.goals[gid] = g
            for giver, to in lines:
                rec.goals[giver]["body"].append({"text": ["carried forward:: [[shop-t2]] - what is left · to [[%s]]" % to]})
                rec.goals[giver]["front"]["state"] = "accomplished"       # with no lists a goal gives on only then (v21.11)
            rec.phases["phase-5"]["lists"] = None
            rec.tasks["shop-t2"]["front"]["goal"] = lines[0][0]
            rec.tasks["shop-t2"].pop("list")
            self.board._save_many(self.vault, rec, [("phases", rec.phases["phase-5"]), ("tasks", rec.tasks["shop-t2"])] + [
                ("goals", g) for g in rec.goals.values()], "test", NOW, "set", {})

    def test_naming_what_one_proved_leaves_it_under_the_goal_it_was_built_for(self):
        self.no_lists_yet([("shop-g1", "shop-g3")], shop_g3="5")
        self.cmd("planner", "list", "shop-t2", "must", "--for", "shop-g3-r1")
        self.assertEqual(self.closing.of(self.rec()).homes["shop-t2"], "shop-g3")

    def test_one_carried_in_and_then_on_is_named_for_the_phase_it_was_built_in(self):
        self.no_lists_yet([("shop-g0", "shop-g1"), ("shop-g1", "shop-g2")], shop_g0="4")
        self.assertEqual(self.closing.of(self.rec()).homes["shop-t2"], "shop-g2")
        self.cmd("planner", "list", "shop-t2", "must", "--for", P.R2)
        self.assertEqual(self.closing.of(self.rec()).homes["shop-t2"], "shop-g1")

    def test_one_listed_for_an_open_phase_is_not_named_out_of_it(self):
        self.owner_run_carried("shop-t2")
        before = self.t("shop-t2")
        self.no("is no requirement of a goal of phase 5", "planner", "list", "shop-t2", "must", "--for", "shop-g2-r1")
        self.assertEqual(self.t("shop-t2"), before)

    def test_one_the_kit_listed_where_it_was_sent_is_named_for_where_it_was_built(self):
        self.no_lists_yet([("shop-g1", "shop-g2")])
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks["shop-t2"]["list"] = {"on": "must", "for": [], "because": None, "by": "kit", "at": NOW, "before": True}
            rec.phases["phase-6"].update(opened="2026-12-01", lists={"by": "owner", "at": NOW})
            self.board._save_many(self.vault, rec, [("tasks", rec.tasks["shop-t2"]), ("phases", rec.phases["phase-6"])], "test", NOW, "set", {})
        self.cmd("planner", "list", "shop-t2", "must", "--for", P.R2)
        self.assertEqual(self.closing.of(self.rec()).homes["shop-t2"], "shop-g1")
        self.no("is no requirement of a goal of phase 5", "planner", "list", "shop-t2", "must", "--for", "shop-g2-r1")

    def test_the_lists_proposed_are_read_as_they_will_be(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.phases["phase-5"]["lists"] = None
            rec.tasks[self.b].pop("list")
            self.board._save_many(self.vault, rec, [("phases", rec.phases["phase-5"]), ("tasks", rec.tasks[self.b])], "test", NOW, "set", {})
        self.cmd("owner", "lists", "5", "propose")
        said = self.cmd("owner", "lists", "5")
        self.assertIn("punch list · %s · planned" % self.a, said)
        self.assertIn("on neither list · %s · planned" % self.b, said)
        self.assertIn("must finish · shop-t2 · planned · for " + P.R2, said)
        self.cmd("planner", "list", self.b, "punch")
        def kinds(text):
            return [l for l in text.split("\n") if " · shop-t" in l]

        before = kinds(self.cmd("owner", "lists", "5"))
        self.cmd("owner", "lists", "5", "approve")
        self.assertEqual(kinds(self.cmd("owner", "lists", "5")), before)

    def test_with_nothing_proposed_what_a_close_brought_changes_no_word_of_the_lists(self):
        self.closed_with_a_gap()
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.phases["phase-6"].update(opened="2026-12-01")
            self.board._save(self.vault, rec, "phases", rec.phases["phase-6"], "test", NOW, "set", {})
        said = self.cmd("owner", "lists", "6")
        self.assertIn("every task counts as must-finish", said)
        self.assertIn("must finish · " + self.a, said)
        self.assertNotIn("on neither list", said)
        self.assertNotIn("waits on it", said)

    def test_a_punch_list_task_built_before_the_approval_is_shown_as_one(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.phases["phase-5"].update(lists=None, asked=NOW)
            rec.tasks[self.a]["front"]["state"] = "done"
            self.board._save_many(self.vault, rec, [("phases", rec.phases["phase-5"]), ("tasks", rec.tasks[self.a])], "test", NOW, "set", {})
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
            rec.phases["phase-5"]["lists"] = None
            self.board._save(self.vault, rec, "phases", rec.phases["phase-5"], "test", NOW, "set", {})
        none, every = per()
        self.assertGreater(every, counted)
        self.assertTrue(none)
        self.assertEqual(with_lists, none)

    def test_a_spec_change_names_the_task_that_carries_it_now(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            reqs = next(b["requirements"] for b in rec.tasks[self.a]["body"] if "requirements" in b)
            next(r for r in reqs if "id" in r)["lines"].append("  spec:: ^cart-r3")
            rec.tasks[self.a]["left"] = {"how": "moved", "to": "shop-t9", "why": "x", "by": "planner", "at": NOW}
            self.assertEqual(self.floor.carriers(rec, ["cart-r3"]), {"cart-r3": ["shop-t9"]})
            rec.tasks[self.a]["left"].update(how="dropped", to=None)
            self.assertEqual(self.floor.carriers(rec, ["cart-r3"]), {"cart-r3": []})

    def test_every_uncovered_requirement_is_told_of(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            reqs = next(b["requirements"] for b in rec.goals["shop-g1"]["body"] if "requirements" in b)
            reqs += [{"id": "shop-g1-r%d" % n, "text": "Another", "lines": []} for n in range(30, 45)]
            self.board._save(self.vault, rec, "goals", rec.goals["shop-g1"], "test", NOW, "set", {})
        job = next(j for j in self.closing.planner_jobs(self.rec()) if j["about"] == "uncovered")
        self.assertIn("and 3 more (all: `factory board lists 5`)", job["what"])
        said = self.cmd("planner", "lists", "5")
        self.assertIn("shop-g1-r44", said)

    def test_with_no_lists_a_goal_whose_built_tasks_are_all_sent_on_is_ready(self):
        for t in [t for t, x in self.rec().tasks.items() if self.board._goal_of(x) == "shop-g1" and t != "shop-t2"]:
            with self.board.locked(self.vault):
                rec = self.rec()
                rec.tasks[t]["front"]["goal"] = "shop-g2"
                self.board._save(self.vault, rec, "tasks", rec.tasks[t], "test", NOW, "set", {})
        self.no_lists_yet([("shop-g1", "shop-g2")])
        self.assertEqual(self.closing.of(self.rec()).homes["shop-t2"], "shop-g2")
        self.assertTrue(self.closing.of(self.rec()).goal_met("shop-g1"))

    def test_a_goal_written_as_a_link_is_refused_in_words(self):
        for who in ("planner", "owner"):
            self.no("goal: one value, not a list", who, "set", "shop-t2", "goal=[[shop-g1]]")

    def test_a_built_task_whose_owner_s_run_goes_to_a_later_goal_stays_where_it_was_built(self):
        self.confirmed("shop-t2")
        before = self.closing.of(self.rec()).uncovered("5")
        goal = self.board.render(self.rec().goals["shop-g1"]).split("\n")
        line = next(l for l in goal if l.startswith("- ") and l.endswith("^" + P.R1))
        self.cmd("planner", "edit", "shop-g1", line, line + "\n\ncarried forward:: [[shop-t2]] - `shop-t2-r1` waits for the owner's run · to [[shop-g2]]")
        self.assertEqual(self.closing.of(self.rec()).uncovered("5"), before)
        self.assertEqual(self.closing.of(self.rec()).phase("shop-t2"), "5")
        self.assertEqual(self.floor.carried_home(self.config()).get("shop-t2"), "shop-g2", "the vault check reads the line as before")

    def older_line(self, where="text", line="carried forward:: [[%s]] - later"):
        """A line in shop-g1's note, above its requirements, below the last of them, or under one."""
        with self.board.locked(self.vault):
            rec = self.rec()
            for g in rec.goals:
                rec.goals[g]["front"]["after"] = [a for a in rec.goals[g]["front"].get("after") or [] if "shop-g1" not in str(a)]
            body, line = rec.goals["shop-g1"]["body"], line % self.a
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
        self.read_alike("shop-g2")
        text = json.dumps(self.rec().goals["shop-g1"]["body"])
        self.assertNotIn("- later", text)
        self.assertIn("a line that stays", text)

    def test_the_close_carries_it_with_the_older_line_among_the_requirements(self):
        for where in ("below", "under"):
            self.older_line(where)
        self.closed_with_a_gap()
        self.read_alike("shop-g2")
        text = json.dumps(self.rec().goals["shop-g1"]["body"])
        self.assertNotIn("- later", text)
        self.assertEqual(text.count("a line that stays"), 2)

    def test_a_line_among_the_requirements_is_read_as_any_other(self):
        self.older_line("below", "carried forward:: [[%s]] - later · to [[shop-g2]]")
        self.read_alike("shop-g2")

    def test_an_after_refused_for_an_older_line_says_how_to_clear_it(self):
        self.older_line()
        line = "carried forward:: [[%s]] - later" % self.a
        self.no('take that line off first, `factory board edit shop-g1 "%s" ""`' % line, "planner", "set", "shop-g2", 'after=["[[shop-g1]]"]')
        self.cmd("planner", "edit", "shop-g1", line, "")
        self.cmd("planner", "set", "shop-g2", 'after=["[[shop-g1]]"]')

    def test_one_carried_and_made_must_finish_is_not_dropped(self):
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks["shop-t2"].update(carried=[{"from": "5", "at": NOW - 9}], list={
                "on": "must", "for": [P.R2], "because": None, "by": "planner", "at": NOW})
            rec.phases["phase-5"].update(lists=None)
            self.board._save_many(self.vault, rec, [("tasks", rec.tasks["shop-t2"]), ("phases", rec.phases["phase-5"])], "test", NOW, "set", {})
        self.no("only a punch-list task", "planner", "drop", "shop-t2", "--why", "not wanted")
        with self.board.locked(self.vault):
            rec = self.rec()
            rec.tasks["shop-t2"]["left"] = {"how": "dropped", "to": None, "why": "x", "by": "planner", "at": NOW}
            self.board._save(self.vault, rec, "tasks", rec.tasks["shop-t2"], "test", NOW, "set", {})
        self.assertIn(("shop-g1", P.R2), self.closing.of(self.rec()).uncovered("5"), "what left the list proves nothing")

    def test_in_a_phase_with_no_lists_one_come_by_hand_is_as_any_other(self):
        import inspections
        self.by_hand(None)
        self.no("in a phase with no lists", "planner", "drop", "shop-t2", "--why", "not wanted")
        fault = {"requirement": None, "question": "exercises", "where": "a.py:1", "what": "it checks the name only"}
        item = inspections._task_for(self.rec(), {"id": "x", "task": "shop-t2"}, fault, [])
        self.assertNotIn("list", item, "the planner is asked to list it")

    def test_a_carried_task_is_not_moved_by_its_goal_s_name(self):
        self.closed_with_a_gap()
        self.no("is worked there, so its `goal` moves nothing", "planner", "set", self.a, "goal=shop-g1")
        self.no("factory board edit shop-g1", "owner", "set", self.a, "goal=shop-g1")
        self.cmd("owner", "set", self.a, "goal=clock-g1")            # no line of that goal sends it on
        self.assertEqual(self.closing.of(self.rec()).homes[self.a], "clock-g1")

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
