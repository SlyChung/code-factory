"""run_tests.py, the one command that runs the six suites in parallel (v20 addendum, package 22, K1 and K4): the pieces
run exactly the tests `unittest discover` finds; a failing, an erroring, a hanging and an unloadable piece each fail
the run and are named; two pieces' temporary files never meet; --serial and the parallel run count the same; skips are
never silent; an interrupt leaves nothing running; root is refused.

    python3 -m unittest discover -s tests -p test_run_tests.py
"""
import collections
import glob
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
RUNNER = os.path.join(REPO, "run_tests.py")
sys.path.insert(0, REPO)
import run_tests  # noqa: E402

DISCOVER = """
import collections, json, sys, unittest
sys.path.insert(0, "")
def flat(s):
    for t in s:
        yield from (flat(t) if isinstance(t, unittest.TestSuite) else [t])
print(json.dumps([t.id() for t in flat(unittest.TestLoader().discover(sys.argv[1]))]))
"""

OK = """
import unittest
class Fine(unittest.TestCase):
    def test_one(self):
        pass
    def test_two(self):
        pass
"""


class Fixture(unittest.TestCase):
    """A small tree laid out as the kit is: tests/ (the kit suite) and bin/tests/ (the bin suite), with this runner and
    run_detached.py, so the runner can be pointed at it with --root."""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="run-tests-fixture-")
        self.addCleanup(shutil.rmtree, self.root, True)
        os.makedirs(os.path.join(self.root, "tests"))
        os.makedirs(os.path.join(self.root, "bin", "tests"))
        shutil.copy(RUNNER, os.path.join(self.root, "run_tests.py"))
        shutil.copy(os.path.join(HERE, "run_detached.py"), os.path.join(self.root, "tests", "run_detached.py"))
        self.json = os.path.join(self.root, "result.json")

    def write(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            h.write(textwrap.dedent(text))
        return path

    def short_scratch(self):
        """v20.2 (K9): -> a scratch folder a nested run accepts. A piece run at the longest TMPDIR has a longer one of
        its own, so the runs it starts are given one under /tmp."""
        if len(os.fsencode(tempfile.gettempdir())) <= run_tests.TMPDIR_MAX:
            return tempfile.gettempdir()
        if not getattr(self, "_short", None):
            self._short = tempfile.mkdtemp(prefix="rt", dir="/tmp")
            self.addCleanup(shutil.rmtree, self._short, True)
        return self._short

    def run_tests(self, *args, timeout=300, **kw):
        cmd = [sys.executable, os.path.join(self.root, "run_tests.py"), "--root", self.root, "--json", self.json]
        kw.setdefault("env", dict(os.environ, TMPDIR=self.short_scratch()))
        r = subprocess.run(cmd + list(args), capture_output=True, text=True, timeout=timeout, **kw)
        return r

    def result(self):
        with open(self.json) as h:
            return json.load(h)


class TheSameTests(unittest.TestCase):
    """The pieces of each Python suite hold exactly the tests `unittest discover` finds in it, counted with repeats."""

    def test_every_python_suite_s_pieces_hold_discover_s_tests(self):
        base = tempfile.mkdtemp(prefix="run-tests-list-")
        self.addCleanup(shutil.rmtree, base, True)
        for suite in ("kit", "bin", "monitor"):
            with self.subTest(suite=suite):
                listing, said = run_tests.list_python(REPO, suite, sys.executable, base)
                self.assertIsNotNone(listing, said[-3000:])
                conf = run_tests.SUITES[suite]
                r = subprocess.run([sys.executable, "-c", DISCOVER, conf["start"]], capture_output=True, text=True,
                                   cwd=os.path.join(REPO, conf["cwd"]), env=run_tests.clean_env(os.environ))
                self.assertEqual(r.returncode, 0, r.stderr[-3000:])
                discovered = collections.Counter(json.loads(r.stdout.strip().splitlines()[-1]))
                planned = collections.Counter(i for g in listing["groups"] for i in g["ids"])
                self.assertEqual(sorted((discovered - planned).elements()), [], "left out of the pieces")
                self.assertEqual(sorted((planned - discovered).elements()), [], "in the pieces, not in discover")
                self.assertEqual((listing["missing"], listing["extra"]), ([], []))
                self.assertGreater(sum(discovered.values()), 50)

    def test_the_kit_suite_s_hook_tests_are_pieces_of_their_own_and_bin_s_are_bin_s(self):
        base = tempfile.mkdtemp(prefix="run-tests-list-")
        self.addCleanup(shutil.rmtree, base, True)
        names = set()
        for suite in ("kit", "bin"):
            listing, said = run_tests.list_python(REPO, suite, sys.executable, base)
            self.assertIsNotNone(listing, said[-3000:])
            names |= {p.name for p in run_tests.python_pieces(REPO, suite, listing, {})}
        self.assertIn("kit:hooks/usage_gate/tests/test_usage_gate.py", names)
        self.assertNotIn("kit:tests/test_hooks.py", names, "v22.1 (K1): it gathers the hooks' tests and has none of its own")
        self.assertIn("bin:bin/tests/test_v20_day.py", names)
        self.assertNotIn("kit:bin/tests/test_v20_day.py", names)      # v20.1 (K2): the day runs once

    def test_no_test_file_runs_in_two_suites(self):
        """v20.1 (K2): a full run executes each test once. The kit suite gathered bin/tests (tests/test_bin.py) from
        when `discover -s tests` was the one test command; the bin suite runs them now, so the simulated day ran twice."""
        base = tempfile.mkdtemp(prefix="run-tests-list-")
        self.addCleanup(shutil.rmtree, base, True)
        seen = collections.defaultdict(set)
        for suite in ("kit", "bin", "monitor"):
            listing, said = run_tests.list_python(REPO, suite, sys.executable, base)
            self.assertIsNotNone(listing, said[-3000:])
            for g in listing["groups"]:
                source = g["only"] if g["only"] and g["only"] != os.devnull else g["entry"]
                seen[os.path.realpath(source)].add(suite)
        twice = sorted(os.path.relpath(f, REPO) for f, suites in seen.items() if len(suites) > 1)
        self.assertEqual(twice, [])

    def test_no_suite_is_run_inside_another(self):
        """Review 1 of v20.1: the file check above does not see one suite run by another's test. One did until v22.1
        (K1): tests/test_hooks.py ran the fence suite, so a full run checked the fence twice."""
        call = '"write_fence", ' + '"tests", "run_suite.py"'         # split, so this file does not hold it whole
        runs_fence = sorted(os.path.relpath(f, REPO) for f in glob.glob(os.path.join(REPO, "tests", "test_*.py"))
                            if call in open(f).read())
        self.assertEqual(runs_fence, [])


class AScratchFile(Fixture):
    def test_a_new_test_file_is_in_the_pieces_and_a_plan_without_it_is_refused(self):
        self.write("tests/test_a.py", OK)
        r = self.run_tests("--suite", "kit")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.result()["suites"]["kit"]["run"], 2)
        self.write("tests/test_scratch.py", OK.replace("Fine", "Scratch"))
        r = self.run_tests("--suite", "kit")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.result()["suites"]["kit"]["run"], 4)
        self.assertIn("kit:tests/test_scratch.py", [p["name"] for p in self.result()["pieces"]])

        real = run_tests.list_python

        def without_scratch(root, suite, python, base):
            listing, said = real(root, suite, python, base)
            dropped = [g for g in listing["groups"] if g["entry"].endswith("test_scratch.py")]
            listing["groups"] = [g for g in listing["groups"] if g not in dropped]
            listing["missing"] = sorted(i for g in dropped for i in g["ids"])
            return listing, said

        with mock.patch.object(run_tests, "list_python", without_scratch), \
                mock.patch.object(tempfile, "tempdir", self.short_scratch()):
            err = []
            with mock.patch("sys.stderr") as stderr:
                stderr.write.side_effect = err.append
                code = run_tests.main(["--root", self.root, "--suite", "kit", "--json", self.json],
                                      out=open(os.devnull, "w"))
        self.assertEqual(code, 1)
        self.assertIn("test_scratch.Scratch.test_one", "".join(err))

    def test_a_file_that_loads_others_by_path_is_cut_per_file(self):
        self.write("bin/tests/test_x.py", OK)
        self.write("bin/tests/test_y.py", OK.replace("Fine", "Other"))
        self.write("tests/test_gather.py", """
            import glob, importlib.util, os, unittest
            BIN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bin", "tests")
            def aggregated_files():
                return sorted(glob.glob(os.path.join(BIN, "test_*.py")))
            def load_tests(loader, standard, pattern):
                only = os.environ.get("KIT_RUN_TESTS_ONLY")
                for path in aggregated_files():
                    if only and os.path.abspath(path) != only:
                        continue
                    spec = importlib.util.spec_from_file_location("g_" + os.path.basename(path)[:-3], path)
                    m = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(m)
                    standard.addTests(loader.loadTestsFromModule(m))
                return standard
            class Own(unittest.TestCase):
                def test_own(self):
                    pass
            """)
        r = self.run_tests("--suite", "kit", "--suite", "bin")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        doc = self.result()
        self.assertEqual((doc["suites"]["kit"]["run"], doc["suites"]["bin"]["run"]), (5, 4))
        names = sorted(p["name"] for p in doc["pieces"])
        self.assertEqual(names, ["bin:bin/tests/test_x.py", "bin:bin/tests/test_y.py", "kit:bin/tests/test_x.py",
                                 "kit:bin/tests/test_y.py", "kit:tests/test_gather.py"])


