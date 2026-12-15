#!/usr/bin/env python3
"""V20, the halt: what the first review of #48 read from code only, each shown through the watcher's own turn (package
18's rulings, "not verified this round"). The owner's `factory halt` and `factory resume` are the kit's own functions.

  planner     a spec commit's job made during a halt is kept, and the planner is started for it once after the resume
  retry       a planner's job parked (nothing filed) before the halt is started again once, at its own
              floor.grounding_hours with the halt left out, never once for each turn
  housekeep   housekeeping due before the halt starts no housekeeper while halted, and one run after the resume
  pace        a halt during a pace hold: nothing typed while halted; at the resume the order picked goes on (told
              once) and the new one waits for the hold to lift, then is told once
  again       halted again within a minute of a resume: the order picked is told once in all
  install     an install's millwright job filed while halted, its window on the simulated clock: nothing typed or
              started while halted; its session up, told once after the resume; its session down, the resume names the
              job and the command to start it, and the closed window and the command to run again, and starts nothing

    python3 -m unittest discover -s bin/tests -p 'test_v20_halt_after.py'
"""
import os
import subprocess
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v20_halt_door as D  # noqa: E402
import test_v19_3_planner as P  # noqa: E402
import test_v19_6_pace as Pace  # noqa: E402

NOW, MIN = D.NOW, D.MIN
HOUR, DAY = 3600, 86400
ALL_IDLE = {"idle": [], "working": [], "down": []}


class Owner:
    """The owner's own shell: CLAUDECODE out of the test's environment; the halt and the resume by the kit's functions."""

    def own_shell(self):
        saved = os.environ.pop("CLAUDECODE", None)
        if saved is not None:
            self.addCleanup(os.environ.__setitem__, "CLAUDECODE", saved)
        import halt
        old = halt.pause
        self.addCleanup(setattr, halt, "pause", old)
        halt.pause = lambda seconds: None

    def halt_at(self, now):
        import halt
        return halt.halt_factory(self.config(), now, why="a test's halt", found=ALL_IDLE)

    def resume_at(self, now):
        import halt
        return halt.resume_factory(self.config(), now)

    keys_sent = D.Halted.keys_sent
    tmux_calls = D.Halted.tmux_calls

    def findings(self):
        import floor
        return [f.get("what") for f in floor.findings(self.config())]


class Planner(Owner, P.Planner):
    def setUp(self):
        super().setUp()
        self.own_shell()

    def test_a_spec_job_made_in_a_halt_is_started_once_after_the_resume(self):
        self.halt_at(NOW)
        self.spec_commit("page-a", NOW + MIN)
        for k in range(1, 30):                                 # five hours of halted turns, the job ready in them
            self.turn(NOW + k * 10 * MIN)
        self.assertEqual(self.planner_starts(), [], "nothing started while halted")
        self.assertEqual([j["kind"] for j in self.jobs(NOW + 5 * HOUR)], ["spec"], "the job is kept")
        back = NOW + 5 * HOUR
        self.resume_at(back)
        for k in range(0, 3):                                  # before the first-day faults' restart (K8, 15 min)
            self.turn(back + k * 5 * MIN)
        self.assertEqual(len(self.planner_starts()), 1, "once after the resume")
        self.assertIn("spec", self.planner_starts()[0][1])

    def test_a_parked_job_is_retried_once_at_its_own_time_the_halt_left_out(self):
        import floor
        self.phase_open()
        self.task("clock-t5")
        self.turn(NOW)
        self.assertEqual(len(self.planner_starts()), 1)
        self.up.add("planner")
        self.idle(NOW + 2 * MIN)
        self.lane("planner", state="idle", last_call=NOW + 2 * MIN)
        self.turn(NOW + 3 * MIN)                               # stopped, nothing filed: the job waits grounding_hours
        self.assertNotIn("planner", self.up)
        wait = self.config().floor["grounding_hours"] * HOUR
        self.halt_at(NOW + 13 * MIN)                           # ten minutes of its wait gone before the halt
        for k in range(1, 3 * 24):
            self.turn(NOW + 13 * MIN + k * HOUR)
        self.assertEqual(len(self.planner_starts()), 1, "no retry while halted")
        back = NOW + 3 * DAY
        self.resume_at(back)
        due = back + wait - 10 * MIN                           # its own time: the halt left out of the wait
        self.turn(back)
        self.turn(due - 10 * MIN)
        self.assertEqual(len(self.planner_starts()), 1, "not at the resume: the wait counts no halted time")
        for k in range(0, 3):                                  # before the first-day faults' restart (K8, 15 min)
            self.turn(due + k * 10 * MIN)
        self.assertEqual(len(self.planner_starts()), 2, "once, at its own time")
        self.assertIn("clock-t5", self.planner_starts()[1][1])
        self.assertEqual([e["kind"] for e in floor.read_log(self.config()) if e.get("agent") == "planner"
                          and e.get("kind") == "start"], ["start", "start"])


