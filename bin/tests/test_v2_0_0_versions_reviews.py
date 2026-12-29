#!/usr/bin/env python3
"""v2.0.0 (part 2, K2): what the reviews of the versions found.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_versions_reviews.py'
"""
import json
import os
import shutil
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v2_0_0_versions as V  # noqa: E402

versions, NOW, git, Made = V.versions, V.NOW, V.git, V.Made


class ReviewOne(Made):
    """The first review of K2."""

    def test_a_room_that_has_it_by_another_library_moves_too(self):
        self.start()
        self.asked("cogs==2.0", "--room", "readers", "--why", "a")
        versions.work(self.config(), NOW)
        self.assertEqual([self.has(r)["cogs"] for r in ("builders", "readers")], ["2.0", "2.0"])

    def test_a_space_with_only_its_page_is_no_red_suite(self):
        self.start()
        repo = os.path.join(self.root, "readers", "desk")
        git(repo, "rm", "-q", "use.py")
        git(repo, "commit", "-q", "-m", "none")
        self.files("desk", {"CLAUDE.md": "# desk\n"})
        oid = self.asked("clock==2.0", "--why", "a")
        self.assertEqual(versions.work(self.config(), NOW), [(oid, "done")])

    def test_a_space_that_cannot_be_tested_is_red(self):
        self.start()
        repo = os.path.join(self.root, "readers", "shelf")
        git(repo, "branch", "-m", "main", "master")
        oid = self.asked("clock==2.0", "--why", "a")
        versions.work(self.config(), NOW)
        self.assertIn("shelf: it has no branch main", self.order(oid)["stuck"])
        git(repo, "branch", "-m", "master", "main")
        os.rename(repo, repo + ".away")
        again = self.asked("clock==2.0", "--why", "a")
        versions.work(self.config(), NOW)
        self.assertIn("the folder of the space shelf is missing", self.order(again)["stuck"])
        r = self.run_board("show", again, where="planner")
        for words in ("clock 2.0", "the folder of the space shelf is missing"):
            self.assertIn(words, r.stdout, "the planner reads what failed")

    def test_what_a_declaration_is_for(self):
        for marker, want in (('python_version < "3.11"', False), ("python_version >= '3.8' and sys_platform == 'linux'", True),
                             ("sys_platform == 'win32' or python_version > '3.10'", True), ("sys_platform == 'win32'", False),
                             ("(os_name == 'nt' or platform_system == 'Windows') and python_version > '3'", False),
                             ("extra == 'fast'", True), ("python_version in '3.10 3.11'", True), ("platform_release > '1'", True),
                             ("python_full_version < '3.11.4'", True), ("nonsense", True), ("'3.12' <= python_version", False)):
            with self.subTest(marker=marker):
                self.assertIs(versions.applies(marker, "3.11"), want)
        self.files("store", {"requirements.txt": "clock>=1\npywin32; sys_platform == 'win32'\n"})
        self.assertEqual(versions.check(self.config()), [])

    def test_a_new_room_leaves_the_set_before(self):
        self.start()
        self.asked("clock==2.0", "--why", "a")
        versions.work(self.config(), NOW)
        gone = versions.prefix(self.config(), self.config().env_name("readers"))
        versions.remove(self.config(), os.path.basename(gone))
        versions.env_for_start(self.config(), "readers")
        self.assertTrue(self.config().env_name("readers").endswith("readers__3"))
        versions.go_back(self.config(), NOW)
        self.assertEqual([self.has(r)["clock"] for r in ("builders", "readers")], ["1.0", "1.0"])

    def test_the_kit_stopped_before_it_tagged_and_told(self):
        self.start()
        self.files("parts", {"dials.py": "face = 1\n", "setup.py": "from setuptools import setup\nsetup(name='dials', version='0.1', py_modules=['dials'])\n"})
        oid = self.asked("gears==1.0", "--room", "readers", "--why", "a")
        was = versions.settled

        def killed(*a):
            raise KeyboardInterrupt
        versions.settled = killed
        try:
            with self.assertRaises(KeyboardInterrupt):
                versions.work(self.config(), NOW)
        finally:
            versions.settled = was
        state = versions.read_state(self.config())
        state["now"]["list"]["own"], state["now"]["list"]["libraries"]["dials"] = {"dials": "parts"}, "0.1"
        sha = git(os.path.join(self.root, "builders", "parts"), "rev-parse", "HEAD")
        state["now"]["commits"] = {"dials": sha}
        versions.write_state(self.config(), state)
        self.assertEqual(versions.work(self.config(), NOW), [(oid, "done")])
        self.assertEqual(git(os.path.join(self.root, "builders", "parts"), "rev-parse", "dials-0.1"), sha)
        self.assertEqual([n["library"] for n in versions.news(self.config())], ["gears"])
        versions.work(self.config(), NOW)
        self.assertEqual(len(versions.news(self.config())), 1)

    def test_a_change_that_waits_can_be_given_up(self):
        self.start()
        oid = self.asked("clock==2.0", "--why", "a")
        usage = shutil.disk_usage
        self.addCleanup(setattr, shutil, "disk_usage", usage)
        shutil.disk_usage = lambda p: usage(p)._replace(free=1000)
        versions.work(self.config(), NOW)
        shutil.disk_usage = usage
        with versions.only_one(self.config()):
            r = self.run_board("withdraw", oid, "--why", "too big", where="planner")
            self.assertIn("is under way", r.stderr)
        r = self.run_board("withdraw", oid, "--why", "too big", where="planner")
        self.assertEqual((r.returncode, self.order(oid)["status"]), (0, "withdrawn"), r.stderr)
        self.assertNotIn("waits", versions.read_state(self.config()))

    def test_only_a_trade_s_environment_is_built_from_the_list(self):
        import factory_config
        path = os.path.join(self.root, "factory.toml")
        with open(path) as h:
            text = h.read()
        self.assertIn("[agents.keeper]\n", text)
        with open(path, "w") as h:
            h.write(text.replace("[agents.keeper]\n", '[agents.keeper]\nenv = "auto"\n'))
        with self.assertRaisesRegex(factory_config.ConfigError, "agents.keeper.env"):
            self.config()


