"""v22.1, the test command: the fence in pieces (K1), a quick run that is never read as a full one (K6), and a line no
test file crosses unnoticed (K7).

    python3 -m unittest discover -s tests -p test_v22_1_fast_tests.py
"""
import glob
import io
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
sys.path.insert(0, HERE)
import run_tests  # noqa: E402
from test_run_tests import Fixture, OK  # noqa: E402
from test_v20_2_test_command import InProcess  # noqa: E402

FENCE = "hooks/write_fence/tests/run_suite.py"


class TheFenceInPieces(unittest.TestCase):
    """K1: the plan holds every group of the fence's checks once, and together they are the whole suite."""

    def listing(self):
        return run_tests.fence_listing(REPO, sys.executable)

    def suite(self, *args):
        return subprocess.run([sys.executable, os.path.join(REPO, FENCE)] + list(args), capture_output=True, text=True,
                              timeout=300)

    def test_every_function_that_makes_a_check_is_in_one_group(self):
        import ast
        with open(os.path.join(REPO, FENCE), encoding="utf-8") as h:
            tree = ast.parse(h.read())
        functions = {f.name: f for f in tree.body if isinstance(f, ast.FunctionDef)}
        calls = {n: {c.id for c in ast.walk(f) if isinstance(c, ast.Name)} & set(functions) for n, f in functions.items()}
        groups = self.listing()["groups"]
        self.assertEqual(len(groups), len(set(groups)))
        reached, queue = set(), list(groups)
        while queue:
            n = queue.pop()
            if n not in reached:
                reached.add(n)
                queue += calls[n]
        self.assertEqual(set(functions) - reached, {"build", "main", "chosen"}, "a function no group runs")

    def test_the_plan_runs_each_group_once(self):
        listing = self.listing()
        pieces = run_tests.fence_pieces(REPO, sys.executable, listing, {})
        self.assertEqual([p.argv[-2:] for p in pieces], [["--group", g] for g in listing["groups"]])
        self.assertEqual(len({p.name for p in pieces}), len(listing["groups"]))
        self.assertGreaterEqual(listing["checks"], 3072)

    def test_two_groups_apart_make_the_checks_they_make_together(self):
        pair = ("v18_4_standing", "v21_1_front_door")
        count = lambda *names: run_tests.read_fence(self.suite(*[a for n in names for a in ("--group", n)]).stdout)  # noqa: E731
        apart = [count(n) for n in pair]
        self.assertTrue(all(c["run"] > 0 and c["failed"] == 0 for c in apart), apart)
        self.assertEqual(count(*pair)["run"], sum(c["run"] for c in apart))

    def test_a_group_it_does_not_have_is_refused(self):
        for args in (["--group", "no_such"], ["--group"], ["--grup", "lanes"]):
            r = self.suite(*args)
            self.assertEqual((r.returncode, r.stdout), (2, ""), args)


FAKE_FENCE = '''
import json, sys
if sys.argv[1:] == ["--list"]:
    print(json.dumps({"groups": ["a", "b"], "checks": %d}))
else:
    n = {"a": 2, "b": 3}[sys.argv[2]] if sys.argv[1:] else 5
    print("write_fence suite: %%d checks, 0 failed" %% n)
'''


