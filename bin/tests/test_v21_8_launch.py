#!/usr/bin/env python3
"""v21.8: an agent's launch is never cut off, and a session counts as up only while claude itself runs in it.

`factory-up` typed an agent's whole launch, its first prompt included, into the session's shell. A terminal hands its
program at most 4,095 characters of a line, so a spec job's launch lost its end and its closing quote, bash waited for
the rest, and claude never started; and the kit took the session, with only bash in it, as up. These run the real
factory-up on a tmux server of the test's own, with a stand-in named `claude` that writes its arguments and stays.

  long        a first prompt far past the limit reaches claude whole; the file it goes through is the owner's alone
  not up      a session whose claude ended, or never began, is down for every reader of who runs, and is not typed to
  again       a session left with an idle shell is closed and started afresh; one with something else in it is left
  failed      a start whose claude never comes says so and exits 1

    python3 -m unittest discover -s bin/tests -p 'test_v21_8_launch.py'
"""
import json
import os
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.dirname(HERE)
KIT = os.path.dirname(BIN)
sys.path[:0] = [HERE, BIN, os.path.join(KIT, "hooks"), os.path.join(KIT, "monitor", "collector")]
import test_factory_up as U  # noqa: E402
import test_v19_3_planner as P  # noqa: E402
import watched as Wd  # noqa: E402

NOW, MIN = Wd.NOW, Wd.MIN

CLAUDE = r'''#!/usr/bin/env python3
import json, os, sys, time
with open(os.path.join(os.environ["FAKE_SB"], "claude.log"), "a") as h:
    h.write(json.dumps({"argv": sys.argv[1:], "agent": os.environ.get("FACTORY_AGENT"), "cwd": os.getcwd()}) + "\n")
time.sleep(300)
'''
U_UP = U.FACTORY_UP
LONG = "The kit started you for a spec job. " + " ".join("section-%d, it's $HOME `here` \"now\"!" % i for i in range(1200))


@unittest.skipUnless(shutil.which("tmux"), "tmux is not installed")
class Real(U.Sandbox):
    """test_factory_up's sandbox on a real tmux."""
    SEEN = 20

    def setUp(self):
        super().setUp()
        fakes = os.path.join(self.sb, "fakebin")
        os.unlink(os.path.join(fakes, "tmux"))
        with open(os.path.join(fakes, "claude"), "w") as h:
            h.write(CLAUDE)
        sock = tempfile.mkdtemp(prefix="tx", dir="/tmp")
        self.addCleanup(shutil.rmtree, sock, ignore_errors=True)
        env = {"TMUX_TMPDIR": sock, "PATH": self.path, "FAKE_SB": self.sb, "FACTORY_TOML": self.toml,
               "HOME": self.sb, "SHELL": "/bin/bash"}          # no rc file of the user's in the panes
        with open(os.path.join(self.sb, ".tmux.conf"), "w") as h:       # /etc/profile sets the PATH afresh in a pane
            h.write('set -g default-command "bash --noprofile --norc"\n')
        saved = {k: os.environ.get(k) for k in list(env) + ["TMUX"]}

        def restore():
            subprocess.run(["tmux", "kill-server"], capture_output=True)
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        self.addCleanup(restore)
        os.environ.update(env)
        os.environ.pop("TMUX", None)
        self.write_toml("start_seen_seconds = %d\n" % self.SEEN)

    def config(self):
        import factory_config
        return factory_config.load(self.toml)

    def shell_session(self, name="toy-store", *command):
        subprocess.run(["tmux", "new-session", "-d", "-s", name] + list(command), check=True)

    def wait_for(self, check, seconds=10):
        end = time.monotonic() + seconds
        while time.monotonic() < end and not check():
            time.sleep(0.1)
        return check()

    def seen(self, stem="store"):
        """claude's starts, its last one given time to write its line."""
        self.wait_for(lambda: self.lines("claude.log"), 5)
        return [c for c in self.lines("claude.log") if c["agent"] == stem]

    def state(self, stem="store"):
        return self.run_up("status", stem)[1].splitlines()[1].split()[1]

    def pane_pid(self, name="toy-store"):
        return subprocess.run(["tmux", "display-message", "-p", "-t", name + ":", "#{pane_pid}"],
                              capture_output=True, text=True).stdout.strip()