class APieceThatFails(Fixture):
    BAD = {
        "fail": ("tests/test_fail.py", "import unittest\nclass F(unittest.TestCase):\n"
                                      "    def test_f(self):\n        self.assertEqual(1, 2)\n"),
        "error": ("tests/test_err.py", "import unittest\nclass E(unittest.TestCase):\n"
                                      "    def test_e(self):\n        raise RuntimeError('boom')\n"),
        "hang": ("tests/test_hang.py", "import time, unittest\nclass H(unittest.TestCase):\n"
                                      "    def test_h(self):\n        time.sleep(600)\n"),
        "unloadable": ("tests/test_broken.py", "import unittest\nimport no_such_module_anywhere\n"),
    }

    def test_each_makes_the_run_fail_and_is_named(self):
        self.write("tests/test_ok.py", OK)
        for kind, (rel, text) in self.BAD.items():
            with self.subTest(kind=kind):
                path = self.write(rel, text)
                r = self.run_tests("--suite", "kit", "--timeout", "5")
                os.remove(path)
                self.assertNotEqual(r.returncode, 0, kind + ": " + r.stdout)
                name = "kit:" + rel
                self.assertIn(name, r.stdout)
                failed = [f for f in self.result()["failures"] if f["piece"] == name]
                self.assertTrue(failed, kind)
                status = {p["name"]: p["status"] for p in self.result()["pieces"]}
                self.assertEqual(status["kit:tests/test_ok.py"], "ok")
                self.assertEqual(status[name], {"hang": "timeout"}.get(kind, "fail"))
                if kind == "fail":
                    self.assertIn("AssertionError", failed[0]["traceback"])

    def test_a_hung_piece_leaves_no_process(self):
        token = "%d" % (6000 + os.getpid() % 1000)
        self.write("tests/test_hang.py", """
            import subprocess, unittest
            class H(unittest.TestCase):
                def test_h(self):
                    subprocess.Popen(["sleep", "%s.5"], start_new_session=True)
                    subprocess.call(["sleep", "%s.25"])
            """ % (token, token))
        r = self.run_tests("--suite", "kit", "--timeout", "3")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(sleeping(token), [], "a sleep the hung piece started is still running")


