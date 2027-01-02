"""v2.0.0 (part 6, K3): what stands in a space's folder when its suite runs, and pytest runs that end early or run twice (bin/takein.py,
testing/factory_outcomes.py)."""
import contextlib
import os
import shutil
import sys
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v2_0_0_takein_suites as S  # noqa: E402
import takein  # noqa: E402
from test_v2_0_0_takein import conformance, git, put, task  # noqa: E402


class TheFolders(S.SuiteBase):
    PYTEST = "%s -m pytest -q" % sys.executable

    def space(self, files, test=PYTEST, more=""):
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "%s"\n%s' % (test, more))
        return config, self.repo(config.spaces["store"]["dir"], files)

    def run_it(self, config):
        return takein.run_suite(config, "store", config.spaces["store"])

    def test_its_modules_are_found_where_a_merge_finds_them(self):
        got = self.run_it(self.space({"src/store.py": "ONE = 1\n", "tests/test_store.py": "import store\ndef test_a(): assert store.ONE == 1\n"})[0])
        self.assertEqual((got["exit"], [t["how"] for t in got["tests"].values()], got.get("held")), (0, ["passed"], None), got)

    def test_a_run_that_no_merge_would_count_proves_nothing(self):
        body = {"store.py": "", "test_store.py": "def test_a(): pass\n"}
        config, at = self.space(body)
        got = self.run_it(config)
        self.assertEqual((got["tests"], takein.told(got)), ({}, False))
        self.assertIn("its run does not count: it loaded none of store's modules (store)", got["held"])
        installed = os.path.join(self.tmp, "installed")
        put(installed, "store.py", "")
        put(at, "test_store.py", "import sys\nsys.path.insert(0, %r)\nimport store\ndef test_a(): pass\n" % installed)
        git(at, "commit", "-qam", "x")
        self.assertIn("not from the copy", self.run_it(config)["held"])

    def test_a_pytest_begun_with_a_path_of_its_own_runs_as_at_a_merge(self):
        """The kit's plugin is not found there, and is not asked for: green, with no test told apart."""
        for command, run in (("%s run.py" % sys.executable, "import os, subprocess, sys\nsys.exit(subprocess.run([sys.executable, '-m', 'pytest', '-q'], env=dict(os.environ, PYTHONPATH='src')).returncode)\n"),
                             ("%s run.py" % sys.executable, "import os, pytest, subprocess, sys\nsys.exit(subprocess.run([sys.executable, '-m', 'pytest', '-q'], env=dict(os.environ, PYTHONPATH='src')).returncode)\n"),
                             ("%s -c 1 && PYTHONPATH=src %s -m pytest -q" % (sys.executable, sys.executable), "")):
            with self.subTest(command=command):
                shutil.rmtree(os.path.join(self.root, "shop"), ignore_errors=True)
                config, _ = self.space({"test_x.py": "def test_a(): pass\n", "run.py": run}, test=command, more="source = []\n")
                got = self.run_it(config)
                self.assertEqual((got["exit"], got.get("blind")), (0, True), got)
                done = {"requirements": {}, "pile": [], "vault": [], "suites": {"store": got}}
                takein.judge(config, done)
                self.assertIn("PYTHONPATH=<folder>:$PYTHONPATH", done["pile"][0]["why"])

    def test_a_test_that_came_while_the_suite_ran_is_none_of_that_run(self):
        self.older(**self.BUILT)
        config, at = self.space({"test_x.py": "import pytest\n@pytest.mark.req('clock-t2-r1')\ndef test_a(): pass\n"})
        takein.take(config, self.old)

        def run(c, name, s):
            got = takein.run_suite(c, name, s)
            put(at, "test_y.py", "import pytest\n@pytest.mark.req('clock-t2-r1')\ndef test_b(): pass\nID = 'x'\n@pytest.mark.req(ID)\ndef test_c(): pass\n")
            git(at, "add", "test_y.py")
            git(at, "commit", "-qm", "merged meanwhile")
            return got
        takein.suites(config, run=run)
        got = takein.read(config.vault_dir)
        self.assertEqual((got["requirements"]["clock-store-r1"]["state"], [x for x in got["pile"] if x["kind"] == "suite"]), ("proven", []))

    def test_what_a_suite_printed_is_in_its_log_and_not_on_the_board(self):
        """A test that fails may print a password, and the board is in git."""
        import copies
        self.older(**self.BUILT)
        word = "hunter" + "2"
        for files in {"test_x.py": "def test_a():\n    v = open('.env').read()\n    assert v == 'x'\n"}, {
                "test_x.py": "import pytest\nV = open('.env').read().strip()\n@pytest.mark.req('clock-t2-r1')\n@pytest.mark.parametrize('v', [V, V + '[a]::b', 'c'])\ndef test_a(v): assert 'c' == v\n"}, {"conftest.py": "raise RuntimeError(open('.env').read())\n"}:
            with self.subTest(files=sorted(files)):
                shutil.rmtree(self.root, ignore_errors=True)
                config, at = self.space(dict(files, **{".gitignore": ".env\n"}))
                put(at, ".env", "WORD=%s\n" % word)
                takein.take(config, self.old)
                said = takein.suites(config)
                with open(copies.suite_log(config, "store")) as h:
                    self.assertIn(word, h.read())
                self.assertNotIn(word, str(said) + str(takein.read(config.vault_dir)) + git(config.vault_dir, "log", "-p"))
        self.assertEqual(takein.read(config.vault_dir)["pile"][0]["why"], "its suite did not run (exit 4), as %s says" % copies.suite_log(config, "store"))

    def test_a_run_and_then_another_with_a_path_of_its_own(self):
        config, _ = self.space({"a/test_x.py": "def test_a(): pass\n", "b/test_y.py": "def test_b(): pass\n", "run.py": "import os, pytest, subprocess, sys\npytest.main(['-q', 'a'])\n"
                                "sys.exit(subprocess.run([sys.executable, '-m', 'pytest', '-q', 'b'], env=dict(os.environ, PYTHONPATH='src')).returncode)\n"}, test="%s run.py" % sys.executable, more="source = []\n")
        got = self.run_it(config)
        self.assertEqual((got["exit"], list(got["tests"])), (0, ["a/test_x.py::test_a"]))

    def test_a_pytest_that_a_test_runs_in_its_own_process(self):
        config, _ = self.space({"conftest.py": "pytest_plugins = 'pytester'\n", "test_x.py": (
            "def test_a(pytester):\n    pytester.makepyfile('def test_in(): assert 0\\nimport nothing_of_that_name')\n    assert pytester.runpytest_inprocess().ret == 2\ndef test_b(): pass\n")})
        got = self.run_it(config)
        self.assertEqual(({n: t["how"] for n, t in got["tests"].items()}, got["ended"]), ({"test_x.py::test_a": "passed", "test_x.py::test_b": "passed"}, True))

    def test_what_a_test_was_given_is_a_number_in_its_name(self):
        config, _ = self.space({"test_x.py": "import pytest\n@pytest.mark.parametrize('v', ['b', 'a'])\ndef test_a(v): assert v == 'a'\n"})
        self.assertEqual({n: t["how"] for n, t in self.run_it(config)["tests"].items()}, {"test_x.py::test_a[1]": "passed", "test_x.py::test_a[2]": "failed"})

    def test_a_command_that_asks_pytest_its_version_first(self):
        config, _ = self.space({"test_x.py": "def test_a(): pass\n"}, test="%s -m pytest --version && %s" % (sys.executable, self.PYTEST))
        self.assertTrue(takein.told(self.run_it(config)))

    def test_a_reason_is_the_same_each_time(self):
        config, at = self.space({"store.py": "", "test_x.py": "import os, sys\nhere = os.environ['TMPDIR']\nopen(here + '/store.py', 'w').close()\nsys.path.insert(0, here)\nimport store\ndef test_a(): pass\n"})
        first = self.run_it(config)["held"]
        self.assertIn("not from the copy", first)
        self.assertEqual(first, self.run_it(config)["held"])

    def test_little_room_on_the_disk_and_a_test_that_fails(self):
        import versions
        config, at = self.space({"test_x.py": "def test_a(): assert 0\ndef test_b(): pass\n"})
        with mock.patch.object(versions, "is_full", lambda *where: True):
            self.assertEqual(sorted(t["how"] for t in self.run_it(config)["tests"].values()), ["failed", "passed"])
            put(at, "test_x.py", "def test_a(): raise OSError(28, 'No space left on device')\n")
            git(at, "commit", "-qam", "x")
            self.assertEqual(self.run_it(config)["held"], versions.FULL)

    def test_what_stands_in_its_folder_is_neither_run_nor_changed(self):
        """It runs the branch as committed, and what it writes over is a copy's: a merge refuses a folder with changes in no commit."""
        import merging
        config, at = self.space({".gitignore": "local_store.py\n.env\n", "made.txt": "1", "test_x.py": "import os\ndef test_a():\n    open('made.txt', 'w').write('2')\n    assert os.path.exists('.env')\n"})
        put(at, ".env", "A=1\n")
        got = self.run_it(config)
        self.assertEqual((got["exit"], got["commit"]), (0, git(at, "rev-parse", "HEAD")[:12]), got)
        self.assertIsNone(merging.not_as_committed(config.spaces["store"]))
        put(at, "test_x.py", "def test_a(): assert 0\n")
        put(at, "test_new.py", "def test_b(): assert 0\n")
        git(at, "checkout", "-q", "-b", "wip")
        self.assertEqual({n: x["how"] for n, x in self.run_it(config)["tests"].items()}, {"test_x.py::test_a": "passed"})
        git(at, "checkout", "-q", "-f", "main")
        put(at, "local_store.py", "")
        put(at, "test_x.py", "import local_store\ndef test_a(): pass\n")
        git(at, "commit", "-qam", "x")
        self.assertEqual(self.run_it(config)["tests"], {}, "no checkout of it has that module")

    def test_a_space_with_nothing_in_it_yet_is_nothing_to_sort(self):
        import startcheck
        self.older(**self.BUILT)
        for test in "touch ran", "":
            with self.subTest(test=test):
                shutil.rmtree(self.root, ignore_errors=True)
                config = self.config('[spaces.store]\nroom = "shop"\n[spaces.ledger]\nroom = "shop"\n' + ('test = "%s"\n' % test if test else ""))
                config.spaces["store"]["test"] = test or None
                self.repo(config.spaces["store"]["dir"], {"CLAUDE.md": "Its page.\n"})
                os.makedirs(config.spaces["ledger"]["dir"])
                git(config.spaces["ledger"]["dir"], "init", "-q", "-b", "main")
                takein.take(config, self.old)
                said = takein.suites(config)
                got = takein.read(config.vault_dir)
                self.assertEqual([x for x in got["pile"] if x["kind"] == "suite"], [])
                self.assertEqual([x["requirements"] for x in got["pile"]], [["clock-store-r1"], ["clock-store-r2"]], "no suite stands for them")
                self.assertIn("store: nothing in it yet but its page", said)
                self.assertEqual(startcheck._red(got), [])
                if test:                          # its code came since
                    put(config.spaces["store"]["dir"], "test_x.py", "import pytest\n@pytest.mark.req('clock-t2-r1')\ndef test_a(): pass\n")
                    git(config.spaces["store"]["dir"], "add", "test_x.py")
                    git(config.spaces["store"]["dir"], "commit", "-qm", "x")
                    config.spaces["store"]["test"] = self.PYTEST
                    takein.suites(config)
                    self.assertEqual(takein.read(config.vault_dir)["requirements"]["clock-store-r1"]["state"], "proven")

    def test_a_space_that_cannot_be_copied_and_a_submodule(self):
        config, at = self.space({"test_x.py": "import lib.conf\ndef test_a(): pass\n"})
        lib = self.repo(os.path.join(self.root, "lib"), {"conf.py": "1\n"})
        git(at, "-c", "protocol.file.allow=always", "submodule", "--quiet", "add", lib, "lib")
        git(at, "commit", "-qm", "its part")
        self.assertEqual([t["how"] for t in self.run_it(config)["tests"].values()], ["passed"])
        config.spaces["store"]["branch"] = "gone"
        self.assertIn("no copy of store could be made", self.run_it(config)["held"])

    def test_an_environment_of_the_owner_s_own_is_found_where_conda_keeps_it(self):
        import fleetagent
        import merging
        config, there = self.space({"x": "x"})[0], os.path.join(self.tmp, "conda", "envs", "shop-env")
        os.makedirs(there)
        config.agents["shop"]["env"] = "shop-env"
        with mock.patch.object(config.__class__, "env_name", lambda self, stem: "shop-env"), mock.patch.object(fleetagent, "conda_folders", lambda: {"shop-env": there}):
            self.assertEqual(merging._surroundings(config, "store")["CONDA_PREFIX"], there)

    def test_one_process_that_runs_pytest_twice(self):
        for first, second, how, ended in ((True, False, "failed", True), (False, True, "failed", True), (False, False, "passed", True), ("stop", False, "passed", False)):
            with self.subTest(first=first, second=second):
                shutil.rmtree(os.path.join(self.root, "shop"), ignore_errors=True)
                self.repo(os.path.join(self.root, "shop", "store"), {
                    "test_x.py": "import os, pytest\n@pytest.mark.req('clock-t2-r1')\ndef test_a():\n    now = os.environ['NOW']\n    if now == 'stop': pytest.exit('x', 3)\n    assert now != 'True'\n",
                    "run.py": "import os, pytest\nfor now in %r:\n    os.environ['NOW'] = now\n    pytest.main(['-q', '-p', 'no:cacheprovider'])\n" % ([str(first), str(second)],)})
                config = self.config('[spaces.store]\nroom = "shop"\ntest = "%s run.py"\nsource = []\n' % sys.executable)
                got = takein.run_suite(config, "store", config.spaces["store"])
                self.assertEqual(([t["how"] for t in got["tests"].values()], got["ended"]), ([how], ended))

    def test_one_run_that_holds_a_test_twice_and_one_that_breaks_off_unheard(self):
        twice = "def pytest_collection_modifyitems(items):\n    items *= 2\n"
        off = "import os, pytest\npytest.main(['-q'])\nos.environ['OFF'] = '1'\npytest.main(['-q'])\n"
        for name, conf, body, run, how, ended in (
                ("twice", twice, "N = []\n@pytest.mark.req('clock-t2-r1')\ndef test_a():\n    N.append(1)\n    assert len(N) > 1\n", "import pytest\npytest.main(['-q'])\n", "failed", True),
                ("off", "import os\ndef pytest_collection():\n    if 'OFF' in os.environ: os._exit(0)\n", "@pytest.mark.req('clock-t2-r1')\ndef test_a(): pass\n", off, "passed", False)):
            with self.subTest(name):
                shutil.rmtree(os.path.join(self.root, "shop"), ignore_errors=True)
                self.repo(os.path.join(self.root, "shop", "store"), {"conftest.py": conf, "test_x.py": "import pytest\n" + body, "run.py": run})
                config = self.config('[spaces.store]\nroom = "shop"\ntest = "%s run.py"\nsource = []\n' % sys.executable)
                got = takein.run_suite(config, "store", config.spaces["store"])
                self.assertEqual(([t["how"] for t in got["tests"].values()], got["ended"]), ([how], ended))

    def test_a_test_whose_clean_up_ends_the_run_has_not_passed(self):
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "%s -m pytest -q"\n' % sys.executable)
        self.repo(os.path.join(self.root, "shop", "store"), {"test_x.py": "import os, pytest\n@pytest.fixture\ndef x():\n    yield\n    os._exit(3)\n"
                                                             "@pytest.mark.req('clock-t2-r1')\ndef test_a(x): pass\n"})
        got = takein.run_suite(config, "store", config.spaces["store"])
        self.assertEqual((got["tests"], got["left"]), ({}, {"test_x.py::test_a": ["clock-t2-r1"]}))