class TheFencesCount(Fixture):
    def test_pieces_that_do_not_add_up_to_the_suite_fail_the_run(self):
        for checks, code in ((5, 0), (6, 1)):
            with self.subTest(checks=checks):
                self.write(FENCE, FAKE_FENCE % checks)
                r = self.run_tests("--suite", "fence")
                self.assertEqual(r.returncode, code, r.stdout + r.stderr)
                doc = self.result()
                self.assertEqual([p["name"] for p in doc["pieces"]], ["fence:a", "fence:b"])
                self.assertEqual(doc["suites"]["fence"]["run"], 5)
                if code:
                    self.assertIn("made 5 checks and its suite names 6", r.stdout)
        self.write("tests/test_ok.py", OK)
        both = {s: ALL_SUITES[s] for s in ("kit", "fence")}
        out = io.StringIO()                    # the third review: a quick run that takes the fence and leaves a file out
        with mock.patch.dict(run_tests.SUITES, both, clear=True), \
                mock.patch.object(run_tests, "changed_since", lambda root, base: ([FENCE], None)), \
                mock.patch.object(run_tests.tempfile, "tempdir", self.short_scratch()):
            code = run_tests.main(["--root", self.root, "--json", self.json, "--changed", "x"], out=out)
        self.assertEqual((code, self.result()["quick"]["left_out"]), (1, ["kit:tests/test_ok.py"]), out.getvalue())
        self.assertIn("made 5 checks and its suite names 6", out.getvalue())
        self.run_tests("--suite", "fence")
        self.run_tests("--suite", "fence", "--failed")
        self.assertEqual(len(self.result()["pieces"]), 2, "the suite failed as a suite: all of it again")


class WhatCovers(unittest.TestCase):
    """K6: a change to each top folder picks the test files that cover it; a file nothing covers picks everything."""

    @classmethod
    def setUpClass(cls):
        cls.texts = run_tests.read_tests(REPO)
        cls.tests = {p for p in cls.texts if os.path.basename(p).startswith("test")}
        r = subprocess.run(["git", "-C", REPO, "ls-files"], capture_output=True, text=True)
        cls.tracked = r.stdout.split("\n")

    def cover(self, *changed):
        return run_tests.covering(REPO, list(changed), self.tests, self.texts, self.tracked)

    def test_each_folder(self):
        for path, needs in {
                "agents/trade/charter.md": ["tests/test_agents.py"],
                "method/inspection.md": ["tests/test_method_mail.py", "tests/test_agents.py"],
                "mail/PROTOCOL.md": ["tests/test_method_mail.py"],
                "bin/places.py": ["bin/tests/test_v21_places.py", "bin/tests/test_v21_5_fill.py"],
                "bin/board.py": ["bin/tests/test_v19_1_record.py", "bin/tests/test_v22_1_board_kept.py"],
                "bin/factory": ["bin/tests/test_factory_cli.py"],
                "hooks/write_fence/hook.py": ["fence:"],
                "hooks/write_fence/tests/run_suite.py": ["fence:"],
                "hooks/factory_config.py": ["fence:"],
                "monitor/static/places-logic.js": ["pages:"],
                "monitor/tests/places.test.js": ["pages:"],
                "monitor/collector/health_source.py": ["monitor/tests/test_v18_7_mcp_health.py"],
                "factory_mcp/server.py": ["tests/test_factory_mcp.py"],
                "testing/factory_req.py": ["tests/test_factory_req.py"],
                "docs/build/PLAN.md": ["tests/test_agents.py"],
                "run_tests.py": ["tests/test_run_tests.py", "tests/test_v22_1_fast_tests.py"],
                ".github/workflows/ci.yml": ["tests/test_ci_without_secret.py"],
                "tests/test_agents.py": ["tests/test_agents.py"],
                "monitor/collector/collector.py": ["monitor/tests/test_collector_auth.py"],
                "bin/fleetruns.py": ["fence:"], "hooks/importline.py": ["fence:"], "hooks/mailnames.py": ["fence:"],
                "hooks/usage_gate/usage_gate.py": ["fence:", "hooks/usage_gate/tests/test_usage_gate.py"],
                "hooks/overlay_block.py": ["fence:"], "bin/vaultnotes.py": ["fence:"],
                "monitor/samples/fleet-monitor-work/sample-work.json": ["pages:"],
                "bin/tests/test_v17_7_check.py": ["bin/tests/test_review28.py"],
                "bin/tests/test_v17_7_install.py": ["bin/tests/test_review28.py"],
                "tests/denylist.py": ["tests/test_ci_without_secret.py", "tests/test_agents.py"],
                "bin/changeorder.py": ["bin/tests/test_v20_halt_clocks.py", "bin/tests/test_v20_halt_door.py",
                                       "bin/tests/test_v20_health.py", "bin/tests/test_v20_one_turn.py",
                                       "bin/tests/test_v19_2_orchestrator.py"],
                "examples/toy-factory/workshop/widgets/widgets.py": ["tests/test_toy_factory.py"],
                "tests/durations.json": ["tests/test_v22_1_fast_tests.py"],
                "upgrades/v2.1.0.toml": ["bin/tests/test_v2_0_0_versions.py"],
                "mail/templates/ruling.md": ["tests/test_v19_2_templates.py", "tests/test_v20_names.py"],
                "agents/millwright/charter.md": ["tests/test_v20_names.py", "tests/test_v19_7_step2.py"],
                "monitor/collector/mail_source.py": ["bin/tests/test_v20_halt_door.py", "monitor/tests/test_v20_public_port.py"],
                "bin/tests/test_a_new_one.py": ["tests/test_test_names.py", "tests/test_v22_1_fast_tests.py"],
                "bin/standing.py": ["bin/tests/test_v20_day.py"],
                "bin/tests/fakecli/claude": ["bin/tests/test_v19_2_forms.py", "bin/tests/test_v21_5_fill.py"],
                "bin/tests/day.py": ["bin/tests/test_v20_day.py", "bin/tests/test_v20_1_floor_reads.py"]}.items():
            with self.subTest(path):
                run, why = self.cover(path)
                self.assertIsNone(why)
                self.assertEqual(set(needs) - set(run), set())
                self.assertEqual(set(run_tests.CORE) - set(run), set(), "the core runs with everything")

    def test_a_test_helper_picks_every_file_that_imports_it_through_others_too(self):
        run, why = self.cover("bin/tests/test_fleetwatch.py")
        self.assertIsNone(why)
        self.assertIn("bin/tests/test_v21_5_fill.py", run, "through watched, test_v19_2_loop, ... : its fixture is that one's")

    def test_a_file_nothing_is_known_to_cover_picks_everything_and_says_which(self):
        for path in ("a-new-folder/thing.bin", "bin/zz_no_test_names_this.py", "zz-top.cfg"):
            run, why = self.cover("agents/trade/charter.md", path)
            self.assertIn(path, why)

    def test_the_core_and_the_folders_files_are_there(self):
        for rel in set(run_tests.CORE) | {f for fs in run_tests.COVERS.values() for f in fs} | set(run_tests.LONG):
            if rel.endswith(".py"):
                self.assertTrue(os.path.isfile(os.path.join(REPO, rel)), rel)