class TheirTemporaryFiles(Fixture):
    def test_a_folder_a_test_left_read_only_goes_with_the_run(self):
        """v2.0.0 (part 3): a built version is read-only, and every full run left 5 GB of them behind."""
        self.write("tests/test_one.py", "import os, tempfile, unittest\n\n\nclass Fine(unittest.TestCase):\n    def test_one(self):\n"
                   "        at = tempfile.mkdtemp()\n        os.makedirs(at + '/envs/one/bin')\n        open(at + '/envs/one/bin/x', 'w').close()\n"
                   "        os.symlink(%r, at + '/envs/one/out')\n"
                   "        for d in ('/envs/one/bin', '/envs/one', '/envs'):\n            os.chmod(at + d, 0o500)\n" % self.root)
        os.chmod(self.root, 0o750)
        scratch = tempfile.mkdtemp(prefix="rt", dir="/tmp")
        self.addCleanup(subprocess.run, ["sh", "-c", "chmod -R u+w %s; rm -rf %s" % (scratch, scratch)])
        r = self.run_tests("--suite", "kit", env=dict(os.environ, TMPDIR=scratch))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(os.listdir(scratch), [])
        self.assertEqual(os.stat(self.root).st_mode & 0o777, 0o750)      # what a link in it leads to is left as it is

    def test_two_workers_writing_one_name_do_not_meet(self):
        for n in (1, 2):
            self.write("tests/test_t%d.py" % n, """
                import os, tempfile, time, unittest
                class T(unittest.TestCase):
                    def test_same_name(self):
                        path = os.path.join(tempfile.gettempdir(), "same.txt")
                        for i in range(20):
                            with open(path, "w") as h:
                                h.write("piece %d")
                            time.sleep(0.1)
                            with open(path) as h:
                                self.assertEqual(h.read(), "piece %d")
                """ % (n, n))
        r = self.run_tests("--suite", "kit", "--workers", "2")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.result()["suites"]["kit"]["passed"], 2)
        self.assertEqual(self.result()["workers"], 2)


