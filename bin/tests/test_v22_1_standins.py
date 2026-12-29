#!/usr/bin/env python3
"""v22.1 (K2): the tests' stand-in programs answer inside the test's process, and as they would in one of their own.

  the same answers   every call a simulated day makes of `tmux` (DAYS_CALLS, which test_v20_day.py holds the day to), and
                     a run of the CLI, played on both: exit code, output, log, stamps
  the same command   a run of `factory board` commands in the session that stands ready and in one started for each
  still real         the watcher types a line, clears a session and reads a pane through real programs; what is not a
                     marked stand-in, and a call with an option standins.py does not know, always starts one

    python3 -m unittest discover -s bin/tests -p 'test_v22_1_standins.py'
"""
import os
import re
import subprocess
import sys
import tempfile
import shutil
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import day as D  # noqa: E402
import session as S  # noqa: E402
import standins  # noqa: E402
import test_v19_2_forms as Fm  # noqa: E402
import watched as Wd  # noqa: E402

PLAYED = [
    ["list-sessions", "-F", "#{session_name}"],
    ["has-session", "-t", "=toy-builders"],
    ["has-session", "-t", "=toy-nobody"],
    ["capture-pane", "-e", "-J", "-p", "-t", "toy-builders:"],
    ["list-clients", "-t", "toy-builders:", "-F", "#{client_activity}"],
    ["display-message", "-p", "-t", "toy-wright:", "#{window_activity}"],
    ["display-message", "-p", "-t", "toy-builders:", "#{window_activity}"],
    ["list-panes", "-a", "-F", "#{pane_pid} #{@kept} #{session_name}"],
    ["send-keys", "-t", "toy-builders:", "-l", "take the next: it's \"yours\" \u2014 $HOME"],
    ["send-keys", "-t", "toy-builders:", "-l", "/clear"],
    ["send-keys", "-t", "elsewhere-builders:", "-l", "/clear"],
    ["send-keys", "-t", "toy-nobody:", "-l", "a line"],
    ["send-keys", "-t", "toy-builders:", "Enter"],
    ["kill-session", "-t", "=toy-builders"],
    ["kill-session", "-t", "=toy-nobody"],
    ["new-session", "-d", "-s", "toy-new"],
    [],
    ["send-keys", "-t"],                     # an argument short: the stand-in fails, the same way in both
]


