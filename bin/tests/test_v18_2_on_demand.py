#!/usr/bin/env python3
"""v18.2 (K7, K8): the orchestrator runs per task. The floor's orchestrator pass starts it, fresh, for the next open
task by the board's order (v19.2, K9: for its job list, the tasks without orders; the kit claims nothing) or for a
letter the floor pass left in its mailbox; one at a time; never while the usage gate is shut. It is stopped once idle for
floor.orchestrator_idle_minutes with its inbox empty and nothing it started unfinished. Started and nothing dispatched
or filed within floor.grounding_hours: Health says so and the alarm path is used, as for a silent agent.
`agents.<stem>.standing = true` returns it to a standing session. A stopped on-demand agent raises no roll call, no
"silent" line, no "down" line and no owed poke.

    python3 -m unittest discover -s bin/tests -p 'test_v18_2_on_demand.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v18_2_task_state as TS  # noqa: E402

F = TS.F
NOW = F.NOW
MIN = 60


class OnDemand(TS.TaskState):
    def setUp(self):
        super().setUp()
        self.up, self.started, self.stopped, self.alarms, self.handed = set(), [], [], [], []
        self.gate = False
        self.lanes = {}
        self.goal("clock-g1", "working")          # the review of #35 (item 2): the kit starts only a working goal's task
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "the goal")

    def goal(self, gid, state):
        goals = os.path.join(self.vault, "Board", "Goals")
        os.makedirs(goals, exist_ok=True)
        with open(os.path.join(goals, gid + ".md"), "w") as h:
            h.write("---\ntype: goal\nid: %s\nstate: %s\ntags: [goal]\n---\n\n# %s\n" % (gid, state, gid))

    def task_note(self, tid, goal="clock-g1", state="open", rank=2):
        d = os.path.join(self.vault, "Board", "Tasks", goal)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, tid + ".md"), "w") as h:
            h.write(TS.TASK.replace("clock-t2", tid).replace("clock-g1", goal).replace("state: open", "state: " + state)
                    .replace("rank: 2", "rank: %d" % rank))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", tid)

    def start(self, stem, prompt):
        self.started.append((stem, prompt))
        self.up.add(stem)

    def stop(self, stem):
        self.stopped.append(stem)
        self.up.discard(stem)

    def orch(self, now=NOW):
        import floor
        out = floor.orchestrator_pass(self.config(), now, running=lambda s: s in self.up, start=self.start,
                                      stop=self.stop, lanes=self.lanes, gate_shut=lambda: self.gate,
                                      alarm=lambda stem, since: self.alarms.append((stem, since)),
                                      poke=lambda stem, line: self.handed.append((stem, line)))
        floor.apply_writes(self.config(), now)
        return out

    def idle_for(self, minutes, now=NOW):
        self.lanes["orchestrator"] = {"state": "idle", "last_call": now - minutes * MIN, "context_tokens": 1000,
                                      "subs_running": 0}

    # ---------------------------------------------------------------- K7: started
    def test_started_for_its_job_list_and_the_kit_claims_nothing(self):
        # v19.2 (K9): retargeted from "started for the next open task, which the kit claims and the prompt names"
        self.orch()
        self.assertEqual([s for s, _ in self.started], ["orchestrator"])
        self.assertIn("factory board jobs orchestrator", self.started[0][1])
        self.assertEqual(self.props()[0]["state"], "open")

    def test_started_for_a_letter_the_floor_pass_left(self):
        with open(self.note, "w") as h:
            h.write(TS.TASK.replace("state: open", "state: claimed"))
        self.git("commit", "-q", "-am", "claimed")
        self.put("orchestrator", "2027-01-15-builders-clock-t2-which-branch.md",
                 [("From", "builders"), ("Asking for", "a decision"), ("Task", "clock-t2")], "Which branch?\n")
        self.floor_pass()
        self.orch()
        self.assertEqual(len(self.started), 1)
        self.assertIn("2027-01-15-builders-clock-t2-which-branch.md", self.started[0][1])

    def test_not_started_twice(self):
        self.orch()
        self.orch(now=NOW + MIN)
        self.assertEqual(len(self.started), 1)

    def test_restarted_its_list_holds_every_task_without_an_order_in_rank(self):
        # v19.2 (K9): retargeted from "one at a time, the next task waits for the last to be dispatched"
        self.orch()
        self.stop("orchestrator")                        # stopped, say, before it dispatched anything
        with open(os.path.join(self.vault, "Board", "Tasks", "clock-g1", "clock-t3.md"), "w") as h:
            h.write(TS.TASK.replace("clock-t2", "clock-t3").replace("rank: 2", "rank: 3"))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "t3")
        self.orch(now=NOW + MIN)
        self.assertEqual(len(self.started), 2)
        import floor
        self.assertEqual(floor.orchestrator_jobs(self.config()), ["clock-t2", "clock-t3"])
        self.assertEqual((self.task_state("clock-t2"), self.task_state("clock-t3")), ("open", "open"))

    def test_not_started_while_the_usage_gate_is_shut(self):
        self.gate = True
        out = self.orch()
        self.assertEqual(self.started, [])
        self.assertIn("usage gate", " ".join(o for _, o in out))

    # ---------------------------------------------------------------- K7: stopped
    def test_stopped_after_the_idle_time_and_not_before(self):
        self.orch()
        n = self.issue()
        self.work_order(n)
        self.floor_pass()                                 # dispatched: nothing it started is unfinished
        self.idle_for(9, now=NOW + 30 * MIN)
        self.orch(now=NOW + 30 * MIN)
        self.assertEqual(self.stopped, [], "not before floor.orchestrator_idle_minutes")
        self.idle_for(11, now=NOW + 30 * MIN)
        self.orch(now=NOW + 30 * MIN)
        self.assertEqual(self.stopped, ["orchestrator"])

    def test_not_stopped_with_a_letter_in_its_inbox_or_a_number_not_yet_dispatched(self):
        self.orch()
        self.issue()                                      # a number taken, its work order not filed
        self.idle_for(30)
        self.orch(now=NOW + 30 * MIN)
        self.assertEqual(self.stopped, [])

    # ---------------------------------------------------------------- K7: nobody answers
    def test_the_alarm_after_the_grounding_wait(self):
        self.orch()
        self.orch(now=NOW + 119 * MIN)
        self.assertEqual(self.alarms, [])
        self.orch(now=NOW + 121 * MIN)
        self.orch(now=NOW + 122 * MIN)
        self.assertEqual(self.alarms, [("orchestrator", NOW)], "once")
        import floor
        self.assertTrue([f for f in floor.findings(self.config()) if "orchestrator" in f["what"]], "Health says so")

    # ---------------------------------------------------------------- the review of #35, items 2, 3 and 5
    def test_only_a_working_goal_s_task_is_started_and_rank_counts_within_it(self):
        self.goal("clock-g2", "planned")
        self.task_note("clock-t9", goal="clock-g2", rank=1)         # lower rank, a goal not working
        self.orch()
        self.assertEqual(len(self.started), 1)
        import floor
        self.assertEqual(floor.orchestrator_jobs(self.config()), ["clock-t2"], "v19.2 (K9): on its job list")
        self.assertEqual(self.task_state("clock-t9"), "open")
        import floor
        said = [f["what"] for f in floor.findings(self.config()) if "not working" in f["what"]]
        self.assertEqual(len(said), 1, floor.findings(self.config()))
        self.orch(now=NOW + MIN)
        self.assertEqual(len([f for f in floor.findings(self.config()) if "not working" in f["what"]]), 1, "once")

    def test_a_task_claimed_before_the_install_with_no_order_is_resumed_first(self):
        self.task_note("clock-t1", state="claimed", rank=5)         # claimed by the vault before v18.2, no order yet
        import floor
        found = floor.place(self.config(), NOW)
        self.assertEqual(found, [])
        resume = floor.to_resume(self.config())
        self.assertEqual(resume, ["clock-t1"])
        self.assertIn("clock-t1", " ".join(floor.plan_lines(found, resume)))
        self.orch()
        self.assertEqual(len(self.started), 1)
        self.assertEqual(floor.orchestrator_jobs(self.config())[0], "clock-t1",
                         "v19.2 (K9): the grounding to resume first on its job list")
        self.assertEqual(self.task_state("clock-t2"), "open")

    def test_up_and_idle_with_a_letter_waiting_it_is_told_its_list_once(self):
        # v19.2 (K9): retargeted from "the next task is handed": told its job list by a fixed line, nothing claimed
        # the session waits on a question it filed nothing about; an open task is next
        self.put("orchestrator", "2027-01-15-builders-clock-t8-which-branch.md",
                 [("From", "builders"), ("Asking for", "a decision")], "Which branch?\n")
        self.up.add("orchestrator")
        self.idle_for(30)
        self.orch()
        self.assertEqual(self.started, [])
        self.assertEqual(len(self.handed), 1, "told by a fixed line")
        self.assertIn("factory board jobs orchestrator", self.handed[0][1])
        self.assertEqual(self.task_state("clock-t2"), "open")
        self.idle_for(30, now=NOW + MIN)
        self.orch(now=NOW + MIN)
        self.assertEqual(len(self.handed), 1, "once for the same list")

    def test_an_open_task_waiting_unstarted_is_named_on_health(self):
        self.put("orchestrator", "2027-01-15-builders-clock-t8-which-branch.md",
                 [("From", "builders"), ("Asking for", "a decision")], "Which branch?\n")
        self.up.add("orchestrator")
        self.lanes["orchestrator"] = {"state": "working", "last_call": NOW, "context_tokens": 1000, "subs_running": 0}
        self.orch()
        import floor
        self.assertFalse([f for f in floor.findings(self.config()) if "clock-t2" in f["what"]])
        self.lanes["orchestrator"]["last_call"] = NOW + 25 * 3600
        self.orch(now=NOW + 25 * 3600)
        self.assertTrue([f for f in floor.findings(self.config()) if "clock-t2" in f["what"] and "waited" in f["what"]])

    def test_standing_true_returns_it_to_a_standing_session(self):
        with open(self.toml) as h:
            text = h.read()
        with open(self.toml, "w") as h:
            h.write(text.replace('type = "orchestrator"\n', 'type = "orchestrator"\nstanding = true\n', 1))
        self.assertEqual(self.orch(), [])
        self.assertEqual(self.started, [])

    def task_state(self, task):
        import floor
        return floor.task_state(self.config(), task)


class TheWatcher(F.Floor):
    """K8: a stopped on-demand agent raises no roll call, no "silent" line, no "down" line and no owed poke."""

    def test_a_stopped_on_demand_orchestrator_is_not_down_and_owed_no_poke(self):
        self.put("orchestrator", "2027-01-15-builders-clock-t2-which-branch.md",
                 [("From", "builders"), ("Asking for", "a decision")], "Which?\n", minutes_old=60)
        import fleetwatch
        out = fleetwatch.mail_pass(self.config(), NOW, lanes={}, poke=lambda s, l: self.poked.append((s, l)),
                                   running=lambda s: False, gate_shut=lambda: False, reads={}, read_times={})
        self.assertNotIn("orchestrator", [s for s, _ in out])
        self.assertFalse([e for e in fleetwatch.read_log(self.config(), NOW)
                          if e.get("agent") == "orchestrator" and e.get("kind") in ("down", "silent")])

    def test_the_open_pass_leaves_an_on_demand_orchestrator_to_the_floor(self):
        import fleetwatch
        out = fleetwatch.open_pass(self.config(), NOW, lanes={}, poke=lambda s, l: self.poked.append((s, l)),
                                   running=lambda s: True, gate_shut=lambda: False,
                                   tasks=[("clock-t2", "open", NOW - 3600)])
        self.assertEqual((out, self.poked), ([], []))

    def test_the_fresh_pass_leaves_an_on_demand_orchestrator_to_the_floor(self):
        import fleetfresh
        said, restarted = [], []
        lane = {"context_tokens": 190000, "last_call": NOW - 3600, "state": "idle", "subs_running": 0}
        out = dict(fleetfresh.pass_once(self.config(), NOW, lanes={"orchestrator": lane}, say=lambda s, l: said.append(s),
                                        restart=restarted.append, wait_for_note=lambda *a: True, running=lambda s: True))
        self.assertEqual((said, restarted), ([], []))
        self.assertEqual(out.get("orchestrator"), "not: on demand, no handoff note: the floor pass stops it")

    def test_on_demand_is_the_orchestrator_s_default_and_only_its(self):
        c = self.config()
        self.assertFalse(c.agents["orchestrator"]["standing"])
        self.assertTrue(all(a["standing"] for s, a in c.agents.items() if s != "orchestrator"))
        self.assertEqual(c.on_demand(), ["orchestrator"])


for _name in dir(TS.TaskState):     # the task rows and the stage tests run once, in their own files
    if _name.startswith("test_"):
        setattr(OnDemand, _name, None)
for _name in dir(F.Floor):
    if _name.startswith("test_"):
        setattr(TheWatcher, _name, None)


if __name__ == "__main__":
    unittest.main()
