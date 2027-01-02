"""tools/factory-monitor.sh: one command starts the collector in a detached tmux session and prints the login line.
The collector is always a stub (FACTORY_COLLECTOR_PY) and tmux is always a private server (`tmux -L <unique name>` through
FACTORY_MONITOR_TMUX_SOCKET, with TMUX_TMPDIR in a temp dir). The real collector and the live monitor session are
never touched. The token is a fake, random per test."""
import glob
import os
import pty
import secrets
import select
import shutil
import subprocess
import tempfile
import time
import unittest

from _collector_support import REPO
import _samples

SCRIPT = os.path.join(REPO, "tools", "factory-monitor.sh")
SESSION = _samples.TOY_NAME.lower() + "-monitor"   # monitor.tmux_session's default: <slug>-monitor
HAVE_TMUX = shutil.which("tmux") is not None

STUB_TEMPLATE = """import os, sys, time
with open({count!r}, 'a') as f:
    f.write('x')
print('STUB-STARTED', flush=True)
{body}
"""


def run_on_tty(argv, env, cwd, timeout=40):
    """Run with stdout and stderr on a pty (the script needs a terminal). -> (returncode, output text)."""
    master, slave = pty.openpty()
    try:
        p = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=slave, stderr=slave, env=env, cwd=cwd)
        os.close(slave)
        slave = None
        buf = b""
        deadline = time.time() + timeout
        while time.time() < deadline:
            if select.select([master], [], [], 0.2)[0]:
                try:
                    chunk = os.read(master, 4096)
                except OSError:
                    break
                if not chunk:
                    break
                buf += chunk
            elif p.poll() is not None:
                break
        p.wait(timeout=10)
    finally:
        if slave is not None:
            os.close(slave)
        os.close(master)
    return p.returncode, buf.decode("utf-8", "replace").replace("\r\n", "\n")


