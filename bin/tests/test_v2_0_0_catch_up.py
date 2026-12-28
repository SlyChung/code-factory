#!/usr/bin/env python3
"""v2.0.0 (part 1, K1): a chore of the owner's whose run an agent must ask for is on the planner's list, which gives it to
that agent; one with nothing to ask for stays the owner's, named on Health.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_catch_up.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "monitor", "collector"))
import test_v19_2_run_form as RF  # noqa: E402
import test_v19_3_planner as P  # noqa: E402

NOW, MIN = P.NOW, 60


class AnOwnersChore(P.Planner):
    def setUp(self):
        super().setUp()
        self.phase_open()

    def chore(self, tid, run, component="owner"):
        self.board.add_task(self.vault, tid, "clock-g1", "a chore", "planner", NOW - 3600, component=component, kind="chore")
        self.rid = self.board.add_requirement(self.vault, tid, "The clock is installed", "planner", NOW - 3600, run_owner=run)

    def listed(self):
        return [j["task"] for j in self.jobs() if j["kind"] == "orders"]

    def test_one_whose_run_an_agent_asks_for_is_the_planner_s_to_give_out(self):
        self.chore("clock-t6", run=True)
        self.assertIn("clock-t6", self.listed())
        self.board.add_order(self.vault, "clock-t6", "builders", NOW, "planner", covers=[self.rid])
        self.assertNotIn("clock-t6", self.listed(), "the agent has it")

    def test_one_with_no_run_to_ask_for_stays_the_owner_s(self):
        self.chore("clock-t6", run=False)
        self.chore("clock-t7", run=True, component="vault")
        self.assertEqual([t for t in self.listed() if t in ("clock-t6", "clock-t7")], [])

    def test_one_whose_run_is_already_met_is_not_listed(self):
        self.chore("clock-t6", run=True)
        self.board.met(self.vault, self.rid, "the clock's first start, exit 0", "planner", NOW)
        self.assertNotIn("clock-t6", self.listed())

    def test_the_install_files_its_gap_as_any_task_s(self):
        import plannerinstall
        self.chore("clock-t6", run=True)
        self.chore("clock-t7", run=False)
        got = plannerinstall.tasks_to_gap(self.board.load(self.vault))
        self.assertIn("clock-t6", got)
        self.assertNotIn("clock-t7", got)

    def test_health_says_whose_step_is_next(self):
        import floor
        self.chore("clock-t6", run=True)
        self.chore("clock-t7", run=False)
        got = {c["task"]: c for c in floor.owner_chores_at(self.vault)}
        self.assertEqual(got["clock-t6"]["asked"], "run", "an agent asks him for the run first")
        self.assertIsNone(got["clock-t7"]["asked"], "his now")

    def requested(self, tid, result=None):
        """A run request of an order of tid's, as the form records it. -> the order."""
        oid = self.board.add_order(self.vault, tid, "builders", NOW, "planner", covers=[self.rid])
        with self.board.locked(self.vault):
            self.board._save_many(self.vault, self.board.load(self.vault), [("runs", {
                "id": "a-run", "by": "builders", "request": "a-run.md", "result": result, "orders": [oid], "at": NOW})], "test", NOW, "run")
        return oid

    def test_health_does_not_wait_for_a_request_that_is_filed(self):
        import floor
        self.chore("clock-t6", run=True)
        self.requested("clock-t6")
        self.assertIsNone(floor.owner_chores_at(self.vault)[0]["asked"], "it is with him")
        self.board.result(self.vault, "a-run", "ran, exit 0", "kit", NOW)
        self.assertIsNone(floor.owner_chores_at(self.vault)[0]["asked"], "it ran")
        self.board.result(self.vault, "a-run", "ran, exit 2", "kit", NOW)
        self.assertEqual(floor.owner_chores_at(self.vault)[0]["asked"], "run", "it failed: another is asked for")

    def test_health_waits_for_the_request_of_each_run(self):
        import floor
        self.chore("clock-t6", run=True)
        self.requested("clock-t6", "ran, exit 0")
        self.board.add_requirement(self.vault, "clock-t6", "The clock is started", "planner", NOW, run_owner=True)
        self.assertEqual(floor.owner_chores_at(self.vault)[0]["asked"], "run", "nobody has asked for the second")

    def test_one_request_is_for_one_run(self):
        import floor
        self.chore("clock-t6", run=True)
        second = self.board.add_requirement(self.vault, "clock-t6", "The clock is started", "planner", NOW, run_owner=True)
        oid = self.requested("clock-t6", "ran, exit 0")
        with self.board.locked(self.vault):
            rec = self.board.load(self.vault)
            self.board._save_many(self.vault, rec, [("orders", dict(rec.orders[oid], covers=[self.rid, second]))], "test", NOW, "set")
        self.assertEqual(floor.owner_chores_at(self.vault)[0]["asked"], "run", "one order, two runs, one request")

    def test_a_run_from_before_a_denial_is_asked_for_again(self):
        import floor
        self.chore("clock-t6", run=True)
        oid = self.requested("clock-t6")
        self.board.result(self.vault, "a-run", "ran, exit 0", "kit", NOW)
        self.assertIsNone(floor.owner_chores_at(self.vault)[0]["asked"])
        with self.board.locked(self.vault):
            rec = self.board.load(self.vault)
            self.board._save_many(self.vault, rec, [("orders", dict(rec.orders[oid], rulings=[
                {"verdict": "deny", "by": "inspector", "at": NOW + MIN}]))], "test", NOW, "set")
        self.assertEqual(floor.owner_chores_at(self.vault)[0]["asked"], "run")

    def test_a_chore_with_a_step_of_his_own_too_is_his_until_that_is_met(self):
        import floor
        self.chore("clock-t6", run=True)
        disk = self.board.add_requirement(self.vault, "clock-t6", "The disk is bought", "planner", NOW - 3600)
        self.assertNotIn("clock-t6", self.listed(), "no order can cover his own step")
        self.assertEqual(floor.owner_chores_at(self.vault)[0]["asked"], "rest")
        self.board.met(self.vault, disk, "bought, 12-28", "owner", NOW)
        self.assertIn("clock-t6", self.listed())
        self.assertEqual(floor.owner_chores_at(self.vault)[0]["asked"], "run")

    def test_its_order_s_repository_is_not_known(self):
        import places
        self.chore("clock-t6", run=True)
        oid = self.board.add_order(self.vault, "clock-t6", "builders", NOW, "planner", covers=[self.rid])
        rec = self.board.load(self.vault)
        self.assertIsNone(places.repo_of(rec, rec.orders[oid]), "`owner` is no repository: it counts as every one")