class Long(Real):
    def test_a_prompt_past_the_terminals_line_limit_reaches_claude_whole(self):
        self.assertGreater(len(LONG), 8 * 4096)
        code, out, err = self.run_up("up", "store", CLAUDE_ARGS=shlex.quote(LONG))
        self.assertEqual(code, 0, err)
        got = self.seen()
        self.assertEqual(len(got), 1, "claude never started")
        self.assertEqual(got[0]["argv"][:4], ["-n", "toy-store", "--model", "opus"])
        self.assertEqual(got[0]["argv"][-1], LONG)
        self.assertEqual(self.state(), "up")

    def test_the_launch_file_is_the_owners_alone_and_is_replaced_at_each_start(self):
        self.run_up("up", "store", CLAUDE_ARGS=shlex.quote(LONG))
        folder = os.path.join(self.config().at_root(self.config().layout["tools_dir"]), "launch")
        path = os.path.join(folder, "store.sh")
        self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
        self.run_up("restart", "store")
        with open(path) as h:
            self.assertNotIn("section-1", h.read())
        self.assertEqual(sorted(os.listdir(folder)), ["store.lock", "store.sh"])

    def test_a_launch_file_that_cannot_be_written_starts_nothing(self):
        tools = self.config().at_root(self.config().layout["tools_dir"])
        os.makedirs(tools, exist_ok=True)
        with open(os.path.join(tools, "launch"), "w") as h:
            h.write("in the way\n")              # a file where the folder would be
        code, out, err = self.run_up("up", "store")
        self.assertEqual(code, 1)
        self.assertIn("could not be written", err)
        self.assertNotIn("toy-store", subprocess.run(["tmux", "ls"], capture_output=True, text=True).stdout)


