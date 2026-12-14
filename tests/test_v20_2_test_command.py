"""v20.2 (K9): the test command. A piece is stopped for hanging, not for a slow machine: its limit follows its recorded
time, with a floor. The mod suite cannot hang: every listen and request in its tests has an error path and a time limit,
and a stub host's timers never keep a test file alive. A scratch folder too long for a Unix socket is refused at the
start, with the number. The fence suite's sandbox is where its controls expect, whatever TMPDIR is.

    python3 -m unittest discover -s tests -p test_v20_2_test_command.py
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
sys.path.insert(0, HERE)
import run_tests  # noqa: E402
from test_run_tests import Fixture, OK  # noqa: E402

MOD = os.path.join(REPO, "monitor", "mod")
NODE = shutil.which("node")


def recorded(root, times):
    os.makedirs(os.path.join(root, run_tests.STATE), exist_ok=True)
    with open(os.path.join(root, run_tests.STATE, "durations.json"), "w") as h:
        json.dump(times, h)


def folder_of_length(n, within=None):
    """-> a new folder whose path is exactly n bytes long (made inside `within`, or the scratch folder, or /tmp when the
    scratch folder is itself too long: a run at the longest TMPDIR runs these too)."""
    if within is None and len(os.fsencode(tempfile.gettempdir())) + 12 > n:
        within = "/tmp"
    base = tempfile.mkdtemp(prefix="L", dir=within)
    left = n - len(os.fsencode(base)) - 1
    if left < 1:
        shutil.rmtree(base)
        raise unittest.SkipTest("the scratch folder is already %d bytes long" % len(os.fsencode(base)))
    path = os.path.join(base, "p" * left)
    os.mkdir(path)
    return base, path


class InProcess(Fixture):
    """The runner's main, called here, so its limits can be made seconds long for a test."""

    def main(self, *args):
        out = io.StringIO()
        short = self.short_scratch()
        self.enterContext(mock.patch.object(tempfile, "tempdir", short))
        self.enterContext(mock.patch.dict(os.environ, {"TMPDIR": short}))
        code = run_tests.main(["--root", self.root, "--json", self.json, "--suite", "kit"] + list(args), out=out)
        return code, out.getvalue()


