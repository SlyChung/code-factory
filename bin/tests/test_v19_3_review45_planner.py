#!/usr/bin/env python3
"""The owner's review of #45 (v19.3), K1: a planner job is never lost and never started for ever, through the watcher's
own turn().

- A session that ends before it registers idle (down, or Claude gone from a session still up) does not take its job:
  the job stays on the list, a finding names it, and the session still up is stopped. Nothing filed, it waits
  floor.grounding_hours, as an empty session's job does.
- A task whose every requirement is already met (`met::`) needs no orders: it is no orders job.
- A task waiting for a task that is done, or one that needs no orders, is near.
- The planner's session up with no job of the kit's while jobs wait is named on Health.
- The written review (planner 3, 6; spec 7): a job still on the list after a session that filed is parked like an
  empty one, and named on Health after two such sessions in a row; a goal of a phase not closed with no task and no gap
  holding it keeps that phase's job; no goal opens while a spec or phase job runs or waits.
- The spec review (3): a gap of the planner's that no job brings it back to is named on Health after floor.stall_hours.

    python3 -m unittest discover -s bin/tests -p 'test_v19_3_review45_planner.py'
"""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_3_planner as P  # noqa: E402

NOW, MIN, HOUR = P.NOW, P.MIN, 3600


class Review(P.Planner):
    def state(self):
        import floor
        return floor.read(self.config()).get("planner") or {}

    def found(self, kind):
        import floor
        return [f for f in floor.findings(self.config()) if (f.get("cause") or {}).get("kind") == kind]

    def spec_jobs(self, now):
        return [j for j in self.jobs(now) if j["kind"] == "spec"]