MIXED = {
    "tests/test_m1.py": """
        import unittest
        class A(unittest.TestCase):
            def test_a(self):
                pass
            @unittest.skip("not on this machine")
            def test_skipped(self):
                pass
        class B(unittest.TestCase):
            def test_sub(self):
                for i in range(3):
                    with self.subTest(i=i):
                        self.assertLess(i, 5)
        """,
    "tests/test_m2.py": """
        import unittest
        class C(unittest.TestCase):
            def test_c1(self):
                pass
            def test_c2(self):
                self.skipTest("needs a thing")
        """,
    "bin/tests/test_m3.py": OK,
}


class SerialAndParallel(Fixture):
    def test_they_report_the_same_totals(self):
        for rel, text in MIXED.items():
            self.write(rel, text)
        counts = {}
        for mode in (["--serial"], ["--workers", "3"]):
            r = self.run_tests("--suite", "kit", "--suite", "bin", *mode)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            doc = self.result()
            counts[mode[0]] = {s: {k: v for k, v in row.items() if k != "seconds"} for s, row in doc["suites"].items()}
            self.assertEqual(doc["mode"], "serial" if mode == ["--serial"] else "parallel")
        self.assertEqual(counts["--serial"], counts["--workers"])
        self.assertEqual(counts["--serial"]["kit"], {"run": 5, "passed": 3, "failed": 0, "errors": 0, "skipped": 2})