class ThePlannersTurns(P.Planner):
    def test_a_job_about_the_lists_is_a_turn_between_two_spec_jobs(self):
        import closing
        self.phase_open()
        self.task("clock-t5")
        self.board.add_requirement(self.vault, "clock-t5", "The clock shall keep the hour", "planner", NOW - 3600)
        self.spec_commit("page-a", NOW)
        self.spec_commit("page-b", NOW + 6 * MIN)
        closing.lists(self.vault, "1", "propose", "owner", NOW)
        for k in (20, 24, 28):
            self.turn(NOW + k * MIN)
            self.up.add("planner")
            self.idle(NOW + (k + 1) * MIN)
            self.turn(NOW + (k + 2) * MIN)
        self.assertEqual([next((k for k in ("spec@", "lists@", "orders@") if k in s[1]), s[1]) for s in self.planner_starts()][:3],
                         ["spec@", "lists@", "spec@"])


class TheInspectorsRun(RF.RunForm):
    def test_its_waiting_request_is_replaced_once(self):
        with self.board.locked(self.vault):
            rec = self.board.load(self.vault)
            self.board._save_many(self.vault, rec, [("orders", dict(rec.orders[self.wo], status="done", rulings=[
                {"verdict": "confirm", "by": "inspector", "at": NOW, "runs": ["clock-t2-r1"]}]))], "test", NOW, "set")

        def ask(**more):
            args = self.whole()
            return self.board.request_run(self.config(), dict(zip(args[::2], args[1::2]), order=self.wo, **more), "inspector", NOW)
        first = ask()
        ask(**{"--refiles": first})
        with self.assertRaises(self.board.Refused) as e:
            ask(**{"--refiles": first})
        self.assertIn("name that one in --refiles", str(e.exception))
        self.assertEqual(len(self.queue()), 2, "one replacement: two would both run")


for _name in [n for n in dir(RF.RunForm) if n.startswith("test_")]:
    setattr(TheInspectorsRun, _name, None)              # its own cases run in its own file


if __name__ == "__main__":
    unittest.main()
