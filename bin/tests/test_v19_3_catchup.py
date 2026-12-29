#!/usr/bin/env python3
"""v19.3 (K10): `factory apply kit v19.3` on the first factory's shape (catchup.Running): a working goal mid-flight,
over a hundred tasks without orders, letters waiting for the orchestrator, and no planner in its factory.toml.

After the install nothing open has changed hands or state: the working goal works, the orders in flight keep their
numbers and statuses, a claimed task stays claimed. Every task of an open phase with no orders is one `order` gap (a task with no work orders)
the planner fills; none is about a done task, an owner's chore or a task with orders. The planner's folder is made as
`factory new` makes an agent, its table is in factory.toml, and its files are no window's. The orchestrator's folder and
mailbox stay as they were, its waiting letters are listed in the plan, nothing is sent to it, and `factory up` starts
neither it nor the planner (the floor starts the planner for a job).

    python3 -m unittest discover -s bin/tests -p 'test_v19_3_catchup.py'
"""
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import catchup as C  # noqa: E402
import watched as Wd  # noqa: E402

C.real_kit_path()
import board  # noqa: E402

WALK = ["v18.%d" % n for n in range(1, 8)] + ["v19", "v19.0", "v19.1", "v19.2"]
FLIGHT = {"p1-t19-builders": 560, "p1-t20-builders": 561, "p1-t21-builders": 562, "p1-t22-builders": 563, "p1-t23-builders": 564, "p1-t24-builders": 565,
          "p1-t25-builders": 566}


class OnTheFirstFactory(C.Running):
    POINTS = WALK
    TARGET = "v19.3"

    def kit_path(self):
        C.real_kit_path()

    def mailbox(self):
        box = self.P("correspondence/conductor")
        return {d: sorted(os.listdir(os.path.join(box, d))) for d in ("", "handled")}

    def watcher_turn(self):
        import fleetwatch
        import floor
        import factory_config
        fake = os.path.join(self.tmp, "watchbin")
        os.makedirs(fake, exist_ok=True)
        with open(os.path.join(fake, "tmux"), "w") as h:
            h.write(Wd.FAKE_TMUX)
        os.chmod(os.path.join(fake, "tmux"), 0o755)
        saved = {k: os.environ.get(k) for k in ("PATH", "FAKE_TMUX_LOG", "FAKE_TMUX_UP")}
        old = (floor.session_start, fleetwatch.gate_is_shut)
        started = []
        os.environ.update(PATH=fake + os.pathsep + os.environ.get("PATH", ""), FAKE_TMUX_LOG=os.path.join(fake, "log"),
                          FAKE_TMUX_UP=os.path.join(fake, "up"))
        floor.session_start = lambda config, stem, prompt, model=None: started.append((stem, model))
        fleetwatch.gate_is_shut = lambda config, now=None: False
        try:
            list(fleetwatch.turn(factory_config.load(self.toml), time.time()))      # a generator: run it whole
            return started
        finally:
            floor.session_start, fleetwatch.gate_is_shut = old
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_nothing_open_changes_hands_and_the_planner_takes_what_is_unplanned(self):
        letters = self.mailbox()
        out = self.install()
        rec = board.load(self.P("vault"))
        # the plan
        self.assertIn("the planner's folder, made as `factory new` makes an agent (planner):", out)
        self.assertRegex(out, r"planner: \d+ tasks of an open phase with no work orders become an `order` gap")
        self.assertIn("2026-11-26-assessor-t21-tests-accepted.md", out, "the orchestrator's waiting letter")
        # the review of #45 (planner 9): a retired setting is never dropped in silence, in the plan and in verify
        self.assertIn("ignored: agents.conductor: the orchestrator was retired in v19.3", out)
        code, said = self.kit_cmd("verify")
        self.assertEqual(code, 0, said[-2000:])
        self.assertIn("ignored: agents.conductor: the orchestrator was retired in v19.3", said)
        # nothing open changed hands or state
        self.assertEqual(rec.goals[C.WORKING_GOAL]["front"]["state"], "working")
        for tid, n in FLIGHT.items():
            o = rec.find("wo%d" % n)[1]
            self.assertEqual(o["task"], tid)
            self.assertNotEqual(o["status"], "withdrawn")
        self.assertEqual(rec.tasks["p1-t7-builders"]["front"]["state"], "done")
        # the gaps: one per task of the open goal with no orders; none about a done task, an owner's chore, or orders
        held = {h: g for g in rec.gaps.values() for h in g.get("holds") or []}
        for tid in ("p1-t3-builders", "p1-t26-builders", "p1-t100-builders", "p1-t%d-builders" % (100 + C.WORKING - 1)):
            self.assertEqual((held[tid]["level"], held[tid]["filed_by"]), ("order", "kit"), tid)
        for tid in ["p1-t7-builders", "p1-t28-builders", "p1-t30-builders", "p1-t31-builders"] + list(FLIGHT):
            self.assertNotIn(tid, held, tid)
        self.assertNotIn("p1-t41-builders", held, "a planned goal's task is no open phase's")
        # the planner's folder and table; the orchestrator's folder and mailbox as they were
        self.assertTrue(os.path.isfile(self.P("planner/CLAUDE.md")))
        with open(self.toml) as h:
            self.assertIn("[agents.planner]", h.read())
        self.assertEqual(self.mailbox(), letters)
        # a turn of the watcher: nothing to the orchestrator; the planner started for one job, on the orders model
        started = self.watcher_turn()
        self.assertEqual(self.mailbox(), letters, "nothing is sent to the orchestrator's mailbox")
        self.assertNotIn("conductor", [s for s, _ in started])
        self.assertEqual([s for s, _ in started if s == "planner"], ["planner"])
        # factory up starts neither
        self.up_fakes()
        code, said, err = self.factory_up("up")
        self.assertEqual(code, 0, err)
        self.assertNotIn("toyworks-conductor", self.sessions())
        self.assertNotIn("toyworks-planner", self.sessions())


if __name__ == "__main__":
    unittest.main()