class TheResult(Fixture):
    def test_the_json_holds_what_the_brief_lists_and_skips_end_the_printout(self):
        for rel, text in MIXED.items():
            self.write(rel, text)
        self.write("tests/test_f.py", "import unittest\nclass F(unittest.TestCase):\n"
                                      "    def test_f(self):\n        self.assertTrue(False, 'said so')\n")
        r = self.run_tests("--suite", "kit", "--suite", "bin")
        self.assertEqual(r.returncode, 1)
        doc = self.result()
        self.assertEqual(set(doc["suites"]["kit"]), {"run", "passed", "failed", "errors", "skipped", "seconds"})
        self.assertIn("workers", doc)
        self.assertIn("commit", doc)
        self.assertIn("alone", doc)
        self.assertEqual(sorted(s["reason"] for s in doc["skips"]), ["needs a thing", "not on this machine"])
        self.assertEqual([f["id"] for f in doc["failures"]], ["test_f.F.test_f"])
        self.assertIn("said so", doc["failures"][0]["traceback"])
        tail = r.stdout.strip().splitlines()
        at = max(i for i, line in enumerate(tail) if line.startswith("skipped: "))
        self.assertEqual(tail[at], "skipped: 2")
        self.assertTrue(all("needs a thing" in "".join(tail[at:]) for _ in [0]))
        self.assertIn("run alone: none", r.stdout)

    def test_skips_fail_unless_allowed_by_name_with_a_reason(self):
        self.write("tests/test_m2.py", MIXED["tests/test_m2.py"])
        self.assertEqual(self.run_tests("--suite", "kit").returncode, 0)
        r = self.run_tests("--suite", "kit", "--skips-fail")
        self.assertEqual(r.returncode, 1, r.stdout)
        r = self.run_tests("--suite", "kit", "--skips-fail", "--allow-skip", "*.test_c2=the fixture skips it")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("allowed: the fixture skips it", r.stdout)
        self.assertEqual(self.run_tests("--suite", "kit", "--allow-skip", "*.test_c2").returncode, 2)

    def test_one_file_and_the_failed_pieces_again(self):
        self.write("tests/test_ok.py", OK)
        bad = self.write("tests/test_f.py", "import unittest\nclass F(unittest.TestCase):\n"
                                            "    def test_f(self):\n        self.assertTrue(False)\n")
        self.assertEqual(self.run_tests("--suite", "kit").returncode, 1)
        r = self.run_tests("--suite", "kit", "--failed")
        self.assertEqual([p["name"] for p in self.result()["pieces"]], ["kit:tests/test_f.py"], r.stdout + r.stderr)
        r = self.run_tests("--suite", "kit", "--file",
                           os.path.join(self.root, "tests", "test_ok.py"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual([p["name"] for p in self.result()["pieces"]], ["kit:tests/test_ok.py"])
        self.assertTrue(os.path.exists(bad))

    def test_a_failing_piece_s_output_is_shown_once_and_whole(self):
        for n in (1, 2):
            self.write("tests/test_loud%d.py" % n, """
                import sys, time, unittest
                class L(unittest.TestCase):
                    def test_loud(self):
                        for i in range(30):
                            print("loud%d line", i, flush=True)
                            time.sleep(0.02)
                        self.fail("loud%d")
                """ % (n, n, ))
        r = self.run_tests("--suite", "kit", "--workers", "2")
        self.assertEqual(r.returncode, 1)
        lines = r.stdout.splitlines()
        for n in (1, 2):
            at = [i for i, line in enumerate(lines) if line.startswith("loud%d line" % n)]
            self.assertEqual(len(at), 30, "each line once")
            self.assertEqual(at, list(range(at[0], at[0] + 30)), "together, not interleaved")


class TheMarks(unittest.TestCase):
    def test_no_piece_s_mark_begins_another_s(self):
        run = run_tests.Run(REPO, [], 1, 10, sys.executable)
        self.addCleanup(shutil.rmtree, run.base, True)
        marks = [run.piece_mark(n) for n in range(1200)]
        clashes = [(a, b) for a in marks[:60] for b in marks if a != b and b.startswith(a)]
        self.assertEqual(clashes[:3], [], "stopping one piece's processes would stop another's")
        self.assertTrue(all(m.startswith(run.mark) for m in marks))


class TheLimit(unittest.TestCase):
    """A piece's limit catches a hang, not a slow machine: one CI runner took over 1,200 s on a day class that takes
    about 565 s here (package 22's closing)."""

    def longest_predicted(self):
        """-> the longest piece the seed predicts: a Python file's time split over its classes, a whole suite's own."""
        import ast
        with open(os.path.join(REPO, run_tests.SEED), encoding="utf-8") as h:
            seed = json.load(h)
        out = 0.0
        for key, secs in seed.items():
            rel = key.split(":", 1)[1]
            classes = 1
            if rel.endswith(".py") and secs >= run_tests.SPLIT_AT:
                with open(os.path.join(REPO, rel), encoding="utf-8") as h:
                    tree = ast.parse(h.read())
                classes = max(1, sum(isinstance(n, ast.ClassDef) for n in tree.body))
            out = max(out, secs / classes)
        return out

    def test_the_default_limit_is_four_times_the_longest_piece_the_seed_predicts(self):
        self.assertGreaterEqual(run_tests.LIMIT, 4 * self.longest_predicted())
        with open(os.path.join(REPO, run_tests.SEED), encoding="utf-8") as h:
            whole = sum(json.load(h).values())          # every suite's pieces end to end: more than any one suite
        self.assertGreaterEqual(run_tests.SERIAL_LIMIT, whole)

    # v20.2 (K9): CI names no limit; each piece has its own (test_v20_2_test_command.py holds it)


class Refusals(unittest.TestCase):
    def test_root_is_refused_with_the_suites_reason(self):
        err = []
        with mock.patch.object(run_tests.os, "geteuid", return_value=0), mock.patch("sys.stderr") as stderr:
            stderr.write.side_effect = err.append
            self.assertEqual(run_tests.main(["--suite", "kit"]), 2)
        self.assertIn("fleet-seal's tests fail by design as root", "".join(err))


def sleeping(token):
    out = []
    for path in glob.glob("/proc/[0-9]*/cmdline"):
        try:
            with open(path, "rb") as h:
                if token.encode() in h.read():
                    out.append(path)
        except OSError:
            pass
    return out


@unittest.skipUnless(os.path.isdir("/proc/self"), "finds leftover processes in /proc")
class AnInterrupt(Fixture):
    def test_ctrl_c_stops_every_piece_and_leaves_no_process_or_tmux_server(self):
        token = "%d" % (7000 + os.getpid() % 1000)
        for n in (1, 2, 3):
            self.write("tests/test_slow%d.py" % n, """
                import os, shutil, subprocess, time, unittest
                class S(unittest.TestCase):
                    def test_slow(self):
                        if shutil.which("tmux"):
                            subprocess.call(["tmux", "-L", "run-tests-%s-%d", "new-session", "-d", "sleep %s.%d1"])
                        subprocess.Popen(["sleep", "%s.%d2"], start_new_session=True)
                        subprocess.call(["sleep", "%s.%d3"])
                """ % (token, n, token, n, token, n, token, n))
        p = subprocess.Popen([sys.executable, os.path.join(self.root, "run_tests.py"), "--root", self.root,
                              "--json", self.json, "--suite", "kit", "--workers", "3"],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             env=dict(os.environ, TMPDIR=self.short_scratch()))
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline and len(sleeping(token + ".")) < 6:
            time.sleep(0.2)
        self.assertGreaterEqual(len(sleeping(token + ".")), 6, "the pieces did not start")
        p.send_signal(signal.SIGINT)
        out, _ = p.communicate(timeout=60)
        self.assertEqual(p.returncode, 130, out)
        self.assertIn("interrupted", out)
        time.sleep(0.5)
        self.assertEqual(sleeping(token + "."), [], "processes left behind")

    def test_a_piece_starts_with_sigint_at_its_default_though_the_caller_ignores_it(self):
        self.write("tests/test_sig.py", """
            import signal, unittest
            class S(unittest.TestCase):
                def test_sigint_not_ignored(self):
                    self.assertIsNot(signal.getsignal(signal.SIGINT), signal.SIG_IGN)
            """)
        r = self.run_tests("--suite", "kit", preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_IGN))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)



