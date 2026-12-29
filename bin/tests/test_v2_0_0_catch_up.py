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
        self.board.add_task(self.vault, tid, "p1-clock1", "a chore", "planner", NOW - 3600, component=component, kind="chore")
        self.rid = self.board.add_requirement(self.vault, tid, "The clock is installed", "planner", NOW - 3600, run_owner=run)

    def listed(self):
        return [j["task"] for j in self.jobs() if j["kind"] == "orders"]

    def test_one_whose_run_an_agent_asks_for_is_the_planner_s_to_give_out(self):
        self.chore("p1-t6-builders", run=True)
        self.assertIn("p1-t6-builders", self.listed())
        self.board.add_order(self.vault, "p1-t6-builders", "builders", NOW, "planner", covers=[self.rid])
        self.assertNotIn("p1-t6-builders", self.listed(), "the agent has it")

    def test_one_with_no_run_to_ask_for_stays_the_owner_s(self):
        self.chore("p1-t6-builders", run=False)
        self.chore("p1-t7-builders", run=True, component="vault")
        self.assertEqual([t for t in self.listed() if t in ("p1-t6-builders", "p1-t7-builders")], [])

    def test_one_whose_run_is_already_met_is_not_listed(self):
        self.chore("p1-t6-builders", run=True)
        self.board.met(self.vault, self.rid, "the clock's first start, exit 0", "planner", NOW)
        self.assertNotIn("p1-t6-builders", self.listed())

    def test_the_install_files_its_gap_as_any_task_s(self):
        import plannerinstall
        self.chore("p1-t6-builders", run=True)
        self.chore("p1-t7-builders", run=False)
        got = plannerinstall.tasks_to_gap(self.board.load(self.vault))
        self.assertIn("p1-t6-builders", got)
        self.assertNotIn("p1-t7-builders", got)

    def test_health_says_whose_step_is_next(self):
        import floor
        self.chore("p1-t6-builders", run=True)
        self.chore("p1-t7-builders", run=False)
        got = {c["task"]: c for c in floor.owner_chores_at(self.vault)}
        self.assertEqual(got["p1-t6-builders"]["run"], "run", "what to run comes to him as a run request, filed yet or not")
        self.assertIsNone(got["p1-t7-builders"]["run"], "his now")

    def test_one_asked_for_from_a_letter_is_not_asked_for_again(self):
        self.chore("p1-t6-builders", run=True)
        oid = self.board.add_order(self.vault, "p1-t2-builders", "builders", NOW, "planner")
        with self.board.locked(self.vault):
            self.board._save_many(self.vault, self.board.load(self.vault), [("runs", {
                "id": "a-run", "by": "builders", "request": "a-run.md", "result": None, "orders": [oid], "at": NOW,
                "task": "p1-t6-builders"})], "test", NOW, "run")
        self.assertNotIn("p1-t6-builders", self.listed(), "it waits for the owner")
        self.board.result(self.vault, "a-run", "ran, exit 2", "kit", NOW)
        self.assertIn("p1-t6-builders", self.listed())
        self.assertEqual(self.board.runs_ended_well(self.board.load(self.vault), "p1-t6-builders"), [])
        self.board.result(self.vault, "a-run", "ran, exit 0", "kit", NOW)
        self.assertEqual([r["id"] for r in self.board.runs_ended_well(self.board.load(self.vault), "p1-t6-builders")], ["a-run"])
        words = "the owner ran a-run for it with exit 0: record what that proves met, and order only what is left"
        self.assertIn(words, self.run_board("jobs", "planner", where="planner").stdout)
        self.turn(NOW + MIN)
        self.assertIn(words, " ".join(s[1] for s in self.planner_starts() if "orders@p1-t6-builders" in s[1]))

    def test_one_held_on_its_request_with_no_order_is_not_listed(self):
        import plannerinstall
        self.chore("p1-t6-builders", run=True)
        self.board.change(self.vault, "p1-t6-builders", {"state": "held", "holds": ["[[a-run]]"]}, "kit", NOW)
        self.assertNotIn("p1-t6-builders", self.listed(), "bin/heldtasks.py settles it")
        self.assertNotIn("p1-t6-builders", plannerinstall.tasks_to_gap(self.board.load(self.vault)))

    def test_a_request_from_before_names_its_task_in_its_file_s_name(self):
        import mailnames
        self.chore("p1-t6-builders", run=True)
        oid = self.board.add_order(self.vault, "p1-t2-builders", "builders", NOW, "planner")
        name = mailnames.build("2027-01-15", "builders", "the service", task="p1-t6-builders")
        with self.board.locked(self.vault):
            self.board._save_many(self.vault, self.board.load(self.vault), [("runs", {
                "id": name[:-3], "by": "builders", "request": name, "result": None, "orders": [oid], "at": NOW})], "test", NOW, "run")
        self.assertNotIn("p1-t6-builders", self.listed())

    def test_a_run_ended_when_its_verdict_says(self):
        import datetime
        import fleetruns
        import theloop
        oid = self.board.add_order(self.vault, "p1-t2-builders", "builders", NOW, "planner")
        with self.board.locked(self.vault):
            self.board._save_many(self.vault, self.board.load(self.vault), [("runs", {
                "id": "a-run", "by": "builders", "request": "a-run.md", "result": None, "orders": [oid], "at": NOW})], "test", NOW, "run")
        folder = os.path.join(fleetruns.queue(self.config()), self.config().layout["handled"])
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "a-run.verdict.md"), "w") as h:
            h.write("**Verdict:** ran, exit 0\n**When:** %s\n" % datetime.datetime.fromtimestamp(
                NOW, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        theloop.resolve_runs(self.config(), self.vault, NOW + 6 * MIN)
        [run] = self.board.runs_ended_well(self.board.load(self.vault), "p1-t2-builders")
        self.assertEqual(self.board.ended(run), NOW, "not when the pass read it")

    def test_a_chore_with_a_step_of_his_own_too_is_his_until_that_is_met(self):
        import floor
        self.chore("p1-t6-builders", run=True)
        disk = self.board.add_requirement(self.vault, "p1-t6-builders", "The disk is bought", "planner", NOW - 3600)
        self.assertNotIn("p1-t6-builders", self.listed(), "no order can cover his own step")
        self.assertEqual(floor.owner_chores_at(self.vault)[0]["run"], "rest")
        self.board.met(self.vault, disk, "bought, 12-28", "owner", NOW)
        self.assertIn("p1-t6-builders", self.listed())
        self.assertEqual(floor.owner_chores_at(self.vault)[0]["run"], "run")

    def refused(self, words, call, *args, **kw):
        with self.assertRaisesRegex(self.board.Refused, words):
            call(self.vault, *args, **kw)

    def test_what_one_given_out_or_done_asks_for_stands(self):
        import closing
        self.board.add_task(self.vault, "p1-t7-builders", "p1-clock1", "a chore", "planner", NOW, component="owner", kind="chore")
        self.board.add_requirement(self.vault, "p1-t7-builders", "The shelf is up", "planner", NOW)
        self.chore("p1-t6-builders", run=True)
        disk = self.board.add_requirement(self.vault, "p1-t6-builders", "The disk is bougth", "planner", NOW)
        self.board.met(self.vault, disk, "bought", "owner", NOW)
        met, = [l for r in self.board.requirements(self.board.load(self.vault).tasks["p1-t6-builders"]) if r["id"] == disk for l in r["lines"]]
        self.board.edit_line(self.vault, "p1-t6-builders", met, "", "planner", NOW)       # with no order out, anything is put right
        self.board.met(self.vault, disk, "bought", "owner", NOW)
        self.board.add_order(self.vault, "p1-t6-builders", "builders", NOW, "planner", covers=[self.rid])
        run = "- The clock is started. ^t6-r9\n  run:: owner"
        for words in ("has an order", "is a chore of the owner's, and done"):
            for sort in (True, False):
                self.refused(words, self.board.add_requirement, "p1-t6-builders", "The clock is started", "planner", NOW, run_owner=sort)
            self.refused(words, self.board.edit_line, "p1-t6-builders", "## Requirements", "## Requirements\n\n" + run, "planner", NOW)
            self.refused(words, self.board.edit_line, "p1-t6-builders", "  run:: owner", "  note:: by hand", "planner", NOW)
            self.refused(words, self.board.edit_line, "p1-t6-builders", met, "", "planner", NOW)
            self.refused(words, self.board.change, "p1-t6-builders", {"component": "store"}, "planner", NOW)
            with mock.patch.object(closing, "_leaves", return_value=[]):
                self.refused(words + "|not done", closing.merge, "p1-t7-builders", "p1-t6-builders", "one cause", "planner", NOW)
            self.board.edit_line(self.vault, "p1-t6-builders", "- The clock is installed ^" + self.rid, "- The clock is installed ^" + self.rid + "\n  note:: as built", "planner", NOW)
            self.board.edit_line(self.vault, "p1-t6-builders", "  note:: as built", "", "planner", NOW)
            self.orders_done()
            self.assertEqual(self.state(), "done")
            self.recorded(state="done")

    def test_one_done_with_no_order_takes_no_other_run(self):
        self.chore("p1-t6-builders", run=True)
        self.recorded(state="done")
        self.refused("and done", self.board.add_requirement, "p1-t6-builders", "The clock is started", "planner", NOW, run_owner=True)

    def test_one_whose_check_the_inspector_has_takes_nothing_new(self):
        self.chore("p1-t6-builders", run=True)
        self.board.met(self.vault, self.rid, "exit 0", "planner", NOW)
        self.board.add_order(self.vault, "p1-t6-builders", "inspector", NOW, "kit", covers=[self.rid], extra={"kind": "met", "status": "reported"})
        self.refused("has an order", self.board.add_requirement, "p1-t6-builders", "The clock is started", "planner", NOW, run_owner=True)

    def test_a_trade_s_with_orders_does_not_become_his(self):
        self.chore("p1-t6-builders", run=True, component="store")
        self.board.add_order(self.vault, "p1-t6-builders", "builders", NOW, "planner", covers=[self.rid])
        self.refused("has an order", self.board.change, "p1-t6-builders", {"component": "owner"}, "planner", NOW)

    def test_its_order_covers_every_run_of_his(self):
        self.chore("p1-t6-builders", run=True)
        disk = self.board.add_requirement(self.vault, "p1-t6-builders", "The disk is bought", "planner", NOW)
        second = self.board.add_requirement(self.vault, "p1-t6-builders", "The store is moved", "planner", NOW, run_owner=True)

        def issue(*covers):
            return self.board.issue_order(self.config(), "p1-t6-builders", "builders", NOW, "planner", covers=covers)
        for covers in ([self.rid, second], [self.rid, second, disk]):
            with self.assertRaisesRegex(self.board.Refused, "factory board met %s" % disk):
                issue(*covers)
        self.board.met(self.vault, disk, "bought", "owner", NOW)
        for covers in ([], [self.rid]):
            with self.assertRaisesRegex(self.board.Refused, "--covers %s,%s" % (self.rid, second)):
                issue(*covers)
        issue(self.rid, second)
        self.assertNotIn("p1-t6-builders", self.listed())
        self.orders_done()
        self.assertEqual(self.state(), "done")

    def test_one_set_aside_with_its_code_order_withdrawn_is_listed_again(self):
        self.chore("p1-t6-builders", run=True)
        for kind in ("tests", "code"):
            oid = self.board.add_order(self.vault, "p1-t6-builders", "builders", NOW, "planner", covers=[self.rid], extra={"kind": kind})
        self.orders_done()
        with self.board.locked(self.vault):
            rec = self.board.load(self.vault)
            self.board._save_many(self.vault, rec, [("orders", dict(rec.orders[oid], status="withdrawn")), ("tasks", dict(
                rec.tasks["p1-t6-builders"], aside={"past": self.board.order_number(oid)}))], "test", NOW, "set")
        self.assertIn("p1-t6-builders", self.listed())

    def recorded(self, **front):
        with self.board.locked(self.vault):
            rec = self.board.load(self.vault)
            task = rec.tasks["p1-t6-builders"]
            self.board._save_many(self.vault, rec, [("tasks", dict(task, front=dict(task["front"], **front)))], "test", NOW, "set")

    def state(self):
        return self.board.task_state(self.board.load(self.vault), "p1-t6-builders")

    def orders_done(self):
        with self.board.locked(self.vault):
            rec = self.board.load(self.vault)
            self.board._save_many(self.vault, rec, [("orders", dict(o, status="done")) for o in rec.orders.values() if o["status"] != "withdrawn"],
                                  "test", NOW, "set")

    def test_a_request_goes_with_the_chore_merged(self):
        self.chore("p1-t7-builders", run=True)
        self.chore("p1-t6-builders", run=True)
        with self.board.locked(self.vault):
            rec = self.board.load(self.vault)
            self.board._save_many(self.vault, rec, [("tasks", dict(rec.tasks["p1-t7-builders"], left={"how": "merged", "to": "p1-t6-builders", "why": "one cause"})), (
                "runs", {"id": "a-run", "by": "builders", "request": "a-run.md", "result": None, "orders": [], "at": NOW, "task": "p1-t7-builders"})], "test", NOW, "set")
        self.assertNotIn("p1-t6-builders", self.listed())
        self.board.result(self.vault, "a-run", "ran, exit 0", "kit", NOW)
        self.assertEqual([r["id"] for r in self.board.runs_ended_well(self.board.load(self.vault), "p1-t6-builders")], ["a-run"])
        with self.board.locked(self.vault):             # a denial of the one that left is of other work
            rec = self.board.load(self.vault)
            denied = dict(next(iter(rec.orders.values())), id="wo90", task="p1-t7-builders", status="withdrawn", rulings=[
                {"verdict": "deny", "by": "inspector", "at": NOW + MIN}])
            self.board._save_many(self.vault, rec, [("orders", denied), ("runs", dict(rec.runs["a-run"], task="p1-t6-builders"))], "test", NOW, "set")
        self.assertEqual([r["id"] for r in self.board.runs_ended_well(self.board.load(self.vault), "p1-t6-builders")], ["a-run"])

    def test_a_denial_after_the_merge_puts_a_run_brought_along_aside(self):
        self.chore("p1-t7-builders", run=True)
        self.chore("p1-t6-builders", run=True)
        oid = self.board.add_order(self.vault, "p1-t6-builders", "builders", NOW, "planner", covers=[self.rid])

        def left_and_denied(at):
            with self.board.locked(self.vault):
                rec = self.board.load(self.vault)
                self.board._save_many(self.vault, rec, [
                    ("tasks", dict(rec.tasks["p1-t7-builders"], left={"how": "merged", "to": "p1-t6-builders", "why": "one cause", "at": NOW + 10 * MIN})),
                    ("orders", dict(rec.orders[oid], rulings=[{"verdict": "deny", "by": "inspector", "at": at}])),
                    ("runs", {"id": "a-run", "by": "builders", "request": "a-run.md", "result": "ran, exit 0", "result_at": NOW, "orders": [],
                              "at": NOW, "task": "p1-t7-builders"})], "test", NOW, "set")
            return [r["id"] for r in self.board.runs_ended_well(self.board.load(self.vault), "p1-t6-builders")]
        self.assertEqual(left_and_denied(NOW + 5 * MIN), ["a-run"], "before the merge, of other work")
        self.assertEqual(left_and_denied(NOW + 20 * MIN), [], "the code has changed since")

    def test_a_chore_of_the_vault_s_with_its_order_is_never_the_planner_s(self):
        self.chore("p1-t7-builders", run=False, component="vault")
        self.board.add_order(self.vault, "p1-t7-builders", "vault", NOW, "kit", covers=[self.rid])
        self.board.add_requirement(self.vault, "p1-t7-builders", "The page reads so", "planner", NOW)
        self.assertNotIn("p1-t7-builders", self.listed())

    def test_one_from_before_with_a_step_left_beside_its_order_is_not_the_planner_s(self):
        self.chore("p1-t6-builders", run=True)
        self.board.add_requirement(self.vault, "p1-t6-builders", "The disk is bought", "planner", NOW)
        self.board.add_order(self.vault, "p1-t6-builders", "builders", NOW, "planner", covers=[self.rid])
        self.assertNotIn("p1-t6-builders", self.listed())

    def test_its_order_s_repository_is_not_known(self):
        import places
        self.chore("p1-t6-builders", run=True)
        oid = self.board.add_order(self.vault, "p1-t6-builders", "builders", NOW, "planner", covers=[self.rid])
        rec = self.board.load(self.vault)
        self.assertIsNone(places.repo_of(rec, rec.orders[oid]), "`owner` is no repository: it counts as every one")


class ThePlannersTurns(P.Planner):
    def test_a_job_about_the_lists_is_a_turn_between_two_spec_jobs(self):
        import closing
        self.phase_open()
        self.task("p1-t5-builders")
        self.board.add_requirement(self.vault, "p1-t5-builders", "The clock shall keep the hour", "planner", NOW - 3600)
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
                {"verdict": "confirm", "by": "inspector", "at": NOW, "runs": ["t2-r1"]}]))], "test", NOW, "set")

        def ask(**more):
            args = self.whole()
            return self.board.request_run(self.config(), dict(zip(args[::2], args[1::2]), order=self.wo, **more), "inspector", NOW)
        first = ask()
        ask(**{"--refiles": first})
        with self.assertRaises(self.board.Refused) as e:
            ask(**{"--refiles": first})
        self.assertIn("name that one in --refiles", str(e.exception))
        self.assertEqual(len(self.queue()), 2, "one replacement: two would both run")
        self.assertEqual({r.get("task") for r in self.board.load(self.vault).runs.values()}, {"p1-t2-builders"})


for _name in [n for n in dir(RF.RunForm) if n.startswith("test_")]:
    setattr(TheInspectorsRun, _name, None)              # its own cases run in its own file


if __name__ == "__main__":
    unittest.main()
