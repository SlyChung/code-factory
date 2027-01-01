"""v2.0.0 (part 6, K3): what stands in a space's folder when its suite runs, and pytest runs that end early or run twice (bin/takein.py,
testing/factory_outcomes.py)."""
import contextlib
import os
import shutil
import subprocess
import sys
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v2_0_0_takein_suites as S  # noqa: E402
import takein  # noqa: E402
from test_v2_0_0_takein import conformance, git, put, task  # noqa: E402


class TheFolders(S.SuiteBase):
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

    def test_a_command_of_a_repository_s_settings_that_hangs(self):
        import restarts
        self.repo(os.path.join(self.root, "shop", "store"), {".gitattributes": "a.txt filter=x\n", "a.txt": "1\n"})
        config = self.config('[spaces.store]\nroom = "shop"\ntest = "true"\n')
        s = config.spaces["store"]
        git(s["dir"], "config", "filter.x.clean", "sleep 30; cat")
        began = time.monotonic()
        with mock.patch.object(takein, "GIT_SECONDS", 1):
            self.assertIn("git cannot say what ", takein.run_suite(config, "store", s)["held"])
        with mock.patch.object(takein, "LOOK", 0.5), mock.patch.object(restarts, "no_start", return_value="a halt"), self.assertRaises(takein.Wrong):
            takein.run_suite(config, "store", s)
        self.assertLess(time.monotonic() - began, 25)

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

    def test_a_file_whose_name_is_no_text(self):
        at = self.repo(os.path.join(self.root, "shop", "store"), {".gitignore": "data\n", "x": "x"})
        os.makedirs(os.path.join(at, "data"))
        for p in b"data/caf\xe9.csv", b"caf\xe9.csv":
            with open(os.path.join(os.fsencode(at), p), "wb"):
                pass
        s = {"dir": at, "branch": "main"}
        self.assertEqual(takein.ignored_code(s), [])
        self.assertIn("caf\\xe9.csv", takein.not_its_branch(s))


class HowASuiteEnds(S.SuiteBase):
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