class NotUp(Real):
    def readers(self, stem="store"):
        """Every reader of who runs."""
        import fleetagent
        import fleetfresh
        import health_source
        import theloop
        config, name = self.config(), "toy-" + stem
        return {"fleetagent": name in fleetagent.agents_up(), "fresh": fleetfresh.is_running(config, stem),
                "loop": theloop.tmux_running(config, stem), "health": name in health_source.agent_sessions(),
                }

    def test_a_session_with_only_bash_is_down_for_every_reader(self):
        self.shell_session()
        self.assertEqual(set(self.readers().values()), {False}, self.readers())
        self.assertEqual(self.state(), "shell(!)")

    def test_a_session_with_claude_is_up_for_every_reader(self):
        self.run_up("up", "store")
        self.assertEqual(set(self.readers().values()), {True}, self.readers())

    def test_a_session_running_something_else_is_down_too(self):
        self.shell_session("toy-store", "sleep", "300")
        self.assertEqual(set(self.readers().values()), {False}, self.readers())
        self.assertEqual(self.state(), "shell(!)")

    def test_nothing_is_typed_into_a_session_with_only_bash(self):
        import fleetagent
        import typist
        self.shell_session()
        self.assertEqual(typist.send(self.config(), "store", "touch typed-here")[0], typist.DOWN)
        self.assertIn("not running", fleetagent.poke(self.config(), "store", None, "a-letter.md"))
        self.assertNotIn("typed-here", typist.capture("tmux", "toy-store:"))

    def test_a_session_tmux_cannot_say_more_of_is_up_as_before(self):
        import agentup
        self.shell_session()
        self.assertEqual(agentup.without({"toy-store"}, proc="/nowhere", ps="/nowhere/ps"), set())
        self.assertEqual(agentup.without({"toy-store"}, tmux="/nowhere/tmux"), set())

    def test_a_claude_stopped_with_ctrl_z_is_up_and_not_typed_to(self):
        import agentup
        self.run_up("up", "store")
        subprocess.run(["tmux", "send-keys", "-t", "toy-store:", "C-z"], check=True)
        self.assertTrue(self.wait_for(lambda: agentup.states().get("toy-store") == "stopped"))
        self.assertEqual(agentup.states(proc="/nowhere")["toy-store"], "stopped")
        self.assertEqual(self.state(), "shell(!)")
        # the fourth review: its conversation is still in it, so it is up, and no pass takes its job or its clear as gone
        self.assertEqual(set(self.readers().values()), {True}, self.readers())
        self.assertIn("already up", self.run_up("up", "store")[1])
        import typist
        self.assertEqual(typist.send(self.config(), "store", "go on")[0], typist.DOWN)
        self.assertEqual(typist.settle(self.config(), "store"), ("", "no box"), "so Health names it (the fifth review)")

    def test_verify_fails_when_claude_ended_in_every_session(self):
        import fleetkit
        self.shell_session()
        self.shell_session("toy-vault")
        ok, line = fleetkit.boxes_line(self.config())
        self.assertFalse(ok)
        self.assertIn("read 0 of 2", line)

    def test_a_millwright_that_did_not_start_finds_its_job_by_letter(self):
        # the review: its session held an editor, the start was refused, and the install's job was nowhere
        import fleetagent
        import fleetkit
        import repair
        from unittest import mock
        self.shell_session("toy-millwright", "sleep", "300")
        letters = []
        window = {"releases": ["v9.2"], "paths": ["a"], "expires_at": time.time() + 3600}
        with mock.patch.object(fleetagent, "file_letter", lambda c, s, n, *a, **k: letters.append(n) or "/mail/" + n):
            with self.assertRaises(Exception) as raised:
                fleetkit.spawn_millwright(self.config(), "millwright", "v9.2", window)
            self.assertIn("/mail/install kit v9.2", str(raised.exception))
            with self.assertRaises(Exception):
                fleetkit.hand_closes(self.config(), "millwright", "v9.2", ["a-letter"])
            with mock.patch.object(repair, "order_text", lambda w, p: "the order"):
                said = repair.give_order(self.config(), {"proposal": "r-1"}, {})
        self.assertIn("did not start", said[0])
        self.assertEqual(letters, ["install kit v9.2", "close kit v9.2 issues", "repair r-1"])

    def test_an_install_run_again_names_the_letter_of_its_first_try(self):
        import fleetkit
        box = os.path.join(self.root, "correspondence", "issues")
        os.makedirs(box)
        self.assertEqual(fleetkit.tried_before(self.config(), "millwright", "install kit v9.2"), "")
        for name in ("2026-12-24-from-owner-install-kit-v9-2.md", "2026-12-24-from-owner-install-kit-v9-2-2.md",
                     "2026-12-24-from-owner-install-kit-v9.md"):
            open(os.path.join(box, name), "w").close()
        said = fleetkit.tried_before(self.config(), "millwright", "install kit v9.2")
        self.assertIn("(2026-12-24-from-owner-install-kit-v9-2-2.md, 2026-12-24-from-owner-install-kit-v9-2.md)", said)

    def test_a_reading_is_kept_only_while_it_found_claude(self):
        import agentup
        self.run_up("up", "store")
        self.assertEqual(agentup.without({"toy-store"}), set())
        self.shell_session("toy-vault")           # made since: not in the reading kept, so read again
        self.assertEqual(agentup.without({"toy-store", "toy-vault"}), {"toy-vault"})
        subprocess.run(["tmux", "kill-session", "-t", "toy-vault"], check=True)
        self.run_up("up", "vault")
        self.assertEqual(agentup.without({"toy-store", "toy-vault"}), set())
        subprocess.run(["tmux", "send-keys", "-t", "toy-store:", "C-c"], check=True)
        self.assertTrue(self.wait_for(lambda: agentup.without({"toy-store"}), 4))

    def test_a_locale_that_is_not_utf_8_reads_the_same(self):
        # the review: tmux writes a tab as `_` there, and every session read as up
        self.shell_session()
        r = subprocess.run([sys.executable, os.path.join(BIN, "agentup.py")], capture_output=True, text=True,
                           env=dict(os.environ, LC_ALL="C", LANG="C"))
        self.assertEqual(r.stdout, "toy-store\tidle\n")

    def test_ps_answers_where_there_is_no_proc(self):
        import agentup
        if not shutil.which("ps"):
            self.skipTest("ps is not installed")
        self.run_up("up", "store")
        self.shell_session("toy-vault")
        self.assertTrue(self.wait_for(lambda: agentup.states(proc="/nowhere").get("toy-vault") == "idle"))
        self.assertEqual(agentup.states(proc="/nowhere")["toy-store"], "claude")


