#!/usr/bin/env python3
"""The owner's review of #45 (v19.3), K1: a planner job is never lost and never started for ever, through the watcher's
own turn().

- A session that ends before it registers idle (down, or Claude gone from a session still up) does not take its job:
  the job stays on the list, a finding names it, and the session still up is stopped. Nothing filed, it waits
  floor.grounding_hours, as an empty session's job does.
- A task whose every requirement is already met (`met::`) needs no orders: it is no orders job.
- A task waiting for a task that is done, or one that needs no orders, is near.
- The planner's session up with no job of the kit's while jobs wait is named on Health.

    python3 -m unittest discover -s bin/tests -p 'test_v19_3_review45_planner.py'
"""
import os
import sys
import unittest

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
        self.turn(NOW + 30 * MIN)
        self.assertEqual(len(self.planner_starts()), 1, "nothing filed: it waits floor.grounding_hours")
        self.turn(NOW + 13 * MIN + 2 * HOUR)
        self.assertEqual(len(self.planner_starts()), 2, "then started again for it")

    def test_claude_gone_from_a_session_still_up_ends_the_job_and_stops_the_session(self):
        self.phase_open()
        self.task("clock-t5")
        self.turn(NOW)
        self.up.add("planner")
        r = self.run_board("add", "goal", "clock-g9", "Half a plan", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.lane("planner", state="offline", last_call=NOW + 5 * MIN)
        self.turn(NOW + 20 * MIN)
        self.assertNotIn("planner", self.up, "the session left up with no Claude in it is stopped")
        self.assertEqual(len(self.found("planner down")), 1)
        self.turn(NOW + 21 * MIN)
        self.assertEqual(len(self.planner_starts()), 2, "something filed: started again for the rest of it")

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
        r = self.run_board("add", "requirement", tid, "When x, the y shall z.", "--spec", "clock-a-r1",
                           where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        rid = [q["id"] for q in self.board.requirements(self.board.load(self.vault).tasks[tid])][0]
        r = self.run_board("met", rid, "--where", "store/x.py:1", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_task_whose_every_requirement_is_met_is_no_orders_job(self):
        self.phase_open()
        self.met_task("clock-t5")
        self.assertNotIn("orders@clock-t5", [j["id"] for j in self.jobs()])
        for k in range(5):
            self.turn(NOW + k * 10 * MIN)
        self.assertEqual(self.planner_starts(), [])

    def test_a_task_after_a_done_task_or_one_that_needs_no_orders_is_near(self):
        self.phase_open()
        self.task("clock-t7", state="done")
        self.task("clock-t6", waits=["clock-t7"])
        self.met_task("clock-t8")
        self.task("clock-t5", waits=["clock-t8"])
        ids = [j["id"] for j in self.jobs()]
        self.assertIn("orders@clock-t6", ids)
        self.assertIn("orders@clock-t5", ids)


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


if __name__ == "__main__":
    unittest.main()
