#!/usr/bin/env python3
"""v21.11: the faults a factory's letters reported on v21, each a small one.

  K2  the planner's list: what stops work comes first, a spec that keeps changing starves nobody, and a carried task is
      its receiving goal's
  K3  a question put to the planner is a job, and the planner may answer it
  K4  asked for help, a board command does nothing; a word that reads as an option is never taken as text
  K5  a task moved to another goal leaves no removal uncommitted
  K6  the vault check takes the callout `factory spec apply` writes
  K7  a run request is replaced while its order is held on it
  K8  a denial may name a requirement the report has a test for

K1 (CLAUDE_ARGS) is in test_factory_up.py and test_v21_8_launch.py, the test plugin's names in tests/test_factory_req.py,
the run queue in the drain hook's own tests, and the Roadmap's days in monitor/tests.

    python3 -m unittest discover -s bin/tests -p 'test_v21_11_letters.py'
"""
import os
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "monitor", "collector"))
import test_fleetcheck as F  # noqa: E402
import test_v19_2_forms as Forms_  # noqa: E402
import test_v19_2_run_form as RF  # noqa: E402
import test_v19_3_planner as P  # noqa: E402

NOW, MIN = P.NOW, P.MIN


class ThePlannersList(P.Planner):
    def setUp(self):
        super().setUp()
        self.phase_open()
        self.task("p1-t5-builders")
        self.board.add_requirement(self.vault, "p1-t5-builders", "The clock shall keep the hour", "planner", NOW - 3600)

    def stuck(self):
        oid = self.board.add_order(self.vault, "p1-t2-builders", "builders", NOW, "planner")
        o = dict(self.board.load(self.vault).orders[oid], status="stuck", stuck_by="denials", stuck="denied twice: no")
        with self.board.locked(self.vault):
            self.board._save_many(self.vault, self.board.load(self.vault), [("orders", o)], "kit", NOW, "test")
        return oid

    def ids(self, now, state=None):
        import floor
        return [j["id"].split("@")[0] + ("@" + j["task"] if j.get("task") else "")
                for j in floor.planner_jobs(self.config(), now, state)]

    def last(self, kind):
        import floor
        return dict(floor.own(self.config())["planner"], last=kind)

    def test_an_order_stuck_by_denials_comes_before_a_spec_job(self):
        self.stuck()
        self.spec_commit("page", NOW)
        self.assertEqual(self.ids(NOW + 10 * MIN)[:2], ["stuck@p1-t2-builders", "spec"])

    def test_after_a_spec_job_the_others_come_before_the_next(self):
        self.spec_commit("page", NOW)
        self.assertEqual(self.ids(NOW + 10 * MIN, self.last("orders")), ["spec", "orders@p1-t5-builders"])
        self.assertEqual(self.ids(NOW + 10 * MIN, self.last("spec")), ["orders@p1-t5-builders", "spec"])

    def test_a_task_a_waiting_spec_job_moves_stays_behind_it(self):
        self.board.add_requirement(self.vault, "p1-t5-builders", "The clock shall commit", "planner", NOW - 3600,
                                   spec="clock-store-commits-r1")
        self.moved("clock-store-commits-r1")
        self.assertEqual(self.ids(NOW + 10 * MIN, self.last("spec")), ["spec", "orders@p1-t5-builders"])

    def test_it_is_not_started_while_that_spec_job_waits_or_settles(self):
        # its session down, a spec job waits floor.planner_restart_minutes, and the next on the list was started
        self.board.add_requirement(self.vault, "p1-t5-builders", "The clock shall commit", "planner", NOW - 3600,
                                   spec="clock-store-commits-r1")
        self.moved("clock-store-commits-r1")
        self.turn(NOW + MIN)
        self.assertEqual(self.planner_starts(), [], "the commit has not settled")
        self.turn(NOW + 10 * MIN)
        self.up.discard("planner")                     # down, with nothing filed
        for k in (13, 14, 15):
            self.turn(NOW + k * MIN)
        self.assertEqual(["spec@" in s[1] for s in self.planner_starts()], [True])

    def moved(self, rid):
        path = os.path.join(self.vault, "Specs", "clock.md")
        with open(path, "w") as h:
            h.write("A page.\n")
        self.vgit(NOW, "add", path)
        self.vgit(NOW, "commit", "-q", "-m", "spec: a change order applied\n\nChange-order: x\nMoved: " + rid)

    def test_a_stuck_order_of_a_task_a_waiting_spec_job_moves_stays_behind_it(self):
        self.stuck()
        self.board.add_requirement(self.vault, "p1-t2-builders", "The clock shall commit", "planner", NOW - 3600,
                                   spec="clock-store-commits-r1")
        self.moved("clock-store-commits-r1")
        self.assertEqual(self.ids(NOW + 10 * MIN)[:2], ["spec", "stuck@p1-t2-builders"])

    def test_a_page_changed_by_hand_holds_the_tasks_that_carry_its_requirements(self):
        self.board.add_requirement(self.vault, "p1-t5-builders", "The clock shall commit", "planner", NOW - 3600,
                                   spec="clock-store-commits-r1")
        with open(os.path.join(self.vault, "Specs", "face.png"), "wb") as h:
            h.write(b"\x89PNG\xff\xfe")                     # a picture beside a page stops no job
        self.vgit(NOW, "add", "Specs/face.png")
        self.spec_commit("Café clock", NOW, "- The clock shall commit twice. ^clock-store-commits-r1\n")
        self.assertEqual(self.ids(NOW + 10 * MIN, self.last("spec")), ["spec", "orders@p1-t5-builders"])
        import floor
        seen = dict(self.last("spec"), seen=floor.vault_head(self.config()))
        self.spec_commit("Café clock", NOW + 20 * MIN, "Dropped.\n")
        self.assertEqual(self.ids(NOW + 30 * MIN, seen), ["spec", "orders@p1-t5-builders"], "a requirement the commit took off")
        self.spec_commit("Café clock", NOW + 40 * MIN, "- The clock shall commit. ^clock-store-commits-r1\n" + "A line.\n" * 9)
        seen["seen"] = floor.vault_head(self.config())
        self.vgit(NOW + 50 * MIN, "mv", "Specs/Café clock.md", "Specs/Clock.md")
        self.spec_commit("Clock", NOW + 50 * MIN, "A line.\n" * 9)
        self.assertEqual(self.ids(NOW + 60 * MIN, seen), ["spec", "orders@p1-t5-builders"], "the page renamed in the same commit")

    def test_two_spec_jobs_are_not_started_one_after_the_other_while_a_task_waits(self):
        self.spec_commit("page-a", NOW)
        self.spec_commit("page-b", NOW + 6 * MIN)
        self.turn(NOW + 20 * MIN)
        self.up.add("planner")
        self.idle(NOW + 21 * MIN)
        self.turn(NOW + 22 * MIN)
        self.turn(NOW + 23 * MIN)
        self.assertEqual([("spec@" in s[1], "orders@p1-t5-builders" in s[1]) for s in self.planner_starts()],
                         [(True, False), (False, True)])

    def test_a_question_between_two_spec_jobs_takes_nobody_s_turn(self):
        self.spec_commit("page-a", NOW)
        self.spec_commit("page-b", NOW + 6 * MIN)
        self.turn(NOW + 20 * MIN)
        self.up.add("planner")
        qid, _ = self.asked()
        self.idle(NOW + 21 * MIN)
        self.turn(NOW + 22 * MIN)
        self.turn(NOW + 23 * MIN)
        self.up.add("planner")
        self.run_board("answer", qid, "The first one", where="planner")
        self.idle(NOW + 24 * MIN)
        self.turn(NOW + 25 * MIN)
        self.turn(NOW + 26 * MIN)
        self.assertEqual([next(k for k in ("spec@", "question@", "orders@p1-t5-builders") if k in s[1]) for s in self.planner_starts()],
                         ["spec@", "question@", "orders@p1-t5-builders"])

    def test_a_carried_task_is_its_receiving_goal_s_once_its_own_is_accomplished(self):
        # its own goal's phase is closed or it has none: no order was ever asked for it
        self.board.add_goal(self.vault, "p8-clock8", "The next one", "planner", NOW - 3600, phase="8")
        self.board.add_phase(self.vault, "8", "owner", NOW - 3600)
        rec = self.board.load(self.vault)
        goal = dict(rec.goals["p1-clock1"])
        goal["body"] = list(goal.get("body") or []) + [{"text": ["", "carried forward:: [[p1-t5-builders]] - not begun · to [[p8-clock8]]", ""]}]
        with self.board.locked(self.vault):
            self.board._save_many(self.vault, self.board.load(self.vault), [("goals", goal)], "kit", NOW, "test")
        self.assertIn("orders@p1-t5-builders", self.ids(NOW), "worked in its own goal while that one works")
        with self.board.locked(self.vault):
            rec = self.board.load(self.vault)
            goal = dict(rec.goals["p1-clock1"], front=dict(rec.goals["p1-clock1"]["front"], state="accomplished"))
            self.board._save_many(self.vault, rec, [("goals", goal)], "kit", NOW, "test")
        self.assertNotIn("orders@p1-t5-builders", self.ids(NOW), "its receiving goal's phase is not open")
        self.board.sign(self.vault, "8", "open", "owner", NOW)
        self.board.sign(self.vault, "1", "close", "owner", NOW)
        self.assertIn("orders@p1-t5-builders", self.ids(NOW))
        self.finished_there()

    def again(self, rec):
        """A record changed in place, as read again: what was worked out from it before is dropped (closing.of)."""
        rec._standing = None
        return rec

    def test_a_goal_waits_for_the_tasks_carried_to_it(self):
        self.board.add_goal(self.vault, "p8-clock8", "The next one", "planner", NOW, phase="8")
        self.board.add_task(self.vault, "p1-t8-builders", "p8-clock8", "its own", "planner", NOW, component="store")
        rec = self.board.load(self.vault)
        rec.goals["p8-clock8"]["front"]["state"] = "working"
        rec.tasks["p1-t8-builders"]["front"]["state"] = "done"
        self.assertEqual(self.board.goal_state(self.again(rec), "p8-clock8"), "ready for review")
        rec.goals["p1-clock1"]["body"].append({"text": ["", "carried forward:: [[p1-t5-builders]] - not begun · to [[p8-clock8]]", ""]})
        rec.goals["p1-clock1"]["front"]["state"] = "accomplished"
        self.assertEqual(self.board.goal_state(self.again(rec), "p8-clock8"), "working")
        self.assertNotIn(("p8-clock8", "ready for review"), [(c["id"], c["worked_out"]) for c in self.board.derived(rec)])
        rec.tasks["p1-t5-builders"]["front"]["state"] = "done"
        self.assertEqual(self.board.goal_state(self.again(rec), "p8-clock8"), "ready for review")

    def test_a_goal_is_not_planned_by_the_tasks_carried_to_it(self):
        # as v22.3 has it: they would open it, and take it off the planner's list, with none of its own work planned
        import floor
        import unplanned
        self.board.add_goal(self.vault, "p8-clock8", "The next one", "planner", NOW, phase="8")
        self.phase_open("8")
        rec = self.board.load(self.vault)
        rec.goals["p1-clock1"]["body"].append({"text": ["", "carried forward:: [[p1-t5-builders]] - not begun · to [[p8-clock8]]", ""]})
        rec.goals["p1-clock1"]["front"]["state"] = "accomplished"
        self.assertIn(("8", "p8-clock8"), floor.taskless_goals(rec))
        self.assertEqual(unplanned.why_not(rec, "p8-clock8"), ["it has no tasks"])

    def test_a_task_carried_to_no_goal_of_the_record_stays_its_own_goal_s(self):
        import floor
        rec = self.board.load(self.vault)
        rec.goals["p1-clock1"]["body"].append({"text": ["", "carried forward:: [[p1-t5-builders]] - not begun · to [[p1-clock88]]", ""]})
        self.phase_open("2")
        rec.goals["p1-clock1"]["front"].update(state="accomplished", phase="2")     # its phase still open
        rec.phases["p2"] = self.board.load(self.vault).phases["p2"]
        self.assertIn("orders@p1-t5-builders", [j["id"] for j in floor.order_jobs(rec)])

    def test_a_task_carried_twice_moves_one_accomplished_goal_at_a_time(self):
        for g in ("p8-clock8", "p9-clock9"):
            self.board.add_goal(self.vault, g, "The next one", "planner", NOW, phase=g[-1])
        rec = self.board.load(self.vault)
        for g, to in (("p1-clock1", "p8-clock8"), ("p8-clock8", "p9-clock9")):
            rec.goals[g]["body"].append({"text": ["", "carried forward:: [[p1-t5-builders]] - not begun · to [[%s]]" % to, ""]})
        self.assertEqual(self.board.carried_goals(self.again(rec)), {})
        rec.goals["p1-clock1"]["front"]["state"] = "accomplished"
        self.assertEqual(self.board.carried_goals(self.again(rec)), {"p1-t5-builders": "p8-clock8"}, "its second goal still works on it")
        rec.goals["p8-clock8"]["front"]["state"] = "accomplished"
        self.assertEqual(self.board.carried_goals(self.again(rec)), {"p1-t5-builders": "p9-clock9"})
        rec.goals["p8-clock8"]["body"][-1]["text"][1] = "carried forward:: [[p1-t5-builders]] - not begun"      # to the goal after it
        rec.goals["p9-clock9"]["front"]["after"] = ["[[p8-clock8]]"]
        self.assertEqual(self.board.carried_goals(self.again(rec)), {"p1-t5-builders": "p9-clock9"})
        rec.goals["p9-clock9"]["front"]["state"] = "accomplished"     # a loop stops
        rec.goals["p9-clock9"]["body"].append({"text": ["", "carried forward:: [[p1-t5-builders]] - not begun · to [[p8-clock8]]", ""]})
        self.assertIn(self.board.carried_goals(self.again(rec))["p1-t5-builders"], ("p8-clock8", "p9-clock9"))

    def carried(self, chain, task="p1-t5-builders", kind=None, **states):
        """The task planned, carried along chain; states: each goal's, by the number in its name."""
        for g in chain[1:]:
            self.board.add_goal(self.vault, g, "The next one", "planner", NOW, phase=g[-1])
            self.phase_open(g[-1])
        with self.board.locked(self.vault):
            rec = self.board.load(self.vault)
            for g, to in zip(chain, chain[1:]):
                rec.goals[g]["body"].append({"text": ["", "carried forward:: [[%s]] - not begun · to [[%s]]" % (task, to), ""]})
            for g in chain:
                rec.goals[g]["front"]["state"] = states["g" + g[-1]]
            rec.tasks[task]["front"]["state"] = "planned"
            self.board._save_many(self.vault, rec, [("goals", rec.goals[g]) for g in chain] + [("tasks", rec.tasks[task])],
                                  "kit", NOW, "test")

    def test_the_vault_opens_a_chore_carried_to_a_working_goal(self):
        import unplanned
        self.board.add_task(self.vault, "p1-t6-builders", "p1-clock1", "a chore", "planner", NOW, component="vault", kind="chore")
        self.carried(["p1-clock1", "p8-clock8"], "p1-t6-builders", g1="accomplished", g8="working")
        self.board.sign(self.vault, "1", "close", "owner", NOW)
        self.assertIsNone(unplanned.opening_refused(self.board.load(self.vault), "p1-t6-builders", "open"))

    def test_a_task_carried_twice_opens_in_the_goal_that_works_on_it(self):
        import floor
        self.carried(["p1-clock1", "p8-clock8", "p9-clock9"], g1="accomplished", g8="working", g9="planned")
        self.assertIn(("p1-t5-builders", "open"), floor.opens_pass(self.config(), NOW))
        self.assertIn(("p1-t5-builders", "working"), [(t, g) for _, t, _, g in floor.board_tasks(self.config())])

    def test_the_install_files_a_gap_for_a_task_carried_to_an_open_phase(self):
        import plannerinstall
        self.carried(["p1-clock1", "p8-clock8"], g1="accomplished", g8="working")
        self.board.sign(self.vault, "1", "close", "owner", NOW)
        rec = self.board.load(self.vault)
        self.assertIn("p1-t5-builders", plannerinstall.tasks_to_gap(rec))
        self.assertEqual(plannerinstall.phase_of(rec, "p1-t5-builders"), "8")

    def test_a_carried_task_s_coverage_row_is_in_its_receiving_goal_s_phase(self):
        import unplanned
        self.board.add_order(self.vault, "p1-t5-builders", "builders", NOW, "planner")
        self.board.add_requirement(self.vault, "p1-t5-builders", "The clock shall keep the minute", "planner", NOW)
        self.carried(["p1-clock1", "p8-clock8"], g1="accomplished", g8="working")
        rows = [r for r in unplanned.coverage_rows(self.board.load(self.vault)) if r["holds"] == ["p1-t5-builders"]]
        self.assertTrue(rows)
        self.assertEqual({r["phase"] for r in rows}, {"8"})

    def finished_there(self):
        """The carried task all met, and a chore of the vault's carried with it: worked in the receiving goal."""
        import floor
        import theloop
        keeper = next(s for s, a in self.config().agents.items() if a["type"] == "vault")
        self.board.add_task(self.vault, "p1-t6-builders", "p1-clock1", "a chore", "planner", NOW, component="vault", kind="chore")
        self.board.add_requirement(self.vault, "p1-t6-builders", "The page shall say so", "planner", NOW)
        with self.board.locked(self.vault):
            rec = self.board.load(self.vault)
            one, two = dict(rec.goals["p1-clock1"]), dict(rec.goals["p8-clock8"])
            one["front"], two["front"] = dict(one["front"], state="accomplished"), dict(two["front"], state="working")
            one["body"] = list(one["body"]) + [{"text": ["", "carried forward:: [[p1-t6-builders]] - not begun · to [[p8-clock8]]", ""]}]
            tasks = [("tasks", dict(rec.tasks[t], front=dict(rec.tasks[t]["front"], state="open"))) for t in ("p1-t5-builders", "p1-t6-builders")]
            self.board._save_many(self.vault, rec, [("goals", one), ("goals", two)] + tasks, "kit", NOW, "test")
        for r in self.board.requirements(self.board.load(self.vault).tasks["p1-t5-builders"]):
            self.board.met(self.vault, r["id"], "store.py:1", "planner", NOW)
        self.assertEqual(len(floor.met_pass(self.config(), NOW)), 1, "its check order")
        import rollup
        self.assertEqual(rollup._vault_chores(self.board.load(self.vault)), ["p1-t6-builders"], "the install's plan says so")
        got = theloop.vault_orders(self.config(), self.board.load(self.vault), NOW, NOW)
        self.assertEqual([(s, w.split(": ")[-1]) for s, w in got], [(keeper, "p1-t6-builders")])

    # ---------------------------------------------------------------- K3
    def asked(self):
        oid = self.board.add_order(self.vault, "p1-t2-builders", "builders", NOW, "planner")
        self.board.settle(self.vault, NOW)
        self.board.pick(self.vault, oid, "builders", NOW)
        return self.board.ask(self.vault, oid, "planner", "Which store?", "builders", NOW), oid

    def test_a_question_to_the_planner_is_a_job_until_it_is_answered(self):
        qid, oid = self.asked()
        self.spec_commit("page", NOW)
        self.assertEqual(self.jobs(NOW + 10 * MIN)[0]["id"], "question@" + qid)
        self.turn(NOW + 10 * MIN)
        [start] = self.planner_starts()
        self.assertIn("factory board answer %s" % qid, start[1])
        self.assertIn(oid, start[1])
        listed = self.run_board("jobs", "planner", where="planner").stdout
        self.assertIn("1. question@%s · %s, asked by builders, holds %s: answer it" % (qid, qid, oid), listed)
        r = self.run_board("answer", qid, "The first one", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("question@" + qid, [j["id"] for j in self.jobs(NOW + 10 * MIN)])

    def test_the_install_s_plan_and_the_monitor_give_the_jobs_in_the_kit_s_order(self):
        import floor
        import rollup
        import work_source
        qid, _ = self.asked()
        self.stuck()
        self.board.add_goal(self.vault, "p8-clock8", "The next one", "planner", NOW, phase="8")
        self.board.add_phase(self.vault, "8", "owner", NOW)
        rec, config = self.board.load(self.vault), self.config()
        kinds = [j["kind"] for j in self.jobs(NOW)]
        self.assertEqual(kinds[:4], ["question", "stuck", "phase", "orders"])
        self.assertEqual([j["kind"] for j in floor.record_jobs(rec, "planner")], kinds)
        self.assertEqual(rollup.first_jobs(config, rec, {"phases": ["8"]})["planner"], "the answer to " + qid)
        doc = work_source.work(rec, [], NOW, config=config, agents=[{"name": "planner", "type": "planner"}])
        self.assertEqual([j["status"] for a in doc["agents"] if a["name"] == "planner" for j in a["jobs"]], kinds)

    def test_a_question_to_another_is_none_of_its_jobs(self):
        qid, oid = self.asked()
        self.board.ask(self.vault, oid, "keeper", "Which hour?", "builders", NOW)
        self.assertEqual([j["id"] for j in self.jobs() if j["kind"] == "question"], ["question@" + qid])


class TheWords(Forms_.Forms):
    """K4"""
    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(self.root, "inspector"), exist_ok=True)
        self.write_config("")
        r = self.form("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one_commit")
        self.assertEqual(r.returncode, 0, r.stderr)

    def ruled(self, *args):
        return self.run_board("rule", self.wo, *args, session=False)      # v22.2: the plain form is the owner's

    def test_asked_for_help_it_rules_nothing(self):
        for args in (("confirm", "--help"), ("deny", "--failed", "t2-r1", "--help"), ("confirm", "-h")):
            r = self.ruled(*args)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("usage: factory board", r.stdout)
            self.assertEqual(self.order()["status"], "reported", args)
        for args in (("--help",), ("-h",), ("add", "--help"), ("add", "goal", "--help")):     # another type's command too
            r = self.run_board(*args, where="inspector")
            self.assertEqual((r.returncode, r.stdout.split(" <")[0].split(" ")[:3]), (0, ["usage:", "factory", "board"]), r.stderr)

    def test_an_option_it_does_not_take_is_refused_and_not_filed_as_text(self):
        for args in (("deny", "--failed", "t2-r1", "--no-such-option"), ("confirm", "--quietly"),
                     ("deny", "it lost a commit", "--failed", "t2-r1")):
            r = self.ruled(*args)
            self.assertEqual(r.returncode, 2, args)
            self.assertIn("nothing was written", r.stderr)
            self.assertEqual(self.order()["status"], "reported", args)
        r = self.run_board("add", "goal", "p1-clock9", "A goal", "--phse", "2", where="planner")
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("p1-clock9", self.board.load(self.vault).goals)
        for words in (("goal", "p1-clock9", "A goal", "--rank", "3"), ("task", "p1-t9-builders", "p1-clock1", "A task", "--phase", "2"),
                      ("requirement", "p1-t2-builders", "The clock shall ring", "--chore")):       # another command's option
            r = self.run_board("add", *words, where="planner")
            self.assertEqual(r.returncode, 2, words)
            self.assertIn("nothing was written", r.stderr)

    def test_a_note_in_quotes_that_names_an_option_passes(self):
        r = self.ruled("deny", "--failed", "t2-r1", "--force is passed where the page forbids it")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.order()["notes"][-1], "--force is passed where the page forbids it")

    def test_the_options_each_command_takes_still_pass(self):
        r = self.run_board("add", "task", "p1-clock1", "A task", "--component", "store", "--owner", "builders", "--rank", "3", "--chore",
                           where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.run_board("add", "requirement", r.stdout.split()[0], "The clock shall ring", "--run-owner", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)


class ADenial(Forms_.Forms):
    """K8"""
    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(self.root, "inspector"), exist_ok=True)

    def test_it_may_name_a_requirement_added_while_the_order_ran_that_the_report_tests(self):
        for sentence in ("The clock shall chime", "The clock shall stop"):
            self.board.add_requirement(self.vault, "p1-t2-builders", sentence, "planner", NOW)
        *_, tested, untested = [r["id"] for r in self.board.requirements(self.board.load(self.vault).tasks["p1-t2-builders"])]
        r = self.form("done", self.wo, "--commit", "abc1234", "--test", "t2-r1=test_one_commit", "--test", tested + "=test_chime")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.write_config("")
        r = self.run_board("rule", self.wo, "deny", "--failed", untested, "no test", where="inspector")
        self.assertEqual(r.returncode, 2, "the report names no test for it")
        r = self.run_board("rule", self.wo, "deny", "--failed", tested, "it never chimes", where="inspector")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.order()["rulings"][-1]["failed"], [tested])


    def test_it_may_name_one_whose_test_was_frozen_for_the_code(self):
        self.board.add_requirement(self.vault, "p1-t2-builders", "The clock shall chime", "planner", NOW)
        rid = self.board.requirements(self.board.load(self.vault).tasks["p1-t2-builders"])[-1]["id"]
        rec = self.board.load(self.vault)
        o = dict(rec.orders[self.wo], covers=["t2-r1"], report={"commit": "abc1234"},
                 frozen={"commit": "abc0000", "tests": {rid: "test_chime"}})
        self.assertEqual(self.board.coverable(rec, o), ["t2-r1", rid])


