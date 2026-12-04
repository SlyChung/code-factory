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
        self.task("clock-t5")
        self.task("clock-t6", state="done")
        self.task("clock-t8", state="proposed done")
        self.board.add_task(self.vault, "clock-t9", "clock-g1", "the owner's step", "owner", NOW - 3600,
                            component="owner", kind="chore")
        self.install()
        gaps = self.gaps()
        self.assertEqual(sorted(gaps), ["clock-t5"], "none for a done task, a chore of the owner's, or clock-t2's")
        g = gaps["clock-t5"]
        self.assertEqual((g["level"], g["phase"], g["filed_by"], g["closed"]), ("order", "1", "kit", None))
        self.assertIn("no work orders", g["missing"])

    def test_a_second_run_files_none_again(self):
        self.phase_open()
        self.task("clock-t5")
        self.install()
        self.install()
        self.assertEqual(len(self.board.load(self.vault).gaps), 1)

    def test_a_dry_run_writes_nothing(self):
        self.phase_open()
        self.task("clock-t5")
        found = self.install(dry=True)
        self.assertEqual(found["gaps"], ["clock-t5"])
        self.assertEqual(self.board.load(self.vault).gaps, {})

    def test_nothing_open_changes_hands_or_state(self):
        self.phase_open()
        self.task("clock-t5")
        self.task("clock-t6", state="claimed")
        before = self.states()
        self.install()
        self.assertEqual(self.states(), before)


class TheList(Install):
    def test_its_gap_leaves_it_on_the_planners_list_and_closes_when_its_orders_land(self):
        import floor
        self.phase_open()
        self.task("clock-t5")
        self.install()
        self.assertIn("orders@clock-t5", [j["id"] for j in self.jobs()], "the install's gap is the planner's to fill")
        r = self.run_board("add", "order", "clock-t5", "builders", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW)
        g = self.gaps()["clock-t5"]
        self.assertEqual(g["closed"], NOW)
        self.assertIn(r.stdout.split()[0], g["closed_by"])
        self.assertNotIn("orders@clock-t5", [j["id"] for j in floor.planner_jobs(self.config(), NOW)])

    def test_a_gap_the_planner_filed_still_takes_a_task_off_its_list(self):
        self.phase_open()
        self.task("clock-t5")
        r = self.run_board("gap", "add", "1", "task", "clock-t5-r1 cannot be tested as written", "--holds",
                           "clock-t5", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("orders@clock-t5", [j["id"] for j in self.jobs()], "the vault's to answer first")


class FirstJobs(Install):
    def test_a_phase_not_yet_open_with_no_goals_is_a_job_and_one_planned_is_none(self):
        self.board.add_phase(self.vault, "2", "owner", NOW - 7200)
        self.board.add_phase(self.vault, "3", "owner", NOW - 7200)
        self.board.add_goal(self.vault, "gauge-g7", "a planned goal", "owner", NOW - 7200, phase="3")
        self.board.add_task(self.vault, "gauge-t7", "gauge-g7", "its task", "owner", NOW - 7200)  # the review of #45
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
        r = self.run_board("add", "goal", "gauge-g8", "the phase's first goal", "--phase", "2", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.run_board("add", "task", "gauge-t8", "gauge-g8", "its first task", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)       # the review of #45 (planner 6): a goal with no task is half
        self.idle(NOW + MIN)                               # planned, and keeps its phase's job
        self.turn(NOW + 2 * MIN)
        self.assertNotIn("phase@2", [j["id"] for j in self.jobs(NOW + 3 * MIN)])


class ThePlan(Install):
    def test_it_lists_the_tasks_the_phases_and_the_orchestrators_waiting_letters(self):
        import plannerinstall
        self.phase_open()
        self.task("clock-t5")
        self.board.add_phase(self.vault, "2", "owner", NOW - 7200)
        os.makedirs(os.path.join(self.root, "mail", "orchestrator", "handled"), exist_ok=True)
        for name in ("2026-11-26-inspector-clock-t2-tests-accepted.md", "2026-11-20-old.md"):
            folder = "mail/orchestrator" if "accepted" in name else "mail/orchestrator/handled"
            with open(os.path.join(self.root, folder, name), "w") as h:
                h.write("From: inspector\n")
        text = "\n".join(plannerinstall.plan_lines(self.config(), self.install(dry=True)))
        self.assertIn("clock-t5", text)
        self.assertIn("phase 2", text)
        self.assertIn("2026-11-26-inspector-clock-t2-tests-accepted.md", text)
        self.assertNotIn("2026-11-20-old.md", text, "a letter it filed is not waiting")

    def test_it_lists_the_goals_that_open_at_the_first_pass_and_the_settings_ignored(self):
        # the review of #45 (spec 7; planner 9): a planned goal that waited for the retired readiness review opens at
        # the first pass, and an old orchestrator setting is ignored: the plan says both
        import plannerinstall
        self.phase_open()
        self.board.add_goal(self.vault, "gauge-g4", "waited for its review", "owner", NOW - 7200, phase="1")
        self.board.add_task(self.vault, "gauge-t4", "gauge-g4", "its task", "owner", NOW - 7200)
        self.board.add_goal(self.vault, "gauge-g5", "held", "owner", NOW - 7200, phase="1")
        self.board.add_task(self.vault, "gauge-t5", "gauge-g5", "its task", "owner", NOW - 7200)
        r = self.run_board("gap", "add", "1", "goal", "no outcome named", "--holds", "gauge-g5", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.write_config(P.Wd.CONFIG + '\n[floor]\norchestrator_idle_minutes = 10\n')
        text = "\n".join(plannerinstall.plan_lines(self.config(), self.install(dry=True)))
        self.assertIn("gauge-g4", text)
        self.assertNotIn("gauge-g5", text)
        self.assertIn("floor.orchestrator_idle_minutes", text)


if __name__ == "__main__":
    unittest.main()
