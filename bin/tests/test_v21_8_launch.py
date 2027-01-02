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
import signal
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
FACTORY_UP = U.FACTORY_UP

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
        for _ in range(3):                    # as factory-up's `made`: a server ending with its last session refuses it
            if subprocess.run(["tmux", "new-session", "-d", "-s", name] + list(command)).returncode == 0:
                return
            time.sleep(0.5)
        self.fail("tmux made no session " + name)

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
        self.assertEqual(sorted(os.listdir(folder)), ["store.lock", "store.runs-on", "store.sh"])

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
        self.assertEqual(letters, ["install kit v9.2", "close kit v9.2 issues"])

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
        self.assertEqual(floor.session_holds(self.config(), "store"), "other")
        self.assertIsNone(floor.session_holds(self.config(), "millwright"), "no session")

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

    def test_a_restart_of_a_start_whose_session_is_there_is_a_down_to_it(self):
        # a review of v21.9: an up that took the down's mark away before the start had read it: a failed start
        self.write_toml("start_seen_seconds = 20\n")
        self.slow_shell(4)
        first = subprocess.Popen(["bash", U_UP, "up", "store"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                 env=dict(os.environ, TMPDIR=self.sb, CLAUDE_ARGS="'the job'"), start_new_session=True)
        self.assertTrue(self.wait_for(lambda: self.pane_pid()))
        time.sleep(1)
        os.killpg(first.pid, signal.SIGSTOP)              # it looks again only once the owner's up is waiting for it
        try:
            self.run_up("down", "store")
            self.assertFalse(self.pane_pid())
            second = self.start("up", "store")
            time.sleep(2)
        finally:
            os.killpg(first.pid, signal.SIGCONT)
        out = [p.communicate(timeout=60) for p in (first, second)]
        self.assertEqual((first.returncode, second.returncode), (5, 0), out)

    def test_a_job_for_a_session_already_up_is_said_not_to_be_given(self):
        import floor
        import restarts
        self.run_up("up", "store")
        code, out, err = self.run_up("up", "store", CLAUDE_ARGS="'the job'")
        self.assertEqual(code, 3)
        self.assertIn("was not given to it", err)
        self.assertEqual(self.run_up("up", "store")[0], 0)
        self.assertIsNone(restarts.start_agent(self.config(), "store", ""))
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

    def test_a_launch_the_shell_cannot_read_ends_at_once_and_is_left_to_be_read(self):
        # the seventh review: the mark of a launch's end was its own last line, which a broken quote kept from running
        self.write_toml("start_seen_seconds = 60\n")
        began = time.monotonic()
        code, out, err = self.run_up("up", "store", CLAUDE_ARGS="'the job")
        self.assertEqual(code, 1)
        self.assertIn("claude did not start in its session toy-store", err)
        self.assertLess(time.monotonic() - began, 15)
        text = subprocess.run(["tmux", "capture-pane", "-p", "-t", "toy-store:"], capture_output=True, text=True).stdout
        self.assertIn("matching", text, "the shell's own words are there")

    def test_a_restart_that_works_takes_the_failed_one_off_health(self):
        # the seventh review: on a factory with no board nothing else did
        import fleetfresh
        import floor
        floor.start_result(self.config(), "store", 1, "", "store: claude did not start")
        self.assertIsNone(fleetfresh.restart(self.config(), "store"))
        self.assertFalse(floor.start_failed(self.config(), "store", time.time()))

    def test_a_start_by_hand_takes_it_off_with_no_board_too(self):
        import floor
        import theloop
        floor.start_result(self.config(), "store", 1, "", "store: claude did not start")
        self.assertEqual(theloop.loop_pass(self.config(), running=lambda stem: stem == "store"), [])
        self.assertFalse(floor.start_failed(self.config(), "store", time.time()))

    def test_a_session_somebody_works_in_is_no_failed_start(self):
        # the seventh review: an editor open for an hour in the planner's old shell held its job for a day
        import agentup
        import floor
        self.shell_session()
        subprocess.run(["tmux", "send-keys", "-t", "toy-store:", "sleep 300", "Enter"])
        self.assertTrue(self.wait_for(lambda: agentup.states().get("toy-store") == "other"))
        why = floor.session_start(self.config(), "store", "the job")
        self.assertIn("something else is open in its session", why)
        self.assertNotEqual(why, floor.START_FAILED)
        self.assertTrue(floor.start_failed(self.config(), "store", time.time()), "named on Health, and tried again later")

    def test_a_helper_the_shell_started_for_itself_is_not_somebodys(self):
        # the seventh review: a prompt's helper, left by the shell's rc file, kept its agent from ever starting again
        rc = os.path.join(self.sb, "rc")
        with open(rc, "w") as h:
            h.write("sleep 300 &\n")
        with open(os.path.join(self.sb, ".tmux.conf"), "w") as h:
            h.write('set -g default-command "bash --noprofile --rcfile %s"\n' % rc)
        self.assertEqual(self.run_up("up", "store")[0], 0)
        subprocess.run(["tmux", "send-keys", "-t", "toy-store:", "C-c"])
        self.assertTrue(self.wait_for(lambda: self.state() == "shell(!)"))
        code, out, err = self.run_up("up", "store")
        self.assertEqual(code, 0, err)
        self.assertIn("its session held only a shell", out)
        subprocess.run(["tmux", "send-keys", "-t", "toy-store:", "C-c"])
        self.assertTrue(self.wait_for(lambda: self.state() == "shell(!)"))
        subprocess.run(["tmux", "send-keys", "-t", "toy-store:", "sleep 301 &", "Enter"])     # the owner's own
        import agentup
        self.assertTrue(self.wait_for(lambda: agentup.states().get("toy-store") == "other"))

    def test_a_helper_is_known_after_a_start_that_failed_too(self):
        # the eighth review: known only once claude was seen, so an agent whose first start failed never started again
        rc = os.path.join(self.sb, "rc")
        with open(rc, "w") as h:
            h.write("sleep 300 &\n")
        with open(os.path.join(self.sb, ".tmux.conf"), "w") as h:
            h.write('set -g default-command "bash --noprofile --rcfile %s"\n' % rc)
        path = os.path.join(self.sb, "fakebin", "claude")
        with open(path, "w") as h:
            h.write("#!/nowhere/no-such-program\n")
        self.assertEqual(self.run_up("up", "store")[0], 1)
        with open(path, "w") as h:
            h.write(CLAUDE)
        code, out, err = self.run_up("up", "store")
        self.assertEqual(code, 0, err)

    def ending_server(self, times, meanwhile=":"):
        """tmux as it answers while its server ends, the first `times` sessions asked of it, and what is run meanwhile.
        -> the file of the asks."""
        real, asks = shutil.which("tmux", path="/usr/bin:/usr/local/bin:/bin"), os.path.join(self.sb, "asks")
        with open(os.path.join(self.sb, "fakebin", "tmux"), "w") as h:
            h.write('#!/bin/bash\nif [ "$1" = new-session ]; then echo x >> "%s"\n'
                    '  [ "$(wc -l < "%s")" -gt %d ] || { %s; echo "server exited unexpectedly" >&2; exit 1; }\nfi\n'
                    'exec %s "$@"\n' % (asks, asks, times, meanwhile, real))
        os.chmod(os.path.join(self.sb, "fakebin", "tmux"), 0o755)
        return asks

    def test_a_start_that_meets_the_tmux_server_ending_is_made_again(self):
        # v21.9: closing the last session ends the server; about one start in a thousand right after it met it ending
        self.ending_server(1)
        code, out, err = self.run_up("up", "store")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.state(), "up")

    def test_the_watcher_s_start_too(self):
        asks = self.ending_server(1)
        code, out, err = self.run_up("begin", "watch")
        with open(asks) as h:
            self.assertEqual((code, h.read()), (0, "x\nx\n"), err)

    def test_a_down_while_a_start_has_no_session_yet_ends_the_start(self):
        # v21.9: it said "already down", and the agent came up after it
        self.ending_server(1, meanwhile="bash %s down store >&2" % shlex.quote(FACTORY_UP))
        code, out, err = self.run_up("up", "store", CLAUDE_ARGS="'the job'")
        self.assertIn("already down", err)
        self.assertEqual(code, 5, err)
        self.assertIn("factory down closed it meanwhile", err)
        self.assertNotIn("toy-store", subprocess.run(["tmux", "ls"], capture_output=True, text=True).stdout)
        self.assertEqual(self.run_up("up", "store")[0], 0, "the next start is its own")

    def while_its_environment_is_made(self, said, *names):
        """The builders' start (NAMES's, or everyone's: "all"), and what is SAID to factory-up meanwhile (shell text, UP being factory-up), once.
        -> (its exit code, its stderr, what was answered)"""
        fake, mark = os.path.join(self.sb, "fakebin", "conda"), os.path.join(self.sb, "said-once")
        os.rename(fake, fake + "-itself")
        with open(fake, "w") as h:
            h.write('#!/bin/bash\nif [ ! -e "%s" ]; then : > "%s"; ( %s ) > "%s" 2>&1; fi\nexec "%s-itself" "$@"\n' % (
                mark, mark, "unset CLAUDECODE; export FACTORY_TOML=%s; " % shlex.quote(self.toml) + said.replace("UP", "bash " + shlex.quote(FACTORY_UP)), mark, fake))
        os.chmod(fake, 0o755)
        code, out, err = self.run_up("up", *([] if names == ("all",) else names or ["builders"]))
        with open(mark) as h:
            return code, err, h.read()

    def is_down_by_the_owner(self, code, err):
        self.assertEqual(code, 1, err)
        self.assertIn("factory down closed it meanwhile", err)
        self.assertNotIn("toy-builders", subprocess.run(["tmux", "ls"], capture_output=True, text=True).stdout)

    def test_a_down_while_a_starts_environment_is_made_ends_the_start(self):
        # v21.10: the mark was taken away once the environment stood, the longest part of a start
        code, err, answer = self.while_its_environment_is_made("UP down builders")
        self.assertIn("already down", answer)
        self.is_down_by_the_owner(code, err)

    def test_a_down_of_one_whose_turn_has_not_come_keeps_it_down(self):
        # a review of v21.9: a start read which downs came before it when its turn came, not when it was asked for
        code, err, answer = self.while_its_environment_is_made("UP down store", "builders", "store")
        self.assertIn("already down", answer)
        self.assertIn("store: not started: factory down closed it meanwhile", err)
        self.assertEqual((code, self.state("builders"), self.state("store")), (1, "up", "down"))

    def test_a_down_of_everyone_ends_the_start_of_everyone(self):
        # a review of v21.9: the agents after it came up, then the watcher and the MCP server
        code, err, answer = self.while_its_environment_is_made("UP down", "all")
        self.assertEqual(code, 1, err)
        self.assertIn("the MCP server: not started: factory down closed them meanwhile", err)
        left = subprocess.run(["tmux", "ls", "-F", "#{session_name}"], capture_output=True, text=True).stdout.split()
        self.assertEqual([s for s in left if "monitor" not in s], [], err)

    def test_a_down_just_as_the_agent_is_asked_for_again_is_not_lost(self):
        # a review of v21.9: the mark was taken away unread, a newer down's with it
        fake = os.path.join(self.sb, "fakebin", "python3")
        with open(fake, "w") as h:         # the second start's first look at the lock: the down comes while it is made
            h.write('#!/bin/bash\nif [ "$2 $3 $4" = "lock 9 0" ] && [ -n "$SECOND" ]; then SECOND= bash %s down builders; fi\n'
                    'exec %s "$@"\n' % (shlex.quote(FACTORY_UP), shlex.quote(sys.executable)))
        os.chmod(fake, 0o755)
        code, err, answer = self.while_its_environment_is_made("SECOND=1 UP up builders")
        self.is_down_by_the_owner(code, err)

    def test_the_kits_own_start_meanwhile_does_not_undo_the_down(self):
        # a review of v21.9: the watcher's next pass asked for the agent the owner had just taken down
        code, err, answer = self.while_its_environment_is_made("UP down builders; FACTORY_START_WAIT=0 UP up builders")
        self.is_down_by_the_owner(code, err)

    def test_a_down_ends_the_start_that_waits_for_another_too(self):
        # a review of v21.9: the waiting start took the mark away, and brought the agent up after the down
        self.write_toml("start_seen_seconds = 20\n")
        after = os.path.join(self.sb, "after")
        other = subprocess.Popen(["bash", "-c", "while [ ! -e %s.env ]; do sleep 0.1; done; . %s.env; CLAUDE_ARGS=x bash %s up builders > %s.out 2>&1 "
                                  "&& : > %s.0 || echo 1 > %s" % (after, after, shlex.quote(FACTORY_UP), after, after, after)], start_new_session=True)
        self.addCleanup(lambda: (other.kill(), other.wait()))      # another terminal: v2.0.0, nothing a build starts outlives it
        code, err, answer = self.while_its_environment_is_made(
            "export -p > %s.tmp; mv %s.tmp %s.env; sleep 2; UP down builders" % (after, after, after))
        self.assertTrue(self.wait_for(lambda: os.path.exists(after) or os.path.exists(after + ".0")))
        with open(after + ".out") as h:
            self.assertIn("factory down closed it meanwhile", h.read())
        self.is_down_by_the_owner(code, err)

    def test_the_kits_own_restart_does_not_end_a_start_of_the_owners(self):
        # a review of v21.9: a stop that found no session left a down's mark, and its own up could not undo it
        code, err, answer = self.while_its_environment_is_made("FACTORY_START_WAIT=0 UP restart builders")
        self.assertIn("another start of it is going on", answer)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.state("builders"), "up")

    def test_a_restart_while_a_starts_environment_is_made_leaves_the_agent_up(self):
        # a review of v21.9: the down ended the start going on, and the up gave up waiting for that start
        code, err, answer = self.while_its_environment_is_made("UP restart builders")
        self.assertIn("another start of it is going on", answer)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.state("builders"), "up")

    def test_an_older_start_does_not_bring_back_a_down_undone_since(self):
        # the ninth review of v21.9: the older start noted its own, older mark as the one undone
        self.assertEqual(self.run_up("up", "store")[0], 0)
        self.run_up("down", "store")
        code, err, answer = self.while_its_environment_is_made("UP down store; UP up store", "builders", "store")
        self.assertEqual((code, self.state("store")), (0, "up"), err)

    def test_a_stop_of_the_kits_own_ends_no_start_that_waits_for_its_turn(self):
        # the ninth review of v21.9: the floor pass closed the session of an ended job, and the owner's up skipped it
        self.assertEqual(self.run_up("up", "store")[0], 0)
        code, err, answer = self.while_its_environment_is_made("UP close store", "builders", "store")
        self.assertIn("store stopped", answer.replace("KILLED", "stopped"))
        self.assertEqual((code, self.state("store")), (0, "up"), err)

    def test_a_start_of_the_kits_own_does_not_undo_a_down_for_one_that_waits(self):
        # a review of v21.10: the watcher's start, asked for after the down, was refused; and the owner's older up went on
        self.assertEqual(self.run_up("up", "store")[0], 0)
        self.run_up("down", "store")
        code, err, answer = self.while_its_environment_is_made(
            "UP down store; FACTORY_START_WAIT=0 CLAUDE_ARGS=x UP up store; UP close store", "builders", "store")
        self.assertIn("store: not started: factory down closed it meanwhile", err)
        self.assertEqual((code, self.state("store")), (1, "down"))

    def test_a_down_that_cannot_be_written_down_is_said(self):
        # v2.0.0 (part 6, K1): the kit's timer starts what the owner stopped by no mark of theirs
        folder = os.path.join(self.config().at_root(self.config().layout["tools_dir"]), "launch")
        self.assertEqual(self.run_up("down")[0], 0)
        self.assertTrue(os.path.exists(os.path.join(folder, "+all.owner")), "a factory never started has no folder yet")
        shutil.rmtree(folder)
        with open(folder, "w"):
            pass
        code, out, err = self.run_up("down")
        self.assertEqual(code, 1)
        self.assertIn("the kit may start it again", err)

    def test_a_down_during_a_restart_is_not_undone_by_it(self):
        # the second review of v21.10: the restart read which downs came before it only once its own was over
        self.assertEqual(self.run_up("up", "store")[0], 0)
        fake, done = os.path.join(self.sb, "fakebin", "sleep"), os.path.join(self.sb, "down-done")
        with open(fake, "w") as h:                        # the pause between a restart's down and its up
            h.write('#!/bin/bash\nif [ "$1" = 1 ] && [ ! -e "%s" ]; then : > "%s"; bash %s down store >&2; fi\nexec /bin/sleep "$@"\n'
                    % (done, done, shlex.quote(FACTORY_UP)))
        os.chmod(fake, 0o755)
        code, out, err = self.run_up("restart", "store")
        self.assertTrue(os.path.exists(done))
        self.assertIn("factory down closed it meanwhile", err)
        self.assertEqual((code, self.state("store")), (1, "down"))

    def test_a_down_of_everyone_ends_the_starts_before_its_first_stop_is_over(self):
        # the third review of v21.10: each agent was marked only at its turn, seconds after the ones before it
        self.assertEqual(self.run_up("up", "store")[0], 0)
        real, seen = shutil.which("tmux", path="/usr/bin:/usr/local/bin:/bin"), os.path.join(self.sb, "marks")
        with open(os.path.join(self.sb, "fakebin", "tmux"), "w") as h:      # the first thing typed: store's Escape
            h.write('#!/bin/bash\n[ "$1" != send-keys ] || [ -e "%s" ] || ls "%s" > "%s"\nexec %s "$@"\n' % (
                seen, os.path.join(self.config().at_root(self.config().layout["tools_dir"]), "launch"), seen, real))
        os.chmod(os.path.join(self.sb, "fakebin", "tmux"), 0o755)
        self.run_up("down")
        with open(seen) as h:
            self.assertIn("millwright.owner", h.read().split())       # after store in the roster

    def test_a_restart_with_the_last_conversation_after_a_down_starts_the_agent(self):
        # the third review of v21.10: -c was read as a name, and the old down as a new one
        self.assertEqual(self.run_up("up", "store")[0], 0)
        self.run_up("down", "store")
        code, out, err = self.run_up("restart", "-c", "store")
        self.assertEqual((code, self.state("store")), (0, "up"), err)
        self.assertIn("-c", self.seen()[-1]["argv"])

    def test_an_up_with_words_for_claude_undoes_the_down_as_any_of_the_owners(self):
        # the fourth review of v21.10: CLAUDE_ARGS alone was taken for a start of the kit's own
        code, err, answer = self.while_its_environment_is_made("UP down builders; CLAUDE_ARGS=--verbose UP up builders")
        self.assertEqual((code, self.state("builders")), (0, "up"), err)

    def test_a_down_between_the_tries_of_the_watchers_restart_is_kept(self):
        # the fourth review of v21.10: each try was a start of its own, asked for after the down
        import fcntl
        import fleetfresh
        folder = os.path.join(self.config().at_root(self.config().layout["tools_dir"]), "launch")
        os.makedirs(folder)
        held = open(os.path.join(folder, "store.lock"), "w")
        fcntl.flock(held, fcntl.LOCK_EX)

        def down_meanwhile(seconds):
            self.run_up("down", "store")
            held.close()
        fleetfresh.time = type("T", (), {"sleep": staticmethod(down_meanwhile), "time": staticmethod(time.time)})
        self.addCleanup(setattr, fleetfresh, "time", time)
        fleetfresh.restart(self.config(), "store")
        self.assertTrue(held.closed)
        self.assertEqual(self.state("store"), "down")

    def test_a_down_between_the_stop_and_the_start_of_a_restart_asked_for_is_kept(self):
        import restarts
        asked = restarts.asked(self.config())
        self.assertEqual(self.run_up("up", "store")[0], 0)
        self.run_up("down", "store")
        self.assertIn("factory down closed it", restarts.start_agent(self.config(), "store", asked))
        self.assertEqual(self.state("store"), "down")

    def test_a_start_too_slow_that_a_down_ends_leaves_no_session(self):
        # the fourth review of v21.10: a bare down marks all agents, and comes to this one's session later or never
        self.write_toml("start_seen_seconds = 4\n")
        with open(os.path.join(self.sb, ".tmux.conf"), "w") as h:
            h.write('set -g default-command "sleep 30; exec bash --noprofile --norc"\n')
        folder = os.path.join(self.config().at_root(self.config().layout["tools_dir"]), "launch")
        first = subprocess.Popen(["bash", FACTORY_UP, "up", "store"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                 env=dict(os.environ, TMPDIR=self.sb, CLAUDE_ARGS="x"))
        self.assertTrue(self.wait_for(lambda: self.pane_pid()))
        time.sleep(0.5)
        with open(os.path.join(folder, "store.owner"), "w") as h:
            h.write("a-down\n")
        out = first.communicate(timeout=60)
        self.assertEqual(first.returncode, 5, out)
        self.assertNotIn("toy-store", subprocess.run(["tmux", "ls"], capture_output=True, text=True).stdout)

    def test_an_agent_named_twice_is_started_once_after_a_down(self):
        # a review of v21.10: its mark was read twice over, and matched itself no more
        self.assertEqual(self.run_up("up", "store")[0], 0)
        self.run_up("down", "store")
        code, out, err = self.run_up("up", "store", "store")
        self.assertEqual((code, self.state("store")), (0, "up"), err)

    def test_the_environment_does_not_say_whose_down_it_is(self):
        # a review of v21.10: a tmux server first started by a start of the kit's own hands its variables on
        code, err, answer = self.while_its_environment_is_made("FACTORY_START_WAIT=0 RESTART=1 UP down builders")
        self.is_down_by_the_owner(code, err)
        self.assertEqual(self.run_up("up", "store", FACTORY_START_WAIT="0")[0], 0)
        kept = subprocess.run(["tmux", "show-environment", "-g"], capture_output=True, text=True).stdout
        self.assertNotIn("FACTORY_START_WAIT", kept)

    def test_a_down_of_everyone_as_the_watcher_comes_up_closes_it(self):
        # the ninth review of v21.9: looked at once, before the usage check, the watcher and the MCP server
        real, done = shutil.which("tmux", path="/usr/bin:/usr/local/bin:/bin"), os.path.join(self.sb, "down-done")
        with open(os.path.join(self.sb, "fakebin", "tmux"), "w") as h:       # the down looks before the watcher is there
            h.write('#!/bin/bash\nif [[ "$*" == "new-session"*"-s toy-watch"* ]] && [ ! -e "%s" ]; then : > "%s"; bash %s down '
                    '> /dev/null 2>&1; fi\nexec %s "$@"\n' % (done, done, shlex.quote(FACTORY_UP), real))
        os.chmod(os.path.join(self.sb, "fakebin", "tmux"), 0o755)
        code, out, err = self.run_up("up")
        self.assertTrue(os.path.exists(done), out + err)
        self.assertIn("factory down closed them meanwhile", err)
        self.assertEqual(code, 1)
        left = subprocess.run([real, "ls", "-F", "#{session_name}"], capture_output=True, text=True).stdout.split()
        self.assertEqual([s for s in left if "monitor" not in s], [], out + err)

    def test_a_start_that_ends_so_closes_no_session_whose_name_begins_with_its_own(self):
        self.shell_session("toy-store-api")
        self.ending_server(99, meanwhile="bash %s down store >&2" % shlex.quote(FACTORY_UP))
        self.assertEqual(self.run_up("up", "store", CLAUDE_ARGS="'the job'")[0], 5)
        self.assertIn("toy-store-api", subprocess.run(["tmux", "ls"], capture_output=True, text=True).stdout)

    def test_a_down_types_nothing_in_a_session_whose_name_begins_with_its_agents(self):
        # its own went between the look and the keys: tmux takes the longer name for the one that is not there
        self.shell_session("toy-store-api")
        real = shutil.which("tmux", path="/usr/bin:/usr/local/bin:/bin")
        with open(os.path.join(self.sb, "fakebin", "tmux"), "w") as h:
            h.write('#!/bin/bash\n%s "$@"; code=$?\n[ "$1" != list-sessions ] || echo toy-store\nexit $code\n' % real)
        os.chmod(os.path.join(self.sb, "fakebin", "tmux"), 0o755)
        code, out, err = self.run_up("down", "store")
        self.assertNotIn("already down", out + err)
        self.assertIn("store", out, err)
        self.assertIn("toy-store-api", subprocess.run([real, "ls"], capture_output=True, text=True).stdout)
        text = subprocess.run([real, "capture-pane", "-p", "-t", "=toy-store-api:"], capture_output=True, text=True).stdout
        self.assertNotIn("/exit", text)

    def test_a_start_whose_session_goes_types_nothing_in_one_whose_name_begins_with_it(self):
        self.shell_session("toy-store-api")
        real = shutil.which("tmux", path="/usr/bin:/usr/local/bin:/bin")
        with open(os.path.join(self.sb, "fakebin", "tmux"), "w") as h:      # its session goes as soon as it is made
            h.write('#!/bin/bash\n%s "$@"; code=$?\n[ "$1" != new-session ] || %s kill-session -t =toy-store\nexit $code\n'
                    % (real, real))
        os.chmod(os.path.join(self.sb, "fakebin", "tmux"), 0o755)
        self.assertEqual(self.run_up("up", "store")[0], 1)
        time.sleep(0.5)
        text = subprocess.run([real, "capture-pane", "-p", "-t", "=toy-store-api:"], capture_output=True, text=True).stdout
        self.assertNotIn("store.sh", text)

    def test_a_tmux_that_makes_no_session_is_asked_three_times_and_said(self):
        asks = self.ending_server(99)
        code, out, err = self.run_up("up", "store")
        self.assertEqual(code, 1)
        self.assertIn("store: tmux new-session failed", err)
        with open(asks) as h:
            self.assertEqual(len(h.readlines()), 3)

    def test_a_shell_in_the_shell_does_not_hide_what_runs_in_it(self):
        # the eighth review: an rc file that ends in `bash`: the inner shell was noted, and the owner's editor under it lost
        import agentup
        rc = os.path.join(self.sb, "rc")
        with open(rc, "w") as h:
            h.write("bash --noprofile --norc\n")
        with open(os.path.join(self.sb, ".tmux.conf"), "w") as h:
            h.write('set -g default-command "bash --noprofile --rcfile %s"\n' % rc)
        self.assertEqual(self.run_up("up", "store")[0], 0)
        subprocess.run(["tmux", "send-keys", "-t", "toy-store:", "C-c"])
        self.assertTrue(self.wait_for(lambda: agentup.states().get("toy-store") == "idle"))
        subprocess.run(["tmux", "send-keys", "-t", "toy-store:", "sleep 300", "Enter"])
        self.assertTrue(self.wait_for(lambda: agentup.states().get("toy-store") == "other"))

    def test_a_session_that_is_gone_leaves_its_neighbours_note_alone(self):
        # the tenth review: tmux takes a name that is not there for a longer one that begins with it
        import agentup
        self.shell_session("toy-storefront")
        subprocess.run(["tmux", "set-option", "-t", "toy-storefront", agentup.HELPERS, "42"], check=True)
        agentup.helpers("toy-store")
        self.assertEqual(agentup.panes().helpers, {42})

    def test_a_down_during_the_start_is_no_failed_start(self):
        # the eleventh review: the owner's `factory down` left a red line, and counted toward the planner's hold
        import threading
        import floor
        with open(os.path.join(self.sb, ".tmux.conf"), "w") as h:
            h.write('set -g default-command "sleep 6; exec bash --noprofile --norc"\n')
        said = []
        start = threading.Thread(target=lambda: said.append(floor.session_start(self.config(), "store", "the job")))
        start.start()
        self.wait_for(lambda: "toy-store" in subprocess.run(["tmux", "ls"], capture_output=True, text=True).stdout)
        time.sleep(0.5)
        self.run_up("down", "store")
        start.join(30)
        self.assertIn("closed", said[0])
        self.assertFalse((floor.own(self.config()).get("start_refused") or {}).get("store"))

    def test_an_up_typed_in_its_own_bare_shell_says_where_to_type_it(self):
        # the eleventh review: the command itself read as somebody's program there, and `factory down` was the advice
        self.shell_session()
        out = os.path.join(self.sb, "said")
        line = "FACTORY_TOML=%s bash %s up store > %s 2>&1; echo over >> %s" % (self.toml, FACTORY_UP, out, out)
        subprocess.run(["tmux", "send-keys", "-t", "toy-store:", line, "Enter"])

        def text():
            return open(out).read() if os.path.exists(out) else ""
        self.wait_for(lambda: "over" in text(), 20)
        self.assertIn("this is its session", text())
        self.assertNotIn("something else is there", text())

    def test_a_shell_somebody_is_attached_to_is_not_closed_for_a_job(self):
        # the thirteenth review: the owner reading why a start failed, as Health says to, lost it to the next try
        import pty
        import floor
        self.shell_session()
        pid, fd = pty.fork()
        if pid == 0:
            os.environ["TERM"] = "xterm"
            os.execvp("tmux", ["tmux", "attach", "-t", "toy-store"])
        try:
            self.assertTrue(self.wait_for(lambda: subprocess.run(["tmux", "list-clients", "-t", "toy-store"],
                                                                 capture_output=True, text=True).stdout.strip()))
            shell = self.pane_pid()
            self.assertEqual(floor.session_start(self.config(), "store", "the job"), floor.OCCUPIED)
            self.assertEqual(self.pane_pid(), shell)
            self.assertIn("attached", floor.own(self.config())["start_refused"]["store"]["why"])
        finally:
            subprocess.run(["tmux", "detach-client", "-s", "toy-store"], capture_output=True)
            os.close(fd)
            os.waitpid(pid, 0)

    def test_a_down_during_a_context_restart_is_no_failed_start(self):
        # the fifteenth review: factory-up told the two apart only for a start with a job
        import threading
        import fleetfresh
        import floor
        with open(os.path.join(self.sb, ".tmux.conf"), "w") as h:
            h.write('set -g default-command "sleep 6; exec bash --noprofile --norc"\n')
        said = []
        start = threading.Thread(target=lambda: said.append(fleetfresh.restart(self.config(), "store")))
        start.start()
        self.wait_for(lambda: "toy-store" in subprocess.run(["tmux", "ls"], capture_output=True, text=True).stdout)
        time.sleep(0.5)
        self.run_up("down", "store")
        start.join(30)
        self.assertIn("factory down", said[0])
        self.assertFalse((floor.own(self.config()).get("start_refused") or {}).get("store"))

    def test_a_restart_that_closed_anothers_start_starts_it_itself(self):
        # the sixteenth review: it closes the session, finds that start's lock held, and left the agent down, unsaid
        import fcntl
        import threading
        import fleetfresh
        import floor
        folder = os.path.join(self.config().at_root(self.config().layout["tools_dir"]), "launch")
        os.makedirs(folder)
        held = open(os.path.join(folder, "store.lock"), "w")
        self.addCleanup(held.close)
        fcntl.flock(held, fcntl.LOCK_EX)
        over = threading.Timer(3, lambda: fcntl.flock(held, fcntl.LOCK_UN))      # as claude_seen's last wait would
        over.start()
        self.addCleanup(over.join)
        self.assertIsNone(fleetfresh.restart(self.config(), "store"))
        self.assertEqual(self.state(), "up")
        self.assertFalse((floor.own(self.config()).get("start_refused") or {}).get("store"))

    def test_ps_is_asked_as_posix_has_it(self):
        # the fifteenth review: what follows a column's `=` is its heading to the argument's end: one `-o`, one column (macOS)
        import agentup
        path = os.path.join(self.sb, "fakebin", "ps")
        with open(path, "w") as h:
            h.write("""#!/usr/bin/env python3
import sys
row = {"pid": "7", "ppid": "1", "stat": "S+", "args": "claude -n toy-store"}
asked = [sys.argv[i + 1].split("=", 1)[0] for i, a in enumerate(sys.argv) if a == "-o"]
print(" ".join(row[k] for k in asked))
""")
        os.chmod(path, 0o755)
        self.assertEqual(agentup._from_ps(path), {7: (1, ["claude", "-n"], False)})
        real = shutil.which("ps", path="/bin:/usr/bin")
        if real:
            got = agentup._from_ps(real)
            self.assertEqual(got[os.getpid()][0], os.getppid())

    def test_health_gives_the_agents_own_reason(self):
        # the thirteenth review: the first line of all, which may be about the stop before it, or about conda
        import floor
        floor.start_result(self.config(), "store", 1, "", "!! one or more agents were killed rather than exiting cleanly\n"
                           "!! store: claude did not start in its session toy-store\n")
        self.assertIn("did not start in its session", floor.own(self.config())["start_refused"]["store"]["why"])
        # the fourteenth: an environment's fault is said under its own name, and the agent's line adds nothing
        floor.start_result(self.config(), "store", 1, "", "!! one or more agents were killed rather than exiting cleanly\n"
                           "!! toy_store: exists but is INCOMPLETE\n!! store: not started\n")
        self.assertIn("INCOMPLETE", floor.own(self.config())["start_refused"]["store"]["why"])

    def test_processes_not_read_once_are_read_again(self):
        # the fourteenth review: tmux answered, `ps` did not: no state read as a session that can never be read
        import contextlib
        import io
        from unittest import mock
        import agentup
        with mock.patch.object(agentup, "panes", lambda *a: {"toy-store": [1]}), \
                mock.patch.object(agentup, "_from_proc", lambda proc: {}), \
                mock.patch.object(agentup, "_from_ps", lambda ps: {}), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(agentup.main([]), 1)
        with mock.patch.object(agentup, "panes", lambda *a: {}):
            self.assertEqual(agentup.main([]), 0)

    def test_a_prompt_too_long_for_any_argument_is_a_failed_start(self):
        # the twelfth review: Linux's own bound on one argument: the error ended the watcher's pass, at every turn
        import floor
        self.assertEqual(floor.session_start(self.config(), "store", "it's " * 40000), floor.START_FAILED)
        self.assertIn("too long", floor.own(self.config())["start_refused"]["store"]["why"])

    def test_a_filesystem_with_no_locks_does_not_stop_a_start(self):
        # the eighth review: any other error of the lock read as another start going on
        import errno
        import fcntl
        from unittest import mock
        import agentup
        with mock.patch.object(fcntl, "flock", side_effect=OSError(errno.ENOLCK, "No locks available")):
            self.assertTrue(agentup.lock(0, 0))
        with mock.patch.object(fcntl, "flock", side_effect=BlockingIOError()):
            self.assertFalse(agentup.lock(0, 0))

    def test_a_failed_start_stands_through_a_look_that_fails(self):
        # the ninth review: what cannot be read counts as up, which is no sight of claude
        import agentup
        import fleetfresh
        import floor
        import theloop
        config = self.config()
        self.shell_session()
        floor.start_result(config, "store", 1, "", "store: claude did not start")
        for name in ("states", "KEPT"):
            self.addCleanup(setattr, agentup, name, getattr(agentup, name))
        agentup.KEPT, agentup.states = 0, lambda **how: {}
        theloop.loop_pass(config)
        self.assertTrue(floor.start_failed(config, "store", time.time()))
        with open(os.path.join(self.sb, "fakebin", "claude"), "w") as h:
            h.write("#!/nowhere/no-such-program\n")
        self.assertIsNotNone(fleetfresh.restart(config, "store"))

    def test_a_halt_that_comes_during_the_start_is_no_failed_start(self):
        # the ninth review: factory-up's own look at the halt exits 1, as a start that failed does
        import floor
        import halt
        said = [None, "the factory is halted"]
        self.addCleanup(setattr, halt, "door", halt.door)
        halt.door = lambda config: said.pop(0) if len(said) > 1 else said[0]
        with open(os.path.join(self.sb, "fakebin", "claude"), "w") as h:
            h.write("#!/nowhere/no-such-program\n")
        why = floor.session_start(self.config(), "store", "the job")
        self.assertIn("halted", why)
        self.assertFalse((floor.own(self.config()).get("start_refused") or {}).get("store"))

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
            self.assertLess(time.monotonic() - began, 30)
            import floor                          # the sixteenth review: down, so on Health
            self.assertIn("another start", floor.own(self.config())["start_refused"]["store"]["why"])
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

    def test_a_launch_cut_short_by_hand_is_not_waited_out(self):
        # the nineteenth review: Ctrl-C drops the typed line's rest, the mark of its end with it: two minutes of waiting
        rc = os.path.join(self.sb, "envs-hang")
        with open(os.path.join(self.sb, "fakebin", "claude"), "w") as h:
            h.write("#!/bin/sh\ntouch %s\nexec sleep 300\n" % rc)          # stands for an environment that hangs
        self.write_toml("start_seen_seconds = 60\n")
        up = subprocess.Popen(["bash", FACTORY_UP, "up", "store"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.assertTrue(self.wait_for(lambda: os.path.exists(rc), 20))
        time.sleep(0.5)
        subprocess.run(["tmux", "send-keys", "-t", "toy-store:", "C-c"])
        began = time.monotonic()
        said = up.communicate(timeout=90)[0]
        self.assertLess(time.monotonic() - began, 20)
        self.assertIn("claude did not start in its session", said)
        self.assertIn("toy-store", subprocess.run(["tmux", "ls"], capture_output=True, text=True).stdout)

    def test_a_claude_stopped_during_its_start_has_its_job(self):
        # the twentieth review: Ctrl-Z runs the rest of the typed line, so the launch read as over, and the job as not given
        up = subprocess.Popen(["bash", FACTORY_UP, "up", "store"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, env=dict(os.environ, CLAUDE_ARGS="'the job'"))
        self.assertTrue(self.wait_for(lambda: self.lines("claude.log"), 20))
        subprocess.run(["tmux", "send-keys", "-t", "toy-store:", "C-z"])
        said = up.communicate(timeout=60)[0]
        self.assertEqual(up.returncode, 0, said)

    def test_a_file_named_claude_in_a_pager_is_not_claude(self):
        # the nineteenth review: the owner looking at it to see why it ended: up again, and typed to
        import agentup
        path = os.path.join(self.sb, "x", "claude")
        os.makedirs(os.path.dirname(path))
        with open(path, "w") as h:
            h.write("x\n" * 500)
        self.shell_session()
        subprocess.run(["tmux", "send-keys", "-t", "toy-store:", "tail -f %s" % path, "Enter"])
        self.assertTrue(self.wait_for(lambda: agentup.states().get("toy-store") == "other"))
        for argv, is_it in ((["vim", "claude"], False), (["less", "/x/@anthropic-ai/claude-code/cli.js"], False),
                            (["node", "/x/@anthropic-ai/claude-code/cli.js"], True), (["/usr/bin/python3.11", "/x/claude"], True),
                            (["/x/claude", "-n"], True)):
            self.assertEqual(agentup._claude(0, argv, "/proc"), is_it, argv)

    def test_a_start_out_of_time_leaves_a_session_somebody_is_attached_to(self):
        # the seventeenth review: Ctrl-C at a launch that hung, an editor opened there, and the time's end closed it
        import pty
        with open(os.path.join(self.sb, "fakebin", "claude"), "w") as h:
            h.write("#!/bin/sh\necho x >> %s/ran\nsleep 300\n" % self.sb)
        with open(os.path.join(self.sb, ".tmux.conf"), "w") as h:
            h.write('set -g default-command "sleep 5; exec bash --noprofile --norc"\n')
        self.write_toml("start_seen_seconds = 3\n")
        up = subprocess.Popen(["bash", FACTORY_UP, "up", "store"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.wait_for(lambda: "toy-store" in subprocess.run(["tmux", "ls"], capture_output=True, text=True).stdout)
        pid, fd = pty.fork()
        if pid == 0:
            os.environ["TERM"] = "xterm"
            os.execvp("tmux", ["tmux", "attach", "-t", "toy-store"])
        try:
            said = up.communicate(timeout=60)[0]
            self.assertEqual(up.returncode, 1)
            self.assertIn("somebody is attached", said)
            self.assertIn("toy-store", subprocess.run(["tmux", "ls"], capture_output=True, text=True).stdout)
            time.sleep(4)                         # its shell comes up now, and the launch typed at it runs
            self.assertFalse(os.path.exists(os.path.join(self.sb, "ran")), "claude never comes up later")
        finally:
            subprocess.run(["tmux", "detach-client", "-s", "toy-store"], capture_output=True)
            os.close(fd)
            os.waitpid(pid, 0)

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
        r = self.add_order("--covers", "t2-r1")
        first = r.stdout.split()[0]
        self.board.settle(self.vault, NOW)
        self.assertEqual(self.run_board("pick", first, where="readers").returncode, 0)
        self.run_board("stuck", first, "--where", "the parser", "--why", "nothing to name", where="readers")
        self.turn(NOW - 2 * MIN)
        self.assertEqual(self.run_board("idle", "readers", where="readers").returncode, 0)
        self.turn(NOW - MIN)
        self.up.discard("readers")
        self.turn(NOW)
        r = self.add_order()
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


    def test_a_room_whose_start_failed_is_absent_so_it_keeps_no_place(self):
        import floor
        import theloop
        self.test_an_order_whose_start_failed_is_offered_again()
        self.write_config(Wd.CONFIG + "\n[places]\nmost = 24\n")        # a place is kept for a room only where they are counted
        r = self.add_order()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.board.settle(self.vault, NOW)
        self.launched.clear()
        self.turn(NOW + 5 * MIN)
        self.assertNotIn("readers", theloop.read_state(self.config()).get("aside") or [])
        r = self.add_order()
        self.board.settle(self.vault, NOW)
        floor.start_result(self.config(), "readers", 1, "", "readers: claude did not start", NOW + 5 * MIN)
        self.launched.clear()
        self.turn(NOW + 6 * MIN)
        self.assertEqual(self.launched, [])
        self.assertIn("readers", theloop.read_state(self.config()).get("aside") or [])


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
        # the seventh review: a start that never ends is not covered for
        fw.beat(config, 5.0, 60)
        with fw.beating(config, 0.05, most=0.0):
            time.sleep(0.3)
        with open(path) as h:
            self.assertEqual(J.load(h)["t"], 5.0)

    def two_down_with_orders(self):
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
            self.assertEqual(self.add_order(stem=stem).returncode, 0)
        self.board.settle(self.vault, NOW)
        self.launched.clear()

    def test_what_a_pass_did_is_kept_before_each_start(self):
        # the twelfth review: a watcher ended while it waited for claude forgot its pass: a /clear and a tell made twice
        import floor
        import theloop
        seen = []

        def start(config, stem, prompt, model=None):
            state = theloop.read_state(config)
            seen.append((state.get("log_seen") == self.board.log_since(self.vault, None)[1],
                         [s for s in ("builders", "readers") if (state.get("told") or {}).get(s)]))
        self.two_down_with_orders()
        floor.session_start = start
        self.turn(NOW)
        self.assertEqual(seen, [(True, []), (True, ["builders"])])

    def test_the_passes_after_a_long_start_have_their_own_time(self):
        # the nineteenth review: a poke stamped before the wait, so a call made during it read as its answer
        fw, seen = self.fleetwatch, []
        for name in fw.PASSES:
            self.addCleanup(setattr, fw, name + "_pass", getattr(fw, name + "_pass"))
            setattr(fw, name + "_pass", lambda config, now, name=name: seen.append(now) or [])
        first = fw.PASSES[0]

        def waits(config, now):
            seen.append(now)
            real, at = time.monotonic, [0.0]
            fw.time.monotonic = lambda: real() + at[0]
            try:
                with fw.beating(config):
                    at[0] = 90.0
            finally:
                fw.time.monotonic = real
            return []
        setattr(fw, first + "_pass", waits)
        self.turn(NOW)
        self.assertEqual(seen[0], NOW)
        self.assertTrue(all(89 <= t - NOW <= 95 for t in seen[1:]), seen)

    def test_the_turn_after_a_long_context_restart_has_its_own_time(self):
        # the twentieth review: the wait of the fresh pass, before the turn, was not counted in
        import fleetfresh
        fw, at, turns = self.fleetwatch, [0.0], []
        real = time.time
        for where, name in ((fw, "turn"), (fw, "check_pass"), (fleetfresh, "pass_once"), (time, "time"), (time, "sleep")):
            self.addCleanup(setattr, where, name, getattr(where, name))
        time.time = lambda: real() + at[0]
        for name, got in (("config", self.config()), ("fresh_config", (self.config(), None))):
            self.addCleanup(setattr, fw.lib(), name, getattr(fw.lib(), name))
            setattr(fw.lib(), name, lambda got=got: got)
        fw.check_pass = lambda config, now: ([], False)

        def fresh(config, now, **how):
            at[0] += 90
            return [("vault", "restarted")]
        fleetfresh.pass_once = fresh
        fw.turn = lambda config, now: turns.append(now - real()) or []

        def over(seconds):
            raise KeyboardInterrupt
        fw.main(["--once"])
        time.sleep = over
        try:
            fw.main([])
        except KeyboardInterrupt:
            pass
        self.assertEqual(len(turns), 2)
        self.assertGreater(turns[0], 80)
        self.assertGreater(turns[1], 170)

    def test_nothing_is_typed_on_what_was_read_before_a_long_start(self):
        # the thirteenth review: a minute's wait for one, then a line into the turn another had begun meanwhile
        import floor
        import theloop
        self.two_down_with_orders()
        self.up.add("readers")

        def start(config, stem, prompt, model=None):
            self.launched.append(stem)
            theloop.time.monotonic = lambda real=real: real() + 60
        real = time.monotonic
        self.addCleanup(setattr, theloop.time, "monotonic", real)
        floor.session_start = start
        sent = []
        self.addCleanup(setattr, theloop, "tmux_send", theloop.tmux_send)
        theloop.tmux_send = lambda config, stem, keys, **how: sent.append((stem, bool(self.launched))) or ("submitted", "")
        self.turn(NOW)
        self.assertEqual(self.launched, ["builders"])
        self.assertTrue(sent, "readers told")
        self.assertEqual([s for s in sent if s[1]], [], "each told before the start")

    def test_one_failed_start_a_pass(self):
        self.two_down_with_orders()
        self.turn(NOW)
        self.assertEqual(len(self.launched), 1)
        self.says = None
        self.turn(NOW + MIN)
        self.assertEqual(sorted(self.launched[1:]), ["builders", "readers"])


class TheAlarm(Wd.Watched):
    def reads(self, bare):
        """What agentup reads: claude in each session tmux lists, but those in bare."""
        import agentup
        import fleetagent
        for name in ("states", "KEPT"):
            self.addCleanup(setattr, agentup, name, getattr(agentup, name))
        agentup.KEPT = 0
        agentup.states = lambda **how: {s: "idle" if s in bare else "claude" for s in fleetagent.tmux_sessions()}

    def test_sessions_left_with_no_claude_raise_it_once_they_have_stood(self):
        # the review: claude ended in every session, each read as down, and nobody was told
        import fleetagent
        bare = {self.config().session(s) for s in ("builders", "readers")}
        self.reads(bare)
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
        # the eighth review: one tmux call that fails is no end of it
        listed = fleetagent.tmux_sessions
        self.addCleanup(setattr, fleetagent, "tmux_sessions", listed)
        fleetagent.tmux_sessions = lambda: set()
        self.turn(NOW + 22.5 * MIN)
        fleetagent.tmux_sessions = listed
        self.assertEqual(alarms("alarm_clear") + alarms("bare_over"), [])
        import agentup                            # the ninth review: nor one whose panes could not be read
        read, agentup.states = agentup.states, lambda **how: {}
        self.turn(NOW + 22.7 * MIN)
        agentup.states = read
        self.assertEqual(alarms("alarm_clear") + alarms("bare_over"), [])
        bare.clear()
        self.turn(NOW + 23 * MIN)
        self.assertEqual(len(alarms("alarm_clear")), 1)


    def test_one_alone_is_named_on_health(self):
        # the eighth review: one room whose claude ended between orders: too few for the alarm, and nothing said so
        import fleetagent
        import floor
        bare = {self.config().session("readers")}
        self.reads(bare)

        def named():
            floor.clear_findings(self.config())
            return [f["what"] for f in floor.findings(self.config()) if "no claude runs" in f["what"]]
        self.turn(NOW)
        self.assertEqual(named(), [], "a start may be going on")
        self.turn(NOW + 11 * MIN)
        self.assertEqual(len(named()), 1)
        self.assertIn("factory up readers", named()[0])
        self.assertIn("no claude", floor.RED_FINDINGS)
        import agentup
        read, agentup.states = agentup.states, lambda **how: {}
        self.assertEqual(len(named()), 1, "a look that fails is no sight of claude")
        agentup.states = read
        bare.clear()
        self.assertEqual(named(), [])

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
    def holds(self, state):
        """What the planner's session is read to hold, once it is not up."""
        import floor
        self.addCleanup(setattr, floor, "session_holds", getattr(floor, "session_holds", None))
        floor.session_holds = lambda config, stem: state

    def test_a_look_that_fails_stops_no_planner_at_work(self):
        # the eleventh review: `/exit` typed into a planner whose session one tmux call had not found
        import floor
        stopped = []
        self.spec_commit("page", NOW)
        self.turn(NOW + 6 * MIN)
        floor.session_stop = lambda config, stem: stopped.append(stem)
        self.up.discard("planner")
        self.holds("claude")
        self.turn(NOW + 10 * MIN)
        self.assertEqual(stopped, [])
        self.assertIsNotNone(floor.own(self.config())["planner"].get("job"), "still at it")
        self.holds(None)
        self.turn(NOW + 11 * MIN)
        self.assertEqual(stopped, [], "one that cannot be read is left alone")

    def test_a_start_cut_short_with_its_session_up_keeps_its_job(self):
        # the eleventh review: Ctrl-C in the watcher's pane during the wait: claude came up with a job nobody knew
        import fleetagent
        import floor
        self.spec_commit("page", NOW)
        real = fleetagent.tmux_sessions
        self.addCleanup(setattr, fleetagent, "tmux_sessions", real)

        def start(config, stem, prompt, model=None):
            if there:
                fleetagent.tmux_sessions = lambda: real() | {config.session(stem)}
            raise KeyboardInterrupt
        floor.session_start = start
        for there, kept in ((False, False), (True, True)):
            with self.assertRaises(KeyboardInterrupt):
                floor.planner_pass(self.config(), NOW + 6 * MIN)
            self.assertEqual("job" in floor.own(self.config())["planner"], kept)

    def failing(self, says):
        """session_start as it is with every start failing while says[0], each failure put on record as it does; the
        letters written."""
        import floor
        import theloop
        letters = []
        self.addCleanup(setattr, theloop, "owner_letter", theloop.owner_letter)
        theloop.owner_letter = lambda config, slug, *a: letters.append(slug) or True

        def start(config, stem, prompt, model=None):
            self.launched.append((stem, prompt, model))
            floor.start_result(config, stem, 1 if says[0] else 0, "", "!! planner: claude did not start", self.at)
            return floor.START_FAILED if says[0] else None
        floor.session_start = start
        return letters

    def turns(self, *minutes):
        for m in minutes:
            self.at = NOW + m * MIN
            self.turn(self.at)

    def test_a_planner_that_never_starts_is_tried_less_often_with_one_letter(self):
        # the second review: tried for ever with nobody told. The seventeenth: an expired login held each job for a day
        import floor
        says = [True]
        letters = self.failing(says)
        for k in range(6):
            self.spec_commit("page%d" % k, NOW)
        self.turns(*[6 + 15 * k for k in range(12)])
        tries = self.config().floor["planner_restarts"]
        self.assertEqual(len(self.planner_starts()), tries + 2, "four in 45 minutes, then one each grounding_hours")
        self.assertEqual(letters.count("planner-down"), 1, "one letter, whatever the jobs")
        st = floor.own(self.config())["planner"]
        self.assertTrue(st.get("start_lettered"))
        self.assertFalse(st.get("held") or st.get("downs"), "no job is held for what is no fault of its own")
        self.assertIn("planner", floor.own(self.config())["start_refused"], "named on Health")
        floor.starts_seen(self.config(), lambda stem: True)       # the login mended, and a start by hand seen
        says[0] = False
        self.turns(6 + 15 * 12)
        self.assertEqual(len(self.planner_starts()), tries + 3, "at once")
        self.assertIsNotNone(floor.own(self.config())["planner"].get("job"))

    def test_its_letter_is_written_once_it_can_be(self):
        # the nineteenth review: the monitor silent on the one pass that wrote it: no letter ever
        import theloop
        self.failing([True])
        tries, asked = self.config().floor["planner_restarts"], []
        theloop.owner_letter = lambda config, slug, *a: slug == "planner-down" and (asked.append(self.at) or len(asked) > 1)
        self.spec_commit("page", NOW)
        self.turns(*[6 + 15 * k for k in range(tries + 1)])
        self.assertEqual(len(asked), 1)
        self.turns(6 + 15 * tries + 121, 6 + 15 * tries + 242, 6 + 15 * tries + 363)
        self.assertEqual(len(asked), 2, "written at the second, and not again")

    def test_a_job_that_cannot_start_does_not_keep_the_others_back(self):
        # its prompt past any argument's length, say: the tries spent, the next job on the list has its turn
        import floor
        self.failing([True])
        jobs = []
        real = floor.planner_jobs
        self.addCleanup(setattr, floor, "planner_jobs", real)
        two = [{"id": "spec@a", "kind": "spec", "commits": ["a"], "names": []},
               {"id": "spec@b", "kind": "spec", "commits": ["b"], "names": []}]
        floor.planner_jobs = lambda config, now=None, st=None: list(two)
        old = self.board.job_log
        self.addCleanup(setattr, self.board, "job_log", old)
        self.board.job_log = lambda vault, what, job, *a, **k: jobs.append(job) if what == "start" else None
        self.turns(6, 21, 36, 51, 51 + 121)
        self.assertEqual(jobs, ["spec@a"] * 4 + ["spec@b"])

    def test_a_session_somebody_works_in_holds_no_job(self):
        import floor
        floor.session_start = lambda config, stem, prompt, model=None: self.launched.append((stem, prompt, model)) or \
            getattr(floor, "OCCUPIED", floor.START_FAILED)
        self.spec_commit("page", NOW)
        for k in range(6):
            self.turn(NOW + (6 + 15 * k) * MIN)
        st = floor.own(self.config())["planner"]
        self.assertEqual(len(self.planner_starts()), 6)
        self.assertFalse(st.get("held") or st.get("downs"))

    def test_a_program_of_the_owners_in_its_session_is_left_alone(self):
        # the sixth review: claude gone, the owner's editor open in the shell left: /exit was typed into it, and it killed
        import floor
        stopped = []
        self.spec_commit("page", NOW)
        self.turn(NOW + 6 * MIN)
        floor.session_stop = lambda config, stem: stopped.append(stem)
        self.holds("other")
        self.up.discard("planner")
        self.turn(NOW + 10 * MIN)
        self.assertEqual(stopped, [])
        self.assertIsNone(floor.own(self.config())["planner"].get("job"))

    def test_a_record_that_takes_no_line_is_no_session_gone_down(self):
        # the tenth review: git held elsewhere as the `start` line was written: the job stayed on record, never started
        import floor
        self.spec_commit("page", NOW)
        old = self.board.job_log
        self.addCleanup(setattr, self.board, "job_log", old)

        def refuses(*a, **k):
            raise OSError("index.lock")
        self.board.job_log = refuses
        for k in (6, 10):
            try:
                self.turn(NOW + k * MIN)
            except OSError:
                pass
            self.assertIsNone(floor.own(self.config())["planner"].get("job"))
        self.board.job_log = old
        self.turn(NOW + 11 * MIN)
        self.assertEqual(len(self.planner_starts()), 1)
        self.assertFalse(floor.own(self.config())["planner"].get("downs"))

    def test_a_rehearsal_counts_no_start_that_did_not_come_off(self):
        import rehearsal
        import floor
        self.addCleanup(setattr, floor, "session_start", floor.session_start)
        says = [floor.OCCUPIED]
        floor.session_start = lambda config, stem, prompt, model=None: says[0]
        self.spec_commit("page", NOW)
        self.turn(NOW + 6 * MIN)

        def row():
            return rehearsal.row_planner(self.config(), None, self.board.log_since(self.vault, {})[0], None)
        self.assertEqual(row(), "not seen")
        says[0] = None
        self.turn(NOW + 22 * MIN)
        self.assertIn("seen", row())
        self.assertNotIn("fail", row())
        self.assertNotIn("not", row())

    def test_a_start_that_failed_is_no_part_of_the_jobs_row(self):
        # the eighteenth review: the dashboard's row for the job took its start, end and outcome from a failed try
        import order_costs
        log = lambda what, t, how=None: self.board.job_log(self.vault, what, "spec@a", "planner", NOW + t, how=how)  # noqa: E731

        def row():
            got = order_costs.OrderCosts(self.vault, types={"planner": "planner"}).info().get("spec@a")
            return got and (got["picked"], got["ended"], got["how"])
        log("start", 1), log("stop", 1, "not started")
        self.assertIsNone(row(), "no session of it yet")
        log("start", 10), log("stop", 20, "down")
        log("start", 30), log("stop", 30, "not started")
        self.assertEqual(row(), (NOW + 10, NOW + 20, "down"))
        log("start", 40)
        self.assertEqual(row(), (NOW + 10, None, None))

    def test_the_job_is_on_record_while_its_session_starts(self):
        # the sixth review: a watcher ended during the wait for claude left a planner at work with no job of the kit's
        import floor
        at_start, job_lines = [], []

        def start(config, stem, prompt, model=None):
            st = floor.own(config).get("planner") or {}
            at_start.append(((st.get("job") or {}).get("kind"), st.get("started_at"), isinstance(st.get("log_at_start"), dict)))
            # the ninth review: and in the board's log, by which its first tokens are booked to it
            new = self.board.log_since(self.vault, st.get("log_at_start") or {})[0]
            job_lines.append([e["what"] for e in new if e.get("kind") == "job"])
        floor.session_start = start
        self.spec_commit("page", NOW)
        self.turn(NOW + 6 * MIN)
        self.assertEqual(at_start, [("spec", NOW + 6 * MIN, True)])
        self.assertEqual(job_lines, [["start"]])

    def test_a_job_that_went_down_leaves_its_shell_to_the_next_start(self):
        # the review: claude stopped or a job left in its shell: every later start was refused. The thirteenth: a bare
        # shell is the next start's to close, which looks whether somebody is attached
        import floor
        stopped = []
        self.spec_commit("page", NOW)
        self.turn(NOW + 6 * MIN)
        floor.session_stop = lambda config, stem: stopped.append(stem)
        self.up.discard("planner")
        self.holds("idle")
        self.turn(NOW + 10 * MIN)
        self.assertEqual(stopped, [])
        self.assertIsNone(floor.own(self.config())["planner"].get("job"))

    def test_a_job_whose_start_failed_is_not_recorded_as_started(self):
        import floor
        says = [floor.START_FAILED]
        floor.session_start = lambda config, stem, prompt, model=None: self.launched.append((stem, prompt, model)) or says[0]
        self.spec_commit("page", NOW)
        self.turn(NOW + 6 * MIN)
        self.assertIsNone((floor.own(self.config()).get("planner") or {}).get("job"))
        lines = [e["what"] for e in self.board.log_since(self.vault, {})[0] if e.get("kind") == "job"]
        self.assertEqual(lines, ["start", "stop"], "its start is closed, so nothing later is booked to the job")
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