class Quick(Fixture):
    """K6: run_tests.py --changed, on a small repository."""

    def setUp(self):
        super().setUp()
        self.write("tests/test_one.py", OK)
        self.write("bin/tests/test_two.py", "import thing\n" + OK)
        self.write("bin/thing.py", "X = 1\n")
        self.write("odd.bin", "x\n")
        self.git("init", "-q", "-b", "main")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "start")
        self.write("result-of-this/ignored", "")
        self.write(".gitignore", ".test-run/\nresult.json*\nresult-of-this/\n__pycache__/\n")
        self.git("add", ".gitignore")
        self.git("commit", "-q", "-m", "ignore")
        self.base = self.git("rev-parse", "HEAD").strip()

    def git(self, *args):
        r = subprocess.run(["git", "-C", self.root, "-c", "user.name=t", "-c", "user.email=t@example.invalid"] + list(args),
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def quick(self, *args, base=None):
        env = dict(os.environ, TMPDIR=self.short_scratch(), PYTHONPATH=os.path.join(self.root, "bin"))
        with mock.patch.dict(run_tests.SUITES, clear=True), mock.patch.dict(os.environ, env):
            # the small tree has no other suite
            run_tests.SUITES.update((s, c) for s, c in ALL_SUITES.items() if s in ("kit", "bin"))
            out = io.StringIO()
            with mock.patch.object(run_tests.tempfile, "tempdir", self.short_scratch()):
                code = run_tests.main(["--root", self.root, "--json", self.json, "--changed", base or self.base]
                                      + list(args), out=out)
        return code, out.getvalue()

    def names(self):
        return sorted(p["name"] for p in self.result()["pieces"])

    def test_a_changed_module_runs_its_test_and_is_not_a_pass(self):
        self.write("bin/thing.py", "X = 2\n")
        code, out = self.quick()
        doc = self.result()
        self.assertEqual((code, self.names()), (0, ["bin:bin/tests/test_two.py"]), out)
        self.assertIs(doc["passed"], False, "whatever reads `passed` does not take a quick run for a full one")
        self.assertIs(doc["quick_passed"], True)
        self.assertEqual(doc["quick"]["left_out"], ["kit:tests/test_one.py"])
        self.assertIn("test files left out: kit:tests/test_one.py", out)
        self.assertNotRegex(out, r"(?m)^passed: yes")
        self.assertIn("not a full run", out)

    def test_committed_new_and_uncommitted_changes_all_count(self):
        self.write("bin/thing.py", "X = 2\n")
        self.git("commit", "-q", "-am", "a change")
        self.assertEqual((self.quick()[0], self.names()), (0, ["bin:bin/tests/test_two.py"]))
        self.write("tests/test_three.py", OK)
        self.assertEqual((self.quick()[0], self.names()), (0, ["bin:bin/tests/test_two.py", "kit:tests/test_three.py"]))

    def test_a_failure_in_a_quick_run_fails_it(self):
        self.write("tests/test_one.py", OK + "    def test_bad(self):\n        self.fail('no')\n")
        code, out = self.quick()
        self.assertEqual((code, self.result()["quick_passed"], self.result()["passed"]), (1, False, False), out)

    def test_its_failed_pieces_run_again_are_still_no_full_pass(self):
        """The second review of v22.1: a quick run's failure mended and run again with --failed read as passed."""
        self.write("tests/test_one.py", OK + "    def test_bad(self):\n        self.fail('no')\n")
        self.assertEqual(self.quick()[0], 1)
        self.write("tests/test_one.py", OK)
        out = io.StringIO()
        both = {s: ALL_SUITES[s] for s in ("kit", "bin")}
        with mock.patch.dict(run_tests.SUITES, both, clear=True), \
                mock.patch.object(run_tests.tempfile, "tempdir", self.short_scratch()):
            code = run_tests.main(["--root", self.root, "--json", self.json, "--failed"], out=out)
        doc = self.result()
        self.assertEqual((code, doc["passed"], doc["quick_passed"]), (0, False, True), out.getvalue())
        self.assertEqual(doc["quick"]["left_out"], ["bin:bin/tests/test_two.py"])
        self.assertIn("not a full run", out.getvalue())

    def test_a_file_nothing_covers_and_a_base_git_does_not_know_run_everything_and_say_why(self):
        self.write("odd.bin", "y\n")
        for base, why in ((None, "nothing is known to cover odd.bin"), ("no-such-commit", "cannot be told")):
            code, out = self.quick(base=base)
            self.assertEqual((code, self.names()), (0, ["bin:bin/tests/test_two.py", "kit:tests/test_one.py"]), out)
            self.assertIn("everything runs: ", out)
            self.assertIn(why, out)
            self.assertIs(self.result()["passed"], True, "it left nothing out")

    def test_nothing_it_goes_with(self):
        for args in (["--serial"], ["--suite", "kit"], ["--failed"], ["--file", "tests/test_one.py"]):
            self.assertEqual(self.quick(*args)[0], 2)
            self.assertEqual(self.result()["state"], "refused")


ALL_SUITES = dict(run_tests.SUITES)


class TheLine(InProcess):
    """K7: a test file over the line fails the run, by its recorded time or by a time no slow machine explains."""

    def took(self, **seconds):
        """Every piece of a run is taken to have needed these seconds ({test file's name: seconds}; 1.0 for another), so
        that no line here is near what a process really needs to start, on any machine."""
        class Timed(run_tests.Piece):
            @property
            def seconds(piece):
                ran = piece.status is not None or piece.result is not None or piece.code is not None
                return seconds.get(os.path.basename(piece.name).split(".")[0], 1.0) if ran else 0.0

            @seconds.setter
            def seconds(piece, measured):
                pass
        self.enterContext(mock.patch.object(run_tests, "Piece", Timed))

    def piece(self, name, seconds, recorded, status="ok"):
        p = run_tests.Piece("kit", "kit:" + name, ".", spec={}, recorded=recorded)      # here, what is committed
        p.seconds, p.status = seconds, status
        return p

    def over(self, *pieces, long=None):
        return [o[0] for o in run_tests.over_the_line(
            run_tests.by_file(pieces, {p.name: p.recorded for p in pieces if p.recorded is not None}), long or {})]

    def test_what_crosses_it(self):
        line = run_tests.LINE
        steady = [self.piece("tests/test_s%d.py" % n, 10.0, 10.0) for n in range(20)]
        for seconds, recorded, crossed in ((line - 1, line - 1, False), (line + 5, line + 5, True),
                                           (line * 1.5, line - 5, False),        # a slow moment, within the allowance
                                           (line * 2.5, line - 5, True), (line * 2.5, None, True), (line, None, False)):
            with self.subTest(seconds=seconds, recorded=recorded):
                name = "kit:tests/test_x.py"
                got = self.over(self.piece("tests/test_x.py", seconds, recorded), *steady)
                self.assertEqual(got, [name] if crossed else [])
        long = {"tests/test_x.py": "why"}
        self.assertEqual(self.over(self.piece("tests/test_x.py", 500, 500), long=long), [])

    def test_a_slow_machine_s_own_times_do_not_turn_its_next_run_red(self):
        """The review of v22.1: a run's times are kept in .test-run and were then read as the recorded ones."""
        self.write("tests/test_slow.py", OK)
        self.write("tests/durations.json", json.dumps({"kit:tests/test_slow.py": 20.0}))
        self.took(test_slow=45.0)
        for _ in range(3):
            code, out = self.main()
            self.assertEqual(code, 0, out)
        with open(os.path.join(self.root, ".test-run", "durations.json")) as h:
            self.assertEqual(json.load(h), {"kit:tests/test_slow.py": 45.0}, "over the line, and this machine's own")

    def test_a_slow_file_does_not_excuse_itself(self):
        """The second review of v22.1: the run's slowness counted the file it judged."""
        slow = self.piece("tests/test_x.py", 300, 5.0)
        self.assertEqual(self.over(slow), ["kit:tests/test_x.py"])
        self.assertEqual(self.over(slow, *[self.piece("tests/test_s%d.py" % n, 5.0, 5.0) for n in range(4)]),
                         ["kit:tests/test_x.py"])

    def test_record_judges_the_time_it_would_write(self):
        """The second review of v22.1: a time over the line was recorded from a green run, and then could not be put right
        by the same command, which failed on the old one."""
        path = self.write("tests/test_slow.py", OK)
        self.took(test_slow=45.0)
        seed = self.write("tests/durations.json", "{}")
        self.assertEqual(self.main("--file", path)[0], 0, "a slow moment")
        code, out = self.main("--file", path, "--record")
        with open(seed) as h:
            self.assertEqual((code, json.load(h)), (1, {}), out)
        self.took(test_slow=10.0)
        self.write("tests/durations.json", json.dumps({"kit:tests/test_slow.py": 45.0}))
        code, out = self.main("--file", path, "--record")
        with open(seed) as h:
            self.assertEqual(json.load(h), {"kit:tests/test_slow.py": 10.0}, out)
        self.assertEqual(code, 0, out)

    def test_a_file_s_classes_count_together(self):
        a, b = self.piece("tests/test_x.py::A", 20, 20.0), self.piece("tests/test_x.py::B", 20, 20.0)
        self.assertEqual(self.over(a, b), ["kit:tests/test_x.py"])

    def test_a_busy_server_does_not_turn_it_red(self):
        busy = [self.piece("tests/test_s%d.py" % n, 40.0, 10.0) for n in range(20)]     # all of it four times as slow
        self.assertEqual(self.over(self.piece("tests/test_x.py", run_tests.LINE * 4, run_tests.LINE - 5), *busy), [])

    def test_a_file_over_it_fails_the_run_and_runs_again_under_failed(self):
        self.write("tests/test_slow.py", OK)
        self.write("tests/test_ok.py", OK)
        self.took(test_slow=90.0)
        code, out = self.main()
        self.assertEqual(code, 1, out)
        self.assertIn("FAILED kit:tests/test_slow.py", out)
        self.assertIn("name it in run_tests.py's LONG", out)
        self.assertIs(self.result()["passed"], False)
        self.main("--failed")
        self.assertEqual([p["name"] for p in self.result()["pieces"]], ["kit:tests/test_slow.py"])
        self.enterContext(mock.patch.dict(run_tests.LONG, {"tests/test_slow.py": "it waits"}))
        self.assertEqual(self.main()[0], 0)

    def test_the_result_gives_the_total_the_slowest_and_the_change(self):
        self.write("tests/test_ok.py", OK)
        self.write("tests/durations.json", json.dumps({"kit:tests/test_ok.py": 0.01}))
        code, out = self.main()
        doc = self.result()
        self.assertEqual(code, 0, out)
        self.assertEqual([r["file"] for r in doc["slowest"]], ["kit:tests/test_ok.py"])
        self.assertGreater(doc["work"]["seconds"], 0)
        self.assertRegex(out, r"(?m)^work: \d+s in 1 test files \(\+\d+% on the recorded 0s\)|^work: \d+s in 1 test files; ")
        self.assertRegex(out, r"(?m)^slowest: kit:tests/test_ok.py")

    def test_record_writes_the_times_and_only_of_what_ran(self):
        self.write("tests/test_ok.py", OK)
        self.write("tests/test_other.py", OK)
        seed = os.path.join(self.root, "tests", "durations.json")
        with open(seed, "w") as h:
            json.dump({"kit:tests/test_gone.py": 9.0, "bin:bin/tests/test_b.py": 8.0, "kit:tests/test_ok.py::X": 7.0}, h)
        code, out = self.main("--record", "--file", os.path.join(self.root, "tests", "test_ok.py"))
        self.assertEqual(code, 0, out)
        with open(seed) as h:
            got = json.load(h)
        self.assertEqual(sorted(got), ["bin:bin/tests/test_b.py", "kit:tests/test_gone.py", "kit:tests/test_ok.py"])

    def test_record_of_one_file_keeps_the_others_when_no_suite_is_named(self):
        """Found by the first release to use it: with no --suite, --file read as a run of everything."""
        self.write("tests/test_ok.py", OK)
        self.write("bin/tests/test_b.py", OK)
        seed = self.write("tests/durations.json", json.dumps({"bin:bin/tests/test_b.py": 8.0, "bin:bin/tests/test_c.py": 7.0}))
        both = {s: ALL_SUITES[s] for s in ("kit", "bin")}

        def times(*args):
            with mock.patch.dict(run_tests.SUITES, both, clear=True), mock.patch("sys.stdout", io.StringIO()):
                self.assertEqual(run_tests.main(["--root", self.root, "--json", self.json, "--record"] + list(args)), 0)
            with open(seed) as h:
                return sorted(json.load(h))
        one = times("--file", os.path.join(self.root, "tests", "test_ok.py"))
        self.assertEqual(one, ["bin:bin/tests/test_b.py", "bin:bin/tests/test_c.py", "kit:tests/test_ok.py"])
        self.assertEqual(times(), ["bin:bin/tests/test_b.py", "kit:tests/test_ok.py"])


class TheRecordedTimes(unittest.TestCase):
    def has_a_test(self, path):
        """Two hold none: one gathers the hooks' tests, and one only says where its retired ones went."""
        with open(path, encoding="utf-8") as h:
            return "    def test" in h.read()

    def test_every_test_file_has_one_and_every_one_a_test_file(self):
        with open(os.path.join(REPO, run_tests.SEED), encoding="utf-8") as h:
            seed = json.load(h)
        have = {k.split("::")[0] for k in seed}
        want = {"%s:%s" % (s, os.path.relpath(f, REPO)) for s, pattern in (
            ("kit", "tests/test*.py"), ("kit", "hooks/*/tests/test_*.py"), ("kit", "hooks/tests/test_*.py"),
            ("bin", "bin/tests/test*.py"), ("monitor", "monitor/tests/test*.py"))
            for f in glob.glob(os.path.join(REPO, pattern)) if self.has_a_test(f)}
        want |= {"fence:" + g for g in run_tests.fence_listing(REPO, sys.executable)["groups"]} | {"pages:whole", "mod:whole"}
        fix = "`python3 run_tests.py --file <the file> --record` writes a new file's time"
        self.assertEqual((sorted(want - have), sorted(have - want)), ([], []), fix)

    def test_none_is_over_the_line_but_the_named(self):
        with open(os.path.join(REPO, run_tests.SEED), encoding="utf-8") as h:
            seed = json.load(h)
        files = {}
        for k, v in seed.items():
            files[k.split("::")[0]] = files.get(k.split("::")[0], 0) + v
        self.assertEqual(sorted(f for f, v in files.items() if v > run_tests.LINE and f.split(":", 1)[1] not in run_tests.LONG),
                         [])
        self.assertLessEqual(len(run_tests.LONG), 16, "a short list")
        self.assertTrue(all(len(why) > 10 for why in run_tests.LONG.values()))


class WhatGitHubRuns(unittest.TestCase):
    """K6: a pull request gets the quick run on one Python, the history and the secrets; the full run, on both, is for a
    push to main and by hand."""

    def setUp(self):
        with open(os.path.join(REPO, ".github", "workflows", "ci.yml"), encoding="utf-8") as h:
            self.ci = h.read()

    def job(self, name):
        return re.search(r"^  %s:\n(.*?)(?=^  [a-z][\w-]*:\n|\Z)" % name, self.ci, re.S | re.M).group(1)

    def test_a_pull_request_still_runs_the_server_s_secret_tests_and_hides_no_skip(self):
        """The review of v22.1: with no mcp and no --skips-fail, a leak of the secret into the log would pass here."""
        quick, full = self.job("quick"), self.job("tests")
        step = re.search(r"mcp==[\d.]+.*?tests\.test_v20_mcp_log.*?grep -q \"skipped\"", full, re.S)
        again = re.search(r"mcp==[\d.]+.*?tests\.test_v20_mcp_log.*?grep -q \"skipped\"", quick, re.S)
        self.assertEqual(again and " ".join(again.group(0).split()), " ".join(step.group(0).split()))
        self.assertIn("--skips-fail", quick)
        allowed = lambda job: set(re.findall(r'--allow-skip "([^"=]+)=', job))  # noqa: E731
        self.assertEqual(allowed(quick) - allowed(full), set())
        self.assertFalse([a for a in allowed(quick) if "v19_7" in a or "v20_1_release" in a], "it has the history")

    def test_the_two_runs(self):
        quick, full = self.job("quick"), self.job("tests")
        self.assertIn("github.event_name == 'pull_request'", quick)
        self.assertIn("--changed", quick)
        self.assertNotIn("matrix", quick)
        self.assertIn("github.event_name != 'pull_request'", full)
        self.assertNotIn("--changed", full)
        self.assertIn('python: ["3.11", "3.12"]', full)
        self.assertIn("workflow_dispatch", self.ci)
        for name in ("history", "secrets"):
            self.assertNotIn("if: github", self.job(name).split("steps:")[0])

    def test_the_base_reaches_the_command_as_a_variable_and_never_as_text_in_it(self):
        quick = self.job("quick")
        for block in re.findall(r"run: \|\n((?:          .*\n|\s*\n)+)", quick):
            self.assertNotIn("${{", block)


if __name__ == "__main__":
    unittest.main()