@unittest.skipUnless(HAVE_TMUX, "tmux is not installed")
class FactoryMonitor(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="eml-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        # v20.2 (K9): short, so the socket path fits under the longest TMPDIR run_tests.py allows (TESTS_ADD there);
        # TMUX_TMPDIR is this test's own folder, so the name needs no pid
        self.sock = "fm-%s" % secrets.token_hex(3)
        self.addCleanup(self.kill_server)
        self.token = "FAKE" + secrets.token_urlsafe(24)
        self.count = os.path.join(self.tmp, "starts")
        self.work = os.path.join(self.tmp, "cwd")      # the client's cwd: where a `tmux -v` log would land
        os.mkdir(self.work)
        toml = os.path.join(self.tmp, "factory.toml")
        with open(toml, "w") as f:
            f.write(_samples.toy_factory_toml(self.tmp))
        self.env = dict(os.environ, FACTORY_MONITOR_TMUX_SOCKET=self.sock, TMUX_TMPDIR=self.tmp,
                        FACTORY_MONITOR_WAIT_SECONDS="6", FACTORY_TOML=toml)
        self.env.pop("TMUX", None)

    def kill_server(self):
        subprocess.run(["tmux", "-L", self.sock, "kill-server"], env=self.env, cwd=self.tmp,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def stub(self, body, login=True):
        path = os.path.join(self.tmp, "stub.py")
        # the stub's source holds the token reversed, so a scan for the token finds only what the run wrote
        pre = ("print('open http://localhost:1/login#' + %r[::-1], flush=True)\n" % self.token[::-1]) if login else ""
        with open(path, "w") as f:
            f.write(STUB_TEMPLATE.format(count=self.count, body=pre + body))
        self.env["FACTORY_COLLECTOR_PY"] = path

    def starts(self):
        try:
            with open(self.count) as f:
                return len(f.read())
        except FileNotFoundError:
            return 0

    def run_script(self, *args):
        return run_on_tty([SCRIPT] + list(args), self.env, self.work)

    def tmux(self, *args):
        return subprocess.run(["tmux", "-L", self.sock] + list(args), env=self.env, cwd=self.tmp,
                              capture_output=True, text=True, timeout=20)

    def login_lines(self, out):
        return [l for l in out.split("\n") if l.startswith("open http://")]

    def test_runs_through_a_symlink(self):
        self.stub("time.sleep(60)")
        link_dir = os.path.join(self.tmp, "bin")
        os.mkdir(link_dir)
        link = os.path.join(link_dir, "factory-monitor")
        os.symlink(SCRIPT, link)
        rc, out = run_on_tty([link], self.env, self.work)
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.login_lines(out), ["open http://localhost:1/login#" + self.token])
        self.assertEqual(self.starts(), 1)

    def test_first_start_prints_url(self):
        self.stub("time.sleep(60)")
        rc, out = self.run_script()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.login_lines(out), ["open http://localhost:1/login#" + self.token])
        self.assertEqual(self.starts(), 1)
        self.assertEqual(self.tmux("has-session", "-t", "=" + SESSION).returncode, 0)

    def test_second_run_is_already_running_with_same_url_and_one_process(self):
        self.stub("time.sleep(60)")
        rc1, out1 = self.run_script()
        rc2, out2 = self.run_script()
        self.assertEqual((rc1, rc2), (0, 0), out1 + out2)
        self.assertIn("already running", out2)
        self.assertNotIn("already running", out1)
        self.assertEqual(self.login_lines(out2), self.login_lines(out1))
        self.assertEqual(len(self.login_lines(out2)), 1)
        self.assertEqual(self.starts(), 1)
        panes = self.tmux("list-panes", "-a", "-F", "#{pane_pid}").stdout.split()
        self.assertEqual(len(panes), 1)
        # the tmux server's own argv also names the stub (-e FACTORY_COLLECTOR_PY=...), so anchor on the interpreter
        stubs = subprocess.run(["pgrep", "-fc", "^python3 " + os.path.join(self.tmp, "stub.py")],
                               capture_output=True, text=True)
        self.assertEqual(stubs.stdout.strip(), "1")

    def test_stub_exiting_at_once_fails_without_token(self):
        self.stub("sys.exit(3)")
        rc, out = self.run_script()
        self.assertNotEqual(rc, 0, out)
        self.assertNotIn(self.token, out)
        self.assertNotIn("login#", out)
        self.assertIn("STUB-STARTED", out)       # the rest of the pane output is reported
        self.assertIn("status 3", out)
        self.assertNotIn("\n\n\n", out)          # no run of pane-padding blank lines
        self.assertEqual(self.tmux("has-session", "-t", "=" + SESSION).returncode, 1)   # session cleared
        self.assertEqual(self.starts(), 1)

    def test_no_login_line_in_time_fails(self):
        self.stub("time.sleep(60)", login=False)
        self.env["FACTORY_MONITOR_WAIT_SECONDS"] = "1"
        rc, out = self.run_script()
        self.assertNotEqual(rc, 0, out)
        self.assertIn("no login line", out)
        self.assertEqual(self.tmux("has-session", "-t", "=" + SESSION).returncode, 1)

    def test_a_collector_slow_to_print_its_login_line_is_waited_for_and_not_killed(self):
        """The first-day faults brief (K6): opening a large history is no failure. With the default wait, a collector
        alive and silent past the old 8 seconds is waited for, and the script says what it waits for."""
        self.stub("time.sleep(60)", login=False)
        path = self.env["FACTORY_COLLECTOR_PY"]
        with open(path) as f:
            body = f.read()
        with open(path, "w") as f:      # silent for 10 seconds (opening its history), then the login line
            f.write(body.replace("time.sleep(60)", "time.sleep(10)\nprint('open http://localhost:1/login#' + %r[::-1], "
                                                    "flush=True)\ntime.sleep(60)" % self.token[::-1]))
        self.env.pop("FACTORY_MONITOR_WAIT_SECONDS")
        rc, out = self.run_script()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.login_lines(out), ["open http://localhost:1/login#" + self.token])
        self.assertIn("waiting for the collector", out)
        self.assertEqual(self.starts(), 1)
        self.assertEqual(self.tmux("has-session", "-t", "=" + SESSION).returncode, 0)

    def test_dead_session_is_cleared_before_fresh_start(self):
        self.stub("time.sleep(60)")
        self.assertEqual(self.run_script()[0], 0)
        self.tmux("respawn-pane", "-k", "-t", "=" + SESSION + ":", "exit 7")     # collector dies, session stays
        deadline = time.time() + 5
        while time.time() < deadline and not self.tmux("list-panes", "-t", "=" + SESSION + ":", "-F",
                                                        "#{pane_dead}").stdout.startswith("1"):
            time.sleep(0.1)
        rc, out = self.run_script()
        self.assertEqual(rc, 0, out)
        self.assertNotIn("already running", out)
        self.assertEqual(len(self.login_lines(out)), 1)
        self.assertEqual(self.starts(), 2)

    def flaky_tmux(self, times):
        """A tmux that is told `server exited unexpectedly` for its first `times` new sessions: the server ends with its last
        session, and a start that meets it ending is refused."""
        tried, at = os.path.join(self.tmp, "tried"), os.path.join(self.tmp, "path")
        os.mkdir(at)
        with open(os.path.join(at, "tmux"), "w") as f:
            f.write('#!/bin/bash\nif [[ " $* " == *" new-session "* ]]; then printf x >> "%s"\n'
                    '  if [ "$(wc -c < "%s")" -le %d ]; then echo "server exited unexpectedly" >&2; exit 1; fi\nfi\nexec %s "$@"\n'
                    % (tried, tried, times, shutil.which("tmux")))
        os.chmod(os.path.join(at, "tmux"), 0o755)
        self.env["PATH"] = at + os.pathsep + self.env.get("PATH", os.defpath)
        return lambda: os.path.getsize(tried)

    def test_a_start_that_meets_the_server_ending_is_tried_again(self):
        self.stub("time.sleep(60)")
        tried = self.flaky_tmux(2)
        rc, out = self.run_script()
        self.assertEqual((rc, tried(), self.starts()), (0, 3, 1), out)

    def test_a_start_that_goes_on_failing_is_given_up(self):
        self.stub("time.sleep(60)")
        tried = self.flaky_tmux(9)
        rc, out = self.run_script()
        self.assertEqual((rc, tried(), self.starts()), (1, 3, 0), out)
        self.assertIn("could not start tmux session", out)

    def test_non_terminal_stdout_refused(self):
        self.stub("time.sleep(60)")
        for kind in ("pipe", "file"):
            out_path = os.path.join(self.tmp, "out.txt")
            if kind == "file":
                with open(out_path, "wb") as f:
                    r = subprocess.run([SCRIPT], stdout=f, stderr=subprocess.PIPE, env=self.env, cwd=self.work,
                                       timeout=20)
                with open(out_path, "rb") as f:
                    stdout = f.read()
            else:
                r = subprocess.run([SCRIPT], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=self.env,
                                   cwd=self.work, timeout=20)
                stdout = r.stdout
            self.assertNotEqual(r.returncode, 0)
            self.assertIn(b"not a terminal", r.stderr)
            self.assertEqual(stdout, b"")
        self.assertEqual(self.starts(), 0)
        self.assertNotEqual(self.tmux("has-session", "-t", "=" + SESSION).returncode, 0)

    def test_token_reaches_no_file_argv_environ_or_tmux_log(self):
        self.stub("time.sleep(60)")
        before = set(glob.glob("/tmp/tmux-*.log")) | set(glob.glob("/tmp/tmux-server-*.log"))
        rc, out = self.run_script()
        self.assertEqual(rc, 0, out)
        tok = self.token.encode()
        # no file under the temp dir (which holds the tmux socket dir, the client cwd and the stub) has the token
        for root, _dirs, files in os.walk(self.tmp):
            for fn in files:
                p = os.path.join(root, fn)
                if os.path.islink(p) or not os.path.isfile(p):
                    continue
                with open(p, "rb") as f:
                    self.assertNotIn(tok, f.read(), p)
        # no tmux -v log was created (tmux only logs with -v, as tmux-server-PID.log in the client's cwd)
        self.assertEqual(glob.glob(os.path.join(self.work, "tmux-*.log")) + glob.glob(os.path.join(self.tmp, "tmux-*.log")), [])
        after = set(glob.glob("/tmp/tmux-*.log")) | set(glob.glob("/tmp/tmux-server-*.log"))
        self.assertEqual(after - before, set())
        # no process has it in argv, and neither the tmux server nor the stub has it in its environment
        ps = subprocess.run(["ps", "-eo", "args"], capture_output=True).stdout
        self.assertNotIn(tok, ps)
        pids = self.tmux("display-message", "-p", "#{pid} #{pane_pid}").stdout.split()
        self.assertEqual(len(pids), 2)
        for pid in pids:
            with open("/proc/%s/environ" % pid, "rb") as f:
                self.assertNotIn(tok, f.read())
            with open("/proc/%s/cmdline" % pid, "rb") as f:
                self.assertNotIn(tok, f.read())

    def test_failure_output_has_no_token_even_when_login_line_printed(self):
        self.stub("print('more output', flush=True)\nsys.exit(1)")
        rc, out = self.run_script()
        self.assertNotEqual(rc, 0)
        self.assertNotIn(self.token, out)
        self.assertIn("more output", out)


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(HAVE_TMUX, "tmux is not installed")
class TheTailnetLine(FactoryMonitor):
    """v16.4: with monitor.public_host set, the one command the owner runs once is printed after the login line, with
    what his tailnet and his phone need; never run (the kit never runs tailscale). Unset, nothing is added."""

    def with_public_host(self):
        toml = self.env["FACTORY_TOML"]
        with open(toml, "a") as f:
            f.write('\n[monitor]\npublic_host = "monitor.example-tailnet.invalid"\nport = 8799\n')
        fakes = os.path.join(self.tmp, "fakes")
        os.mkdir(fakes)
        with open(os.path.join(fakes, "tailscale"), "w") as f:
            f.write("#!/bin/sh\necho ran >> %s\n" % os.path.join(self.tmp, "tailscale-ran"))
        os.chmod(os.path.join(fakes, "tailscale"), 0o755)
        self.env["PATH"] = fakes + os.pathsep + self.env.get("PATH", "/usr/bin:/bin")

    def test_the_serve_command_is_printed_after_the_login_line_and_never_run(self):
        self.with_public_host()
        self.stub("time.sleep(60)")
        rc, out = self.run_script()
        self.assertEqual(rc, 0, out)
        lines = [l for l in out.split("\n") if l.strip()]
        at = next(i for i, l in enumerate(lines) if l.startswith("open http://"))
        after = "\n".join(lines[at + 1:])
        self.assertIn("tailscale serve --bg --https=443 http://127.0.0.1:8799", after)
        self.assertIn("https://monitor.example-tailnet.invalid", after)
        for needle in ("HTTPS", "MagicDNS", "Tailscale app", "same tailnet"):
            self.assertIn(needle, after)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "tailscale-ran")), "printed, never run")

    def test_unset_one_line_points_to_health_devices(self):
        # v17.11 (K5): unset, one more line after the login line says where the phone route is explained
        self.stub("time.sleep(60)")
        rc, out = self.run_script()
        self.assertEqual(rc, 0, out)
        self.assertNotIn("tailscale", out)
        lines = [l for l in out.split("\n") if l.strip()]
        at = next(i for i, l in enumerate(lines) if l.startswith("open http://"))
        self.assertEqual(lines[at + 1], "On a phone: Health, Devices.")

    def test_v20_on_a_port_the_command_and_the_address_carry_it(self):
        # V20 addendum (package 20, K2): monitor.public_port 8766, when 443 on that name is used by something else
        self.with_public_host()
        with open(self.env["FACTORY_TOML"], "a") as f:
            f.write("public_port = 8766\n")
        self.stub("time.sleep(60)")
        rc, out = self.run_script()
        self.assertEqual(rc, 0, out)
        lines = [l for l in out.split("\n") if l.strip()]
        at = next(i for i, l in enumerate(lines) if l.startswith("open http://"))
        after = "\n".join(lines[at + 1:])
        self.assertIn("tailscale serve --bg --https=8766 http://127.0.0.1:8799", after)
        self.assertIn("https://monitor.example-tailnet.invalid:8766 ", after)
        self.assertNotIn("--https=443", after)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "tailscale-ran")), "printed, never run")

    def test_set_no_pointer_line(self):
        self.with_public_host()
        self.stub("time.sleep(60)")
        rc, out = self.run_script()
        self.assertEqual(rc, 0, out)
        self.assertNotIn("On a phone: Health, Devices.", out)


for _name in [n for n in dir(FactoryMonitor) if n.startswith("test_")]:
    setattr(TheTailnetLine, _name, None)        # FactoryMonitor's own tests run once, under FactoryMonitor
