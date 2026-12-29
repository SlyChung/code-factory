#!/usr/bin/env python3
"""v19.3 (K10): the planner's part of `factory apply kit v19.3` on a running factory, on the watcher's fixture.

  gaps           every task of an open phase that has no work orders becomes one `order` gap, filed by the kit;
                 a done task (or one proposed done), a chore of the vault's or the owner's and a task with orders get
                 none; a second run files none again
  states         goals, tasks and orders keep their numbers, states and statuses: nothing open changes hands
  the list       a task the install's gap holds stays on the planner's list, and the gap closes, naming the orders,
                 once the planner has written them
  first jobs     a phase not yet open with no goals is the planner's first job (the spec model); a phase already
                 planned (it has goals) is none
  the plan       lists the tasks that become gaps, the phases that become jobs and the orchestrator's waiting letters

The install as a whole, on the first factory's shape, is test_v19_3_catchup.py.

    python3 -m unittest discover -s bin/tests -p 'test_v19_3_install.py'
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_3_planner as P  # noqa: E402

NOW, MIN = P.NOW, P.MIN


class Install(P.Planner):
    def install(self, dry=False):
        import plannerinstall
        return plannerinstall.apply(self.config(), NOW, dry=dry)

    def gaps(self):
        return {h: g for g in self.board.load(self.vault).gaps.values() for h in g.get("holds") or []}

    def states(self):
        rec = self.board.load(self.vault)
        return ({t: (x.get("front") or {}).get("state") for t, x in rec.tasks.items()},
                {g: (x.get("front") or {}).get("state") for g, x in rec.goals.items()},
                {o: x.get("status") for o, x in rec.orders.items()})


class Gaps(Install):
    def test_a_task_of_an_open_phase_with_no_orders_becomes_one_work_order_gap(self):
        self.phase_open()
        self.task("p1-t5-builders")
        self.task("p1-t6-builders", state="done")
        self.task("p1-t8-builders", state="proposed done")
        self.board.add_task(self.vault, "p1-t9-builders", "p1-clock1", "the owner's step", "owner", NOW - 3600,
                            component="owner", kind="chore")
        self.install()
        gaps = self.gaps()
        self.assertEqual(sorted(gaps), ["p1-t5-builders"], "none for a done task, a chore of the owner's, or p1-t2-builders's")
        g = gaps["p1-t5-builders"]
        self.assertEqual((g["level"], g["phase"], g["filed_by"], g["closed"]), ("order", "1", "kit", None))
        self.assertIn("no work orders", g["missing"])

    def test_a_second_run_files_none_again(self):
        self.phase_open()
        self.task("p1-t5-builders")
        self.install()
        self.install()
        self.assertEqual(len(self.board.load(self.vault).gaps), 1)

    def test_a_dry_run_writes_nothing(self):
        self.phase_open()
        self.task("p1-t5-builders")
        found = self.install(dry=True)
        self.assertEqual(found["gaps"], ["p1-t5-builders"])
        self.assertEqual(self.board.load(self.vault).gaps, {})

    def test_nothing_open_changes_hands_or_state(self):
        self.phase_open()
        self.task("p1-t5-builders")
        self.task("p1-t6-builders", state="claimed")
        before = self.states()
        self.install()
        self.assertEqual(self.states(), before)


class TheList(Install):
    def test_its_gap_leaves_it_on_the_planners_list_and_closes_when_its_orders_land(self):
        import floor
        self.phase_open()
        self.task("p1-t5-builders")
        self.install()
        self.assertIn("orders@p1-t5-builders", [j["id"] for j in self.jobs()], "the install's gap is the planner's to fill")
        r = self.add_order(task="p1-t5-builders", stem="builders")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW)
        g = self.gaps()["p1-t5-builders"]
        self.assertEqual(g["closed"], NOW)
        self.assertIn(r.stdout.split()[0], g["closed_by"])
        self.assertNotIn("orders@p1-t5-builders", [j["id"] for j in floor.planner_jobs(self.config(), NOW)])

    def test_a_gap_the_planner_filed_still_takes_a_task_off_its_list(self):
        self.phase_open()
        self.task("p1-t5-builders")
        r = self.run_board("gap", "add", "1", "task", "t5-r1 cannot be tested as written", "--holds",
                           "p1-t5-builders", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("orders@p1-t5-builders", [j["id"] for j in self.jobs()], "the vault's to answer first")


class FirstJobs(Install):
    def test_a_phase_not_yet_open_with_no_goals_is_a_job_and_one_planned_is_none(self):
        self.board.add_phase(self.vault, "2", "owner", NOW - 7200)
        self.board.add_phase(self.vault, "3", "owner", NOW - 7200)
        self.board.add_goal(self.vault, "p3-gauge7", "a planned goal", "owner", NOW - 7200, phase="3")
        self.board.add_task(self.vault, "p1-t1307-builders", "p3-gauge7", "its task", "owner", NOW - 7200)  # the review of #45
        found = self.install()
        self.assertEqual(found["phases"], ["2"])
        self.assertIn("phase@2", [j["id"] for j in self.jobs()])
        self.assertNotIn("phase@3", [j["id"] for j in self.jobs()])
        self.turn(NOW)
        starts = self.planner_starts()
        self.assertEqual(len(starts), 1)
        self.assertIn("phase 2", starts[0][1])
        self.assertEqual(starts[0][2], "opus", "a phase is planned on the spec model")

    def test_the_command_lists_it(self):
        self.board.add_phase(self.vault, "2", "owner", NOW - 7200)
        self.install()
        r = self.run_board("jobs", "planner", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("phase@2 · phase 2, not yet open, has no goals: plan it", r.stdout)

    def test_planned_it_leaves_the_list(self):
        self.board.add_phase(self.vault, "2", "owner", NOW - 7200)
        self.install()
        self.turn(NOW)
        self.up.add("planner")
        r = self.run_board("add", "goal", "p2-gauge8", "the phase's first goal", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.run_board("add", "task", "p2-gauge8", "--component", "store", "its first task", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)       # the review of #45 (planner 6): a goal with no task is half
        self.idle(NOW + MIN)                               # planned, and keeps its phase's job
        self.turn(NOW + 2 * MIN)
        self.assertNotIn("phase@2", [j["id"] for j in self.jobs(NOW + 3 * MIN)])


class ThePlan(Install):
    def test_it_lists_the_tasks_the_phases_and_the_orchestrators_waiting_letters(self):
        import plannerinstall
        self.phase_open()
        self.task("p1-t5-builders")
        self.board.add_phase(self.vault, "2", "owner", NOW - 7200)
        os.makedirs(os.path.join(self.root, "mail", "orchestrator", "handled"), exist_ok=True)
        for name in ("2026-11-26-inspector-t2-tests-accepted.md", "2026-11-20-old.md"):
            folder = "mail/orchestrator" if "accepted" in name else "mail/orchestrator/handled"
            with open(os.path.join(self.root, folder, name), "w") as h:
                h.write("From: inspector\n")
        text = "\n".join(plannerinstall.plan_lines(self.config(), self.install(dry=True)))
        self.assertIn("p1-t5-builders", text)
        self.assertIn("phase 2", text)
        self.assertIn("2026-11-26-inspector-t2-tests-accepted.md", text)
        self.assertNotIn("2026-11-20-old.md", text, "a letter it filed is not waiting")

    def test_it_lists_the_goals_that_open_at_the_first_pass_and_the_settings_ignored(self):
        # the review of #45 (spec 7; planner 9): a planned goal that waited for the retired readiness review opens at
        # the first pass, and an old orchestrator setting is ignored: the plan says both
        import plannerinstall
        self.phase_open()
        self.board.add_goal(self.vault, "p1-gauge4", "waited for its review", "owner", NOW - 7200, phase="1")
        self.board.add_task(self.vault, "p1-t1304-builders", "p1-gauge4", "its task", "owner", NOW - 7200)
        self.board.add_goal(self.vault, "p1-gauge5", "held", "owner", NOW - 7200, phase="1")
        self.board.add_task(self.vault, "p1-t1305-builders", "p1-gauge5", "its task", "owner", NOW - 7200)
        r = self.run_board("gap", "add", "1", "goal", "no outcome named", "--holds", "p1-gauge5", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.write_config(P.Wd.CONFIG + '\n[floor]\norchestrator_idle_minutes = 10\n')
        text = "\n".join(plannerinstall.plan_lines(self.config(), self.install(dry=True)))
        self.assertIn("p1-gauge4", text)
        self.assertNotIn("p1-gauge5", text)
        self.assertIn("floor.orchestrator_idle_minutes", text)


if __name__ == "__main__":
    unittest.main()