class TheSameAnswers(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="standins-")
        self.addCleanup(shutil.rmtree, self.root, True)

    def world(self, name, text, program="tmux"):
        top = os.path.join(self.root, name)
        os.makedirs(os.path.join(top, "bin"))
        for rel, said in (("bin/" + program, text), ("up", "toy-builders\ntoy-wright\n"), ("clock", "1800000000.5"),
                          ("seen", '{"toy-wright": 1799999990.7}')):
            with open(os.path.join(top, rel), "w") as h:
                h.write(said)
        os.chmod(os.path.join(top, "bin", program), 0o755)
        env = {"PATH": os.path.join(top, "bin") + os.pathsep + os.environ["PATH"], "FAKE_TMUX_LOG": top + "/log",
               "FAKE_TMUX_UP": top + "/up", "FAKE_TMUX_ACTIVITY": top + "/seen", "FAKE_TMUX_STAMPS": top + "/stamps",
               "FAKE_TMUX_PREFIX": "toy-", "FAKE_TMUX_CLOCK": top + "/clock", "FAKE_CLAUDE_LOG": top + "/log"}
        return top, env

    def after(self, top):
        """What a call left behind: {file: (its text, its time when it is a stamp)}."""
        out = {}
        for d, _, files in os.walk(top):
            for n in files:
                p = os.path.join(d, n)
                with open(p) as h:
                    out[os.path.relpath(p, top)] = (h.read(), os.stat(p).st_mtime if "stamps" in p else None)
        return out

    def played(self, text, calls, program="tmux"):
        here, there = self.world("here", text, program), self.world("there", text, program)
        for call in calls:
            with self.subTest(call=call):
                ran = []
                real, standins._run = standins._run, lambda *a, **k: ran.append(a) or real(*a, **k)
                try:
                    a = standins.run([program] + call, capture_output=True, text=True, env=here[1])
                    self.assertEqual(ran, [], "answered in this process")
                    with standins.real():
                        b = standins.run([program] + call, capture_output=True, text=True, env=there[1])
                    self.assertEqual(len(ran), 1, "and by a program")
                finally:
                    standins._run = real
                self.assertEqual((a.returncode, a.stdout), (b.returncode, b.stdout))
                self.assertEqual(a.stderr.splitlines()[-1:], b.stderr.splitlines()[-1:])
                self.assertEqual(self.after(here[0]), self.after(there[0]))

    def test_the_day_s_tmux(self):
        self.played(D.FAKE_TMUX, PLAYED)

    def test_the_watcher_tests_tmux(self):
        self.played(Wd.FAKE_TMUX, PLAYED)

    def test_the_cli(self):
        self.played(D.FAKE_CLAUDE, [["--print", "a line"], []], program="claude")

    def test_every_form_the_day_may_use_is_played(self):
        self.assertEqual(D.DAYS_CALLS - {D.form(c) for c in PLAYED}, set())

    def test_bytes_discarded_output_and_check(self):
        _, env = self.world("here", D.FAKE_TMUX)
        ls = ["tmux", "list-sessions"]
        self.assertEqual(standins.run(ls, capture_output=True, env=env).stdout, b"toy-builders\ntoy-wright\n")
        done = standins.run(ls, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
        self.assertEqual((done.returncode, done.stdout, done.stderr), (0, None, None))
        with self.assertRaises(subprocess.CalledProcessError):
            standins.run(["tmux", "has-session", "-t", "=nobody"], capture_output=True, check=True, env=env)

    def test_the_environment_it_sees_is_the_caller_s_and_this_process_s_is_left_alone(self):
        text = "#!/usr/bin/env python3\n%s\nimport os, sys\nos.environ['LEFT'] = 'x'\nsys.argv.append('y')\n" \
               "print(os.environ.get('GIVEN'))\nsys.exit('said and failed')\n" % standins.MARK
        _, env = self.world("here", text)
        argv = list(sys.argv)
        done = standins.run(["tmux"], capture_output=True, text=True, env=dict(env, GIVEN="given"))
        self.assertEqual((done.returncode, done.stdout, done.stderr), (1, "given\n", "said and failed\n"))
        self.assertNotIn("LEFT", os.environ)
        self.assertEqual(sys.argv, argv)

    def test_what_starts_a_real_process(self):
        _, env = self.world("here", D.FAKE_TMUX.replace(standins.MARK, "# another program"))
        _, marked = self.world("there", D.FAKE_TMUX)
        ran = []
        real, standins._run = standins._run, lambda *a, **k: ran.append(a[0]) or real(*a, **k)
        try:
            ls = ["tmux", "list-sessions"]
            standins.run(ls, capture_output=True, env=env)                              # no mark
            standins.run(ls, capture_output=True, env=marked, cwd=self.root)            # an option it does not know
            standins.run("tmux list-sessions", shell=True, capture_output=True, env=marked)
            standins.run(["true"], env=marked)
        finally:
            standins._run = real
        self.assertEqual(len(ran), 4)


class TheSameCommand(Fm.Forms):
    """The same commands in the session that stands ready and in a real one: what each says and does."""

    COMMANDS = [("builders", ["stuck", "WO", "--where", "the build", "--why", "nothing"], None),
                ("builders", ["pick", "OTHER"], "readers"),
                ("readers", ["pick", "OTHER"], "builders"),
                ("builders", ["no-such-verb"], None),
                ("vault", ["show", "p1-t2-builders"], None),
                ("planner", ["add", "task", "p1-clock1", "a task", "--owner", "builders", "--component", "store"], None),
                ("builders", ["idle", "builders"], None)]

    def play(self):
        out = []
        for where, args, cd in self.COMMANDS:
            r = self.run_board(*[{"WO": self.wo, "OTHER": self.other}.get(a, a) for a in args], where=where, cd=cd)
            text = (r.stdout + "|" + r.stderr).replace(self.root, "ROOT")
            out.append((args[0], r.returncode, re.sub(r"\d\d\d\d-\d\d-\d\d[T ]\d\d:\d\d(:\d\d)?|\bprocess \d+", "WHEN", text)))
        rec = self.board.load(self.vault)
        return out, {i: (o["status"], o.get("agent")) for i, o in rec.orders.items()}, sorted(rec.tasks)

    def test_ready_or_started_each_command_says_and_does_the_same(self):
        ready = self.play()
        self.assertIsNotNone(S._ready["sock"], "the ready session ran them")
        self.assertEqual({code == 0 for _, code, _ in ready[0]}, {True, False}, "some taken, some refused")
        self.doCleanups()
        with standins.real():
            self.setUp()
            self.assertEqual(self.play(), ready)

    def test_the_command_s_clock(self):
        env = dict(os.environ, FACTORY_TOML=self.toml, CLAUDECODE="1")
        for n, real in enumerate((False, True)):
            now = 1900000000.0 + n
            args = ["add", "task", "p1-clock1", "task %d" % n, "--owner", "builders", "--component", "store"]
            if real:
                with standins.real():
                    r = S.factory(["board"] + args, os.path.join(self.root, "planner"), env, now=now)
            else:
                r = S.factory(["board"] + args, os.path.join(self.root, "planner"), env, now=now)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn(now, [e.get("t") for e in self.board.log_entries(self.vault)])

    def test_when_the_ready_session_is_gone_the_command_still_runs(self):
        self.assertEqual(self.run_board("show", "p1-t2-builders").returncode, 0)
        S._ready["process"].kill()
        S._ready["process"].wait()
        for _ in range(2):
            r = self.run_board("show", "p1-t2-builders")
            self.assertEqual(r.returncode, 0, r.stderr)


class StillReal(Wd.Watched):
    """One pass of each command the kit gives tmux through real programs: no stand-in answers in this process."""

    def test_a_line_typed_a_clear_and_a_pane_read(self):
        import fleetagent
        import typist
        ran = []
        real, standins._run = standins._run, lambda *a, **k: ran.append(list(a[0])) or real(*a, **k)
        self.addCleanup(setattr, standins, "_run", real)
        with open(self.tmux_up, "w") as h:
            h.write(self.config().session("builders") + "\n")
        name = self.config().session("builders")
        with standins.real():
            self.assertIn(name, fleetagent.tmux_sessions())
            self.assertIsNotNone(typist.box(typist.capture("tmux", name + ":")))
            for text in ("take the order", "/clear"):
                typist.line("tmux", name + ":", name, text, pause=0.001, tries=2)
        forms = {D.form(a[1:]) for a in ran if a[:1] == ["tmux"]}
        self.assertLessEqual({D.form(["list-sessions", "-F", "#{session_name}"]), D.form(["send-keys", "-t", "x", "-l", "a"]),
                              D.form(["send-keys", "-t", "x", "Enter"])}, forms)
        with open(self.tmux_log) as h:
            log = h.read()
        self.assertIn("take the order", log)
        self.assertIn("/clear", log)


if __name__ == "__main__":
    unittest.main()