class ALimitFollowsTheRecordedTime(InProcess):
    def test_a_piece_recorded_short_that_never_ends_is_stopped_within_the_floor(self):
        self.write("tests/test_ok.py", OK)
        self.write("tests/test_hang.py", "import time, unittest\nclass H(unittest.TestCase):\n"
                                         "    def test_h(self):\n        time.sleep(600)\n")
        recorded(self.root, {"kit:tests/test_hang.py": 0.1, "kit:tests/test_ok.py": 0.1})
        started = time.monotonic()
        with mock.patch.multiple(run_tests, FLOOR=2.0, FACTOR=6.0, LIMIT=30.0):
            code, out = self.main()
        self.assertLess(time.monotonic() - started, 20, out)
        self.assertEqual(code, 1, out)
        status = {p["name"]: p["status"] for p in self.result()["pieces"]}
        self.assertEqual(status["kit:tests/test_hang.py"], "timeout")
        self.assertEqual(status["kit:tests/test_ok.py"], "ok")
        self.assertIn("passed its limit of 2s", out)

    def test_a_piece_recorded_long_that_takes_four_times_as_long_is_reported_slow_and_passes(self):
        self.write("tests/test_slow.py", "import time, unittest\nclass S(unittest.TestCase):\n"
                                         "    def test_s(self):\n        time.sleep(2.0)\n")
        recorded(self.root, {"kit:tests/test_slow.py": 0.5})
        with mock.patch.multiple(run_tests, FLOOR=1.0, FACTOR=6.0, LIMIT=1.0, SLOW_FACTOR=2.0, SLOW_MIN=0.0):
            code, out = self.main()
        self.assertEqual(code, 0, out)
        doc = self.result()
        self.assertTrue(doc["passed"])
        slow = {s["piece"]: s for s in doc["slow"]}
        self.assertIn("kit:tests/test_slow.py", slow)
        self.assertEqual(slow["kit:tests/test_slow.py"]["recorded"], 0.5)
        self.assertEqual(slow["kit:tests/test_slow.py"]["limit"], 3.0)
        self.assertIn("slow: kit:tests/test_slow.py", out)

    def test_a_piece_with_no_recorded_time_has_the_old_limit(self):
        self.write("tests/test_hang.py", "import time, unittest\nclass H(unittest.TestCase):\n"
                                         "    def test_h(self):\n        time.sleep(600)\n")
        recorded(self.root, {})
        started = time.monotonic()
        with mock.patch.multiple(run_tests, FLOOR=100.0, LIMIT=2.0):
            code, out = self.main()
        self.assertLess(time.monotonic() - started, 20, out)
        self.assertEqual({p["name"]: p["status"] for p in self.result()["pieces"]}["kit:tests/test_hang.py"],
                         "timeout")

    def test_timeout_still_names_every_piece_s_limit(self):
        self.write("tests/test_hang.py", "import time, unittest\nclass H(unittest.TestCase):\n"
                                         "    def test_h(self):\n        time.sleep(600)\n")
        recorded(self.root, {"kit:tests/test_hang.py": 100.0})
        started = time.monotonic()
        code, out = self.main("--timeout", "2")
        self.assertLess(time.monotonic() - started, 20, out)
        self.assertIn("passed its limit of 2s", out)

    def test_the_defaults_stop_a_six_second_piece_in_minutes_and_spare_a_slow_machine(self):
        self.assertEqual(run_tests.piece_limit(6.0), run_tests.FLOOR)
        self.assertLessEqual(run_tests.FLOOR, 600)
        self.assertGreater(run_tests.piece_limit(500.0), 2000)
        # one CI runner took over 1,200 s on a day class that takes about 565 s here: twice that ratio still passes
        self.assertGreaterEqual(run_tests.FACTOR, 2 * 1200 / 565)
        self.assertEqual(run_tests.piece_limit(None), run_tests.LIMIT)
        self.assertEqual(run_tests.piece_limit(None, serial=True), run_tests.SERIAL_LIMIT)
        self.assertEqual(run_tests.piece_limit(500.0, timeout=7.0), 7.0)

    def test_a_class_of_a_cut_file_with_no_time_of_its_own_takes_the_file_s(self):
        listing = {"groups": [{"entry": os.path.join(REPO, "tests", "test_x.py"), "only": None, "cls": "test_x.%s" % c,
                               "ids": ["test_x.%s.test_a" % c]} for c in ("A", "B")]}
        pieces = run_tests.python_pieces(REPO, "kit", listing, {"kit:tests/test_x.py": 100.0})
        self.assertEqual(len(pieces), 2)
        self.assertEqual([p.recorded for p in pieces], [100.0, 100.0])
        pieces = run_tests.python_pieces(REPO, "kit", listing, {"kit:tests/test_x.py": 100.0,
                                                                "kit:tests/test_x.py::test_x.A": 70.0})
        self.assertEqual([p.recorded for p in pieces], [70.0, 100.0])

    def test_ci_leaves_each_piece_its_own_limit(self):
        with open(os.path.join(REPO, ".github", "workflows", "ci.yml"), encoding="utf-8") as h:
            ci = h.read()
        step = ci[ci.index("python run_tests.py"):]
        step = step[:step.index("\n      - name:")]
        self.assertNotIn("--timeout", step)