class EndedBeforeIdle(Review):
    def test_a_spec_job_whose_session_never_came_up_stays_on_the_list_and_is_named(self):
        self.spec_commit("page-a", NOW)
        self.turn(NOW + 10 * MIN)
        self.assertEqual(len(self.planner_starts()), 1)
        self.turn(NOW + 13 * MIN)                                   # its session is not up
        self.assertEqual(len(self.spec_jobs(NOW + 20 * MIN)), 1, "the spec job is not taken")
        self.assertEqual(len(self.found("planner down")), 1)
        # the first-day faults brief (K8): down with nothing filed, started again after floor.planner_restart_minutes
        self.turn(NOW + 27 * MIN)
        self.assertEqual(len(self.planner_starts()), 1, "not before 15 minutes")
        self.turn(NOW + 28 * MIN)
        self.assertEqual(len(self.planner_starts()), 2, "then started again for it")

    def test_claude_gone_from_a_session_still_up_ends_the_job_and_stops_the_session(self):
        self.phase_open()
        self.task("p1-t5-builders")
        self.turn(NOW)
        self.up.add("planner")
        r = self.run_board("add", "goal", "p2-clock9", "Half a plan", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.lane("planner", state="offline", last_call=NOW + 5 * MIN)
        self.turn(NOW + 20 * MIN)
        self.assertNotIn("planner", self.up, "the session left up with no Claude in it is stopped")
        self.assertEqual(len(self.found("planner down")), 1)
        self.turn(NOW + 21 * MIN)
        self.assertEqual(len(self.planner_starts()), 1, "something filed, still it waits floor.grounding_hours "
                         "(the third review of #45: a session that keeps going down after filing was started at once)")
        self.turn(NOW + 21 * MIN + 2 * HOUR)
        self.assertEqual(len(self.planner_starts()), 2, "then started again for the rest of it")

    def test_a_spec_job_half_filed_then_offline_is_not_taken(self):
        self.spec_commit("page-a", NOW)
        self.turn(NOW + 10 * MIN)
        self.up.add("planner")
        r = self.run_board("gap", "add", "1", "goal", "half a plan", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.lane("planner", state="offline", last_call=NOW + 12 * MIN)
        self.turn(NOW + 30 * MIN)
        self.assertEqual(len(self.spec_jobs(NOW + 30 * MIN)), 1)
        self.assertNotIn("planner", self.up)

    def test_a_clean_end_clears_the_finding(self):
        self.spec_commit("page-a", NOW)
        self.turn(NOW + 10 * MIN)
        self.turn(NOW + 13 * MIN)                                   # down, nothing filed
        later = NOW + 13 * MIN + 2 * HOUR
        self.turn(later)
        self.up.add("planner")
        r = self.run_board("gap", "add", "1", "goal", "the page names no goal's outcome", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.idle(later + MIN)
        self.lane("planner", state="idle", last_call=later + MIN)
        self.turn(later + 15 * MIN)
        self.turn(later + 16 * MIN)                                 # findings are cleared on the pass after
        self.assertEqual(self.found("planner down"), [])
        self.assertEqual(self.spec_jobs(later + 20 * MIN), [])


class NoOrdersNeeded(Review):
    def met_task(self, tid):
        self.task(tid)
        r = self.run_board("add", "requirement", tid, "When x, the y shall z.", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        rid = [q["id"] for q in self.board.requirements(self.board.load(self.vault).tasks[tid])][0]
        r = self.run_board("met", rid, "--where", "store/x.py:1", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_task_whose_every_requirement_is_met_is_no_orders_job(self):
        self.phase_open()
        self.met_task("p1-t5-builders")
        self.assertNotIn("orders@p1-t5-builders", [j["id"] for j in self.jobs()])
        for k in range(5):
            self.turn(NOW + k * 10 * MIN)
        self.assertEqual(self.planner_starts(), [])

    def test_a_task_after_a_done_task_or_one_that_needs_no_orders_is_near(self):
        self.phase_open()
        self.task("p1-t7-builders", state="done")
        self.task("p1-t6-builders", waits=["p1-t7-builders"])
        self.met_task("p1-t8-builders")
        self.task("p1-t5-builders", waits=["p1-t8-builders"])
        ids = [j["id"] for j in self.jobs()]
        self.assertIn("orders@p1-t6-builders", ids)
        self.assertIn("orders@p1-t5-builders", ids)


class UpWithNoJob(Review):
    def test_the_planner_up_with_no_job_of_the_kits_while_jobs_wait_is_named(self):
        self.up.add("planner")
        self.spec_commit("page-a", NOW)
        self.turn(NOW + 10 * MIN)
        self.assertEqual(self.found("planner up"), [], "not at once")
        self.turn(NOW + 25 * MIN)
        got = self.found("planner up")
        self.assertEqual(len(got), 1)
        self.assertIn("factory down planner", got[0]["what"])
        self.up.discard("planner")
        self.turn(NOW + 26 * MIN)
        self.turn(NOW + 27 * MIN)
        self.assertEqual(self.found("planner up"), [], "gone with the session, on the pass after")


class FiledStillListed(Review):
    def session(self, t, *board_args):
        self.up.add("planner")
        r = self.run_board(*board_args, where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.idle(t)
        self.lane("planner", state="idle", last_call=t)
        self.turn(t + MIN)

    def test_a_job_its_session_filed_for_and_left_on_the_list_waits_then_is_named(self):
        self.phase_open()
        self.task("p1-t5-builders")
        self.turn(NOW)
        self.session(NOW + 2 * MIN, "gap", "add", "1", "task", "a gap that holds nothing")
        self.turn(NOW + 5 * MIN)
        self.assertEqual(len(self.planner_starts()), 1, "still listed after a session that filed: it waits")
        self.assertEqual(self.found("planner repeat"), [])
        later = NOW + 3 * MIN + 2 * HOUR
        self.turn(later)
        self.assertEqual(len(self.planner_starts()), 2)
        self.session(later + 2 * MIN, "gap", "add", "1", "task", "another that holds nothing")
        self.turn(later + 5 * MIN)
        got = self.found("planner repeat")
        self.assertEqual(len(got), 1)
        self.assertIn("orders@p1-t5-builders", got[0]["what"])
        self.add_order(task="p1-t5-builders")
        self.turn(later + 6 * MIN)
        self.turn(later + 7 * MIN)
        self.assertEqual(self.found("planner repeat"), [], "off the list: the finding goes")


class GoalWithNoTasks(Review):
    def test_a_goal_left_with_no_task_keeps_its_phases_job(self):
        self.phase_open()
        r = self.run_board("add", "goal", "p1-clock9", "Half a plan", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("phase@1", [j["id"] for j in self.jobs()])
        r = self.run_board("gap", "add", "1", "goal", "the page names no outcome", "--holds", "p1-clock9",
                           where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("phase@1", [j["id"] for j in self.jobs()], "a gap holds it: the vault's, not the planner's")


class APhaseJobThatFiledNothing(Review):
    def test_what_was_sorted_into_the_phase_is_planned_all_the_same(self):
        import sorting
        self.phase_open()
        r = self.run_board("add", "goal", "p1-clock9", "Half a plan", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW)
        self.up.add("planner")
        self.idle(NOW + 5 * MIN)
        with mock.patch.object(sorting, "planned") as told:
            self.turn(NOW + 6 * MIN)
        self.assertEqual([c.args[1] for c in told.call_args_list], ["1"])

    def test_the_end_of_another_job_says_no_phase(self):
        import sorting
        self.spec_commit("page-a", NOW)
        self.turn(NOW + 10 * MIN)
        self.up.add("planner")
        self.idle(NOW + 15 * MIN)
        with mock.patch.object(sorting, "planned") as told:
            self.turn(NOW + 16 * MIN)
        self.assertEqual([c.args[1] for c in told.call_args_list], [None])


class NoGoalOpensMidPlan(Review):
    def test_a_goal_does_not_open_while_the_planner_writes_its_phase(self):
        self.phase_open()
        self.spec_commit("page-a", NOW)
        self.turn(NOW + 10 * MIN)
        self.up.add("planner")
        for args in (("add", "goal", "p1-clock9", "A goal"),
                     ("add", "task", "p1-clock9", "Its first task", "--component", "store")):
            r = self.run_board(*args, where="planner")
            self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + 12 * MIN)
        state = lambda: self.board.load(self.vault).goals["p1-clock9"]["front"].get("state")  # noqa: E731
        self.assertEqual(state(), "planned", "its job still runs")
        self.idle(NOW + 13 * MIN)
        self.lane("planner", state="idle", last_call=NOW + 13 * MIN)
        self.turn(NOW + 14 * MIN)
        self.turn(NOW + 15 * MIN)
        self.assertEqual(state(), "working")


class GapWithNoJob(Review):
    def test_an_order_gap_the_planner_filed_is_named_after_stall_hours(self):
        # the review of #45 (spec 3): an `order` gap is the planner's, but no job brings the planner back to it
        self.phase_open()
        self.task("p1-t5-builders")
        self.turn(NOW)
        r = self.run_board("gap", "add", "1", "order", "the store's lock is not decided", "--holds", "p1-t5-builders",
                           where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + 2 * HOUR)
        self.assertEqual(self.found("planner gap"), [], "not at once")
        self.turn(NOW + 25 * HOUR)
        self.assertEqual(self.found("planner gap"), [], "seen first at the pass after it was filed")
        self.turn(NOW + 26 * HOUR)
        got = self.found("planner gap")
        self.assertEqual(len(got), 1)
        self.assertIn("gap1", got[0]["what"])
        self.assertIn("p1-t5-builders", got[0]["what"])
        r = self.run_board("gap", "close", "gap1", "--by", "p1-t5-builders", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW + 27 * HOUR)
        self.turn(NOW + 28 * HOUR)
        self.assertEqual(self.found("planner gap"), [], "closed: the line goes on the pass after")


class SpecJobStart(Review):
    """The spec review (9): the start said "no other task changes" of a job that also held hand commits, and could not
    tell a change order that moved nothing from a commit with no list."""
    def co_commit(self, t, moved, name="clock"):
        path = os.path.join(self.vault, "Specs", name + ".md")
        with open(path, "a") as h:
            h.write("A line.\n")
        self.vgit(t, "add", path)
        self.vgit(t, "commit", "-q", "-m", "spec: change order, x\n\nChange-order: keeper/x.md\nMoved: " + moved)

    def start_said(self):
        return self.planner_starts()[-1][1]

    def test_a_job_with_hand_commits_names_them_and_says_not_exactly(self):
        self.co_commit(NOW, "clock-store-commits-r1")
        self.spec_commit("page-a", NOW + MIN)
        self.turn(NOW + 15 * MIN)
        said = self.start_said()
        self.assertIn("clock-store-commits-r1", said)
        self.assertNotIn("no other task changes", said)
        self.assertIn("1 commit by hand", said)

    def test_a_change_order_that_moved_nothing_says_so(self):
        self.co_commit(NOW, "none")
        self.turn(NOW + 15 * MIN)
        self.assertIn("moved no requirement", self.start_said())

    def test_change_orders_alone_are_changed_exactly(self):
        self.co_commit(NOW, "clock-store-commits-r1")
        self.turn(NOW + 15 * MIN)
        said = self.start_said()
        self.assertIn("no other task changes", said)
        self.assertIn("a new task lists it", said)


class NeverTyped(Review):
    def test_a_poke_to_the_planner_types_nothing(self):
        # the review of #45 (planner 8): `factory poke`, a letter's poke and the MCP send all go by fleetagent.poke
        import fleetagent
        self.up.add("planner")
        said = fleetagent.poke(self.config(), "planner", None, "mail/planner/2027-01-15-builders-x.md")
        self.assertEqual(self.typed_to("planner"), [])
        self.assertIn("never typed to", said)


if __name__ == "__main__":
    unittest.main()
