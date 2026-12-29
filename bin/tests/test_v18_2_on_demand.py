#!/usr/bin/env python3
"""v18.2 (K7, K8): an agent that runs on demand. v19.3 (K1, K10): the orchestrator retired; the planner is the one
on-demand agent, started by its own pass (test_v19_3_planner.py). Kept here: the fixture other files build on (OnDemand),
what the v18.2 install found, and the watcher's side: a stopped on-demand agent raises no roll call, no "silent" line,
no "down" line and no owed poke, and the open and fresh passes leave it to the floor.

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
        self.goal("p1-clock1", "working")          # the review of #35 (item 2): the kit starts only a working goal's task
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "the goal")

    def goal(self, gid, state):
        goals = os.path.join(self.vault, "Board", "Goals")
        os.makedirs(goals, exist_ok=True)
        with open(os.path.join(goals, gid + ".md"), "w") as h:
            h.write("---\ntype: goal\nid: %s\nstate: %s\ntags: [goal]\n---\n\n# %s\n" % (gid, state, gid))

    def task_note(self, tid, goal="p1-clock1", state="open", rank=2):
        d = os.path.join(self.vault, "Board", "Tasks", goal)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, tid + ".md"), "w") as h:
            h.write(TS.TASK.replace("p1-t2-builders", tid).replace("p1-clock1", goal).replace("state: open", "state: " + state)
                    .replace("rank: 2", "rank: %d" % rank))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", tid)

    def start(self, stem, prompt):
        self.started.append((stem, prompt))
        self.up.add(stem)

    def stop(self, stem):
        self.stopped.append(stem)
        self.up.discard(stem)

    # v19.3 (K1, K10): the orchestrator's on-demand pass retired with it, and its tests with it: started for its job
    # list or a letter, not twice, never while the gate is shut, stopped after floor.orchestrator_idle_minutes, the
    # grounding alarm, a working goal's tasks only, resumes first, told its list once, an open task named on Health, and
    # standing = true. The planner's on-demand pass is test_v19_3_planner.py (Starts: one job a session, the gate shut,
    # stopped when it registers idle, the grounding finding and alarm; standing = true refused in
    # hooks/tests/test_v19_3_planner_config.py). What the v18.2 install found stays here.

    def test_a_task_claimed_before_the_install_with_no_order_is_found_to_resume(self):
        # v19.3: the v18.2 install's plan still lists it; the orchestrator's job list that resumed it retired (K10)
        self.task_note("p1-t1-builders", state="claimed", rank=5)         # claimed by the vault before v18.2, no order yet
        import floor
        found = floor.place(self.config(), NOW)
        self.assertEqual(found, [])
        resume = floor.to_resume(self.config())
        self.assertEqual(resume, ["p1-t1-builders"])
        self.assertIn("p1-t1-builders", " ".join(floor.plan_lines(found, resume)))

    def task_state(self, task):
        import floor
        return floor.task_state(self.config(), task)


class TheWatcher(F.Floor):
    """K8: a stopped on-demand agent raises no roll call, no "silent" line, no "down" line and no owed poke. v19.3 (K1):
    the planner, in the orchestrator's place."""

    def test_a_stopped_on_demand_planner_is_not_down_and_owed_no_poke(self):
        self.put("planner", "2027-01-15-builders-t2-which-branch.md",
                 [("From", "builders"), ("Asking for", "a decision")], "Which?\n", minutes_old=60)
        import fleetwatch
        out = fleetwatch.mail_pass(self.config(), NOW, lanes={}, poke=lambda s, l: self.poked.append((s, l)),
                                   running=lambda s: False, gate_shut=lambda: False, reads={}, read_times={})
        self.assertNotIn("planner", [s for s, _ in out])
        self.assertFalse([e for e in fleetwatch.read_log(self.config(), NOW)
                          if e.get("agent") == "planner" and e.get("kind") in ("down", "silent")])

    def test_the_open_pass_leaves_an_on_demand_planner_to_the_floor(self):
        import fleetwatch
        out = fleetwatch.open_pass(self.config(), NOW, lanes={}, poke=lambda s, l: self.poked.append((s, l)),
                                   running=lambda s: True, gate_shut=lambda: False,
                                   tasks=[("p1-t2-builders", "open", NOW - 3600)])
        self.assertEqual((out, self.poked), ([], []))

    def test_the_fresh_pass_leaves_an_on_demand_planner_to_the_floor(self):
        import fleetfresh
        said, restarted = [], []
        lane = {"context_tokens": 190000, "last_call": NOW - 3600, "state": "idle", "subs_running": 0}
        out = dict(fleetfresh.pass_once(self.config(), NOW, lanes={"planner": lane}, say=lambda s, l: said.append(s),
                                        restart=restarted.append, wait_for_note=lambda *a: True, running=lambda s: True))
        self.assertEqual((said, restarted), ([], []))
        # v19.3 (K1): the planner is never one of the fresh pass's agents (fleetfresh.agents), so it has no line at all
        self.assertNotIn("planner", out)

    def test_on_demand_is_the_planner_s_default_and_only_its(self):
        c = self.config()
        self.assertFalse(c.agents["planner"]["standing"])
        self.assertTrue(all(a["standing"] for s, a in c.agents.items() if s != "planner"))
        self.assertEqual(c.on_demand(), ["planner"])


for _name in dir(TS.TaskState):     # the task rows and the stage tests run once, in their own files
    if _name.startswith("test_"):
        setattr(OnDemand, _name, None)
for _name in dir(F.Floor):
    if _name.startswith("test_"):
        setattr(TheWatcher, _name, None)


if __name__ == "__main__":
    unittest.main()
