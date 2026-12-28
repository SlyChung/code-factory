#!/usr/bin/env python3
"""v2.0.0 (part 1, K1): a chore of the owner's whose run an agent must ask for is on the planner's list, which gives it to
that agent; one with nothing to ask for stays the owner's, named on Health.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_catch_up.py'
"""
import os
import sys
import unittest
from unittest import mock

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
        self.assertEqual(got["clock-t6"]["run"], "run", "what to run comes to him as a run request, filed yet or not")
        self.assertIsNone(got["clock-t7"]["run"], "his now")

    def test_one_asked_for_from_a_letter_is_not_asked_for_again(self):
        self.chore("clock-t6", run=True)
        oid = self.board.add_order(self.vault, "clock-t2", "builders", NOW, "planner")
        with self.board.locked(self.vault):
            self.board._save_many(self.vault, self.board.load(self.vault), [("runs", {
                "id": "a-run", "by": "builders", "request": "a-run.md", "result": None, "orders": [oid], "at": NOW,
                "task": "clock-t6"})], "test", NOW, "run")
        self.assertNotIn("clock-t6", self.listed(), "it waits for the owner")
        self.board.result(self.vault, "a-run", "ran, exit 2", "kit", NOW)
        self.assertIn("clock-t6", self.listed())
        self.assertEqual(self.board.runs_ended_well(self.board.load(self.vault), "clock-t6"), [])
        self.board.result(self.vault, "a-run", "ran, exit 0", "kit", NOW)
        self.assertEqual([r["id"] for r in self.board.runs_ended_well(self.board.load(self.vault), "clock-t6")], ["a-run"])
        words = "the owner ran a-run for it with exit 0: record what that proves met, and order only what is left"
        self.assertIn(words, self.run_board("jobs", "planner", where="planner").stdout)
        self.turn(NOW + MIN)
        self.assertIn(words, " ".join(s[1] for s in self.planner_starts() if "orders@clock-t6" in s[1]))

    def test_one_held_on_its_request_with_no_order_is_not_listed(self):
        import plannerinstall
        self.chore("clock-t6", run=True)
        self.board.change(self.vault, "clock-t6", {"state": "held", "holds": ["[[a-run]]"]}, "kit", NOW)
        self.assertNotIn("clock-t6", self.listed(), "bin/heldtasks.py settles it")
        self.assertNotIn("clock-t6", plannerinstall.tasks_to_gap(self.board.load(self.vault)))

    def test_a_request_from_before_names_its_task_in_its_file_s_name(self):
        import mailnames
        self.chore("clock-t6", run=True)
        oid = self.board.add_order(self.vault, "clock-t2", "builders", NOW, "planner")
        name = mailnames.build("2027-01-15", "builders", "the service", task="clock-t6")
        with self.board.locked(self.vault):
            self.board._save_many(self.vault, self.board.load(self.vault), [("runs", {
                "id": name[:-3], "by": "builders", "request": name, "result": None, "orders": [oid], "at": NOW})], "test", NOW, "run")
        self.assertNotIn("clock-t6", self.listed())

    def test_a_run_ended_when_its_verdict_says(self):
        import datetime
        import fleetruns
        import theloop
        oid = self.board.add_order(self.vault, "clock-t2", "builders", NOW, "planner")
        with self.board.locked(self.vault):
            self.board._save_many(self.vault, self.board.load(self.vault), [("runs", {
                "id": "a-run", "by": "builders", "request": "a-run.md", "result": None, "orders": [oid], "at": NOW})], "test", NOW, "run")
        folder = os.path.join(fleetruns.queue(self.config()), self.config().layout["handled"])
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "a-run.verdict.md"), "w") as h:
            h.write("**Verdict:** ran, exit 0\n**When:** %s\n" % datetime.datetime.fromtimestamp(
                NOW, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        theloop.resolve_runs(self.config(), self.vault, NOW + 6 * MIN)
        [run] = self.board.runs_ended_well(self.board.load(self.vault), "clock-t2")
        self.assertEqual(self.board.ended(run), NOW, "not when the pass read it")

    def test_a_chore_with_a_step_of_his_own_too_is_his_until_that_is_met(self):
        import floor
        self.chore("clock-t6", run=True)
        disk = self.board.add_requirement(self.vault, "clock-t6", "The disk is bought", "planner", NOW - 3600)
        self.assertNotIn("clock-t6", self.listed(), "no order can cover his own step")
        self.assertEqual(floor.owner_chores_at(self.vault)[0]["run"], "rest")
        self.board.met(self.vault, disk, "bought, 12-28", "owner", NOW)
        self.assertIn("clock-t6", self.listed())
        self.assertEqual(floor.owner_chores_at(self.vault)[0]["run"], "run")

    def test_one_given_out_takes_no_step_of_his_own(self):
        self.chore("clock-t6", run=True)
        oid = self.board.add_order(self.vault, "clock-t6", "builders", NOW, "planner", covers=[self.rid])
        with self.assertRaises(self.board.Refused) as e:
            self.board.add_requirement(self.vault, "clock-t6", "The disk is bought", "planner", NOW)
        self.assertIn("a chore of its own", str(e.exception))
        with self.board.locked(self.vault):
            rec = self.board.load(self.vault)
            self.board._save_many(self.vault, rec, [("orders", dict(rec.orders[oid], status="done"))], "test", NOW, "set")
        self.assertEqual(self.board.task_state(self.board.load(self.vault), "clock-t6"), "done")

    def test_no_command_gives_one_given_out_a_step_of_his_own(self):
        import closing
        self.chore("clock-t6", run=True)
        disk = self.board.add_requirement(self.vault, "clock-t6", "The disk is bought", "planner", NOW)
        args = (self.config(), "clock-t6", "builders", NOW, "planner")
        with self.assertRaises(self.board.Refused) as e:
            self.board.issue_order(*args, covers=[self.rid])
        self.assertIn("factory board met %s" % disk, str(e.exception))
        self.board.met(self.vault, disk, "bought", "owner", NOW)
        self.board.issue_order(*args, covers=[self.rid])
        self.assertNotIn("clock-t6", self.listed())
        with self.assertRaises(self.board.Refused):
            self.board.edit_line(self.vault, "clock-t6", "## Requirements", "## Requirements\n\n- The shelf is up. ^clock-t6-r9", "planner", NOW)
        self.board.add_task(self.vault, "clock-t7", "clock-g1", "a chore", "planner", NOW, component="owner", kind="chore")
        self.board.add_requirement(self.vault, "clock-t7", "The shelf is up", "planner", NOW)
        with mock.patch.object(closing, "_leaves", return_value=[]), self.assertRaises(self.board.Refused) as e:
            closing.merge(self.vault, "clock-t7", "clock-t6", "one cause", "planner", NOW)
        self.assertIn("a chore of its own", str(e.exception))

    def test_an_order_s_covers_do_not_make_a_step_of_his_an_agent_s(self):
        self.chore("clock-t6", run=True)
        disk = self.board.add_requirement(self.vault, "clock-t6", "The disk is bought", "planner", NOW)
        args = (self.config(), "clock-t6", "builders", NOW, "planner")
        with self.assertRaises(self.board.Refused):
            self.board.issue_order(*args, covers=[self.rid, disk])
        oid = self.board.add_order(self.vault, "clock-t6", "inspector", NOW, "kit", covers=[self.rid, disk], extra={"kind": "met"})
        with self.board.locked(self.vault):             # a check denied: neither was met after all
            rec = self.board.load(self.vault)
            self.board._save_many(self.vault, rec, [("orders", dict(rec.orders[oid], status="stuck", stuck_by="denials"))], "test", NOW, "set")
        with self.assertRaises(self.board.Refused):
            self.board.issue_order(*args, covers=[self.rid])

    def test_a_chore_with_orders_is_made_his_only_with_no_step_left(self):
        self.chore("clock-t6", run=True, component="store")
        self.board.add_order(self.vault, "clock-t6", "builders", NOW, "planner", covers=[self.rid])
        self.board.add_requirement(self.vault, "clock-t6", "The disk is bought", "planner", NOW)
        with self.assertRaises(self.board.Refused):
            self.board.change(self.vault, "clock-t6", {"component": "owner"}, "planner", NOW)
        disk = self.rid[:-1] + "2"                      # its tests done, its code not: nobody has built it
        for kind in ("tests", "code"):
            oid = self.board.add_order(self.vault, "clock-t6", "builders", NOW, "planner", covers=[disk], extra={"kind": kind})
            if kind == "tests":
                with self.board.locked(self.vault):
                    rec = self.board.load(self.vault)
                    self.board._save_many(self.vault, rec, [("orders", dict(rec.orders[oid], status="done"))], "test", NOW, "set")
        with self.assertRaises(self.board.Refused):
            self.board.change(self.vault, "clock-t6", {"component": "owner"}, "planner", NOW)

    def test_a_second_run_of_his_is_asked_for_once_the_first_is_done(self):
        self.chore("clock-t6", run=True)
        second = self.board.add_requirement(self.vault, "clock-t6", "The store is moved", "planner", NOW, run_owner=True)
        oid = self.board.add_order(self.vault, "clock-t6", "builders", NOW, "planner", covers=[self.rid])

        def all_done():
            with self.board.locked(self.vault):
                rec = self.board.load(self.vault)
                self.board._save_many(self.vault, rec, [("orders", dict(rec.orders[i], status="done")) for i in rec.orders], "test", NOW, "set")
            rec = self.board.load(self.vault)
            return self.board.task_state(rec, "clock-t6"), self.board.rollup(rec, "clock-t6")
        self.assertEqual(all_done(), ("open", "not done"))
        self.assertIn("clock-t6", self.listed())
        self.board.add_order(self.vault, "clock-t6", "builders", NOW, "planner", covers=[second])
        self.assertEqual(all_done(), ("done", "done"))

    def recorded(self, **front):
        with self.board.locked(self.vault):
            rec = self.board.load(self.vault)
            task = rec.tasks["clock-t6"]
            self.board._save_many(self.vault, rec, [("tasks", dict(task, front=dict(task["front"], **front)))], "test", NOW, "set")

    def state(self):
        return self.board.task_state(self.board.load(self.vault), "clock-t6")

    def orders_done(self):
        with self.board.locked(self.vault):
            rec = self.board.load(self.vault)
            self.board._save_many(self.vault, rec, [("orders", dict(o, status="done")) for o in rec.orders.values() if o["status"] != "withdrawn"],
                                  "test", NOW, "set")

    def test_a_chore_recorded_done_stays_done(self):    # as v22.3 left it: an order of one run, done, and nothing said of the other
        self.chore("clock-t6", run=True)
        self.board.add_requirement(self.vault, "clock-t6", "The store is moved", "planner", NOW, run_owner=True)
        self.board.add_order(self.vault, "clock-t6", "builders", NOW, "planner", covers=[self.rid])
        self.orders_done()
        self.recorded(state="done")
        self.assertEqual(self.state(), "done")
        with self.assertRaises(self.board.Refused):
            self.board.add_requirement(self.vault, "clock-t6", "The clock is started", "planner", NOW, run_owner=True)
        with self.assertRaises(self.board.Refused):
            self.board.edit_line(self.vault, "clock-t6", "## Requirements", "## Requirements\n\n- The clock is started. ^clock-t6-r9\n  run:: owner", "planner", NOW)

    def test_one_done_with_no_order_takes_no_other_run(self):
        self.chore("clock-t6", run=True)
        self.recorded(state="done")
        with self.assertRaises(self.board.Refused):
            self.board.add_requirement(self.vault, "clock-t6", "The clock is started", "planner", NOW, run_owner=True)

    def test_a_step_there_before_stops_no_other_edit(self):
        self.chore("clock-t6", run=True)
        disk = self.board.add_requirement(self.vault, "clock-t6", "The disk is bougth", "planner", NOW)
        self.board.add_order(self.vault, "clock-t6", "builders", NOW, "planner", covers=[self.rid])
        self.board.edit_line(self.vault, "clock-t6", "- The disk is bougth ^%s" % disk, "- The disk is bought ^%s" % disk, "planner", NOW)
        with self.assertRaisesRegex(self.board.Refused, "a step he takes himself"):     # his run made a step of his
            self.board.edit_line(self.vault, "clock-t6", "  run:: owner", "  note:: by hand", "planner", NOW)
        self.board.add_requirement(self.vault, "clock-t6", "The clock is started", "planner", NOW, run_owner=True)
        with self.assertRaises(self.board.Refused):
            self.board.add_requirement(self.vault, "clock-t6", "The shelf is up", "planner", NOW)

    def test_a_step_of_his_recorded_met_can_be_put_right(self):
        for old, new in (("- The disk is bougth ^%s", "- The disk is bought ^%s"), ("  met:: bought", "")):
            with self.subTest(old=old):
                self.chore("clock-t6", run=True)
                disk = self.board.add_requirement(self.vault, "clock-t6", "The disk is bougth", "planner", NOW)
                self.board.edit_line(self.vault, "clock-t6", "- The disk is bougth ^%s" % disk, "- The disk is bougth ^%s\n  met:: bought" % disk, "planner", NOW)
                self.board.add_order(self.vault, "clock-t6", "builders", NOW, "planner", covers=[self.rid])
                self.board.edit_line(self.vault, "clock-t6", old % disk if "%" in old else old, new % disk if "%" in new else new, "planner", NOW)
                self.orders_done()
                self.assertEqual(self.state(), "open", "until he records it")
                self.setUp()

    def test_an_order_that_covers_a_step_of_his_does_not_take_it_for_him(self):
        self.chore("clock-t6", run=True)
        disk = self.board.add_requirement(self.vault, "clock-t6", "The disk is bought", "planner", NOW)
        self.board.edit_line(self.vault, "clock-t6", "- The disk is bought ^%s" % disk, "- The disk is bought ^%s\n  met:: bought" % disk, "planner", NOW)
        self.board.add_order(self.vault, "clock-t6", "builders", NOW, "planner", covers=[self.rid, disk])
        self.board.edit_line(self.vault, "clock-t6", "  met:: bought", "", "planner", NOW)
        self.orders_done()
        self.assertEqual(self.state(), "open")

    def test_with_a_step_put_back_no_order_is_the_planner_s_to_write(self):
        self.chore("clock-t6", run=True)
        disk = self.board.add_requirement(self.vault, "clock-t6", "The disk is bought", "planner", NOW)
        self.board.edit_line(self.vault, "clock-t6", "- The disk is bought ^%s" % disk, "- The disk is bought ^%s\n  met:: bought" % disk, "planner", NOW)
        third = self.board.add_requirement(self.vault, "clock-t6", "The store is moved", "planner", NOW, run_owner=True)
        self.board.add_order(self.vault, "clock-t6", "builders", NOW, "planner", covers=[self.rid, disk])
        self.assertIn("clock-t6", self.listed())
        self.board.edit_line(self.vault, "clock-t6", "  met:: bought", "", "planner", NOW)
        self.assertNotIn("clock-t6", self.listed(), "his step first")
        for _ in ("its order open", "and done"):
            with self.assertRaises(self.board.Refused):
                self.board.issue_order(self.config(), "clock-t6", "builders", NOW, "planner", covers=[third])
            self.orders_done()
        self.assertNotIn("clock-t6", self.listed())

    def test_a_step_an_order_built_is_no_step_of_his(self):
        self.chore("clock-t6", run=True, component="store")
        shelf = self.board.add_requirement(self.vault, "clock-t6", "The shelf is up", "planner", NOW)
        with self.board.locked(self.vault):
            rec = self.board.load(self.vault)
            self.board._save_many(self.vault, rec, [("tasks", dict(rec.tasks["clock-t6"], gained=[shelf]))], "test", NOW, "set")
        self.board.add_order(self.vault, "clock-t6", "builders", NOW, "planner", covers=[shelf])
        self.orders_done()
        self.board.change(self.vault, "clock-t6", {"component": "owner"}, "planner", NOW)
        self.assertIn("clock-t6", self.listed())
        self.board.add_order(self.vault, "clock-t6", "builders", NOW, "planner", covers=[self.rid])
        self.orders_done()
        self.assertEqual(self.state(), "done")

    def test_one_open_again_for_another_run_is_nobody_s_mistake(self):
        import efficiency_records
        self.chore("clock-t6", run=True)
        self.board.add_order(self.vault, "clock-t6", "builders", NOW, "planner", covers=[self.rid])
        self.board.add_requirement(self.vault, "clock-t6", "The store is moved", "planner", NOW, run_owner=True)
        self.assertEqual(efficiency_records._gained(self.vault), {"clock-t6": []})

    def test_the_command_s_orders_leave_the_other_run_to_ask_for(self):
        self.chore("clock-t6", run=True)
        self.board.add_requirement(self.vault, "clock-t6", "The store is moved", "planner", NOW, run_owner=True)
        self.board.issue_order(self.config(), "clock-t6", "builders", NOW, "planner", covers=[self.rid])
        self.orders_done()
        self.assertEqual(self.state(), "open")

    def test_an_order_withdrawn_for_one_that_covers_less_leaves_the_other_run(self):
        self.chore("clock-t6", run=True)
        second = self.board.add_requirement(self.vault, "clock-t6", "The store is moved", "planner", NOW, run_owner=True)
        both = self.board.add_order(self.vault, "clock-t6", "builders", NOW, "planner", covers=[self.rid, second])
        self.board.add_order(self.vault, "clock-t6", "builders", NOW, "planner", covers=[self.rid])
        with self.board.locked(self.vault):
            rec = self.board.load(self.vault)
            self.board._save_many(self.vault, rec, [("orders", dict(rec.orders[both], status="withdrawn"))], "test", NOW, "set")
        self.orders_done()
        self.assertEqual(self.state(), "open")

    def test_a_run_added_by_edit_is_left_to_ask_for(self):
        self.chore("clock-t6", run=True)
        self.board.add_order(self.vault, "clock-t6", "builders", NOW, "planner", covers=[self.rid])
        self.board.edit_line(self.vault, "clock-t6", "## Requirements", "## Requirements\n\n- The clock is started. ^clock-t6-r9\n  run:: owner", "planner", NOW)
        self.orders_done()
        self.assertEqual(self.state(), "open")

    def test_a_request_goes_with_the_chore_merged(self):
        self.chore("clock-t7", run=True)
        self.chore("clock-t6", run=True)
        with self.board.locked(self.vault):
            rec = self.board.load(self.vault)
            self.board._save_many(self.vault, rec, [("tasks", dict(rec.tasks["clock-t7"], left={"how": "merged", "to": "clock-t6", "why": "one cause"})), (
                "runs", {"id": "a-run", "by": "builders", "request": "a-run.md", "result": None, "orders": [], "at": NOW, "task": "clock-t7"})], "test", NOW, "set")
        self.assertNotIn("clock-t6", self.listed())
        self.board.result(self.vault, "a-run", "ran, exit 0", "kit", NOW)
        self.assertEqual([r["id"] for r in self.board.runs_ended_well(self.board.load(self.vault), "clock-t6")], ["a-run"])
        with self.board.locked(self.vault):             # a denial of the one that left is of other work
            rec = self.board.load(self.vault)
            denied = dict(next(iter(rec.orders.values())), id="wo-%d" % 90, task="clock-t7", status="withdrawn", rulings=[
                {"verdict": "deny", "by": "inspector", "at": NOW + MIN}])
            self.board._save_many(self.vault, rec, [("orders", denied), ("runs", dict(rec.runs["a-run"], task="clock-t6"))], "test", NOW, "set")
        self.assertEqual([r["id"] for r in self.board.runs_ended_well(self.board.load(self.vault), "clock-t6")], ["a-run"])

    def test_a_denial_after_the_merge_puts_a_run_brought_along_aside(self):
        self.chore("clock-t7", run=True)
        self.chore("clock-t6", run=True)
        oid = self.board.add_order(self.vault, "clock-t6", "builders", NOW, "planner", covers=[self.rid])

        def left_and_denied(at):
            with self.board.locked(self.vault):
                rec = self.board.load(self.vault)
                self.board._save_many(self.vault, rec, [
                    ("tasks", dict(rec.tasks["clock-t7"], left={"how": "merged", "to": "clock-t6", "why": "one cause", "at": NOW + 10 * MIN})),
                    ("orders", dict(rec.orders[oid], rulings=[{"verdict": "deny", "by": "inspector", "at": at}])),
                    ("runs", {"id": "a-run", "by": "builders", "request": "a-run.md", "result": "ran, exit 0", "result_at": NOW, "orders": [],
                              "at": NOW, "task": "clock-t7"})], "test", NOW, "set")
            return [r["id"] for r in self.board.runs_ended_well(self.board.load(self.vault), "clock-t6")]
        self.assertEqual(left_and_denied(NOW + 5 * MIN), ["a-run"], "before the merge, of other work")
        self.assertEqual(left_and_denied(NOW + 20 * MIN), [], "the code has changed since")

    def test_a_chore_of_the_vault_s_with_its_order_is_never_the_planner_s(self):
        self.chore("clock-t7", run=False, component="vault")
        self.board.add_order(self.vault, "clock-t7", "vault", NOW, "kit", covers=[self.rid])
        self.board.add_requirement(self.vault, "clock-t7", "The page reads so", "planner", NOW)
        self.assertNotIn("clock-t7", self.listed())

    def test_one_from_before_with_a_step_left_beside_its_order_is_not_the_planner_s(self):
        self.chore("clock-t6", run=True)
        self.board.add_requirement(self.vault, "clock-t6", "The disk is bought", "planner", NOW)
        self.board.add_order(self.vault, "clock-t6", "builders", NOW, "planner", covers=[self.rid])
        self.assertNotIn("clock-t6", self.listed())

    def test_another_run_added_to_one_given_out_is_the_planner_s(self):
        self.chore("clock-t6", run=False)                                   # covered already, before this release
        oid = self.board.add_order(self.vault, "clock-t6", "builders", NOW, "planner", covers=[self.rid])
        with self.board.locked(self.vault):
            rec = self.board.load(self.vault)
            self.board._save_many(self.vault, rec, [("orders", dict(rec.orders[oid], status="done"))], "test", NOW, "set")
        self.assertNotIn("clock-t6", self.listed())
        self.board.add_requirement(self.vault, "clock-t6", "The clock is started", "planner", NOW, run_owner=True)
        self.assertIn("clock-t6", self.listed())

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
        self.assertEqual({r.get("task") for r in self.board.load(self.vault).runs.values()}, {"clock-t2"})


for _name in [n for n in dir(RF.RunForm) if n.startswith("test_")]:
    setattr(TheInspectorsRun, _name, None)              # its own cases run in its own file


if __name__ == "__main__":
    unittest.main()