# ---------------------------------------------------------------------------------------------------------------------
# v20.1 (K1): the test command never reads as passed when nothing passed.

FAIL_ONE = "import unittest\nclass F(unittest.TestCase):\n    def test_f(self):\n        self.assertTrue(False)\n"


class NothingSelected(Fixture):
    """A run that selects nothing exits non-zero and says why (each of these exited 0 before)."""

    def assert_refused(self, r, *words):
        out = r.stdout + r.stderr
        self.assertNotEqual(r.returncode, 0, out)
        for w in words:
            self.assertIn(w, out)
        doc = self.result()
        self.assertIs(doc["passed"], False)
        self.assertEqual(doc["exit_code"], r.returncode)

    def test_a_run_that_plans_no_piece(self):
        self.assert_refused(self.run_tests("--suite", "kit"), "nothing selected")

    def test_a_file_that_matches_nothing(self):
        self.write("tests/test_ok.py", OK)
        nope = os.path.join(self.root, "tests", "test_nope.py")
        self.assert_refused(self.run_tests("--suite", "kit", "--file", nope), "test_nope.py")
        ok = os.path.join(self.root, "tests", "test_ok.py")
        self.assert_refused(self.run_tests("--suite", "kit", "--file", ok, "--file", nope), "test_nope.py")

    def test_a_suite_that_runs_no_test(self):
        self.write("hooks/write_fence/tests/run_suite.py", 'print("write_fence suite: 0 checks, 0 failed")\n')
        r = self.run_tests("--suite", "fence")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("fence ran 0 tests", r.stdout)
        self.assertIs(self.result()["passed"], False)

    def test_a_fence_count_is_read_only_from_its_own_line(self):
        self.write("hooks/write_fence/tests/run_suite.py", 'print("an old log said: 12 checks, 0 failed")\n')
        r = self.run_tests("--suite", "fence")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual(self.result()["suites"]["fence"]["run"], 0)

    def test_a_node_suite_whose_pattern_matches_no_file(self):
        os.makedirs(os.path.join(self.root, "monitor", "tests"))
        self.assert_refused(self.run_tests("--suite", "pages"), "matches no file")


class NodeSuitesHeld(Fixture):
    def test_a_node_test_file_the_command_would_not_run_stops_the_run(self):
        self.write("monitor/tests/a.test.js", "")
        self.write("monitor/tests/sub/b.test.js", "")
        self.write("monitor/tests/c.test.mjs", "")
        r = self.run_tests("--suite", "pages")
        out = r.stdout + r.stderr
        self.assertNotEqual(r.returncode, 0, out)
        self.assertIn(os.path.join("tests", "sub", "b.test.js"), out)
        self.assertIn(os.path.join("tests", "c.test.mjs"), out)
        self.assertIs(self.result()["passed"], False)

    def test_the_kit_s_node_folders_hold_no_test_file_left_out(self):
        for suite in ("pages", "mod"):
            files, left_out = run_tests.node_files(REPO, suite)
            self.assertTrue(files, suite)
            self.assertEqual(left_out, [], suite)


class FailedAfterSerial(Fixture):
    def test_a_serial_piece_s_name_reruns_all_of_its_suite(self):
        self.write("tests/test_ok.py", OK)
        self.write("tests/test_f.py", FAIL_ONE)
        self.write("bin/tests/test_b.py", OK)
        self.assertEqual(self.run_tests("--suite", "kit", "--suite", "bin", "--serial").returncode, 1)
        r = self.run_tests("--suite", "kit", "--suite", "bin", "--failed")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual(sorted(p["name"] for p in self.result()["pieces"]),
                         ["kit:tests/test_f.py", "kit:tests/test_ok.py"])

    def test_a_parallel_failure_reruns_its_suite_whole_under_serial(self):
        self.write("tests/test_f.py", FAIL_ONE)
        self.write("bin/tests/test_b.py", OK)
        self.assertEqual(self.run_tests("--suite", "kit", "--suite", "bin").returncode, 1)
        self.run_tests("--suite", "kit", "--suite", "bin", "--failed", "--serial")
        self.assertEqual([p["name"] for p in self.result()["pieces"]], ["kit:whole"])

    def test_a_result_that_says_running_is_not_read_as_a_result(self):
        self.write("tests/test_ok.py", OK)
        with open(self.json, "w") as h:
            json.dump({"state": "running", "passed": False, "pieces": [{"name": "kit:tests/test_ok.py",
                                                                         "status": "fail"}]}, h)
        r = self.run_tests("--suite", "kit", "--failed")
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("did not finish", r.stderr)