class AMovedTask(Forms_.Forms):
    """K5"""
    def setUp(self):
        super().setUp()
        self.board.add_goal(self.vault, "p8-clock8", "Another", "planner", NOW)
        self.board.add_task(self.vault, "p1-t7-builders", "p1-clock1", "A task", "planner", NOW)
        self.old = self.path()

    def git(self, *args):
        r = subprocess.run(["git", "-C", self.vault, "-c", "user.name=t", "-c", "user.email=t@example.invalid"] + list(args),
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def path(self):
        return self.board.load(self.vault).rel["p1-t7-builders"]

    def folders(self):
        return [p for p in self.git("ls-tree", "-r", "--name-only", "HEAD", "Board/record/tasks").split() if "p1-t7-builders" in p]

    def move(self):
        """The task under another goal, its record's folder with it."""
        import json
        with self.board.locked(self.vault):
            rec = self.board.load(self.vault)
            item = json.loads(json.dumps(rec.tasks["p1-t7-builders"]))
            item["front"]["goal"] = "[[p8-clock8]]"
            if item.get("note"):
                item["note"] = item["note"].replace("p1-clock1", "p8-clock8")
            self.board._save(self.vault, rec, "tasks", item, "planner", NOW, "set", {"goal": "p8-clock8"})

    def test_the_old_file_goes_in_the_same_commit(self):
        self.move()
        self.assertNotEqual(self.path(), self.old)
        self.assertEqual(self.folders(), [self.path()])
        self.assertEqual(self.git("status", "--short", "Board/record"), "")

    def test_a_move_that_fails_puts_the_old_file_back(self):
        hook = os.path.join(self.vault, ".git", "index.lock")
        open(hook, "w").close()
        with self.assertRaises(OSError):
            self.move()
        os.remove(hook)
        self.assertEqual(self.path(), self.old)
        self.assertEqual(self.git("status", "--short", "Board/record"), "")

    def test_a_removal_an_older_release_left_is_committed_and_another_missing_file_is_not(self):
        self.move()
        kept = os.path.join(self.vault, self.old)
        os.makedirs(os.path.dirname(kept), exist_ok=True)
        with open(kept, "w") as h:
            h.write("{}")
        self.git("add", "--", self.old)
        self.git("commit", "-q", "-m", "both, as before v21.11")
        os.remove(kept)
        lost = self.board.load(self.vault).rel["p1-t2-builders"]
        os.remove(os.path.join(self.vault, lost))
        self.assertEqual(self.board.commit_moved(self.vault), [self.old])
        self.assertEqual(self.folders(), [self.path()])
        self.assertEqual(self.git("status", "--short", "Board/record").split(), ["D", lost])


class TheKitsRestart(Forms_.Forms):
    """K1"""
    def test_a_model_left_over_in_the_shell_is_not_the_millwright_s(self):
        import restarts
        with mock.patch.dict(os.environ, FACTORY_START_MODEL="haiku", CLAUDE_ARGS="'left over'"), \
                mock.patch.object(restarts.subprocess, "run") as run, mock.patch("halt.door", return_value=None), \
                mock.patch.object(restarts, "go_on_prompt", lambda c, s: "the job"):
            run.return_value.configure_mock(returncode=0, stdout="", stderr="")
            self.assertIsNone(restarts.start_agent(self.config(), "wright", ""))
        self.assertEqual(run.call_args.kwargs["env"]["CLAUDE_ARGS"], "'the job'")
        self.assertEqual(run.call_args.args[0][1:], ["up", "--job", "wright"])
        self.assertNotIn("FACTORY_START_MODEL", run.call_args.kwargs["env"])


class TheRunForm(RF.RunForm):
    """K7"""
    def test_a_waiting_request_is_replaced_while_the_order_is_held_on_it(self):
        self.form("run", self.wo, *self.whole())
        [first] = self.queue()
        r = self.form("run", self.wo, *self.whole(**{"--why": "the service, as the owner asked", "--refiles": first[:-3]}))
        self.assertEqual(r.returncode, 0, r.stderr)
        [second] = [n for n in self.queue() if n != first]
        o = self.order()
        self.assertEqual((o["status"], [l["id"] for l in o["links"]]), ("held", [first[:-3], second[:-3]]))
        whats = [e["what"] for e in self.board.log_since(self.vault, {})[0] if e.get("id") == self.wo]
        self.assertEqual(whats[-2:], ["run", "refile"], "the loop reads `run` as the order this session just ended")
        r = self.form("run", self.wo, *self.whole(**{"--why": "once more", "--refiles": first[:-3]}))
        self.assertEqual((r.returncode, len(self.queue())), (2, 2), "one replacement each: two would both run")
        self.assertIn("name that one in --refiles", r.stderr)
        queue = os.path.join(self.root, "mail", "runs")
        import fleetlib
        import fleetruns
        old = os.stat(queue).st_mtime - 3600
        for n in (first, second):
            os.utime(os.path.join(queue, n), (old, old))
        with mock.patch.object(fleetlib, "log_append"):
            self.assertEqual(fleetruns.supersede(self.config()), [(first[:-3], second[:-3])])
        self.run_pass()
        self.run_pass()
        self.assertEqual(self.order()["status"], "held", "on the new one alone")
        self.assertEqual(self.board.unresolved(self.board.load(self.vault), self.order()), [("run", second[:-3])])

    def test_a_request_another_order_s_replaces_is_not_replaced_again(self):
        self.form("run", self.wo, *self.whole())
        [first] = self.queue()
        other = self.board.add_order(self.vault, "p1-t2-builders", "builders", NOW, "planner")
        self.board.settle(self.vault, NOW)
        self.board.pick(self.vault, other, "builders", NOW)
        r = self.form("run", other, *self.whole(**{"--refiles": first[:-3]}))
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.form("run", self.wo, *self.whole(**{"--refiles": first[:-3]}))
        self.assertEqual((r.returncode, len(self.queue())), (2, 2))
        self.assertIn("name that one in --refiles", r.stderr)

    def test_a_held_order_takes_no_other_request(self):
        self.form("run", self.wo, *self.whole())
        [first] = self.queue()
        r = self.form("run", self.wo, *self.whole(**{"--why": "another"}))
        self.assertEqual(r.returncode, 2)
        self.assertIn("--refiles", r.stderr)
        self.assertEqual(self.queue(), [first])


for _name in [n for n in dir(RF.RunForm) if n.startswith("test_")]:
    setattr(TheRunForm, _name, None)                    # its own cases run in its own file


class TheCallout(F.Vault):
    """K6"""
    SPEC = "Specs/The Tick Clock.md"

    def test_a_callout_that_names_its_change_order_passes_and_one_that_names_nothing_does_not(self):
        import changeorder
        line = changeorder._callout("2026-12-03-design-ticks", {"added": [], "changed": [], "removed": [], "prose": []})[0]
        self.edit(self.SPEC, "> [!pending] [[p1-t5-builders]]", line)
        self.assertEqual([f for f in self.failures() if f["rule"] == "spec.pending"], [])
        self.edit(self.SPEC, line, "> [!pending] change order")
        self.assertFails("spec.pending", self.SPEC, 19, "names no change order and no task")


if __name__ == "__main__":
    unittest.main()