class ReviewTwo(Made):
    """The second review of K2."""

    def test_a_change_of_no_room_is_refused_and_blocks_nothing(self):
        self.start()
        self.asked("gears==1.0", "--room", "builders", "--why", "a")
        versions.work(self.config(), NOW)
        r = self.ask("gears==none", "--why", "a", where="readers")
        self.assertIn("gears is in no room this change names", r.stderr)

    def test_a_room_that_is_gone_stops_no_change(self):
        self.start()
        path = os.path.join(self.root, "factory.toml")
        state = versions.read_state(self.config())
        state["now"]["list"]["rooms"]["attic"] = ["clock", "gears"]
        state["now"]["list"]["libraries"]["gears"] = "1.0"
        versions.write_state(self.config(), state)
        oid = self.asked("clock==2.0", "--why", "a")
        self.assertEqual(versions.work(self.config(), NOW), [(oid, "done")])
        self.assertTrue(os.path.isfile(path))
        oid = self.asked("gears==none", "--why", "a")
        self.assertEqual(versions.work(self.config(), NOW), [(oid, "done")])
        self.assertNotIn("gears", versions.in_use(self.config())["libraries"])

    def test_what_an_environment_is_made_with_may_come_from_anywhere(self):
        self.start()
        said = json.dumps([["setuptools", "70", {"url": "file:///croot/setuptools", "dir_info": {}}],
                           ["packaging", "24", {"url": "file:///croot/packaging", "dir_info": {}}]])
        run = subprocess.run
        self.addCleanup(setattr, subprocess, "run", run)
        subprocess.run = lambda *a, **k: subprocess.CompletedProcess(a, 0, said, "")
        self.assertEqual(versions.installed(self.config(), self.config().env_name("builders")), {"packaging": "24"})

    def test_a_stuck_change_of_more_is_not_replaced(self):
        self.start()
        self.files("shelf", {"use.py": "import clock\nclock.old()\n"})
        both = self.asked("clock==2.0", "gears==1.0", "--room", "builders,readers", "--why", "a")
        versions.work(self.config(), NOW)
        self.asked("clock==2.0", "--why", "a", where="builders")
        self.assertEqual(self.order(both)["status"], "stuck")
        again = self.asked("clock==2.0", "gears==1.0", "--room", "builders,readers", "--why", "a")
        self.assertEqual(self.order(both)["replaced_by"], again)

    def test_a_change_that_would_wait_on_itself_is_refused(self):
        self.start()
        oid = self.asked("clock==9", "--why", "a")
        versions.work(self.config(), NOW)
        tid = self.new_task("Keep the store", component="store")
        between = self.board.add_order(self.vault, tid, "builders", NOW, "planner", after=[oid], what="keep-the-store")
        for after in (oid, between):
            self.assertIn("would wait on itself", self.ask("clock==2.0", "--why", "a", "--after", after).stderr)
        self.assertEqual(self.order(oid)["status"], "stuck")

    def test_a_disk_that_fills_up_under_pip_waits(self):
        self.start()
        oid = self.asked("clock==2.0", "--why", "a")
        run = versions._run

        def full(argv, log, **k):
            if "pip" in argv:
                with open(log, "a") as h:
                    h.write("ERROR: Could not install packages due to an OSError: [Errno 28] No space left on device\n")
                return 1
            return run(argv, log, **k)
        versions._run = full
        try:
            self.assertIn("the disk filled up", versions.work(self.config(), NOW)[0][1])
        finally:
            versions._run = run
        self.assertEqual(self.order(oid)["status"], "picked")

    def test_an_environment_yml_as_people_write_them(self):
        text = "dependencies:\n  - python=3.10.*\n  - clock=1.0  # why\n  - cogs=1.0=py310_0\n  - 'gears=1.*'  # x\n  - dials>=2 # y\n"
        self.assertEqual({(n, w) for n, w, _ in versions.declared({"environment.yml": text}.get)}, {
            ("python", "==3.10.*"), ("clock", "==1.0.*"), ("cogs", "==1.0.*"), ("gears", "==1.*"), ("dials", ">=2")})

    def test_what_another_environment_shares_is_not_closed(self):
        self.start()
        at = os.path.realpath(versions.prefix(self.config(), self.config().env_name("builders")))
        mine, shared = os.path.join(at, "mine"), os.path.join(at, "shared")
        os.chmod(at, 0o755)
        for p in (mine, shared):
            with open(p, "w") as h:
                h.write("x")
        os.link(shared, os.path.join(self.root, "elsewhere"))
        versions.close(at)
        self.assertEqual([os.stat(p).st_mode & 0o200 for p in (mine, shared)], [0, 0o200])


if __name__ == "__main__":
    unittest.main()