class HowASuiteEnds(S.SuiteBase):
    def test_a_suite_is_nobody_in_the_factory_and_nothing_it_detached_outlives_it(self):
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "%s -m pytest -q"\n' % sys.executable)
        self.repo(os.path.join(self.root, "shop", "store"), {"test_x.py": (
            "import os, subprocess, sys\nsys.path.insert(0, %r)\ndef test_a():\n    import fleetlib\n    open(%r, 'w').write('%%s %%s' %% (fleetlib.under_a_space(), 'CLAUDECODE' in os.environ))\n"
            "    open(%r, 'w').write(str(subprocess.Popen(['sleep', '600'], start_new_session=True).pid))\n" % (os.path.join(takein.KIT, "bin"), os.path.join(self.tmp, "said"), os.path.join(self.tmp, "pid")))})
        got = takein.run_suite(config, "store", config.spaces["store"])
        self.assertEqual([t["how"] for t in got["tests"].values()], ["passed"])
        with open(os.path.join(self.tmp, "said")) as h, open(os.path.join(self.tmp, "pid")) as p:
            self.assertEqual(h.read(), "True True")
            self.assertFalse(os.path.exists("/proc/%s" % p.read()))

    def test_what_a_suite_leaves_running_and_the_plugins_of_its_own_tests(self):
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "sleep 600 & echo $! > %s; PYTEST_PLUGINS=mine %s -m pytest -q"\n' % (os.path.join(self.tmp, "pid"), sys.executable))
        self.repo(os.path.join(self.root, "shop", "store"), {
            "mine.py": "import pytest\n@pytest.fixture\ndef there(): return 1\n",
            "test_x.py": "import subprocess, sys\ndef test_a(tmp_path):\n    p = tmp_path / 'test_in.py'\n    p.write_text('def test_in(there): pass')\n"
                         "    assert subprocess.run([sys.executable, '-m', 'pytest', str(p)]).returncode == 0\n"})
        self.assertEqual(takein.run_suite(config, "store", config.spaces["store"])["tests"]["test_x.py::test_a"]["how"], "passed")
        with open(os.path.join(self.tmp, "pid")) as h:
            pid = h.read().strip()
        with contextlib.suppress(FileNotFoundError), open("/proc/%s/stat" % pid) as h:
            self.assertEqual(h.read().split()[2], "Z", "it is over")

    def test_a_suite_that_breaks_off_is_one_thing(self):
        for code, tagged, n in ((139, [], 1), (1, ["clock-t2-r2"], 1), (1, [], 2)):
            with self.subTest(code=code, tagged=tagged):
                shutil.rmtree(self.root, ignore_errors=True)
                if not os.path.exists(os.path.join(self.old, "Board/record/tasks")):
                    self.older(tasks=[task("clock-t2", "clock-g1", reqs=[("One.", ["clock-store-r1"]), ("Two.", ["clock-store-r2"])])], more=[
                        ("Conformance/clock-t2.md", conformance("clock-t2", [("clock-t2-r%d" % i, "t.py::x", "passing", "abc1234") for i in (1, 2)]))])
                config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
                takein.take(config, self.old)
                with mock.patch.object(takein, "_tags", lambda c, only=None, at=None: {t: ["t.py::a"] for t in tagged}):
                    takein.suites(config, run=lambda c, name, s: {"commit": "a", "exit": code, "tests": {
                        "t": {"tags": ["clock-t2-r1"], "how": "passed"}, "u": {"tags": [], "how": "failed"}}})
                pile = takein.read(config.vault_dir)["pile"]
                self.assertEqual(len(pile), n, pile)
                self.assertEqual(pile[-1]["requirements"], ["clock-store-r2"])

    def test_what_the_vault_s_own_check_proved_and_a_test_of_it_left_out(self):
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
        self.older(**self.BUILT)
        takein.take(config, self.old)
        done = takein.read(config.vault_dir)
        done["requirements"]["clock-store-r1"].update(check=True, state="proven", needs=[])
        done["suites"] = {"store": {"commit": "a", "exit": 0, "ended": True, "tests": {"t": {"tags": [], "how": "passed"}}, "left": {"t.py::slow": ["clock-store-r1"]}}}
        takein.judge(config, done)
        self.assertEqual(done["requirements"]["clock-store-r1"]["state"], "not proven")

    def test_a_halt_ends_the_one_that_runs(self):
        import restarts
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "sleep 600"\n')
        self.repo(os.path.join(self.root, "shop", "store"), {"x": "x"})
        began = time.monotonic()
        with mock.patch.object(takein, "LOOK", 0.2), mock.patch.object(restarts, "no_start", lambda c: "the factory is halted"):
            with self.assertRaisesRegex(takein.Wrong, "store was stopped"):
                takein.run_suite(config, "store", config.spaces["store"])
        self.assertLess(time.monotonic() - began, 20)

    def test_a_halt_ends_them(self):
        import restarts
        self.older(**self.BUILT)
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n[spaces.ledger]\nroom = "shop"\ntest = "x"\n')
        takein.take(config, self.old)
        ran = []
        with mock.patch.object(restarts, "no_start", lambda c: "the factory is halted" if ran else None), self.assertRaisesRegex(takein.Wrong, "halted.*from store"):
            takein.suites(config, run=lambda c, name, s: ran.append(name) or {"commit": "a", "exit": 0, "tests": {}})
        self.assertEqual((ran, list(takein.read(config.vault_dir)["suites"])), (["ledger"], ["ledger"]))

    def test_what_the_vault_s_check_proved_and_what_was_failing(self):
        for passes in (False, True):
            with self.subTest(passes=passes):
                shutil.rmtree(self.root, ignore_errors=True)
                if not passes:
                    self.older(tasks=[task("clock-t2", "clock-g1", reqs=[("One.", ["clock-store-r1"]), ("Two.", ["clock-store-r2"], ["  check:: vault"])])], more=[
                        ("Conformance/clock-t2.md", conformance("clock-t2", [("clock-t2-r1", "t.py::x", "failing", "abc1234"), ("clock-t2-r2", "", "passing", "abc1234")]))])
                config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
                takein.take(config, self.old)
                self.assertEqual([p["id"] for p in takein.read(config.vault_dir)["pile"]], ["clock-store-r1"])
                takein.suites(config, run=lambda c, name, s: {"commit": "a", "exit": 0, "tests": {
                    "t": {"tags": ["clock-t2-r1"] if passes else [], "how": "passed"}}})
                got = takein.read(config.vault_dir)
                self.assertEqual(got["requirements"]["clock-store-r2"]["state"], "proven")
                self.assertEqual([p["id"] for p in got["pile"]], [] if passes else ["clock-store-r1"])

    def test_no_test_command(self):
        _, said, got = self.ran(command=None)
        self.assertIn("no test command", said[0])
        self.assertEqual([p["id"] for p in got["pile"]], ["suite of store"])

    def test_one_that_does_not_end(self):
        self.older()
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "sleep 600 & sleep 600"\n')
        self.repo(os.path.join(self.root, "shop", "store"), {"x": "x"})
        began = time.monotonic()
        got = takein.run_suite(config, "store", config.spaces["store"], seconds=1)
        self.assertLess(time.monotonic() - began, 20)
        self.assertIsNone(got["exit"])


if __name__ == "__main__":
    unittest.main()