class TheResultFile(Fixture):
    def test_its_top_level_says_whether_the_run_passed(self):
        self.write("tests/test_ok.py", OK)
        r = self.run_tests("--suite", "kit")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        doc = self.result()
        self.assertEqual((doc["state"], doc["passed"], doc["exit_code"], doc["skips_fail"]),
                         ("finished", True, 0, False))
        self.assertEqual(doc["selection"], {"suites": ["kit"], "files": [], "failed": False, "serial": False})
        self.assertRegex(doc["started"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00:00$")
        self.assertLessEqual(doc["started"], doc["finished"])
        self.write("tests/test_f.py", FAIL_ONE)
        r = self.run_tests("--suite", "kit", "--skips-fail")
        doc = self.result()
        self.assertEqual((doc["state"], doc["passed"], doc["exit_code"], doc["skips_fail"]),
                         ("finished", False, 1, True))

    def test_a_refusal_writes_a_result(self):
        self.write("tests/test_ok.py", OK)
        self.assertEqual(self.run_tests("--suite", "kit").returncode, 0)
        r = self.run_tests("--suite", "kit", "--allow-skip", "no-reason")
        self.assertEqual(r.returncode, 2)
        doc = self.result()
        self.assertEqual((doc["state"], doc["passed"], doc["exit_code"]), ("refused", False, 2))
        self.assertIn("--allow-skip", doc["reason"])

    def test_the_commit_is_never_unknown_without_a_reason(self):
        self.write("tests/test_ok.py", OK)
        self.run_tests("--suite", "kit")             # the fixture is no git checkout
        commit = self.result()["commit"]
        self.assertRegex(commit, r"^unknown \(.+\)$")

    @unittest.skipUnless(os.path.isdir("/proc/self"), "finds the piece's process in /proc")
    def test_a_run_killed_mid_way_leaves_a_file_that_says_running(self):
        self.write("tests/test_ok.py", OK)
        self.assertEqual(self.run_tests("--suite", "kit").returncode, 0)
        self.assertIs(self.result()["passed"], True)
        token = "%d.%d" % (40 + os.getpid() % 50, os.getpid() % 997)
        self.write("tests/test_slow.py", """
            import subprocess, unittest
            class S(unittest.TestCase):
                def test_slow(self):
                    subprocess.call(["sleep", "%s"])
            """ % token)
        cmd = [sys.executable, os.path.join(self.root, "run_tests.py"), "--root", self.root, "--json", self.json,
               "--suite", "kit"]
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
                                env=dict(os.environ, TMPDIR=self.short_scratch()))
        self.addCleanup(self.stop_sleep, token)
        deadline = time.time() + 60
        while time.time() < deadline and not sleeping(token):
            time.sleep(0.2)
        self.assertTrue(sleeping(token), "the slow piece never started")
        os.kill(proc.pid, signal.SIGKILL)
        proc.wait(10)
        doc = self.result()
        self.assertEqual((doc["state"], doc["passed"]), ("running", False))

    @staticmethod
    def stop_sleep(token):
        for path in sleeping(token):
            try:
                os.kill(int(path.split("/")[2]), signal.SIGKILL)
            except (OSError, ValueError):
                pass


# ---------------------------------------------------------------------------------------------------------------------
# Review 1 of v20.1 (pull request 51), findings 1-3 and two small items.

SKIP_TWO = """
import unittest
class S(unittest.TestCase):
    @unittest.skip("not here")
    def test_one(self):
        pass
    @unittest.skip("not here")
    def test_two(self):
        pass
"""


class EverySelectedSuite(Fixture):
    """Finding 1 (blocking): a selected suite that finds no tests fails the run though another suite has tests."""

    def test_a_suite_with_no_tests_beside_one_with_tests_fails(self):
        self.write("bin/tests/test_b.py", OK)
        r = self.run_tests("--suite", "kit", "--suite", "bin")
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("kit ran 0 tests", r.stdout + r.stderr)
        doc = self.result()
        self.assertIs(doc["passed"], False)
        self.assertEqual(doc["state"], "finished")
        self.assertEqual(doc["suites"]["bin"]["passed"], 2)

    def test_a_narrowed_run_is_judged_on_the_suites_as_selected(self):
        self.write("tests/test_ok.py", OK)
        b = self.write("bin/tests/test_b.py", OK)
        r = self.run_tests("--suite", "kit", "--suite", "bin", "--file", b)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIs(self.result()["passed"], True)
        self.write("tests/test_f.py", FAIL_ONE)
        self.assertEqual(self.run_tests("--suite", "kit", "--suite", "bin").returncode, 1)
        r = self.run_tests("--suite", "kit", "--suite", "bin", "--failed")
        self.assertEqual(sorted(p["suite"] for p in self.result()["pieces"]), ["kit"])
        self.assertNotIn("bin ran 0 tests", r.stdout + r.stderr)


class NothingPassed(Fixture):
    """Finding 2 (ruled): a selected suite whose every test skipped fails the run, without --skips-fail too."""

    def test_a_suite_whose_every_test_skipped_fails(self):
        self.write("tests/test_skip.py", SKIP_TWO)
        r = self.run_tests("--suite", "kit")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("kit passed no test", r.stdout + r.stderr)
        self.assertIs(self.result()["passed"], False)

    def test_one_passing_test_beside_the_skips_passes(self):
        self.write("tests/test_skip.py", SKIP_TWO)
        self.write("tests/test_ok.py", OK)
        r = self.run_tests("--suite", "kit")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class AFailedSuiteIsFailedAgain(Fixture):
    """Review 2, finding 1: a suite that failed as a suite (it passed no test, or ran none) is recorded as failed, and
    --failed selects it and judges it again: the next run never reads as passed for a suite nobody fixed."""

    def fix_bin(self):
        self.write("bin/tests/test_b.py", OK)

    def test_a_suite_that_passed_no_test_fails_again_under_failed(self):
        self.write("tests/test_skip.py", SKIP_TWO)
        self.write("bin/tests/test_b.py", FAIL_ONE)
        r = self.run_tests("--suite", "kit", "--suite", "bin")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("kit passed no test", r.stdout)
        self.assertEqual(self.result()["suites_failed"], ["kit"])
        self.fix_bin()
        r = self.run_tests("--suite", "kit", "--suite", "bin", "--failed")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("kit passed no test", r.stdout)
        self.assertIs(self.result()["passed"], False)
        self.assertIn("kit:tests/test_skip.py", [p["name"] for p in self.result()["pieces"]])

    def test_a_suite_that_ran_no_test_under_serial_fails_again_under_failed(self):
        self.write("bin/tests/test_b.py", FAIL_ONE)
        r = self.run_tests("--suite", "kit", "--suite", "bin", "--serial")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("kit ran 0 tests", r.stdout)
        self.fix_bin()
        r = self.run_tests("--suite", "kit", "--suite", "bin", "--failed", "--serial")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("kit ran 0 tests", r.stdout)
        self.assertIs(self.result()["passed"], False)


class TheOldPassNeverStays(Fixture):
    """Finding 3: the result file never keeps the last run's pass, through a refused argument or an early signal."""

    def passed_once(self):
        self.write("tests/test_ok.py", OK)
        self.assertEqual(self.run_tests("--suite", "kit").returncode, 0)
        self.assertEqual((self.result()["state"], self.result()["passed"]), ("finished", True))

    def test_a_refused_argument_writes_a_refused_result(self):
        self.passed_once()
        r = self.run_tests("--suite", "kits")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        doc = self.result()
        self.assertEqual((doc["state"], doc["passed"], doc["exit_code"]), ("refused", False, 2))
        self.assertIn("kits", doc["reason"])

    def test_help_writes_nothing(self):
        self.passed_once()
        self.assertEqual(self.run_tests("--help").returncode, 0)
        self.assertEqual((self.result()["state"], self.result()["passed"]), ("finished", True))

    def test_a_sigterm_while_git_runs_leaves_no_pass(self):
        """The commit is read with git; a slow git stands in for the window before the running marker."""
        self.passed_once()
        fake = os.path.join(self.root, "fakebin")
        os.makedirs(fake)
        mark = os.path.join(self.root, "git-started")
        with open(os.path.join(fake, "git"), "w") as h:
            h.write("#!/bin/sh\ntouch %s\nexec sleep 30\n" % mark)
        os.chmod(os.path.join(fake, "git"), 0o755)
        env = dict(os.environ, PATH=fake + os.pathsep + os.environ.get("PATH", ""), TMPDIR=self.short_scratch())
        cmd = [sys.executable, os.path.join(self.root, "run_tests.py"), "--root", self.root, "--json", self.json,
               "--suite", "kit"]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline and not os.path.exists(mark):
            time.sleep(0.05)
        self.assertTrue(os.path.exists(mark), "git never ran")
        proc.send_signal(signal.SIGTERM)
        out, _ = proc.communicate(timeout=30)
        self.assertNotEqual(proc.returncode, 0, out)
        doc = self.result()
        self.assertIs(doc["passed"], False, doc)
        self.assertIn(doc["state"], ("running", "interrupted"))


class NodeFilesAreNotSelectable(Fixture):
    def test_file_on_a_node_test_file_says_so(self):
        self.write("tests/test_ok.py", OK)
        js = self.write("monitor/tests/a.test.js", "")
        r = self.run_tests("--suite", "kit", "--file", js)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("node test files are not selectable with --file", r.stderr)


if __name__ == "__main__":
    unittest.main()
