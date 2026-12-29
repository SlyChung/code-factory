#!/usr/bin/env python3
"""v19.3 (K1): the planner, started fresh for one job on its list, through the watcher's own turn().

Its list holds three kinds of job:
  spec     commits in the vault's repository that touch a spec page; commits within planner.settle_minutes of each
           other make one job, ready once the last is settle_minutes old; a commit that touches only the board's record
           or a note the kit renders makes none; the first look takes the vault as it is and makes none
  orders   a task nearing opening with no work orders: its phase open and every task it waits for with each of its
           orders picked (a task with none waiting is near when its phase opens)
  stuck    an order made stuck by denials (K4)
Nothing starts or types to the planner without a job on its list, never while the usage gate is shut; the start names
the job and takes the job's model ([planner]'s spec_model, orders_model). One job a session: it is stopped when it
registers idle (its work filed) and started fresh for the next. The loop never clears it or types to it. Each start and
stop is a line in the record's log, so the monitor records a session's cost against its job, as an order's.

    python3 -m unittest discover -s bin/tests -p 'test_v19_3_planner.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import watched as Wd  # noqa: E402

NOW, MIN = Wd.NOW, Wd.MIN


class Planner(Wd.Watched):
    def setUp(self):
        super().setUp()
        import floor
        old = floor.session_start, floor.session_stop
        self.addCleanup(lambda: (setattr(floor, "session_start", old[0]), setattr(floor, "session_stop", old[1])))
        floor.session_start = lambda config, stem, prompt, model=None: self.launched.append((stem, prompt, model))
        floor.session_stop = lambda config, stem: self.up.discard(stem)
        os.makedirs(os.path.join(self.vault, "Specs"), exist_ok=True)
        self.up.discard("planner")
        self.turn(NOW - 60 * MIN)             # the first look: the vault as it is makes no job

    def planner_starts(self):
        return [x for x in self.launched if x[0] == "planner"]

    def spec_commit(self, name, t, text="A page.\n"):
        path = os.path.join(self.vault, "Specs", name + ".md")
        with open(path, "w") as h:
            h.write(text)
        self.vgit(t, "add", path)
        self.vgit(t, "commit", "-q", "-m", "spec: " + name)

    def vgit(self, t, *args):
        import subprocess
        env = dict(os.environ, GIT_AUTHOR_DATE="@%d +0000" % t, GIT_COMMITTER_DATE="@%d +0000" % t)
        r = subprocess.run(["git", "-C", self.vault, "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
                           + list(args), capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def jobs(self, now=NOW):
        import floor
        return floor.planner_jobs(self.config(), now)

    def phase_open(self, number="1"):
        if "p" + number not in self.board.load(self.vault).phases:
            self.board.add_phase(self.vault, number, "owner", NOW - 7200)
        self.board.sign(self.vault, number, "open", "owner", NOW - 7200)

    def task(self, tid, waits=(), state="planned"):
        self.board.add_task(self.vault, tid, "p1-clock1", "a task " + tid, "planner", NOW - 3600, component="store",
                            waits_for=list(waits))
        if state != "planned":
            self.board.change(self.vault, tid, {"state": state}, "owner", NOW - 3600)

    def idle(self, now):
        r = self.run_board("idle", "planner", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)


class SpecJobs(Planner):
    def test_three_spec_commits_in_two_minutes_make_one_job_and_one_start(self):
        for k in range(3):
            self.spec_commit("page-%d" % k, NOW + k * MIN)
        self.turn(NOW + 3 * MIN)
        self.assertEqual(self.planner_starts(), [], "not before planner.settle_minutes after the last")
        self.turn(NOW + 8 * MIN)
        starts = self.planner_starts()
        self.assertEqual(len(starts), 1)
        self.assertIn("spec", starts[0][1])
        self.assertEqual(starts[0][2], "opus", "a spec job takes [planner]'s spec_model")
        self.assertEqual([j["kind"] for j in self.jobs(NOW + 8 * MIN)], ["spec"])
        self.assertEqual(len(self.jobs(NOW + 8 * MIN)[0]["commits"]), 3)

    def test_commits_further_apart_than_the_settle_time_make_two_jobs(self):
        self.spec_commit("page-a", NOW)
        self.spec_commit("page-b", NOW + 6 * MIN)
        self.assertEqual([len(j["commits"]) for j in self.jobs(NOW + 20 * MIN)], [1, 1])

    def test_a_record_only_commit_makes_none(self):
        self.add_order()
        self.board.settle(self.vault, NOW)
        self.turn(NOW + 20 * MIN)
        self.assertEqual(self.planner_starts(), [])
        self.assertEqual(self.jobs(NOW + 20 * MIN), [])

    def test_the_planners_own_board_commands_make_no_job(self):
        r = self.run_board("add", "goal", "p1-clock9", "Another goal", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.run_board("gap", "add", "1", "task", "the store's batch size is not said", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.jobs(NOW + 20 * MIN), [])

    def test_the_moved_requirements_a_commit_names_go_with_the_job(self):
        path = os.path.join(self.vault, "Specs", "clock.md")
        with open(path, "w") as h:
            h.write("A page.\n")
        self.vgit(NOW, "add", path)
        self.vgit(NOW, "commit", "-q", "-m", "spec: a change order applied\n\nMoved: clock-store-commits-r1, "
                  "clock-store-commits-r2")
        self.assertEqual(self.jobs(NOW + 10 * MIN)[0]["moved"], ["clock-store-commits-r1", "clock-store-commits-r2"])

    def moved_commit(self, moved):
        path = os.path.join(self.vault, "Specs", "clock.md")
        with open(path, "w") as h:
            h.write("A page.\n")
        self.vgit(NOW, "add", path)
        self.vgit(NOW, "commit", "-q", "-m", "spec: a change order applied\n\nMoved: " + moved)

    def test_moved_none_is_no_requirement(self):
        self.moved_commit("none")
        self.assertEqual(self.jobs(NOW + 10 * MIN)[0]["moved"], [])

    def test_a_changed_requirement_reaches_exactly_the_tasks_that_carry_it(self):
        """K2: the start names, for each requirement that moved, the tasks whose requirement carries its spec ID."""
        for tid, sid in (("p1-t5-builders", "clock-store-commits-r1"), ("p1-t6-builders", "clock-store-commits-r3")):
            self.task(tid)
            r = self.run_board("add", "requirement", tid, "When a tick has observations, the store shall commit once.",
                               "--spec", sid, where="planner")
            self.assertEqual(r.returncode, 0, r.stderr)
        self.moved_commit("clock-store-commits-r1, clock-chime-r1")
        self.turn(NOW + 10 * MIN)
        prompt = self.planner_starts()[0][1]
        self.assertIn("clock-store-commits-r1 (on p1-t5-builders)", prompt)
        self.assertIn("clock-chime-r1 (on no task)", prompt)
        self.assertNotIn("p1-t6-builders", prompt)


class Requirements(Planner):
    def test_the_planner_writes_a_tasks_requirement_with_its_spec_id(self):
        self.task("p1-t5-builders")
        r = self.run_board("add", "requirement", "p1-t5-builders", "When a tick has observations, the store shall commit "
                           "once.", "--spec", "^clock-store-commits-r1", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        req = self.board.requirements(self.board.load(self.vault).tasks["p1-t5-builders"])[-1]
        self.assertEqual([l.strip() for l in req["lines"]], ["spec:: ^clock-store-commits-r1"])

    def test_a_spec_id_is_a_requirement_id(self):
        self.task("p1-t5-builders")
        r = self.run_board("add", "requirement", "p1-t5-builders", "When x, the y shall z.", "--spec", "clock store",
                           where="planner")
        self.assertEqual(r.returncode, 2)

    def test_the_vault_no_longer_writes_a_tasks_requirements(self):
        r = self.run_board("add", "requirement", "p1-t2-builders", "When x, the y shall z.", where="vault")
        self.assertNotEqual(r.returncode, 0)


class OrderJobs(Planner):
    def test_a_task_whose_predecessor_has_an_order_still_open_is_not_near(self):
        self.write_config(Wd.CONFIG + '\n[board]\ntests_and_code = "one"\n')
        self.phase_open()
        self.task("p1-t4-builders", state="open")
        self.task("p1-t5-builders", waits=["p1-t4-builders"])
        r = self.add_order(task="p1-t4-builders")
        self.assertEqual(r.returncode, 0, r.stderr)
        last = r.stdout.split()[0]
        self.board.settle(self.vault, NOW)
        self.assertNotIn("p1-t5-builders", [j.get("task") for j in self.jobs()], "p1-t4-builders's last order is still open")
        r = self.run_board("pick", last, where="readers")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("p1-t5-builders", [j.get("task") for j in self.jobs()], "p1-t4-builders's last order picked")

    def test_the_last_order_is_the_code_order(self):
        self.phase_open()
        self.board.settle(self.vault, NOW)
        self.task("p1-t5-builders", waits=["p1-t2-builders"])
        r = self.run_board("pick", self.other, session=False)       # the second tests order: its code order waits
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("p1-t5-builders", [j.get("task") for j in self.jobs()], "p1-t2-builders's code orders are not picked")

    def test_its_phase_not_open_it_is_not_near(self):
        self.board.add_phase(self.vault, "1", "owner", NOW - 7200)
        self.task("p1-t5-builders")
        self.assertNotIn("p1-t5-builders", [j.get("task") for j in self.jobs()])
        self.phase_open()
        self.assertIn("p1-t5-builders", [j.get("task") for j in self.jobs()])

    def test_a_task_with_orders_is_off_the_list(self):
        self.phase_open()
        self.task("p1-t5-builders")
        r = self.add_order(task="p1-t5-builders")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("p1-t5-builders", [j.get("task") for j in self.jobs()])

    def test_an_orders_job_takes_the_orders_model(self):
        self.phase_open()
        self.task("p1-t5-builders")
        self.turn(NOW)
        starts = self.planner_starts()
        self.assertEqual(len(starts), 1)
        self.assertIn("p1-t5-builders", starts[0][1])
        self.assertEqual(starts[0][2], "sonnet")


class Starts(Planner):
    def test_with_an_empty_list_nothing_starts_it(self):
        self.turn(NOW)
        self.turn(NOW + 30 * MIN)
        self.assertEqual(self.planner_starts(), [])

    def test_the_gate_shut_starts_nothing(self):
        self.spec_commit("page-a", NOW)
        self.gate = True
        self.turn(NOW + 10 * MIN)
        self.assertEqual(self.planner_starts(), [])
        self.gate = False
        self.turn(NOW + 11 * MIN)
        self.assertEqual(len(self.planner_starts()), 1)

    def test_one_job_a_session_stopped_when_it_registers_idle_then_started_fresh_for_the_next(self):
        self.spec_commit("page-a", NOW)
        self.spec_commit("page-b", NOW + 20 * MIN)
        self.turn(NOW + 10 * MIN)
        self.assertEqual(len(self.planner_starts()), 1)
        self.up.add("planner")
        self.lane("planner", state="working", last_call=NOW + 11 * MIN)
        self.turn(NOW + 30 * MIN)
        self.assertEqual(len(self.planner_starts()), 1, "never started over a job it is on")
        self.assertEqual(self.typed_to("planner"), [], "never typed to mid-job")
        self.idle(NOW + 31 * MIN)
        self.lane("planner", state="idle", last_call=NOW + 31 * MIN)
        self.turn(NOW + 32 * MIN)
        self.assertNotIn("planner", self.up, "stopped once its work is filed")
        self.assertEqual(self.typed_to("planner"), [], "never cleared: stopped")
        self.turn(NOW + 33 * MIN)
        self.assertEqual(len(self.planner_starts()), 2, "fresh, for the next job")
        self.assertIn("page-b", self.planner_starts()[1][1] + " ".join(
            c for j in self.jobs(NOW + 33 * MIN) for c in j.get("names", [])))

    def test_each_start_and_stop_is_in_the_records_log_against_its_job(self):
        self.spec_commit("page-a", NOW)
        self.turn(NOW + 10 * MIN)
        self.up.add("planner")
        self.idle(NOW + 12 * MIN)
        self.lane("planner", state="idle", last_call=NOW + 12 * MIN)
        self.turn(NOW + 13 * MIN)
        jobs = [e for e in self.board.log_entries(self.vault) if e.get("kind") == "job"]
        self.assertEqual([e["what"] for e in jobs], ["start", "stop"])
        self.assertEqual(jobs[0]["id"], jobs[1]["id"])
        self.assertTrue(jobs[0]["id"].startswith("spec@"))
        self.assertEqual(jobs[0]["agent"], "planner")

    def test_a_sessions_cost_is_recorded_against_its_job(self):
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "monitor", "collector"))
        import order_costs
        self.spec_commit("page-a", NOW)
        self.turn(NOW + 10 * MIN)
        costs = order_costs.OrderCosts(self.vault, {"planner": "planner"})
        job = costs.order_of("planner")
        self.assertTrue(job and job.startswith("spec@"), job)
        self.up.add("planner")
        r = self.run_board("gap", "add", "1", "goal", "the page names no goal's outcome", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.idle(NOW + 12 * MIN)
        self.lane("planner", state="idle", last_call=NOW + 12 * MIN)
        self.turn(NOW + 13 * MIN)
        self.assertIsNone(costs.order_of("planner"))
        info = costs.info()[job]
        self.assertEqual((info["agent"], info["type"], info["how"]), ("planner", "planner", "filed"))

    def test_a_session_that_files_nothing_is_counted_and_its_job_waits(self):
        self.phase_open()
        self.task("p1-t5-builders")
        self.turn(NOW)
        self.up.add("planner")
        self.idle(NOW + 2 * MIN)
        self.lane("planner", state="idle", last_call=NOW + 2 * MIN)
        self.turn(NOW + 3 * MIN)
        self.turn(NOW + 4 * MIN)
        self.assertEqual(len(self.planner_starts()), 1, "not started again at once for the same job")
        import floor
        self.assertEqual([e["kind"] for e in floor.read_log(self.config()) if e.get("agent") == "planner"
                          and e.get("kind") == "empty"], ["empty"])

    def test_a_session_that_writes_only_orders_filed_them(self):
        """V20 (K2, the day): the orders `factory board add order` writes are the planner's in the record's log, so the
        session that wrote its task's orders is counted as filed, not empty."""
        import floor
        self.phase_open()
        self.task("p1-t5-builders")
        self.turn(NOW)
        self.assertEqual([j["kind"] for j in self.jobs(NOW)], ["orders"])
        self.up.add("planner")
        r = self.add_order(task="p1-t5-builders", stem="builders")
        self.assertEqual(r.returncode, 0, r.stderr)
        made = r.stdout.split()[:2]
        self.assertEqual({e.get("who") for e in self.board.log_entries(self.vault)
                          if e.get("id") in made and e.get("kind") == "order"}, {"planner"})
        self.idle(NOW + 2 * MIN)
        self.lane("planner", state="idle", last_call=NOW + 2 * MIN)
        self.turn(NOW + 3 * MIN)
        self.assertEqual([e["kind"] for e in floor.read_log(self.config()) if e.get("agent") == "planner"
                          and e.get("kind") == "empty"], [])
        stops = [e for e in self.board.log_entries(self.vault) if e.get("kind") == "job" and e.get("what") == "stop"]
        self.assertEqual([(s.get("fields") or {}).get("how") for s in stops], ["filed"])

    def test_started_and_silent_past_grounding_hours_is_a_finding_that_stands(self):
        import floor
        self.phase_open()
        self.task("p1-t5-builders")
        self.turn(NOW)
        self.up.add("planner")
        later = NOW + 2 * 3600 + MIN
        self.lane("planner", state="busy", last_call=later)
        self.turn(later)
        self.turn(later + MIN)
        self.assertEqual([f["cause"] for f in floor.findings(self.config())
                          if (f.get("cause") or {}).get("kind") == "grounding"], [{"kind": "grounding"}],
                         "told once, and still standing after the pass that clears findings whose cause is gone")


