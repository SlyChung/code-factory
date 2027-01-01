"""v2.0.0 (part 6, K3): each space's suite, run once after a project is taken in, and what it says of each requirement (bin/takein.py,
testing/factory_outcomes.py)."""
import contextlib
import json
import os
import shutil
import subprocess
import sys
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v2_0_0_takein as K  # noqa: E402
import takein  # noqa: E402
from test_v2_0_0_takein import git, put, task, conformance  # noqa: E402


class TheSuites(K.Base):
    TESTS = ("import pytest\n@pytest.mark.req('clock-t2-r1')\ndef test_one():\n    pass\n@pytest.mark.req('clock-store-r3')\ndef test_full():\n    assert %s\n"
             "def test_untagged():\n    assert %s\n")

    def repo(self, at, files):
        os.makedirs(at)
        git(at, "init", "-q", "-b", "main")
        for rel, text in files.items():
            put(at, rel, text)
        git(at, "add", ".")
        git(at, "commit", "-qm", "x")
        return at

    def ran(self, full="True", untagged="True", command="%s -m pytest -q" % sys.executable, tasks=(), body=None):
        self.older(tasks=self.BUILT["tasks"] + list(tasks), more=self.BUILT["more"])
        repo = os.path.join(self.root, "shop", "store")
        os.makedirs(repo)
        git(repo, "init", "-q", "-b", "main")
        put(repo, "test_store.py", body or self.TESTS % (full, untagged))
        put(repo, "pytest.ini", "[pytest]\nmarkers =\n    req: x\n")
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "x")
        config = self.config('[spaces.store]\nroom = "shop"\n' + ("test = '%s'\n" % command if command else ""))
        takein.take(config, self.old)
        said = takein.suites(config)
        got = takein.read(config.vault_dir)
        self.assertEqual(git(config.vault_dir, "status", "--porcelain"), "")
        return config, said, got

    @classmethod
    def setUpClass(cls):
        try:
            import pytest  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("pytest is not importable")

    def test_a_test_that_puts_its_own_open_and_an_at_in_a_folder(self):
        config = self.config("")
        s = {"dir": self.repo(os.path.join(self.root, "shop", "store"), {
            "pkg@1/test_x.py": "import builtins, os, pytest\n@pytest.mark.req('clock-t2-r1')\ndef test_a(monkeypatch):\n    def no(*a, **k): raise OSError('disk full')\n"
                               "    monkeypatch.setattr(builtins, 'open', no); monkeypatch.setattr(os, 'open', no); monkeypatch.setattr(os, 'write', no)\n"
                               "def test_b(): assert 0\n"
                               "def test_c():\n    import factory_outcomes\n    os.close(factory_outcomes.FILE[0])\ndef test_d(): pass\n"}), "branch": "main", "test": "%s -m pytest -q -p no:cacheprovider" % sys.executable, "room": "shop"}
        got = takein.run_suite(config, "store", s)
        self.assertEqual({n: t["how"] for n, t in got["tests"].items()}, {"pkg@1/test_x.py::test_" + n: how for n, how in (
            ("a", "passed"), ("b", "failed"), ("c", "passed"), ("d", "passed"))}, got["said"])
        self.assertTrue(got["ended"])

    def test_what_passes_with_a_proving_tag_is_proven_here(self):
        config, said, got = self.ran()
        self.assertEqual({r: x["state"] for r, x in got["requirements"].items()}, {
            "clock-store-r1": "proven", "clock-store-r2": "proven", "clock-store-r3": "proven", "clock-ledger-r1": "not proven", "p1-clock-r1": "not proven"})
        self.assertEqual(got["requirements"]["clock-store-r3"]["here"], ["store: test_store.py::test_full"])
        self.assertIn("store: 3 passed, 0 failed", said[0])
        self.assertEqual(got["pile"], [])
        with mock.patch.object(takein, "run_suite", side_effect=AssertionError("once")):
            self.assertEqual(takein.suites(config), said)

    def test_two_spaces_one_of_which_does_not_run(self):
        self.older(tasks=[task("clock-t2", "clock-g1", reqs=[("One.", ["clock-store-r1"]), ("Two.", ["clock-store-r2"])])], more=[
            ("Conformance/clock-t2.md", conformance("clock-t2", [("clock-t2-r%d" % n, "t.py::x", "passing", "abc1234") for n in (1, 2)]))])
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n[spaces.ledger]\nroom = "shop"\ntest = "x"\n')
        takein.take(config, self.old)
        ran = {"store": {"commit": "a", "exit": 0, "said": "", "tests": {"t": {"tags": ["clock-t2-r1"], "how": "passed"}}},
               "ledger": {"commit": "b", "exit": 2, "said": "no", "tests": {}}}
        takein.suites(config, run=lambda c, name, s: ran[name])
        self.assertEqual([(p["id"], p["requirements"]) for p in takein.read(config.vault_dir)["pile"]], [("suite of ledger", ["clock-store-r2"])])

    def test_one_of_its_tests_passed_and_the_run_broke_off(self):
        self.older(**self.BUILT)
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
        takein.take(config, self.old)
        with mock.patch.object(takein, "_tags", lambda c, only=None: {"clock-t2-r1": ["t.py::a", "t.py::b"]}):
            takein.suites(config, run=lambda c, name, s: {"commit": "a", "exit": None, "said": "", "tests": {"t": {"tags": ["clock-t2-r1"], "how": "passed"}}})
        got = takein.read(config.vault_dir)
        self.assertEqual(got["requirements"]["clock-store-r1"]["why"], "not every test of it was run")
        self.assertEqual([p["requirements"] for p in got["pile"]], [["clock-store-r1", "clock-store-r2"]])

    def test_a_test_the_command_leaves_out_and_a_command_with_an_exit_of_its_own(self):
        body = ("import pytest\n@pytest.mark.req('clock-t2-r1')\n@pytest.mark.parametrize('n', [1, 2])\ndef test_one(n): pass\ndef test_untagged(): assert 0\n%s"
                "class TestTwo:\n    @pytest.mark.slow\n    @pytest.mark.req('clock-t2-r1')\n    def test_two(self): pass\n")
        py = "%s -m pytest -q" % sys.executable
        for command, proven in (("%s; exit 2" % py, True), ("%s -x" % py, False), ("%s -m 'not slow'" % py, False)):
            with self.subTest(command=command):
                self.setUp()
                _, _, got = self.ran(command=command.replace("'", '"'), body=body % "")
                self.assertEqual(got["requirements"]["clock-store-r1"]["state"], "proven" if proven else "not proven")
                self.assertEqual("clock-store-r1" in [r for p in got["pile"] if p["kind"] == "suite" for r in p["requirements"]], not proven)
                self.assertTrue(takein.told(got["suites"]["store"]))

    def test_a_root_above_the_space_and_a_test_written_in_another_file(self):
        self.older(**self.BUILT)
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "%s -m pytest -q tests"\n' % sys.executable)
        at = self.repo(os.path.join(self.root, "shop", "store"), {
            "tests/test_a.py": "import pytest\n@pytest.mark.req('clock-t2-r1')\ndef test_x(): pass\n",
            "tests/cases.py": "import pytest\nclass StoreCases:\n    @pytest.mark.req('clock-t2-r1')\n    def test_y(self): pass\n",
            "tests/test_disk.py": "from cases import StoreCases\nclass TestDisk(StoreCases): pass\n"})
        put(os.path.dirname(at), "pytest.ini", "[pytest]\nmarkers =\n    req: x\n")
        takein.take(config, self.old)
        takein.suites(config)
        got = takein.read(config.vault_dir)
        self.assertEqual(sorted(got["suites"]["store"]["tests"]), ["tests/test_a.py::test_x", "tests/test_disk.py::TestDisk::test_y"])
        self.assertEqual((got["requirements"]["clock-store-r1"]["state"], got["pile"]), ("proven", []))

    def test_whatever_leaves_a_tagged_test_out(self):
        req = "import pytest\n"
        cases = "import pytest\nclass Cases:\n    @pytest.mark.req('clock-t2-r1')\n    def test_y(self): assert self.ok\n"
        for files in ({"test_a.py": req + "class TestFast:\n    @pytest.mark.req('clock-t2-r1')\n    def test_e(self): pass\n"
                                    "@pytest.mark.slow\nclass TestDisk:\n    @pytest.mark.req('clock-t2-r1')\n    def test_e(self): assert 0\n"},
                      {"cases.py": cases, "test_a.py": "from cases import Cases\nclass TestA(Cases): ok = 1\n",
                       "test_b.py": req + "from cases import Cases\n@pytest.mark.slow\nclass TestB(Cases): ok = 0\n"},
                      {"test_a.py": req + "ID = 'clock-t2-r1'\n@pytest.mark.req('clock-t2-r1')\ndef test_a(): pass\n@pytest.mark.slow\n@pytest.mark.req(ID)\ndef test_b(): assert 0\n"}):
            with self.subTest(files=sorted(files)):
                self.setUp()
                self.older(**self.BUILT)
                config = self.config("[spaces.store]\nroom = \"shop\"\ntest = \"%s -m pytest -q -p no:legacypath -m 'not slow'\"\n" % sys.executable)
                self.repo(os.path.join(self.root, "shop", "store"), files)
                takein.take(config, self.old)
                takein.suites(config)
                got = takein.read(config.vault_dir)
                self.assertEqual(got["suites"]["store"]["exit"], 0, got["suites"])
                self.assertEqual(got["requirements"]["clock-store-r1"]["state"], "not proven")
                self.assertEqual([(p["kind"], p["requirements"]) for p in got["pile"]], [("suite", ["clock-store-r1", "clock-store-r2"])])

    def test_a_tag_that_is_no_text_in_a_file_never_run_and_one_not_proven_before(self):
        self.older(tasks=self.BUILT["tasks"])
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "%s -m pytest -q test_a.py -k one"\n' % sys.executable)
        self.repo(os.path.join(self.root, "shop", "store"), {
            "test_a.py": "import pytest\ndef test_one(): pass\n@pytest.mark.req('clock-t2-r1')\ndef test_two(): pass\n",
            "test_b.py": "import pytest\nID = 'clock-t2-r1'\n@pytest.mark.req(ID)\ndef test_b(): pass\n"})
        takein.take(config, self.old)
        takein.suites(config)
        pile = takein.read(config.vault_dir)["pile"]
        self.assertEqual(sorted(p["requirements"] for p in pile), [[], ["clock-store-r1"], ["clock-store-r2"]], "the older factory had no result of them: each is on the list already")
        self.assertIn("what they prove is not known: test_b.py", next(p for p in pile if p["kind"] == "suite")["why"])

    def test_one_stopped_at_its_limit_with_some_done(self):
        self.older(**self.BUILT)
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
        takein.take(config, self.old)
        takein.suites(config, run=lambda c, name, s: {"commit": "a", "exit": None, "said": "", "tests": {"t": {"tags": ["clock-t2-r1"], "how": "passed"}}})
        self.assertIn("stopped at its time limit, 1 tests done", takein.read(config.vault_dir)["pile"][0]["why"])

    def test_a_test_in_two_files_and_a_test_that_starts_pytest(self):
        """A worker's file has the tags, the controller's none; a pytest that a test starts is no part of the suite."""
        self.older()
        config, store = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n'), os.path.join(self.root, "shop", "store")
        rows = [(1, "", "a", [], "failed"), (2, "/x", "a", ["b"], "passed"), (3, "", "a", ["a"], "failed"), (3, "", "c", [], "passed")]
        lines = "".join("echo '%s' >> $KIT_OUTCOMES.%d; " % (json.dumps({"root": store + at, "test": "t.py::" + t, "tags": tags, "how": how}), n)
                        for n, at, t, tags, how in rows) + "echo '{\"root\": ' >> $KIT_OUTCOMES.3"
        self.repo(store, {"x": "x"})
        config.spaces["store"]["test"] = lines
        got = takein.run_suite(config, "store", config.spaces["store"])
        self.assertEqual(got["tests"], {"t.py::a": {"tags": ["a"], "how": "failed"}, "t.py::c": {"tags": [], "how": "passed"}, "x/t.py::a": {"tags": ["b"], "how": "passed"}})
        inner = os.path.join(self.root, "shop", "inner")
        self.repo(inner, {"test_outer.py": "import os, subprocess, sys\nENV = dict(os.environ)\ndef test_outer(tmp_path):\n    p = tmp_path / 'test_in.py'\n    p.write_text('def test_bad(): assert False')\n"
            "    r = subprocess.run([sys.executable, '-m', 'pytest', str(p)], env=ENV)\n"
            "    assert r.returncode == 1\n"})
        got = takein.run_suite(config, "store", dict(config.spaces["store"], dir=inner, test="%s -m pytest -q test_outer.py" % sys.executable))
        self.assertEqual(got["tests"], {"test_outer.py::test_outer": {"tags": [], "how": "passed"}})

    def test_what_fails_joins_the_planner_s_list(self):
        _, said, got = self.ran("False", "False")
        self.assertEqual(got["requirements"]["clock-store-r3"]["why"], "a test of it fails here")
        self.assertEqual([(p["id"], p["kind"]) for p in got["pile"]], [("suite of store", "suite"), ("clock-store-r3", "requirement")])

    def test_a_task_that_says_otherwise_keeps_it_not_proven(self):
        _, _, got = self.ran(tasks=[task("ledger-t2", "ledger-g1", "planned", [("It mends.", ["clock-store-r1"])])])
        self.assertEqual((got["requirements"]["clock-store-r1"]["state"], got["requirements"]["clock-store-r1"]["open"]), ("not proven", ["ledger-t2"]))
        self.assertTrue(got["requirements"]["clock-store-r1"]["here"])

    def test_a_suite_that_does_not_run_is_one_thing_to_sort(self):
        _, said, got = self.ran(body="import nothing_of_that_name\n")
        self.assertEqual([p["id"] for p in got["pile"]], ["suite of store"])
        self.assertIn("did not run", got["pile"][0]["why"])
        self.assertEqual(got["requirements"]["clock-store-r1"]["state"], "not proven")

    def test_a_command_with_a_path_of_its_own_and_one_that_fails_past_its_tests(self):
        _, said, got = self.ran(command="PYTHONPATH=src:lib %s -m pytest -q; exit 7" % sys.executable)
        self.assertIn("store: 3 passed, 0 failed", said[0])
        self.assertEqual([p["id"] for p in got["pile"]], ["suite of store"])
        self.assertIn("ends with exit 7", got["pile"][0]["why"])

    def test_no_space_at_all(self):
        self.older(**self.BUILT)
        config = self.config()
        takein.take(config, self.old)
        self.assertIn("0 of", takein.suites(config)[0])

    def test_a_run_that_crashed_past_a_failure_and_a_test_that_waits_for_the_owner(self):
        self.older(**self.BUILT)
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
        takein.take(config, self.old)
        with mock.patch.object(takein, "_tags", lambda c, only=None: {"clock-t2-r1": ["t.py::a", "t.py::b"]}):
            takein.suites(config, run=lambda c, name, s: {"commit": "a", "exit": 139, "said": "", "tests": {"t": {"tags": ["clock-t2-r1"], "how": "failed"}}})
        self.assertIn("ends with exit 139", takein.read(config.vault_dir)["pile"][0]["why"])
        shutil.rmtree(self.root)
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
        takein.take(config, self.old)
        with mock.patch.object(takein, "_tags", lambda c, only=None: {"clock-t2-r1": ["t"]}):
            takein.suites(config, run=lambda c, name, s: {"commit": "a", "exit": 0, "said": "", "tests": {"t": {"tags": ["clock-t2-r1"], "how": "skipped"}}})
        self.assertEqual({(p["kind"], p["why"]) for p in takein.read(config.vault_dir)["pile"]}, {("requirement", "a test of it waits for the owner's run, or is skipped")})

    def test_one_held_is_run_once_it_is_mended(self):
        self.older(**self.BUILT)
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
        takein.take(config, self.old)
        said = takein.suites(config, run=lambda c, name, s: {"commit": "a", "exit": None, "said": "", "tests": {}, "held": "its folder is on wip"})
        self.assertIn("mended, `factory step suites` runs it", said[0])
        self.assertEqual(takein.read(config.vault_dir)["requirements"]["clock-store-r1"]["state"], "not proven")
        takein.suites(config, run=lambda c, name, s: {"commit": "a", "exit": 0, "said": "", "tests": {"t": {"tags": ["clock-t2-r1"], "how": "passed"}}})
        got = takein.read(config.vault_dir)
        self.assertEqual((got["requirements"]["clock-store-r1"]["state"], got["pile"]), ("proven", []))

    def test_what_ran_while_the_room_changed_its_folder_proves_nothing(self):
        import together
        own = "def test_a():\n    open('made.txt', 'w').write('x')\n"
        moves = "import subprocess\ndef test_a():\n    subprocess.run(['git', '-c', 'user.name=x', '-c', 'user.email=x@example.invalid', 'commit', '-qam', 'y', '--allow-empty'], check=True)\n"
        for n, (body, alone, held) in enumerate(((own, True, None), (own, False, "changes in no commit: made.txt"), (moves, True, "it went from "))):
            with self.subTest(n), mock.patch.object(together, "alone", lambda config: alone):
                at = self.repo(os.path.join(self.root, "shop", "store%d" % n), {"test_x.py": body, "made.txt": ""})
                got = takein.run_suite(self.config(""), "store", {"dir": at, "room": "shop", "branch": "main", "test": "%s -m pytest -q" % sys.executable})
                if held:
                    self.assertIn("its folder changed while its suite ran: ", got["held"])
                    self.assertIn(held, got["held"])
                    self.assertFalse(takein.told(got))
                else:
                    self.assertTrue(takein.told(got), got)

    def test_a_task_closed_as_built_holds_nothing_when_the_suites_are_judged_again(self):
        import sorting
        config, _, got = self.ran(tasks=[task("clock-t3", "clock-g1", state="ready", reqs=[("One commit.", ["clock-store-r1"])])])
        self.assertEqual((got["requirements"]["clock-store-r1"]["state"], got["requirements"]["clock-store-r1"]["here"] != []), ("not proven", True))
        sorting.settle(config.vault_dir, ["clock-t3"], "planner", 5.0, close="built and proven")
        self.assertEqual(takein.read(config.vault_dir)["requirements"]["clock-store-r1"]["state"], "proven")
        done = takein.read(config.vault_dir)
        done["judged"] = None
        put(config.vault_dir, takein.BEFORE, done)
        takein.suites(config)
        self.assertEqual(takein.read(config.vault_dir)["requirements"]["clock-store-r1"]["state"], "proven")

    def test_a_test_that_fails_is_told_beside_the_older_task_and_stays_when_that_is_closed(self):
        import board
        import sorting
        config, _, got = self.ran(body="import pytest\n@pytest.mark.req('clock-t2-r1')\ndef test_one():\n    assert 0\n", tasks=[
            task("clock-t%d" % n, "clock-g1", state="ready", reqs=[("One commit.", ["clock-store-r1"])]) for n in (3, 4)])
        vault, rid = config.vault_dir, "clock-store-r1"
        ids = lambda: [sorting.key(x) for x in sorting.left(vault)]          # noqa: E731
        why = {x["id"]: x["why"] for x in got["pile"]}
        self.assertIn("; a test fails here of clock-store-r1", why["clock-t3"])
        self.assertIn("a test of it fails here", got["requirements"][rid]["why"])
        self.assertNotIn("requirement " + rid, ids())
        sorting.settle(vault, ["clock-t3", "clock-t4"], "planner", 5.0, close="built and proven")
        self.assertIn("requirement " + rid, ids())
        self.assertEqual(takein.read(vault)["requirements"][rid]["why"], "a test of it fails here")
        with self.assertRaises(board.Refused):
            sorting.refuse_opening(vault, "p2")
        sorting.back(vault, "clock-t3", "it is not", "owner", 6.0)
        self.assertNotIn("requirement " + rid, ids())
        self.assertIn("clock-t3, clock-t4 says otherwise", takein.read(vault)["requirements"][rid]["why"])

    def test_a_failure_is_told_on_its_own_item_whatever_leaves_the_list(self):
        config = self.config("")
        one = {"by": [], "tests": [], "commits": []}
        for first in (True, False):
            change = {"id": "alpha", "kind": "change", "title": "alpha", "goal": None, "space": None, "why": "waits", "requirements": ["alpha-r1"]}
            pile = [takein.requirement_item("beta-r1", "it was failing"), change]
            reqs = {"alpha-r1": dict(one, state="not proven", why="a change", waits="alpha"), "beta-r1": dict(one, state="not proven", why="it was failing")}
            done = {"requirements": reqs, "pile": pile if first else pile[::-1], "vault": [], "suites": {"store": {
                "commit": "a", "exit": 1, "said": "", "ended": True, "tests": {"t.py::a": {"how": "failed", "tags": ["alpha-r1"]}, "t.py::b": {"how": "passed", "tags": ["beta-r1"]}}}}}
            takein.judge(config, done)
            self.assertEqual([(x["id"], x["why"]) for x in done["pile"]], [("alpha", "waits; a test fails here of alpha-r1")])

    def test_a_run_that_ends_the_same_way_says_nothing_new(self):
        import sorting
        config, got = self.config(""), []
        for said, n in (("1 error in 0.11s", 1), ("1 error in 0.13s", 2)):
            for exit_, tests in ((2, {}), (None, {"t.py::%d" % i: {"how": "passed", "tags": []} for i in range(n)})):
                done = {"requirements": {}, "pile": [], "vault": [], "suites": {"store": {"commit": "a", "exit": exit_, "said": said, "ended": False, "tests": tests}}}
                takein.judge(config, done)
                got.append(sorting.says(done["pile"][0]))
                self.assertIn(said, done["pile"][0]["why"])
        self.assertEqual((got[0], got[1]), (got[2], got[3]))
        self.assertNotEqual(got[0], got[1])

    def judged(self, req, tests, pile=(), tagged=None, **more):
        """One requirement, alpha-r1, and one suite judged. tests: {a test: how it went}, each tagged with it."""
        done = {"requirements": {"alpha-r1": req}, "vault": [], "pile": list(pile), "suites": {"store": dict({
            "commit": "a", "exit": 0, "said": "", "ended": True, "tests": {"t.py::z": {"how": "passed", "tags": []}, **{t: {
                "how": how, "tags": ["alpha-r1"]} for t, how in tests.items()}}}, tagged=tagged or {})}, **more}
        takein.judge(self.config(""), done)
        return done, req, [x["why"] for x in done["pile"] if x["kind"] == "requirement"]

    def test_a_test_that_fails_is_told_on_the_change_it_is_about(self):
        done, r, _ = self.judged({"by": [], "tests": [], "commits": [], "state": "not proven", "why": "a change", "waits": True}, {"t.py::a": "failed"}, [
            {"id": "alpha", "kind": "change", "title": "alpha", "goal": None, "space": None, "why": "waits", "requirements": ["alpha-r1"]}])
        self.assertEqual((r["why"], [x["why"] for x in done["pile"]]), ("a change; a test of it fails here", ["waits; a test fails here of alpha-r1"]))

    def test_what_an_older_task_named_stands_as_it_would_without_the_task_once_that_is_closed(self):
        item = {"id": "clock-t3", "kind": "task", "title": "x", "goal": None, "space": None, "why": "unfinished", "requirements": ["alpha-r1"]}
        proven, bare = {"state": "proven", "tests": ["old"]}, {"state": "not proven", "why": takein.NO_TEST}
        untagged, reason = "no test that ran here carries its tag", "a test of it waits for the owner's run, or is skipped"
        for n, (free, tests, state, why, waiting, owed) in enumerate((
                (bare, {"a": "passed"}, "proven", [], None, None), (proven, {}, "not proven", [untagged], None, None),
                (dict(proven, check=True), {}, "proven", [], None, None),            # by the vault's own check
                (dict(proven, check=True), {"a": "failed"}, "not proven", ["a test of it fails here"], None, None),
                (dict(bare, why="clock-t2-r1 was failing"), {}, "not proven", ["clock-t2-r1 was failing"], None, "clock-t2-r1 was failing"),
                (proven, {"a": "skipped"}, "not proven", [reason], None, None), (bare, {}, "not proven", [], None, None),
                (dict(bare, why="a change"), {"a": "passed"}, "not proven", ["a change"], "a change", None),
                (dict(bare, why="a change"), {"a": "failed"}, "not proven", ["a change; a test of it fails here"], "a change", None))):
            for beside in (True, False):
                with self.subTest(n, beside=beside):
                    if beside or not waiting:                    # one with a change and no task waits on the change's own item
                        r = dict({"by": [], "tests": [], "commits": []}, **json.loads(json.dumps(free)))
                        if beside:
                            takein.beside(r, ["clock-t3"], waiting, owed)
                        done, r, items = self.judged(r, tests, [dict(item)] if beside else [takein.requirement_item("alpha-r1", owed)] if owed else [])
                        if beside:
                            self.assertEqual((r["state"], items), ("not proven", []))
                            held = json.dumps(done, sort_keys=True)
                            self.assertTrue(takein.set_aside(done, {"task clock-t3"}))
                            items = [x["why"] for x in done["pile"][1:]]
                        self.assertEqual((r["state"], items), (state, why))
                        if beside:
                            self.assertFalse(takein.set_aside(done, {"task clock-t3"}))
                            self.assertTrue(takein.set_aside(done, set()))
                            self.assertEqual(json.dumps(done, sort_keys=True), held)

    def test_what_a_held_suite_did_not_come_to_is_one_thing_beside_an_older_task_too(self):
        for beside in (True, False):
            r = {"by": [], "tests": [], "commits": [], "state": "proven"}
            pile = [{"id": "clock-t3", "kind": "task", "title": "x", "goal": None, "space": None, "why": "unfinished", "requirements": ["alpha-r1"]}] if beside else []
            if beside:
                takein.beside(r, ["clock-t3"], None, None)
            done, r, _ = self.judged(r, {}, pile)
            done["suites"]["store"].update(tests={}, exit=None, ended=False, held="its folder is on wip", tagged={"alpha-r1": ["t.py::a"]})
            done["pile"] = pile
            if beside:
                r["free"].update(state="proven")
                r["free"].pop("why", None), r["free"].update(item=None)
            else:
                r.update(state="proven")
            takein.judge(self.config(""), done)
            if beside:
                self.assertEqual([x["requirements"] for x in done["pile"]], [["alpha-r1"], []])
                takein.set_aside(done, {"task clock-t3"})
            self.assertEqual([(x["id"], x["requirements"]) for x in done["pile"]][beside:], [("suite of store", ["alpha-r1"])])
            if beside:
                takein.set_aside(done, set())
                self.assertEqual([x["requirements"] for x in done["pile"]], [["alpha-r1"], []])

    def test_a_test_left_out_beside_one_that_passed_is_the_suite_s_to_say_beside_an_older_task_too(self):
        for state in ("proven", "not proven"):
            for beside in (True, False):
                with self.subTest(state=state, beside=beside):
                    r = {"by": [], "tests": [], "commits": [], "state": state}
                    if beside:
                        takein.beside(r, ["clock-t3"], None, None)
                    item = {"id": "clock-t3", "kind": "task", "title": "x", "goal": None, "space": None, "why": "unfinished", "requirements": ["alpha-r1"]}
                    done, r, _ = self.judged(r, {"t.py::a": "passed"}, [item] if beside else [], tagged={"alpha-r1": ["t.py::b"]})
                    if beside:
                        self.assertTrue(takein.set_aside(done, {"task clock-t3"}))
                    self.assertEqual([(x["id"], x["requirements"]) for x in done["pile"]][beside:], [("suite of store", ["alpha-r1"])])
                    self.assertEqual((r["state"], r["why"]), ("not proven", "not every test of it was run"))

    def test_a_computed_tag_is_read_from_the_run(self):
        done, r, _ = self.judged({"by": [], "tests": [], "commits": [], "state": "not proven", "why": takein.NO_TEST, "open": []}, {}, proves={"clock-t3-r1": ["alpha-r1"]})
        self.assertEqual(r["state"], "not proven")
        done["suites"]["store"]["tests"]["t.py::b"] = {"how": "passed", "tags": ["clock-t3-r1"]}
        takein.judge(self.config(""), done)
        self.assertEqual(r["state"], "proven")
        self.older(tasks=self.BUILT["tasks"] + [task("clock-t3", "clock-g1", reqs=[("Three.", ["clock-store-r3"])])], more=self.BUILT["more"])
        proves = self.intake().proves
        self.assertEqual((proves["clock-t3-r1"], "clock-t2-r1" in proves), (["clock-store-r3"], False), "what stands on the page of old tags is the page's to say")

    def test_the_vault_has_one_letter_of_what_only_it_can_settle(self):
        import repair
        import together
        self.older(**self.BUILT)
        config = self.config("")
        together.write_state(config, {"begun": 1, "take_in": {"vault": self.old, "phases": {}}})
        config.agents["vault"] = dict(config.agents["shop"], type="vault")
        with mock.patch.object(repair, "letter") as wrote:
            for _ in range(2):
                said = together.step_intake(config)
        self.assertEqual(wrote.call_count, 1)
        self.assertEqual(wrote.call_args.args[1], "vault")
        self.assertIn("clock-t2-r2, of clock-t2 (The task clock-t2): It is quick.; it names none of the spec's", wrote.call_args.args[5])
        self.assertIn("  clock-t2-r2, of clock-t2 (The task clock-t2): It is quick.; it names none of the spec's", takein.show(config.vault_dir))
        self.assertTrue(said)

    def test_the_page_of_what_was_sorted_follows_a_suite_run_again(self):
        import board
        import sorting
        config, _, _ = self.ran(command="exit 3")
        page = lambda: open(os.path.join(config.vault_dir, sorting.PAGE), encoding="utf-8").read()          # noqa: E731
        board.run(["sort", "suite of store", "--close", "known"], config, "planner", 5000.0, out=lambda line: None)
        text = open(config.path).read()
        with open(config.path, "w") as h:
            h.write(text.replace("exit 3", "%s -m pytest -q" % sys.executable))
        import factory_config
        config = factory_config.load(config.path)
        takein.suites(config)
        done = takein.read(config.vault_dir)
        self.assertIn("%d of %d still to be sorted" % (len(sorting.left(config.vault_dir)), len(done["pile"])), page())

    def test_a_suite_held_the_next_time_keeps_what_it_proved(self):
        config, _, got = self.ran()
        done = takein.read(config.vault_dir)
        done["suites"]["store"].update(ended=False, exit=None)        # stopped at its limit
        put(config.vault_dir, takein.BEFORE, done)
        was = {i for i, r in got["requirements"].items() if r["state"] == "proven"}
        self.assertTrue(was)
        said = takein.suites(config, run=lambda c, name, s: {"commit": "b", "exit": None, "said": "", "tests": {}, "held": "its folder is on wip"})
        self.assertLessEqual(was, {i for i, r in takein.read(config.vault_dir)["requirements"].items() if r["state"] == "proven"})
        self.assertIn("not run again, as its folder is on wip", said[0])

    def test_a_folder_that_is_not_its_branch_as_committed(self):
        self.older(**self.BUILT)
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "touch ran"\n')
        at = self.repo(os.path.join(self.root, "shop", "store"), {"x": "x"})
        put(at, "CLAUDE.md", "Our own.\n")
        git(at, "add", "CLAUDE.md")
        git(at, "commit", "-qm", "its page")
        store = config.spaces["store"]
        put(at, "CLAUDE.md", "@/kit/rules.md\n\nOur own.\n")
        put(at, ".claude/x.py", "")
        put(at, ".claude/settings.json", "{}")
        git(at, "add", "-f", ".claude/settings.json")
        git(at, "commit", "-qm", "its settings", "--", ".claude/settings.json")
        put(at, ".claude/settings.json", "{1}")
        self.assertIsNone(takein.not_its_branch(store), "the kit's own line on top")
        git(at, "mv", "CLAUDE.md", "AGENTS.md")
        put(at, "AGENTS.md", "Our own.\n")
        os.symlink("AGENTS.md", os.path.join(at, "CLAUDE.md"))
        git(at, "add", "CLAUDE.md", "AGENTS.md")
        git(at, "commit", "-qm", "a link")
        put(at, "AGENTS.md", "@/kit/rules.md\n\nOur own.\n")
        self.assertIsNone(takein.not_its_branch(store))
        put(at, "test_new.py", "")
        self.assertIn("files in no commit, which its repository does not ignore: test_new.py", takein.not_its_branch(store, before=False))
        os.unlink(os.path.join(at, "test_new.py"))
        put(at, "data.json", "{}")
        self.assertIn("files in no commit, which its repository does not ignore: data.json", takein.not_its_branch(store))
        self.assertIsNone(takein.not_its_branch(store, before=False), "what a suite leaves behind is its own")
        os.unlink(os.path.join(at, "data.json"))
        put(at, "AGENTS.md", "Another's.\n")
        self.assertIn("changes in no commit: AGENTS.md", takein.not_its_branch(store))
        put(at, "x", "y")
        self.assertIn("changes in no commit", takein.run_suite(config, "store", store)["held"])
        git(at, "checkout", "-qb", "wip")
        self.assertIn("is on wip, not on its branch main", takein.run_suite(config, "store", config.spaces["store"])["held"])
        self.assertFalse(os.path.exists(os.path.join(at, "ran")))
        takein.take(config, self.old)
        takein.suites(config)
        self.assertIn("was not run: its folder is on wip", takein.read(config.vault_dir)["pile"][0]["why"])

    def test_what_a_stopped_run_had_done(self):
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "%s -m pytest -q"\n' % sys.executable)
        self.repo(os.path.join(self.root, "shop", "store"), {"test_x.py": "import time\ndef test_a(): pass\ndef test_b(): time.sleep(600)\n"})
        got = takein.run_suite(config, "store", config.spaces["store"], seconds=5)
        self.assertEqual((got["exit"], got["tests"]), (None, {"test_x.py::test_a": {"tags": [], "how": "passed"}}))

    def test_a_command_with_options_and_plugins_of_its_own(self):
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "PYTEST_ADDOPTS=-q PYTEST_PLUGINS=mine PYTHONPATH=. %s -m pytest"\n' % sys.executable)
        self.repo(os.path.join(self.root, "shop", "store"), {"test_x.py": "def test_a(there): assert there\n",
                                                             "mine.py": "import pytest\n@pytest.fixture\ndef there(): return 1\n"})
        self.assertEqual(list(takein.run_suite(config, "store", config.spaces["store"])["tests"]), ["test_x.py::test_a"])

    def test_a_path_set_where_the_kit_cannot_reach(self):
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "sh run.sh"\n')
        at = self.repo(os.path.join(self.root, "shop", "store"), {"test_x.py": "def test_a(): pass\n", "run.sh": "PYTHONPATH=src %s -m pytest -q\n" % sys.executable})
        self.assertEqual(list(takein.run_suite(config, "store", config.spaces["store"])["tests"]), ["test_x.py::test_a"])
        put(at, "run.sh", "PYTHONNOUSERSITE=1 PYTHONPATH=src %s -m pytest -q\n" % sys.executable)
        git(at, "commit", "-qam", "x")
        got = takein.run_suite(config, "store", config.spaces["store"])
        self.assertEqual((got["tests"], got["exit"], got["blind"]), ({}, 0, True))

    def test_a_detached_process_that_a_test_stops_is_gone(self):
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "%s -m pytest -q"\n' % sys.executable)
        self.repo(os.path.join(self.root, "shop", "store"), {"test_x.py": (
            "import os, signal, subprocess, time\ndef test_a():\n    pid = int(subprocess.run('setsid sleep 600 >/dev/null 2>&1 & echo $!', shell=True, capture_output=True, text=True).stdout)\n"
            "    os.kill(pid, signal.SIGKILL)\n    end = time.monotonic() + 10\n    while os.path.exists('/proc/%d' % pid):\n        assert time.monotonic() < end\n        time.sleep(0.05)\n")})
        self.assertEqual([t["how"] for t in takein.run_suite(config, "store", config.spaces["store"])["tests"].values()], ["passed"])

    def test_a_test_with_subtests_is_as_good_as_the_worst_of_them(self):
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "%s -m pytest -q"\n' % sys.executable)
        for body, want in (("for n in 1, 2:\n            with self.subTest(n=n): self.skipTest('x')", "skipped"), ("for n in 1, 2:\n            with self.subTest(n=n): n == 1 or os._exit(3)", None),
                           ("for n in 1, 2:\n            with self.subTest(n=n): self.assertEqual(n, 2)", "failed"), ("for n in 1, 2:\n            with self.subTest(n=n): pass", "passed")):
            with self.subTest(body=body):
                shutil.rmtree(os.path.join(self.root, "shop"), ignore_errors=True)
                self.repo(os.path.join(self.root, "shop", "store"), {"test_x.py": "import os, unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        %s\n" % body})
                self.assertEqual([t["how"] for t in takein.run_suite(config, "store", config.spaces["store"])["tests"].values()], [want] if want else [])

    def test_a_change_that_git_does_not_tell_of_by_itself(self):
        at, lib = (self.repo(os.path.join(self.root, *p), {"conf.py": "1\n", ".gitignore": "local.py\n"}) for p in (("shop", "store"), ("lib",)))
        git(at, "-c", "protocol.file.allow=always", "submodule", "--quiet", "add", lib, "lib")
        git(at, "commit", "-qm", "its part")
        s = {"dir": at, "branch": "main"}
        self.assertEqual((takein.not_its_branch(s), takein.ignored_code(s)), (None, []))
        put(at, "lib/local.py", "")
        self.assertEqual((takein.not_its_branch(s), takein.ignored_code(s)), (None, ["lib/local.py"]))
        put(at, "lib/new_store.py", "")
        for value in "normal", "no":
            git(os.path.join(at, "lib"), "config", "status.showUntrackedFiles", value)
            self.assertIn("does not ignore: lib/new_store.py", takein.not_its_branch(s) or "")
        os.unlink(os.path.join(at, "lib/new_store.py"))
        for how in "--skip-worktree", "--assume-unchanged":
            for where in "", "lib/":
                with self.subTest(how=how, where=where):
                    git(os.path.join(at, where), "update-index", how, "conf.py")
                    self.assertIsNone(takein.not_its_branch(s))
                    put(at, where + "conf.py", "2\n")
                    self.assertIn("changes in no commit: %sconf.py" % where, takein.not_its_branch(s) or "")
                    os.unlink(os.path.join(at, where + "conf.py"))
                    self.assertIn("changes in no commit: %sconf.py" % where, takein.not_its_branch(s) or "")
                    put(at, where + "conf.py", "1\n")
                    git(os.path.join(at, where), "update-index", how.replace("--", "--no-"), "conf.py")

    def test_what_this_clone_alone_ignores_and_a_file_made_executable(self):
        at = self.repo(os.path.join(self.root, "shop", "store"), {"run.sh": "echo\n"})
        s = {"dir": at, "branch": "main"}
        put(at, ".git/info/exclude", "fixture.json\n")
        git(at, "config", "core.fileMode", "false")
        self.assertIsNone(takein.not_its_branch(s))
        put(at, "fixture.json", "")
        self.assertIn("does not ignore: fixture.json", takein.not_its_branch(s) or "")
        os.chmod(os.path.join(at, "run.sh"), 0o755)
        self.assertIn("changes in no commit: run.sh", takein.not_its_branch(s) or "")

    def test_one_process_that_runs_pytest_twice(self):
        for first, second, how, ended in ((True, False, "failed", True), (False, True, "failed", True), (False, False, "passed", True), ("stop", False, "passed", False)):
            with self.subTest(first=first, second=second):
                shutil.rmtree(os.path.join(self.root, "shop"), ignore_errors=True)
                self.repo(os.path.join(self.root, "shop", "store"), {
                    "test_x.py": "import os, pytest\n@pytest.mark.req('clock-t2-r1')\ndef test_a():\n    now = os.environ['NOW']\n    if now == 'stop': pytest.exit('x', 3)\n    assert now != 'True'\n",
                    "run.py": "import os, pytest\nfor now in %r:\n    os.environ['NOW'] = now\n    pytest.main(['-q', '-p', 'no:cacheprovider'])\n" % ([str(first), str(second)],)})
                config = self.config('[spaces.store]\nroom = "shop"\ntest = "%s run.py"\n' % sys.executable)
                got = takein.run_suite(config, "store", config.spaces["store"])
                self.assertEqual(([t["how"] for t in got["tests"].values()], got["ended"]), ([how], ended))

    def test_what_an_ignore_file_of_no_commit_hides(self):
        at = self.repo(os.path.join(self.root, "shop", "store"), {".gitignore": "node_modules\n*.log\n"})
        s = {"dir": at, "branch": "main"}
        for made, mark in ((".pytest_cache", "CACHEDIR.TAG"), ("room", "pyvenv.cfg"), ("htmlcov", "index.html"), ("node_modules/a", "a.js")):
            put(at, made + "/.gitignore", "*\n")
            put(at, made + "/" + mark, "")
        put(at, "a.log", "")
        self.assertIsNone(takein.not_its_branch(s))
        put(at, "data/.gitignore", "*\n")
        put(at, "data/local.json", "{}")
        self.assertIn("does not ignore: data/.gitignore, data/local.json", takein.not_its_branch(s) or "")

    def test_what_a_space_s_repository_has_git_run_is_the_space_s_own(self):
        at = self.repo(os.path.join(self.root, "shop", "store"), {".gitattributes": "a.txt filter=x\n", "a.txt": "1\n"})
        who = os.path.join(self.root, "who")
        git(at, "config", "filter.x.clean", 'echo "asked by ${CLAUDECODE:-the owner}" >> %s; cat' % who)
        git(at, "config", "core.fsmonitor", 'echo "asked by ${CLAUDECODE:-the owner}" >> %s; false' % who)
        with mock.patch.dict(os.environ):
            os.environ.pop("CLAUDECODE", None)
            self.assertIsNone(takein.not_its_branch({"dir": at, "branch": "main"}))
        with open(who, encoding="utf-8") as h:
            self.assertEqual(set(h.read().split("\n")), {"asked by 1", ""})

    def test_one_run_that_holds_a_test_twice_and_one_that_breaks_off_unheard(self):
        twice = "def pytest_collection_modifyitems(items):\n    items *= 2\n"
        off = "import os, pytest\npytest.main(['-q'])\nos.environ['OFF'] = '1'\npytest.main(['-q'])\n"
        for name, conf, body, run, how, ended in (
                ("twice", twice, "N = []\n@pytest.mark.req('clock-t2-r1')\ndef test_a():\n    N.append(1)\n    assert len(N) > 1\n", "import pytest\npytest.main(['-q'])\n", "failed", True),
                ("off", "import os\ndef pytest_collection():\n    if 'OFF' in os.environ: os._exit(0)\n", "@pytest.mark.req('clock-t2-r1')\ndef test_a(): pass\n", off, "passed", False)):
            with self.subTest(name):
                shutil.rmtree(os.path.join(self.root, "shop"), ignore_errors=True)
                self.repo(os.path.join(self.root, "shop", "store"), {"conftest.py": conf, "test_x.py": "import pytest\n" + body, "run.py": run})
                config = self.config('[spaces.store]\nroom = "shop"\ntest = "%s run.py"\n' % sys.executable)
                got = takein.run_suite(config, "store", config.spaces["store"])
                self.assertEqual(([t["how"] for t in got["tests"].values()], got["ended"]), ([how], ended))

    def test_a_submodule_whose_repository_is_gone(self):
        at, lib = (self.repo(os.path.join(self.root, *p), {"conf.py": "1\n"}) for p in (("shop", "store"), ("lib",)))
        git(at, "-c", "protocol.file.allow=always", "submodule", "--quiet", "add", lib, "lib")
        git(at, "commit", "-qm", "its part")
        s = {"dir": at, "branch": "main"}
        os.rename(os.path.join(at, ".git", "modules"), os.path.join(self.root, "away"))
        self.assertIn("git cannot say what ", takein.not_its_branch(s) or "")
        self.assertIn("git cannot say what ", takein.ignored_code(s)[0])
        os.unlink(os.path.join(at, "lib", ".git"))
        self.assertIn("changes in no commit: lib", takein.not_its_branch(s) or "")
        shutil.rmtree(os.path.join(at, "lib"))
        os.makedirs(os.path.join(at, "lib"))
        self.assertIsNone(takein.not_its_branch(s), "as a clone has it")

    def test_code_its_repository_ignores_is_named(self):
        self.older(**self.BUILT)
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "%s -m pytest -q"\n' % sys.executable)
        at = self.repo(os.path.join(self.root, "shop", "store"), {".gitignore": "local_store.py\nvenv\nbuild\nnode_modules\nvendor\nshared\n", "test_x.py": "import local_store, pytest\n@pytest.mark.req('clock-t2-r1')\ndef test_a(): pass\n"})
        for p in "local_store.py", "build/a.py", "venv/b.py", "venv/pyvenv.cfg", "node_modules/c.py":
            put(at, p, "")
        self.repo(os.path.join(at, "vendor", "lib"), {"a.py": ""})
        os.symlink("vendor/lib", os.path.join(at, "shared"))
        takein.take(config, self.old)
        takein.suites(config)
        done = takein.read(config.vault_dir)
        self.assertEqual([p["why"] for p in done["pile"]], ["it ran beside code that its repository ignores, so what passes may not pass in a clone: local_store.py, shared, vendor/lib/"])
        self.assertEqual(done["requirements"]["clock-store-r1"]["state"], "proven")

    def test_a_test_whose_clean_up_ends_the_run_has_not_passed(self):
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "%s -m pytest -q"\n' % sys.executable)
        self.repo(os.path.join(self.root, "shop", "store"), {"test_x.py": "import os, pytest\n@pytest.fixture\ndef x():\n    yield\n    os._exit(3)\n"
                                                             "@pytest.mark.req('clock-t2-r1')\ndef test_a(x): pass\n"})
        got = takein.run_suite(config, "store", config.spaces["store"])
        self.assertEqual((got["tests"], got["left"]), ({}, {"test_x.py::test_a": ["clock-t2-r1"]}))

    def test_a_suite_is_nobody_in_the_factory_and_nothing_it_detached_outlives_it(self):
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "%s -m pytest -q"\n' % sys.executable)
        at = self.repo(os.path.join(self.root, "shop", "store"), {".gitignore": "pid\nsaid\n", "test_x.py": (
            "import os, subprocess, sys\nsys.path.insert(0, %r)\ndef test_a():\n    import fleetlib\n    open('said', 'w').write('%%s %%s' %% (fleetlib.under_a_space(), 'CLAUDECODE' in os.environ))\n"
            "    open('pid', 'w').write(str(subprocess.Popen(['sleep', '600'], start_new_session=True).pid))\n" % os.path.join(takein.KIT, "bin"))})
        got = takein.run_suite(config, "store", config.spaces["store"])
        self.assertEqual([t["how"] for t in got["tests"].values()], ["passed"])
        with open(os.path.join(at, "said")) as h, open(os.path.join(at, "pid")) as p:
            self.assertEqual(h.read(), "True True")
            self.assertFalse(os.path.exists("/proc/%s" % p.read()))

    def test_what_a_suite_leaves_running_and_the_plugins_of_its_own_tests(self):
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "sleep 600 & echo $! > pid; PYTEST_PLUGINS=mine PYTHONPATH=. %s -m pytest -q"\n' % sys.executable)
        at = self.repo(os.path.join(self.root, "shop", "store"), {
            "mine.py": "import pytest\n@pytest.fixture\ndef there(): return 1\n",
            "test_x.py": "import subprocess, sys\ndef test_a(tmp_path):\n    p = tmp_path / 'test_in.py'\n    p.write_text('def test_in(there): pass')\n"
                         "    assert subprocess.run([sys.executable, '-m', 'pytest', str(p)]).returncode == 0\n"})
        self.assertEqual(takein.run_suite(config, "store", config.spaces["store"])["tests"]["test_x.py::test_a"]["how"], "passed")
        with open(os.path.join(at, "pid")) as h:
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
                with mock.patch.object(takein, "_tags", lambda c, only=None: {t: ["t.py::a"] for t in tagged}):
                    takein.suites(config, run=lambda c, name, s: {"commit": "a", "exit": code, "said": "", "tests": {
                        "t": {"tags": ["clock-t2-r1"], "how": "passed"}, "u": {"tags": [], "how": "failed"}}})
                pile = takein.read(config.vault_dir)["pile"]
                self.assertEqual(len(pile), n, pile)
                self.assertEqual(pile[-1]["requirements"], ["clock-store-r2"])

    def test_a_room_s_environment_is_made_its_own_as_factory_up_does(self):
        conda = os.path.join(self.tmp, "conda")
        put(conda, "etc/profile.d/conda.sh", 'conda() { [ "$1" = activate ] && export ROOM_ENV="$2"; }\n')
        put(conda, "bin/conda", "#!/bin/sh\necho %s\n" % conda)
        os.chmod(os.path.join(conda, "bin", "conda"), 0o755)
        with mock.patch.dict(os.environ, PATH=os.path.join(conda, "bin") + os.pathsep + os.environ["PATH"]):
            said = takein.activation("shop-env")
        self.assertEqual(subprocess.run(["bash", "-c", takein.command("echo $ROOM_ENV", said)], capture_output=True, text=True).stdout, "shop-env\n")
        self.assertEqual(takein.activation(None), "")
        envs = os.path.join(self.tmp, "envs")
        config = self.config('[ops]\nconda_envs_dir = "%s"\n[spaces.store]\nroom = "shop"\ntest = "echo at $ROOM_ENV; exit 3"\n' % envs)
        config.agents["shop"]["env"] = "auto"
        self.repo(os.path.join(self.root, "shop", "store"), {"x": "x"})
        with mock.patch.dict(os.environ, PATH=os.path.join(conda, "bin") + os.pathsep + os.environ["PATH"]):
            self.assertEqual(takein.run_suite(config, "store", config.spaces["store"])["said"], "at " + os.path.join(envs, config.env_name("shop")), "the kit's own is known by its folder alone")

    def test_a_room_with_an_environment_does_not_see_the_user_s_packages(self):
        for own in False, True:
            there = takein.user_base(os.path.join(self.tmp, str(own)), own=own)
            with open(os.path.join(there, "lib", "python3.11", "site-packages", "factory.pth")) as h:
                self.assertEqual(".local" in h.read(), not own)

    def test_a_file_whose_name_is_no_text(self):
        at = self.repo(os.path.join(self.root, "shop", "store"), {".gitignore": "data\n", "x": "x"})
        os.makedirs(os.path.join(at, "data"))
        for p in b"data/caf\xe9.csv", b"caf\xe9.csv":
            with open(os.path.join(os.fsencode(at), p), "wb"):
                pass
        s = {"dir": at, "branch": "main"}
        self.assertEqual(takein.ignored_code(s), [])
        self.assertIn("caf\\xe9.csv", takein.not_its_branch(s))

    def test_what_the_vault_s_own_check_proved_and_a_test_of_it_left_out(self):
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "x"\n')
        self.older(**self.BUILT)
        takein.take(config, self.old)
        done = takein.read(config.vault_dir)
        done["requirements"]["clock-store-r1"].update(check=True, state="proven", needs=[])
        done["suites"] = {"store": {"commit": "a", "exit": 0, "said": "", "ended": True, "tests": {"t": {"tags": [], "how": "passed"}}, "left": {"t.py::slow": ["clock-store-r1"]}}}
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
            takein.suites(config, run=lambda c, name, s: ran.append(name) or {"commit": "a", "exit": 0, "said": "", "tests": {}})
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
                takein.suites(config, run=lambda c, name, s: {"commit": "a", "exit": 0, "said": "", "tests": {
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