class Again(Real):
    SEEN = 2

    def test_an_idle_shell_left_behind_is_started_again(self):
        self.shell_session()
        was = self.pane_pid()
        code, out, err = self.run_up("up", "store")
        self.assertEqual(code, 0, err)
        self.assertNotIn("already up", out)
        self.assertEqual(len(self.seen()), 1)
        self.assertNotEqual(self.pane_pid(), was)

    def test_a_session_with_something_else_in_it_is_left_and_named(self):
        self.shell_session()
        subprocess.run(["tmux", "send-keys", "-t", "toy-store:", "sleep 300", "Enter"])
        import agentup
        self.assertTrue(self.wait_for(lambda: agentup.states().get("toy-store") == "other"))
        was = self.pane_pid()
        code, out, err = self.run_up("up", "store")
        self.assertEqual(code, 1)
        self.assertIn("something else is there (sleep", err)
        self.assertEqual(self.pane_pid(), was)
        self.assertEqual(self.lines("claude.log"), [])

    def test_a_stopped_job_or_a_pane_that_is_no_shell_is_not_idle(self):
        # the review: a Ctrl-Z'd editor leaves the shell at its prompt, its unsaved text with it
        import agentup
        self.shell_session()
        subprocess.run(["tmux", "send-keys", "-t", "toy-store:", "sleep 300", "Enter"])
        self.assertTrue(self.wait_for(lambda: agentup.states().get("toy-store") == "other"))
        subprocess.run(["tmux", "send-keys", "-t", "toy-store:", "C-z"])
        time.sleep(0.5)
        self.assertEqual(agentup.states()["toy-store"], "other")
        self.shell_session("toy-vault", "sleep", "300")
        self.assertEqual(agentup.states()["toy-vault"], "other")
        import floor
        self.assertTrue(floor.others_program(self.config(), "store"))
        self.assertFalse(floor.others_program(self.config(), "millwright"), "no session")

    def slow_shell(self, seconds):
        with open(os.path.join(self.sb, ".tmux.conf"), "w") as h:
            h.write('set -g default-command "sleep %s; exec bash --noprofile --norc"\n' % seconds)

    def start(self, *args, **env):
        """factory-up, not waited for."""
        return subprocess.Popen(["bash", U_UP] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                env=dict(os.environ, TMPDIR=self.sb, **env))

    def test_two_starts_at_once_are_one_start_and_the_job_is_not_lost(self):
        # the review: the second replaced the first's launch file as its shell came up, or closed its session
        self.write_toml("start_seen_seconds = 20\n")
        self.slow_shell(2)
        first = self.start("up", "store", CLAUDE_ARGS="'the job'")
        self.assertTrue(self.wait_for(lambda: self.pane_pid()))
        second = self.start("up", "store")
        out = [p.communicate(timeout=60) for p in (first, second)]
        self.assertEqual((first.returncode, second.returncode), (0, 0), out)
        self.assertIn("already up", out[1][0])
        self.assertEqual([c["argv"][-1] for c in self.seen()], ["the job"])

    def test_a_job_for_a_session_already_up_is_said_not_to_be_given(self):
        import floor
        import repair
        self.run_up("up", "store")
        code, out, err = self.run_up("up", "store", CLAUDE_ARGS="'the job'")
        self.assertEqual(code, 3)
        self.assertIn("was not given to it", err)
        self.assertEqual(self.run_up("up", "store")[0], 0)
        self.assertEqual(repair.start(self.config(), "store", "the job"), repair.ALREADY_UP)
        self.assertEqual(floor.session_start(self.config(), "store", "the job"), floor.ALREADY_UP)
        self.assertEqual(floor.findings(self.config()), [])
        self.assertEqual(len(self.seen()), 1)

    def test_the_lock_goes_with_the_start(self):
        # held by nothing it started, the tmux server least of all: the next start is not kept waiting
        self.run_up("up", "store")
        subprocess.run(["tmux", "kill-session", "-t", "toy-store"])
        self.shell_session("toy-other")
        began = time.monotonic()
        self.assertEqual(self.run_up("up", "store")[0], 0)
        self.assertLess(time.monotonic() - began, 15)