class PlannerDown(Planner):
    """The brief's "nobody answers": the planner down, a task nearing opening waits, and Health names it after
    floor.stall_hours, once; its orders written, the finding goes."""

    def waits(self):
        import floor
        return [f for f in floor.findings(self.config()) if (f.get("cause") or {}).get("kind") == "planner wait"]

    def test_a_task_waiting_on_the_planner_past_stall_hours_is_named_on_health_until_its_orders_land(self):
        import floor
        floor.session_start = lambda config, stem, prompt, model=None: None      # it never comes up
        self.phase_open()
        self.task("p1-t5-builders")
        self.turn(NOW)
        self.turn(NOW + 23 * 3600)
        self.assertEqual(self.waits(), [], "not before floor.stall_hours")
        later = NOW + 24 * 3600 + MIN
        self.turn(later)
        self.turn(later + MIN)
        got = self.waits()
        self.assertEqual([f["letter"] for f in got], ["p1-t5-builders"], "named once")
        self.assertIn("planner", got[0]["what"])
        self.assertIn("24 h", got[0]["what"])
        r = self.add_order(task="p1-t5-builders", stem="builders")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(later + 2 * MIN)
        self.assertEqual(self.waits(), [], "its orders written, the finding goes")


if __name__ == "__main__":
    unittest.main()