class AScratchFolderTooLong(Fixture):
    def test_the_longest_allowed_is_what_a_socket_holds_less_what_the_runner_and_the_tests_add(self):
        self.assertEqual(run_tests.SOCKET_BYTES, 107)
        self.assertEqual(run_tests.TMPDIR_MAX, run_tests.SOCKET_BYTES - run_tests.RUNNER_ADDS - run_tests.TESTS_ADD)
        self.assertGreaterEqual(run_tests.TMPDIR_MAX, 40)

    def test_one_byte_longer_is_refused_with_one_line_and_the_numbers(self):
        self.write("tests/test_ok.py", OK)
        base, path = folder_of_length(run_tests.TMPDIR_MAX + 1)
        self.addCleanup(shutil.rmtree, base, True)
        r = self.run_tests("--suite", "kit", env=dict(os.environ, TMPDIR=path))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        lines = r.stderr.strip().splitlines()
        self.assertEqual(len(lines), 1, r.stderr)
        self.assertIn(str(run_tests.TMPDIR_MAX + 1), lines[0])
        self.assertIn(str(run_tests.TMPDIR_MAX), lines[0])
        self.assertIn("TMPDIR", lines[0])
        self.assertEqual(self.result()["state"], "refused")
        self.assertEqual(os.listdir(path), [], "nothing is made in a scratch folder the run refuses")

    def test_at_the_longest_allowed_the_run_goes_and_no_piece_s_folder_is_longer_than_promised(self):
        self.write("tests/test_len.py", """
            import os, unittest
            class L(unittest.TestCase):
                def test_len(self):
                    self.assertLessEqual(len(os.fsencode(os.environ["TMPDIR"])), %d, os.environ["TMPDIR"])
            """ % (run_tests.TMPDIR_MAX + run_tests.RUNNER_ADDS))
        base, path = folder_of_length(run_tests.TMPDIR_MAX)
        self.addCleanup(shutil.rmtree, base, True)
        r = self.run_tests("--suite", "kit", env=dict(os.environ, TMPDIR=path))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.result()["suites"]["kit"]["passed"], 1)


@unittest.skipUnless(NODE, "node is not installed")
class AtTheLongestAllowed(unittest.TestCase):
    """A piece's scratch folder at its longest (the longest TMPDIR a run allows and what the runner adds): the mod suite
    and the monitor tests that make Unix sockets (a collector's, tmux's) pass."""

    def setUp(self):
        self.base, self.path = folder_of_length(run_tests.TMPDIR_MAX + run_tests.RUNNER_ADDS)
        self.addCleanup(shutil.rmtree, self.base, True)
        self.env = dict(os.environ, TMPDIR=self.path, TMP=self.path, TEMP=self.path, TMUX_TMPDIR=self.path)

    def test_mod(self):
        files = sorted(os.path.join("test", f) for f in os.listdir(os.path.join(MOD, "test")) if f.endswith(".test.js"))
        r = subprocess.run([NODE, "--test"] + files, cwd=MOD, env=self.env, capture_output=True, text=True,
                           timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout[-4000:] + r.stderr[-2000:])

    def test_monitor_sockets(self):
        r = subprocess.run([sys.executable, os.path.join(REPO, "tests", "run_detached.py"), sys.executable, "-m",
                            "unittest", "test_factory_monitor", "test_collector_http"],
                           cwd=os.path.join(REPO, "monitor", "tests"), env=self.env, capture_output=True, text=True,
                           timeout=600)
        self.assertEqual(r.returncode, 0, r.stdout[-4000:] + r.stderr[-4000:])


class TheModSuitesCommand(unittest.TestCase):
    def test_it_runs_the_test_files_and_not_their_helpers(self):
        self.assertEqual(run_tests.SUITES["mod"]["glob"], os.path.join("test", "*.test.js"))
        files, left_out = run_tests.node_files(REPO, "mod")
        self.assertEqual(left_out, [])
        self.assertTrue(files and all(f.endswith(".test.js") for f in files), files)
        self.assertNotIn(os.path.join("test", "_host.js"), files)

    def test_claude_md_names_the_same(self):
        with open(os.path.join(REPO, "CLAUDE.md"), encoding="utf-8") as h:
            text = h.read()
        self.assertIn("node --test test/*.test.js", text)
        self.assertNotIn("node --test test/*.js", text)