class Failed(Real):
    SEEN = 2

    def test_a_claude_that_never_comes_is_said_and_the_exit_is_1(self):
        os.unlink(os.path.join(self.sb, "fakebin", "claude"))
        path = os.path.join(self.sb, "fakebin", "claude")
        with open(path, "w") as h:
            h.write("#!/nowhere/no-such-program\n")     # found first on the PATH, and cannot be run
        os.chmod(path, 0o755)
        self.write_toml("start_seen_seconds = 60\n")
        began = time.monotonic()
        code, out, err = self.run_up("up", "store")
        self.assertEqual(code, 1)
        self.assertIn("claude did not start in its session toy-store", err)
        self.assertLess(time.monotonic() - began, 15, "a launch that ended is not waited for")
        self.assertNotIn("store up", out)
        self.assertEqual(self.state(), "shell(!)")

    def test_a_claude_that_quits_at_once_did_not_start(self):
        # the review: a bad login: seen for a second, its job taken as given
        import floor
        with open(os.path.join(self.sb, "fakebin", "claude"), "w") as h:
            h.write("#!/usr/bin/env python3\nimport sys, time\ntime.sleep(1)\nsys.exit('Invalid API key')\n")
        self.write_toml("start_seen_seconds = 30\n")
        self.assertIsNotNone(floor.session_start(self.config(), "store", "the job"))
        self.assertTrue(floor.start_failed(self.config(), "store", time.time()))
        # and Health's line is over once claude runs there, whoever started it
        floor.starts_seen(self.config(), lambda stem: False)
        self.assertTrue(floor.start_failed(self.config(), "store", time.time()))
        floor.starts_seen(self.config(), lambda stem: stem == "store")
        self.assertFalse(floor.start_failed(self.config(), "store", time.time()))

    def test_a_look_that_fails_is_no_sight_of_claude(self):
        # the sixth review: tmux too slow to answer once, and a launch that then failed counted as up, its job given
        with open(os.path.join(self.sb, "fakebin", "claude"), "w") as h:
            h.write("#!/nowhere/no-such-program\n")
        real, mark = shutil.which("tmux", path="/usr/bin:/usr/local/bin:/bin"), os.path.join(self.sb, "looks")
        with open(os.path.join(self.sb, "fakebin", "tmux"), "w") as h:      # its looks fail while the launch goes on
            h.write('#!/bin/bash\nif [ "$1" = list-panes ]; then echo x >> "%s"; [ "$(wc -l < "%s")" -gt 2 ] || exit 1; fi\n'
                    'exec %s "$@"\n' % (mark, mark, real))
        os.chmod(os.path.join(self.sb, "fakebin", "tmux"), 0o755)
        with open(os.path.join(self.sb, ".tmux.conf"), "w") as h:
            h.write('set -g default-command "sleep 1; exec bash --noprofile --norc"\n')
        code, out, err = self.run_up("up", "store", CLAUDE_ARGS="'the job'")
        self.assertEqual(code, 1, out)
        self.assertNotIn("store up", out)

    def test_a_restart_waits_for_no_other_start_and_keeps_the_watchers_beat(self):
        # the sixth review: the watcher's turn waited here with no sign of life, and Health called it late
        import contextlib
        import fleetfresh
        import fleetwatch
        import fcntl
        beats = []

        @contextlib.contextmanager
        def beating(config):
            beats.append("on")
            yield
            beats.append("over")
        self.addCleanup(setattr, fleetwatch, "beating", fleetwatch.beating)
        fleetwatch.beating = beating
        self.write_toml("start_seen_seconds = 40\n")
        folder = os.path.join(self.config().at_root(self.config().layout["tools_dir"]), "launch")
        os.makedirs(folder)
        with open(os.path.join(folder, "store.lock"), "w") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            began = time.monotonic()
            self.assertIn("did not start again", fleetfresh.restart(self.config(), "store"))
            self.assertLess(time.monotonic() - began, 20)
        self.assertEqual(beats, ["on", "over"])

    def test_a_restart_that_fails_is_said(self):
        import fleetfresh
        import floor
        self.run_up("up", "store")
        self.assertIsNone(fleetfresh.restart(self.config(), "store"))
        with open(os.path.join(self.sb, "fakebin", "claude"), "w") as h:
            h.write("#!/nowhere/no-such-program\n")
        self.assertIn("did not start again", fleetfresh.restart(self.config(), "store"))
        self.assertTrue(floor.start_failed(self.config(), "store", time.time()))

    def test_a_start_still_going_on_at_the_end_is_closed(self):
        # the review: claude came up later with a job the kit had taken as not given
        with open(os.path.join(self.sb, ".tmux.conf"), "w") as h:
            h.write('set -g default-command "sleep 5; exec bash --noprofile --norc"\n')
        code, out, err = self.run_up("up", "store", CLAUDE_ARGS="'the job'")
        self.assertEqual(code, 1)
        self.assertIn("claude was not up 2s after its start, and the start was closed", err)
        time.sleep(5)
        self.assertEqual(self.lines("claude.log"), [])
        self.assertEqual(self.state(), "down")

    def test_a_start_held_up_by_another_is_not_waited_for_without_end(self):
        import fcntl
        folder = os.path.join(self.config().at_root(self.config().layout["tools_dir"]), "launch")
        os.makedirs(folder)
        with open(os.path.join(folder, "store.lock"), "w") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            self.assertEqual(self.run_up("up", "store", CLAUDE_ARGS="'the job'")[0], 3)
            import floor                          # the watcher's own start waits for none
            self.write_toml("start_seen_seconds = 60\n")
            began = time.monotonic()
            self.assertEqual(floor.session_start(self.config(), "store", "the job"), floor.ALREADY_UP)
            self.assertLess(time.monotonic() - began, 15)
            self.write_toml("start_seen_seconds = 2\n")
            code, out, err = self.run_up("up", "store")
        self.assertEqual(code, 1)
        self.assertIn("another start of it is going on", err)

    def test_a_claude_that_ended_leaves_its_agent_down(self):
        self.run_up("up", "store")
        self.assertEqual(self.state(), "up")
        subprocess.run(["tmux", "send-keys", "-t", "toy-store:", "C-c"])
        self.assertTrue(self.wait_for(lambda: self.state() == "shell(!)"))