class Housekeeping(Owner, D.Halted):
    def setUp(self):
        super().setUp()
        self.own_shell()
        repo = os.path.join(self.root, "readers", "api")
        os.makedirs(repo, exist_ok=True)
        g = ["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        subprocess.run(["git", "init", "-q", "-b", "main", repo], check=True)
        with open(os.path.join(repo, "README.md"), "w") as h:
            h.write("# A store\n")
        subprocess.run(g + ["add", "README.md"], check=True)
        subprocess.run(g + ["commit", "-q", "-m", "the start"], check=True)
        self.repo = os.path.realpath(repo)

    def test_housekeeping_due_before_the_halt_runs_once_after_the_resume(self):
        import housekeep
        config = self.config()
        self.assertEqual(housekeep.start(config, "readers", NOW - 8 * DAY)[0], self.repo)
        housekeep.done(config, "readers", NOW - 8 * DAY + 10 * MIN)
        self.halt_at(NOW)                                      # its seven days are up before the halt
        for k in range(1, 3 * 24):
            self.turn(NOW + k * HOUR)
            if k % 12 == 0:
                repo, why = housekeep.start(config, "readers", NOW + k * HOUR)
                self.assertIsNone(repo)
                self.assertIn("halted since", why)
        self.assertIsNone(housekeep.open_run(config, "readers"))
        back = NOW + 3 * DAY
        self.resume_at(back)
        self.turn(back)
        repo, _ = housekeep.start(config, "readers", back + MIN)
        self.assertEqual(repo, self.repo, "once after the resume")
        housekeep.done(config, "readers", back + 10 * MIN)
        again, why = housekeep.start(config, "readers", back + HOUR)
        self.assertIsNone(again, "not again: within housekeeping.every_days")
        self.assertIn("every_days", why)
        self.assertEqual(self.findings(), [])


class PaceHold(Owner, D.Halted):
    told_of = Pace.Holds.told_of
    an_idle_reader_with_a_new_order = Pace.Holds.an_idle_reader_with_a_new_order

    def setUp(self):
        super().setUp()
        self.own_shell()
        r = self.run_board("add", "order", "clock-t2", "readers", "--covers", "clock-t2-r1", where="planner")
        self.ro = r.stdout.split()[0]
        self.board.settle(self.vault, NOW)

    def test_a_halt_during_a_pace_hold(self):
        new = self.an_idle_reader_with_a_new_order()           # readers idle with a new order; builders has wo picked
        Pace.holding_reading(self.config(), NOW + 2 * MIN)
        self.turn(NOW + 2 * MIN)
        self.assertEqual(self.told_of(new), [])
        self.halt_at(NOW + 3 * MIN)
        sent, launched = len(self.keys_sent()), len(self.launched)
        for k in range(1, 24):
            Pace.holding_reading(self.config(), NOW + 3 * MIN + k * HOUR)
            self.assertEqual(list(self.turn(NOW + 3 * MIN + k * HOUR)), ["halt"])
        self.assertEqual((len(self.keys_sent()), len(self.launched)), (sent, launched), "nothing typed or started")
        back = NOW + DAY
        Pace.holding_reading(self.config(), back)
        said = self.resume_at(back)
        self.assertIn("holds to its pace", " ".join(said))
        for k in range(0, 4):
            Pace.holding_reading(self.config(), back + k * MIN)
            self.turn(back + k * MIN)
        go_on = [k for k in self.typed_to("builders") if "Go on with it" in k]
        self.assertEqual(len(go_on), 1, "the order picked goes on in a hold: told once")
        self.assertEqual(self.told_of(new), [], "the new order waits for the hold")
        Pace.free_reading(self.config(), back + 10 * MIN)
        self.turn(back + 10 * MIN)
        self.turn(back + 11 * MIN)
        self.assertEqual(len(self.told_of(new)), 1, "told once when the hold lifts")
        self.assertEqual(len([k for k in self.typed_to("builders") if "Go on with it" in k]), 1)


class Again(Owner, D.Halted):
    def setUp(self):
        super().setUp()
        self.own_shell()

    def test_halted_again_within_a_minute_of_a_resume_the_order_is_told_once(self):
        import theloop
        self.turn(NOW)
        self.turn(NOW + 5 * MIN)
        self.halt_at(NOW + 6 * MIN)
        back = NOW + DAY
        self.resume_at(back)
        self.turn(back)
        self.assertEqual(len(self.typed_to("builders")), 1)
        self.halt_at(back + 30)
        self.assertEqual(list(self.turn(back + 40)), ["halt"])
        self.resume_at(back + 50)
        for m in range(1, 9):                                  # inside board.stopped_minutes of the tell: the
            self.turn(back + 50 + m * MIN)                     # fixture's agent never acts on it
        told = self.typed_to("builders")
        self.assertEqual(len(told), 1, told)
        self.assertNotIn(theloop.STOPPED_LINE % (self.wo, self.wo, self.wo), told)
        self.assertEqual(self.findings(), [])


class Install(Owner, D.Halted):
    """An install's millwright job, filed as a letter while halted (fleetkit.spawn_millwright asks the door), its update
    window written as `factory apply kit` writes it, on the simulated clock (package 19, M-9). Its session up, it is told
    once after the resume (the morning pass's issues line; the job is on its list). Its session down (package 19, M-4,
    Q31 option c): the resume names the job and `factory up <millwright>`, and, when the window has closed, `factory
    apply kit <release>` again; it starts nothing and leaves the window as it was."""

    CONFIG_EXTRA = '\n[agents.wright]\ntype = "millwright"\ndir = "wright"\n'

    def setUp(self):
        super().setUp()
        self.own_shell()
        self.write_config(D.Wd.CONFIG + self.CONFIG_EXTRA)
        os.makedirs(os.path.join(self.root, "wright"), exist_ok=True)
        self.up = self.up | {"wright"}

    def install_in_the_halt(self, at):
        """`factory apply kit v99` at `at`, halted: the window written from the simulated clock, the job filed."""
        import fleetkit
        config = self.config()
        window = fleetkit.write_window(config, "v99", "wright", [{"path": "wright/CLAUDE.md"}], at)
        fleetkit.spawn_millwright(config, "wright", "v99", window)
        issues = os.path.join(config.correspondence, "issues")
        self.job, = [os.path.join(issues, n) for n in os.listdir(issues) if "install-kit-v99" in n]
        return window

    def window_bytes(self):
        import fleetkit
        with open(fleetkit.window_path(self.config()), "rb") as h:
            return h.read()

    def test_an_installs_millwright_job_filed_in_a_halt_is_told_once_after_the_resume(self):
        config = self.config()
        self.turn(NOW)
        self.halt_at(NOW + MIN)
        window = self.install_in_the_halt(NOW + MIN)
        self.assertEqual(window["expires_at"], NOW + MIN + 2 * HOUR, "the window's end on the simulated clock")
        for k in range(1, 24):
            self.turn(NOW + MIN + k * HOUR)
        self.assertEqual(self.typed_to("wright"), [], "nothing typed while halted")
        self.assertEqual([s for s, _ in self.launched if s == "wright"], [], "nothing started while halted")
        back = NOW + DAY
        said = self.resume_at(back)
        self.assertFalse([line for line in said if "install job" in line], "its session up: told by the watcher")
        for m in range(0, 9):
            self.turn(back + m * MIN)
        told = self.typed_to("wright")                         # its job is a letter in issues: the morning pass's
        self.assertEqual(len(told), 1, told)                   # line names it, once, as for any issues letter
        self.assertTrue(told[0].startswith("issues: 1 at the top"), told)
        import theloop
        self.assertEqual([o["letter"] for o in theloop.work_on_list(config, self.board.load(self.vault), "wright")],
                         ["issues/" + os.path.basename(self.job)], "the job on its list")
        self.assertEqual([s for s, _ in self.launched if s == "wright"], [])

    def down_through_a_halt(self, back):
        """The millwright's session down, an install in a halt from NOW + MIN, resumed at back. -> the resume's lines."""
        self.up = self.up - {"wright"}
        self.turn(NOW)
        self.halt_at(NOW + MIN)
        self.install_in_the_halt(NOW + MIN)
        step, k = (HOUR if back - NOW > 2 * HOUR else 10 * MIN), 1
        while NOW + MIN + k * step < back:                     # halted turns
            self.turn(NOW + MIN + k * step)
            k += 1
        before = self.window_bytes()
        said = self.resume_at(back)
        self.assertEqual(self.window_bytes(), before, "the resume does not move the window")
        for m in range(0, 8 * 12):                             # eight hours of turns after it
            self.turn(back + m * 5 * MIN)
        self.assertEqual(self.typed_to("wright"), [], "nothing types to a session that is down")
        self.assertEqual([s for s, _ in self.launched if s == "wright"], [], "the resume starts nothing")
        self.assertTrue(os.path.exists(self.job), "the job waits in issues")
        return said

    def test_its_session_down_the_resume_names_the_job_and_the_closed_window(self):
        import halt
        said = self.down_through_a_halt(NOW + DAY)
        job = [line for line in said if "install job" in line]
        self.assertEqual(len(job), 1, said)
        self.assertIn("issues/" + os.path.basename(self.job), job[0])
        self.assertIn("factory up wright", job[0])
        closed = [line for line in said if "update window" in line]
        self.assertEqual(len(closed), 1, said)
        self.assertIn(halt.clock(self.config(), NOW + MIN + 2 * HOUR), closed[0])
        self.assertIn("factory apply kit v99", closed[0])
        self.assertIn("again", closed[0])
        self.assertGreater(said.index(closed[0]), said.index(job[0]), "the window's line second")

    def test_its_session_down_within_the_window_the_resume_names_the_job_alone(self):
        said = self.down_through_a_halt(NOW + MIN + 30 * MIN)
        self.assertEqual(len([line for line in said if "install job" in line and "factory up wright" in line]), 1, said)
        self.assertEqual([line for line in said if "update window" in line], [], "the window is still open")


if __name__ == "__main__":
    unittest.main()