@unittest.skipUnless(NODE, "node is not installed")
class TheModSuiteCannotHang(unittest.TestCase):
    """A script beside the mod's tests, run by node: it must end, and say what it found."""

    def node(self, body, limit=30):
        d = tempfile.mkdtemp(prefix="modhang-")
        self.addCleanup(shutil.rmtree, d, True)
        script = os.path.join(d, "probe.mjs")
        test_dir = "file://" + os.path.join(MOD, "test") + "/"
        with open(script, "w") as h:
            h.write(textwrap.dedent(body).replace("TEST/", test_dir))
        started = time.monotonic()
        try:
            r = subprocess.run([NODE, script], cwd=d, capture_output=True, text=True, timeout=limit,
                               env=dict(os.environ, TMPDIR=d))
        except subprocess.TimeoutExpired:
            self.fail("node did not end within %ds" % limit)
        return r, time.monotonic() - started

    def test_a_listen_that_fails_rejects(self):
        r, _ = self.node("""
            import http from 'node:http';
            import path from 'node:path';
            import { listen } from 'TEST/_server.js';
            const server = http.createServer();
            try { await listen(server, path.join(process.cwd(), 'missing', 'mod.sock'), 2000); console.log('listened'); }
            catch (e) { console.log('rejected ' + e.code); }
            """)
        self.assertRegex(r.stdout.strip(), r"^rejected E[A-Z]+$", r.stdout + r.stderr)   # node says EACCES here

    def test_a_request_nobody_answers_ends_within_its_limit(self):
        r, took = self.node("""
            import net from 'node:net';
            import path from 'node:path';
            import { nodeFetch, listen } from 'TEST/_server.js';
            const sock = path.join(process.cwd(), 's');
            const silent = net.createServer(() => {});           // accepts and never answers
            await listen(silent, sock, 2000);
            const t = Date.now();
            try { await nodeFetch('http://x/v1/events', { method: 'POST', headers: {}, body: '', socketPath: sock, timeout: 500 }); console.log('answered'); }
            catch (e) { console.log('rejected ' + (Date.now() - t < 3000)); }
            silent.close();
            """)
        self.assertEqual(r.stdout.strip(), "rejected true", r.stdout + r.stderr)

    def test_a_stub_host_s_real_timer_keeps_no_file_alive(self):
        r, took = self.node("""
            import { makeHost } from 'TEST/_host.js';
            const h = makeHost({ realTimers: true });
            h.$.clock.after(8000, () => console.log('fired'));
            console.log('set');
            """)
        self.assertEqual(r.stdout.strip(), "set", r.stdout + r.stderr)
        self.assertLess(took, 6)

    def test_no_test_listens_or_requests_but_through_the_helpers(self):
        bad = []
        for name in sorted(os.listdir(os.path.join(MOD, "test"))):
            if not name.endswith(".js") or name == "_server.js":
                continue
            with open(os.path.join(MOD, "test", name), encoding="utf-8") as h:
                for n, line in enumerate(h, 1):
                    if ".listen(" in line or "http.request(" in line or "net.connect(" in line \
                            or "createConnection(" in line:
                        bad.append("%s:%d: %s" % (name, n, line.strip()[:120]))
        self.assertEqual(bad, [], "a test listens or connects without the helpers' error path and time limit")


class TheFenceSandbox(unittest.TestCase):
    def test_it_is_under_tmp_whatever_tmpdir_says(self):
        elsewhere = next((d for d in (os.path.join(REPO, run_tests.STATE), os.path.expanduser("~"))
                          if not os.path.realpath(d).startswith("/tmp/")), None)
        if elsewhere is None:
            self.skipTest("no writable folder outside /tmp to point TMPDIR at")
        os.makedirs(elsewhere, exist_ok=True)
        scratch = tempfile.mkdtemp(prefix="fence-tmpdir-", dir=elsewhere)
        self.addCleanup(shutil.rmtree, scratch, True)
        probe = ("import sys; sys.path.insert(0, sys.argv[1]); import run_suite, os; print(run_suite.SB); "
                 "os.rmdir(run_suite.SB)")
        r = subprocess.run([sys.executable, "-c", probe, os.path.join(REPO, "hooks", "write_fence", "tests")],
                           env=dict(os.environ, TMPDIR=scratch), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.strip().startswith("/tmp/"), r.stdout)


if __name__ == "__main__":
    unittest.main()