class ToldOnlyWhenStarted(Wd.Watched):
    """The review: an idle agent whose start did not come off was recorded as told, and its order not offered again."""

    def setUp(self):
        super().setUp()
        import floor
        self.says = floor.START_FAILED
        floor.session_start = lambda config, stem, prompt, model=None: self.launched.append(stem) or self.says

    def test_an_order_whose_start_failed_is_offered_again(self):
        r = self.run_board("add", "order", "clock-t2", "readers", "--covers", "clock-t2-r1", where="planner")
        first = r.stdout.split()[0]
        self.board.settle(self.vault, NOW)
        self.assertEqual(self.run_board("pick", first, where="readers").returncode, 0)
        self.run_board("stuck", first, "--where", "the parser", "--why", "nothing to name", where="readers")
        self.turn(NOW - 2 * MIN)
        self.assertEqual(self.run_board("idle", "readers", where="readers").returncode, 0)
        self.turn(NOW - MIN)
        self.up.discard("readers")
        self.turn(NOW)
        r = self.run_board("add", "order", "clock-t2", "readers", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.board.settle(self.vault, NOW)
        self.turn(NOW + MIN)
        self.turn(NOW + 2 * MIN)
        self.assertEqual(self.launched, ["readers"] * 2)
        self.says = None
        self.turn(NOW + 3 * MIN)
        self.turn(NOW + 4 * MIN)
        self.assertEqual(self.launched, ["readers"] * 3, "started, and told once")

    def test_a_failed_start_is_not_tried_at_every_pass(self):
        import floor
        floor.start_result(self.config(), "readers", 1, "", "readers: claude did not start", NOW)
        self.assertTrue(floor.start_failed(self.config(), "readers", NOW + 14 * MIN))
        self.assertFalse(floor.start_failed(self.config(), "readers", NOW + 15 * MIN))
        self.assertFalse(floor.start_failed(self.config(), "builders", NOW + MIN))
        floor.start_result(self.config(), "readers", 0, "", "", NOW)
        self.assertFalse(floor.start_failed(self.config(), "readers", NOW + MIN))


    def test_a_trade_whose_start_failed_is_absent_so_it_keeps_no_place(self):
        import floor
        import theloop
        self.test_an_order_whose_start_failed_is_offered_again()
        r = self.run_board("add", "order", "clock-t2", "readers", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.board.settle(self.vault, NOW)
        self.launched.clear()
        self.turn(NOW + 5 * MIN)
        self.assertNotIn("readers", theloop.read_state(self.config()).get("absent") or [])
        r = self.run_board("add", "order", "clock-t2", "readers", where="planner")
        self.board.settle(self.vault, NOW)
        floor.start_result(self.config(), "readers", 1, "", "readers: claude did not start", NOW + 5 * MIN)
        self.launched.clear()
        self.turn(NOW + 6 * MIN)
        self.assertEqual(self.launched, [])
        self.assertIn("readers", theloop.read_state(self.config()).get("absent") or [])


    def test_a_long_start_keeps_the_watchers_beat(self):
        import json as J
        fw, config = self.fleetwatch, self.config()
        with fw.beating(config, 0.05):
            time.sleep(0.2)
        path = fw.log_path(config, fw.LAST_PASS)
        self.assertFalse(os.path.exists(path), "no watcher here")
        fw.beat(config, 5.0, 60)
        with fw.beating(config, 0.05):
            time.sleep(0.3)
        with open(path) as h:
            got = J.load(h)
        self.assertGreater(got["t"], 5.0)
        self.assertEqual(got["every"], 60)

    def test_one_failed_start_a_pass(self):
        for _ in range(3):                        # one freed as another is stuck is made stuck in its turn
            for o in list(self.board.load(self.vault).orders.values()):
                if o.get("agent") in ("readers", "builders") and o.get("status") in ("open", "picked"):
                    self.run_board("pick", o["id"], where=o["agent"])
                    self.run_board("stuck", o["id"], "--where", "the parser", "--why", "nothing to name", where=o["agent"])
            self.board.settle(self.vault, NOW - 3 * MIN)
        self.turn(NOW - 2 * MIN)
        for stem in ("readers", "builders"):
            r = self.run_board("idle", stem, where=stem)
            self.assertEqual(r.returncode, 0, r.stderr)
        self.turn(NOW - MIN)
        self.up -= {"readers", "builders"}
        for stem in ("readers", "builders"):
            self.assertEqual(self.run_board("add", "order", "clock-t2", stem, where="planner").returncode, 0)
        self.board.settle(self.vault, NOW)
        self.launched.clear()
        self.turn(NOW)
        self.assertEqual(len(self.launched), 1)
        self.says = None
        self.turn(NOW + MIN)
        self.assertEqual(sorted(self.launched[1:]), ["builders", "readers"])


class TheAlarm(Wd.Watched):
    def test_sessions_left_with_no_claude_raise_it_once_they_have_stood(self):
        # the review: claude ended in every session, each read as down, and nobody was told
        import fleetagent
        bare = {self.config().session(s) for s in ("builders", "readers")}
        old = fleetagent.agents_up
        self.addCleanup(setattr, fleetagent, "agents_up", old)
        fleetagent.agents_up = lambda sessions=None: set(fleetagent.tmux_sessions() if sessions is None else sessions) - bare
        self.write_config(Wd.CONFIG + "\n[watch]\nalarm_share = 0.1\n")

        def alarms(kind="alarm"):
            import fleetwatch
            return [e for e in fleetwatch.read_log(self.config(), NOW + 60 * MIN) if e.get("kind") == kind]
        self.turn(NOW)
        self.turn(NOW + 5 * MIN)
        self.assertEqual(alarms(), [], "a start may be going on")
        self.turn(NOW + 11 * MIN)
        self.turn(NOW + 22 * MIN)                 # the roll call's own wait for the others' answers
        self.assertEqual([e["agents"] for e in alarms()], [["builders", "readers"]])
        bare.clear()
        self.turn(NOW + 23 * MIN)
        self.assertEqual(len(alarms("alarm_clear")), 1)


    def test_it_is_raised_with_the_monitor_silent_too(self):
        # the sixth review: the monitor's lanes say nothing then, but tmux and the processes do
        import fleetwatch
        config = self.config()
        said = []
        st = fleetwatch.watch_state([{"kind": "silent", "agent": "tables", "since": NOW, "t": NOW + MIN}])
        self.addCleanup(setattr, fleetwatch, "monitor_stale", fleetwatch.monitor_stale)
        fleetwatch.monitor_stale = lambda config, now: True

        def alarms(bare):
            fleetwatch.fleet_alarm(config, st, NOW + 20 * MIN, lambda s: False, lambda *a, **k: said.append(a), None,
                                   lambda: None, bare=bare)
            return [e["agents"] for e in fleetwatch.read_log(config, NOW + 21 * MIN) if e["kind"] == "alarm"]
        self.assertEqual(alarms({"readers": NOW}), [], "one with no claude; the other's silence is not judged")
        self.assertEqual(alarms({"builders": NOW, "readers": NOW}), [["builders", "readers"]])

    def test_a_standing_alarm_stays_when_claude_ends_in_the_silent_sessions(self):
        # the review: they counted as neither for answer_minutes, so the alarm cleared as things got worse
        import fleetwatch
        config = self.config()
        said = []
        st = fleetwatch.watch_state([{"kind": "silent", "agent": s, "since": NOW, "t": NOW + MIN}
                                     for s in ("builders", "readers")] + [{"kind": "alarm", "t": NOW + 2 * MIN}])
        got = fleetwatch.bare_sessions(config, st, NOW + 20 * MIN, {"builders", "readers"})
        self.assertEqual(got, {})
        fleetwatch.fleet_alarm(config, st, NOW + 20 * MIN, lambda s: False, lambda *a, **k: said.append(a), None, None,
                               bare=got)
        self.assertEqual([e for e in fleetwatch.read_log(config, NOW + 21 * MIN) if e["kind"] == "alarm_clear"], [])


class PlannerEnds(P.Planner):
    def test_a_planner_that_never_starts_is_held_with_one_letter(self):
        import floor
        import theloop
        letters = []
        old = theloop.owner_letter
        self.addCleanup(setattr, theloop, "owner_letter", old)
        theloop.owner_letter = lambda config, slug, *a: letters.append(slug)
        floor.session_start = lambda config, stem, prompt, model=None: self.launched.append((stem, prompt, model)) or \
            floor.START_FAILED
        self.spec_commit("page", NOW)
        for k in range(12):
            self.turn(NOW + (6 + 15 * k) * MIN)
        tries = self.config().floor["planner_restarts"]
        self.assertEqual(len(self.planner_starts()), tries + 1)
        self.assertEqual(letters.count("planner-down"), 1)
        # the sixth review: Health names the job held, the letter written or not, once a start by hand took the red line off
        config = self.config()
        found = [f["what"] for f in floor.findings(config) if (f.get("cause") or {}).get("kind") == "planner down"]
        self.assertEqual(len(found), 1, found)
        self.assertIn("did not start", found[0])

    def test_a_program_of_the_owners_in_its_session_is_left_alone(self):
        # the sixth review: claude gone, the owner's editor open in the shell left: /exit was typed into it, and it killed
        import floor
        stopped = []
        self.spec_commit("page", NOW)
        self.turn(NOW + 6 * MIN)
        floor.session_stop = lambda config, stem: stopped.append(stem)
        self.addCleanup(setattr, floor, "others_program", getattr(floor, "others_program", None))
        floor.others_program = lambda config, stem: True
        self.up.discard("planner")
        self.turn(NOW + 10 * MIN)
        self.assertEqual(stopped, [])
        self.assertIsNone(floor.own(self.config())["planner"].get("job"))

    def test_the_job_is_on_record_while_its_session_starts(self):
        # the sixth review: a watcher ended during the wait for claude left a planner at work with no job of the kit's
        import floor
        at_start = []

        def start(config, stem, prompt, model=None):
            st = floor.own(config).get("planner") or {}
            at_start.append(((st.get("job") or {}).get("kind"), st.get("started_at"), isinstance(st.get("log_at_start"), dict)))
        floor.session_start = start
        self.spec_commit("page", NOW)
        self.turn(NOW + 6 * MIN)
        self.assertEqual(at_start, [("spec", NOW + 6 * MIN, True)])

    def test_a_job_that_went_down_has_its_session_closed(self):
        # the review: claude stopped or a job left in its shell: every later start was refused
        import floor
        stopped = []
        self.spec_commit("page", NOW)
        self.turn(NOW + 6 * MIN)
        floor.session_stop = lambda config, stem: stopped.append(stem)
        self.up.discard("planner")
        self.turn(NOW + 10 * MIN)
        self.assertEqual(stopped, ["planner"])

    def test_a_job_whose_start_failed_is_not_recorded_as_started(self):
        import floor
        says = [floor.START_FAILED]
        floor.session_start = lambda config, stem, prompt, model=None: self.launched.append((stem, prompt, model)) or says[0]
        self.spec_commit("page", NOW)
        self.turn(NOW + 6 * MIN)
        self.assertIsNone((floor.own(self.config()).get("planner") or {}).get("job"))
        floor.start_result(self.config(), "planner", 1, "", "planner: claude did not start", NOW + 6 * MIN)
        self.turn(NOW + 8 * MIN)
        self.assertEqual(len(self.planner_starts()), 1, "not at every pass")
        says[0] = None
        self.turn(NOW + 22 * MIN)
        self.assertEqual(len(self.planner_starts()), 2)
        self.assertEqual((floor.own(self.config())["planner"].get("job") or {}).get("kind"), "spec")

    def test_a_job_registered_idle_is_ended_cleanly_with_its_session_gone(self):
        # the review: claude ended after `factory board idle`, before the pass looked: the job read as gone down
        self.spec_commit("page", NOW)
        self.turn(NOW + 6 * MIN)
        self.assertEqual(len(self.planner_starts()), 1)
        self.idle(NOW + 7 * MIN)
        self.up.discard("planner")
        self.turn(NOW + 10 * MIN)
        self.turn(NOW + 60 * MIN)
        self.assertEqual(self.jobs(NOW + 60 * MIN), [], "taken, not parked to be done again")
        self.assertEqual(len(self.planner_starts()), 1)

    def test_a_job_whose_session_is_the_owners_is_not_recorded_as_started(self):
        import floor
        floor.session_start = lambda config, stem, prompt, model=None: floor.ALREADY_UP
        self.spec_commit("page", NOW)
        self.turn(NOW + 6 * MIN)
        self.assertIsNone((floor.own(self.config()).get("planner") or {}).get("job"))
        self.assertEqual([j["kind"] for j in self.jobs(NOW + 6 * MIN)], ["spec"])


del P, U                                             # its own cases run in its own module


if __name__ == "__main__":
    unittest.main()
