#!/usr/bin/env python3
"""v2.0.0 (part 2, K2): one set of versions for the project, one environment for each room, and a change of version as an order the
kit works.

The environments are real ones, made by a stand-in `conda` that copies one virtual environment, and pip installs invented wheels from a
folder: nothing is fetched.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_versions.py'
"""
import errno
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(KIT, "bin"))
import test_fleetwatch as W  # noqa: E402
import test_v19_1_commands as Wd  # noqa: E402
import versions  # noqa: E402

NOW, MIN = W.NOW, 60
CONDA = """#!/bin/sh
[ -e "$FAKE_CONDA/broken" ] && { echo "conda: broken" >&2; exit 1; }
for a; do case "$was" in -p) at="$a";; esac; was="$a"; done
cp -a "$FAKE_CONDA/template" "$at"
"""


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], check=True,
                          capture_output=True, text=True).stdout.strip()


def wheel(folder, name, version, code, requires=()):
    info = "%s-%s.dist-info/" % (name, version)
    with zipfile.ZipFile(os.path.join(folder, "%s-%s-py3-none-any.whl" % (name, version)), "w") as z:
        z.writestr(name + ".py", code)
        z.writestr(info + "METADATA", "Metadata-Version: 2.1\nName: %s\nVersion: %s\n%s" % (
            name, version, "".join("Requires-Dist: %s\n" % r for r in requires)))
        z.writestr(info + "WHEEL", "Wheel-Version: 1.0\nGenerator: t\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
        z.writestr(info + "RECORD", "")


class Words(unittest.TestCase):
    """Names and versions, read as Python's packaging reads them."""

    def test_versions_sort(self):
        order = ["1.0.dev1", "1.0a1", "1.0b2", "1.0rc1", "1.0", "1.0.post1", "1.1", "1.10", "2.0", "1!0.1"]
        self.assertEqual(sorted(reversed(order), key=versions.parsed), order)
        self.assertEqual(versions.parsed("1.0"), versions.parsed("v1.0.0"))
        self.assertIsNone(versions.parsed("latest"))

    def test_what_a_declaration_allows(self):
        for spec, version, want in ((">=1.2,<2", "1.10", True), (">=1.2,<2", "2.0", False), ("==1.2.*", "1.2.9", True),
                                    ("==1.2.*", "1.20", False), ("~=1.4.2", "1.4.9", True), ("~=1.4.2", "1.5", False),
                                    ("!=1.3", "1.3.0", False), ("", "7", True), ("(>=1)", "1", True), ("newest", "1", None)):
            with self.subTest(spec=spec, version=version):
                self.assertIs(versions.allows(spec, version), want)

    def test_what_a_repository_declares(self):
        files = {"requirements.txt": "clock>=1  # why\n-r more/dev.txt\n--index-url x\nGears_Kit[fast]==2 ; python_version > '3'\n",
                 "more/dev.txt": "cogs @ https://example.invalid/cogs.zip\n-r ../requirements.txt\n",
                 "pyproject.toml": '[project]\ndependencies = ["springs~=1.0"]\n[project.optional-dependencies]\nx = ["dials"]\n',
                 "setup.cfg": "[options]\ninstall_requires =\n  hands<3\n",
                 "environment.yml": "name: x\ndependencies:\n  - python=3.11\n  - levers=1.4\n  - pip\n  - pip:\n    - bells==1\nchannels:\n  - y\n"}
        got = {(n, w) for n, w, _ in versions.declared(files.get)}
        self.assertEqual(got, {("clock", ">=1"), ("gears-kit", "==2"), ("cogs", None), ("springs", "~=1.0"), ("dials", ""), ("hands", "<3"),
                               ("levers", "==1.4.*"), ("pip", ""), ("python", "==3.11.*"), ("bells", "==1")})


class Made(Wd.Board):
    """A project of five spaces in two rooms, whose list has clock 1.0 in both."""

    SPACES = {"store": {"room": "builders", "test": "python use.py"}, "gauge": {"room": "builders", "test": "python use.py"},
              "parts": {"room": "builders", "test": "python use.py"}, "shelf": {"room": "readers", "test": "python use.py"},
              "desk": {"room": "readers", "test": "python use.py"}}

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.kept = os.path.realpath(tempfile.mkdtemp(prefix="versions-test-"))
        cls.addClassCleanup(shutil.rmtree, cls.kept, True)
        subprocess.run([sys.executable, "-m", "venv", os.path.join(cls.kept, "template")], check=True, capture_output=True)
        wheels = os.path.join(cls.kept, "wheels")
        os.makedirs(wheels)
        wheel(wheels, "clock", "1.0", "def tick(): return 1\ndef old(): return 1\n", ["cogs"])
        wheel(wheels, "clock", "2.0", "def tick(): return 2\n", ["cogs"])
        wheel(wheels, "clock", "3.0", "def tick(): return 3\n", ["cogs>=2"])
        wheel(wheels, "cogs", "1.0", "teeth = 1\n")
        wheel(wheels, "cogs", "2.0", "teeth = 2\n")
        wheel(wheels, "gears", "1.0", "")
        os.makedirs(os.path.join(cls.kept, "bin"))
        with open(os.path.join(cls.kept, "bin", "conda"), "w") as h:
            h.write(CONDA)
        os.chmod(os.path.join(cls.kept, "bin", "conda"), 0o755)

    def setUp(self):
        super().setUp()
        was = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(was)))
        os.environ.update(PATH=os.path.join(self.kept, "bin") + os.pathsep + os.environ["PATH"], FAKE_CONDA=self.kept,
                          PIP_NO_INDEX="1", PIP_FIND_LINKS=os.path.join(self.kept, "wheels"))
        self.addCleanup(lambda: os.path.exists(self.kept + "/broken") and os.remove(self.kept + "/broken"))
        self.envs = os.path.join(self.root, "envs")
        self.write_config('\n[ops]\nconda_envs_dir = "%s"\n\n[versions]\nfree_gb = 0\n' % self.envs)
        for name, s in self.SPACES.items():
            self.files(name, {"use.py": "import clock\nclock.tick()\n"})
        with open(os.path.join(self.root, "versions.toml"), "w") as h:
            h.write(versions.list_text({"libraries": {"clock": "1.0"}, "own": {}, "rooms": {"builders": ["clock"], "readers": ["clock"]},
                                        "brought": {"cogs": "1.0"}}))

    def files(self, space, files):
        repo = os.path.join(self.root, self.SPACES[space]["room"], space)
        if os.path.isdir(os.path.join(repo, ".git")) and not os.path.exists(os.path.join(repo, ".git", "config")):
            shutil.rmtree(os.path.join(repo, ".git"))
            git(repo, "init", "-q", "-b", "main")
        for name, text in files.items():
            with open(os.path.join(repo, name), "w") as h:
                h.write(text)
            git(repo, "add", name)
        git(repo, "commit", "-q", "-m", "files")
        return repo

    def start(self):
        """The first environments, as the first `factory up` makes them."""
        versions.change(self.config(), "first", {}, now=NOW)

    def ask(self, *args, where="planner", **more):
        return self.run_board("add", "version", *args, where=where, **more)

    def asked(self, *args, where="planner"):
        r = self.ask(*args, where=where)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.board.settle(self.vault, NOW)
        return r.stdout.split()[0]

    def order(self, oid):
        return self.board.load(self.vault).orders[oid]

    def now(self):
        return versions.read_state(self.config()).get("now")

    def text(self):
        with open(versions.list_path(self.config())) as h:
            return h.read()

    def has(self, room):
        return versions.installed(self.config(), self.config().env_name(room))


class Change(Made):
    def test_the_first_environments_are_the_list_s(self):
        self.start()
        config = self.config()
        self.assertEqual([config.env_name(r) for r in ("builders", "readers")], [config.naming["env_prefix"] + r + "__1" for r in ("builders", "readers")])
        self.assertEqual(self.has("builders"), {"clock": "1.0", "cogs": "1.0"})
        link = versions.prefix(config, config.naming["env_prefix"] + "builders")
        self.assertEqual(os.path.realpath(link), os.path.realpath(versions.prefix(config, config.env_name("builders"))))
        self.assertFalse(os.access(os.path.join(os.path.realpath(link), "pyvenv.cfg"), os.W_OK) and os.getuid() != 0)
        self.assertEqual(versions.change(config, "first", {}, now=NOW), [], "nothing lacks")

    def test_all_green_takes_over_in_every_room_that_has_it(self):
        self.start()
        oid = self.asked("clock==2.0", "--why", "it ticks faster")
        self.assertEqual(versions.work(self.config(), NOW), [(oid, "done")])
        self.assertEqual(self.order(oid)["status"], "done")
        for room in ("builders", "readers"):
            self.assertEqual(self.has(room), {"clock": "2.0", "cogs": "1.0"}, "what it brings stays")
            self.assertTrue(self.config().env_name(room).endswith("__2"))
        self.assertEqual(versions.read_list(versions.list_path(self.config()))["libraries"], {"clock": "2.0"})
        self.assertEqual(versions.news(self.config()), [], "no library new to the list")

    def test_one_space_red_out_of_five_and_nothing_changes(self):
        self.start()
        self.files("shelf", {"use.py": "import clock\nclock.old()\n"})
        before, text = self.now(), self.text()
        oid = self.asked("clock==2.0", "--why", "it ticks faster")
        [(_, said)] = versions.work(self.config(), NOW)
        o = self.order(oid)
        self.assertEqual((o["status"], o["stuck_by"]), ("stuck", "version"))
        self.assertIn("shelf: its suite failed", o["stuck"])
        self.assertEqual([n for n in self.SPACES if n + ": its suite" in o["stuck"]], ["shelf"])
        self.assertEqual((self.now(), self.text()), (before, text))
        self.assertEqual(sorted(n for n in os.listdir(self.envs) if n.endswith("__2")), [])
        import floor
        jobs = [j for j in floor.stuck_jobs(self.board.load(self.vault)) if j["order"] == oid]
        self.assertEqual([j["version"] for j in jobs], ["change of version: clock 2.0"])
        words = floor.PLANNER_PROMPTS["version"] % dict(jobs[0], stem="planner")
        self.assertIn("add version", words)
        again = self.asked("clock==2.0", "--why", "shelf no longer uses old()")
        self.assertEqual((self.order(oid)["status"], self.order(oid)["replaced_by"]), ("withdrawn", again))

    def test_two_changes_at_once_and_one_waits(self):
        self.start()
        first, second = self.asked("clock==2.0", "--why", "a"), self.asked("gears==1.0", "--room", "readers", "--why", "b")
        with versions.only_one(self.config()) as mine:
            self.assertTrue(mine)
            self.assertEqual(versions.work(self.config(), NOW), [], "another process is at one")
        self.assertEqual([self.order(o)["status"] for o in (first, second)], ["open", "open"])
        self.assertEqual(versions.work(self.config(), NOW), [(first, "done"), (second, "done")])
        self.assertEqual(self.has("readers"), {"clock": "2.0", "cogs": "1.0", "gears": "1.0"}, "the second is built on the first")
        self.assertEqual(self.has("builders"), {"clock": "2.0", "cogs": "1.0"})

    def test_the_kit_stopped_half_way(self):
        self.start()
        oid = self.asked("clock==2.0", "--why", "a")
        before = self.now()

        def killed(*a):
            raise KeyboardInterrupt                         # nothing of its own runs after it, as after a kill
        for at, half in (("suite", True), ("tag", False)):
            with self.subTest(at=at):
                was, tidied = getattr(versions, at), versions.remove
                setattr(versions, at, killed)
                versions.remove = killed if half else tidied
                try:
                    with self.assertRaises(KeyboardInterrupt):
                        versions.work(self.config(), NOW)
                finally:
                    setattr(versions, at, was)
                    versions.remove = tidied
                self.assertEqual(self.order(oid)["status"], "picked")
                if half:
                    self.assertEqual(self.now(), before)
                    self.assertTrue(os.path.isdir(versions.prefix(self.config(), self.config().naming["env_prefix"] + "readers__2")))
        begun = []
        versions.versions_pass(self.config(), NOW + 2 * MIN, start=lambda c: begun.append(versions.work(c, NOW)), running=lambda s: False)
        self.assertEqual(begun, [[(oid, "done")]])
        self.assertEqual(versions.read_list(versions.list_path(self.config()))["libraries"], {"clock": "2.0"})
        self.assertEqual(self.has("readers")["clock"], "2.0")
        self.assertEqual([k for k in versions.read_state(self.config()) if k in ("making", "writing", "waits")], [])

    def test_a_disk_with_no_room(self):
        self.start()
        oid = self.asked("clock==2.0", "--why", "a")
        before = self.now()
        usage = shutil.disk_usage
        self.addCleanup(setattr, shutil, "disk_usage", usage)
        shutil.disk_usage = lambda p: usage(p)._replace(free=1000)
        [(_, said)] = versions.work(self.config(), NOW)
        self.assertIn("make room", said)
        self.assertEqual((self.now(), self.order(oid)["status"]), (before, "picked"))
        import floor
        begun = []
        go = lambda at: versions.versions_pass(self.config(), at, start=lambda c: begun.append(at), running=lambda s: False)  # noqa: E731
        go(NOW + 2 * MIN)
        self.assertEqual(begun, [], "tried again after versions.retry_minutes")
        self.assertTrue([f for f in floor.findings(self.config()) if "make room" in f["what"]], "the owner is told")
        self.assertIn("version.waits", [r for r, _ in versions.check(self.config())])
        go(NOW + 11 * MIN)
        self.assertEqual(begun, [NOW + 11 * MIN])
        shutil.disk_usage = usage

        def full(*a, **k):
            raise OSError(errno.ENOSPC, "No space left on device")
        was = versions.installed                            # it fills up on the way
        versions.installed = full
        try:
            self.assertIn("filled up", versions.work(self.config(), NOW)[0][1])
        finally:
            versions.installed = was
        self.assertEqual([n for n in os.listdir(self.envs) if n.endswith("__2")], [])
        self.assertEqual(versions.work(self.config(), NOW), [(oid, "done")])

    def test_a_process_still_on_the_environment_of_before(self):
        self.start()
        config = self.config()
        old = config.env_name("builders")
        for n, v in enumerate(("2.0", "1.0"), 2):
            self.asked("clock==" + v, "--why", "a")
            if n == 3:
                p = subprocess.Popen([versions.python(config, old), "-c", "import sys; sys.stdin.read()"], stdin=subprocess.PIPE)
                self.addCleanup(p.wait)
                self.addCleanup(p.stdin.close)
                time.sleep(0.3)
            versions.work(self.config(), NOW)
        tidied = versions.tidy(self.config())
        self.assertEqual(tidied, [config.naming["env_prefix"] + "readers__1"], "builders' is in use, and __2 is the set before")
        self.assertTrue(os.path.isdir(versions.prefix(config, old)))
        p.stdin.close()
        p.wait()
        self.assertEqual(versions.tidy(self.config(), kept=[old]), [], "a session was started on it")
        self.assertEqual(versions.tidy(self.config()), [old])

    def test_what_a_library_brings_moves_only_when_it_must(self):
        self.start()
        self.asked("gears==1.0", "--room", "builders", "--why", "a")
        versions.work(self.config(), NOW)
        oid = self.asked("clock==3.0", "--why", "a")
        self.assertEqual(versions.work(self.config(), NOW), [(oid, "done")])
        for room, more in (("builders", {"gears": "1.0"}), ("readers", {})):
            self.assertEqual(self.has(room), dict({"clock": "3.0", "cogs": "2.0"}, **more))
        self.assertEqual(versions.read_list(versions.list_path(self.config()))["brought"], {"cogs": "2.0"})

    def test_a_version_nobody_has(self):
        self.start()
        oid = self.asked("clock==9", "--why", "a")
        versions.work(self.config(), NOW)
        self.assertIn("do not install together", self.order(oid)["stuck"])

    def test_going_back_is_the_whole_product(self):
        self.start()
        self.asked("clock==2.0", "--why", "a")
        versions.work(self.config(), NOW)
        self.assertEqual(versions.go_back(self.config(), NOW), ["builders", "readers"])
        self.assertEqual([self.has(r)["clock"] for r in ("builders", "readers")], ["1.0", "1.0"])
        self.assertEqual(versions.read_list(versions.list_path(self.config()))["libraries"], {"clock": "1.0"})

    def test_a_library_new_to_the_list_is_the_day_s_news(self):
        self.start()
        oid = self.asked("gears==1.0", "--why", "the hour hand", where="builders")
        versions.work(self.config(), NOW)
        self.assertEqual(versions.news(self.config()), [{"t": NOW, "library": "gears", "version": "1.0", "rooms": ["builders"], "by": "builders",
                                                         "why": "the hour hand", "order": oid}])
        said = []
        versions.show(self.config(), said.append)
        self.assertIn("gears 1.0", " ".join(said))

    def test_the_project_s_own_library_is_installed_at_a_version(self):
        self.start()
        repo = self.files("parts", {"dials.py": "face = 1\n"})
        config = self.config()
        got = dict(versions.empty(), libraries={"dials": "0.1"}, own={"dials": "parts"}, rooms={"readers": ["dials"]})
        sha = git(repo, "rev-parse", "HEAD")
        self.assertEqual(versions._source(config, got, "dials", {"dials": versions.commit_of(config, got, "dials")}),
                         "dials @ git+file://%s@%s" % (repo, sha))
        versions.tag(config, got, {"dials": sha})
        self.files("parts", {"dials.py": "face = 2\n"})
        self.assertEqual(versions.commit_of(config, got, "dials"), sha, "a version is the commit it was made of, whatever came after")

    def test_a_working_folder_is_refused(self):
        self.start()
        env = self.config().env_name("builders")
        run = subprocess.run
        self.addCleanup(setattr, subprocess, "run", run)
        subprocess.run = lambda *a, **k: subprocess.CompletedProcess(a, 0, json.dumps(
            [["dials", "1", {"url": "file:///work/dials", "dir_info": {"editable": True}}]]), "")
        with self.assertRaisesRegex(versions.Red, "from a working folder"):
            versions.installed(self.config(), env)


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


class Asking(Made):
    def test_what_is_refused_where_it_is_asked(self):
        for args, where, words in ((("clock", "--why", "a"), "planner", "is no change of version"), (("clock==2.0",), "planner", "say why"),
                                   (("gears==1.0", "--why", "a"), "planner", "say the rooms"),
                                   (("gears==1.0", "--room", "attic", "--why", "a"), "planner", "is no room"),
                                   (("gears==1.0", "--room", "readers", "--why", "a"), "builders", "its own room only"),
                                   (("gears==none", "--why", "a"), "planner", "nothing to take out"),
                                   (("clock==2.0", "--why", "a"), "vault", "is not the vault's")):
            with self.subTest(args=args, where=where):
                r = self.ask(*args, where=where)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(words, r.stderr)

    def test_a_change_given_up_frees_what_waits_for_it(self):
        oid = self.asked("clock==2.0", "--why", "a")
        tid = self.new_task("Keep the store", component="store")
        after = self.board.add_order(self.vault, tid, "builders", NOW, "planner", after=[oid], what="keep-the-store")
        self.board.settle(self.vault, NOW)
        self.assertEqual(self.order(after)["status"], "held")
        r = self.run_board("withdraw", oid, "--why", "nobody needs it", where="planner")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.board.settle(self.vault, NOW)
        self.assertEqual((self.order(oid)["status"], self.order(after)["status"]), ("withdrawn", "open"))


class Check(Made):
    def rules(self):
        return [r for r, _ in versions.check(self.config())]

    def test_a_declaration_that_disagrees(self):
        self.assertEqual(self.rules(), [])
        self.files("store", {"requirements.txt": "clock>=1\n"})
        self.assertEqual(self.rules(), [])
        self.files("store", {"requirements.txt": "clock>=2\ngears\n"})
        self.assertEqual([l for _, l in versions.check(self.config())], [
            "store: requirements.txt declares clock >=2, and the list has 1.0",
            "store: requirements.txt declares gears, which is not on the list for its room, builders"])
        self.files("store", {"requirements.txt": "", "pyproject.toml": '[project]\nrequires-python = ">=3.10.2"\n'})
        self.assertEqual(self.rules(), [])
        self.files("store", {"pyproject.toml": '[project]\nrequires-python = ">=3.99"\n'})
        self.assertEqual(self.rules(), ["version.declared"])

    def test_a_list_changed_by_hand(self):
        self.start()
        path = versions.list_path(self.config())
        text = self.text()
        with open(path, "w") as h:
            h.write(text.replace('"clock" = "1.0"', '"clock" = "2.0"'))
        self.assertEqual(self.rules(), ["version.by-hand"])
        with open(path, "w") as h:
            h.write("[libraries\n")
        self.assertEqual(self.rules(), ["version.list"])

    def test_a_bare_check_says_them(self):
        import fleetcheck
        self.files("store", {"requirements.txt": "gears\n"})
        self.assertIn("version.declared", [r for r, _ in fleetcheck.check_spaces(self.config())])


class UnderWay(Made):
    """What was begun on an environment ends on it."""

    def setUp(self):
        super().setUp()
        self.start()
        os.makedirs(os.path.join(self.root, "_tools", "launch"), exist_ok=True)
        self.on("builders")
        tid = self.new_task("Keep the store", component="store")
        self.first, self.next = [self.board.add_order(self.vault, tid, "builders", NOW, "planner", what=w) for w in ("keep-it", "count-it")]
        self.board.settle(self.vault, NOW)
        self.restarted = []

    def on(self, stem):
        with open(os.path.join(self.root, "_tools", "launch", stem + ".env"), "w") as h:
            h.write(versions.prefix(self.config(), self.config().env_name(stem)) + "\n")

    def turn(self):
        return versions.versions_pass(self.config(), NOW, start=lambda c: versions.work(c, NOW), running=lambda s: s == "builders",
                                      restart=lambda stem: (self.restarted.append(stem), self.on(stem))[0])

    def pick(self, oid):
        r = self.run_board("pick", oid, where="builders")
        return r.returncode, r.stdout + r.stderr

    def test_an_order_ends_where_it_began_and_the_next_waits_for_the_new_one(self):
        self.assertEqual(self.pick(self.first)[0], 0)
        old = self.config().env_name("builders")
        self.assertEqual(self.order(self.first)["env"], old)
        self.asked("clock==2.0", "--why", "a")
        self.turn()
        self.assertNotEqual(self.config().env_name("builders"), old)
        self.turn()
        self.assertEqual(self.restarted, [], "an order is in work there")
        import closing
        self.assertIn("the versions changed", closing.waits(self.config(), self.board.load(self.vault), self.order(self.next), NOW))
        self.assertNotEqual(self.pick(self.next)[0], 0)
        self.board.change(self.vault, self.first, {}, "kit", NOW)
        self.board._order_change(self.vault, self.first, "kit", NOW, "t", lambda rec, o: o.update(status="done"))
        self.turn()
        self.assertEqual(self.restarted, ["builders"])
        code, said = self.pick(self.next)
        self.assertEqual(code, 0, said)
        self.assertEqual(self.order(self.next)["env"], self.config().env_name("builders"))

    def test_an_order_that_waits_for_the_change_goes_on_where_it_is_made(self):
        self.assertEqual(self.pick(self.first)[0], 0)
        oid = self.asked("gears==1.0", "--why", "a", where="builders")
        r = self.run_board("wait", self.first, "--on", oid, "--where", "the hour hand", where="builders")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.turn()
        self.turn()
        self.assertEqual(self.restarted, ["builders"])

    def test_what_waits_on_an_order_of_the_same_agent_is_not_locked_with_it(self):
        self.assertEqual(self.pick(self.first)[0], 0)
        r = self.run_board("wait", self.first, "--on", self.next, "--where", "half", where="builders")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.asked("clock==2.0", "--why", "a")
        self.turn()
        self.turn()
        self.assertEqual(self.restarted, [])
        code, said = self.pick(self.next)
        self.assertEqual(code, 0, said)

    def test_a_change_it_waited_for_is_no_reason_to_move_it_later(self):
        self.assertEqual(self.pick(self.first)[0], 0)
        oid = self.asked("gears==1.0", "--why", "a", where="builders")
        self.run_board("wait", self.first, "--on", oid, "--where", "the hour hand", where="builders")
        self.turn()
        self.turn()
        self.assertEqual(self.restarted, ["builders"])
        self.board.settle(self.vault, NOW)
        self.assertEqual(self.pick(self.first)[0], 0)
        r = self.run_board("ask", self.first, "--to", "vault", "--question", "which hand?", "--where", "half", where="builders")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(versions.begun(self.board.load(self.vault), self.order(self.first)))

    def test_a_session_in_a_turn_is_not_restarted(self):
        self.asked("clock==2.0", "--why", "a")
        import fleetfresh
        was = fleetfresh.read_lanes
        self.addCleanup(setattr, fleetfresh, "read_lanes", was)
        fleetfresh.read_lanes = lambda config, now: {"builders": {"state": "working"}}
        self.turn()
        self.turn()
        self.assertEqual(self.restarted, [])
        fleetfresh.read_lanes = lambda config, now: {}
        self.turn()
        self.assertEqual(self.restarted, ["builders"])

    def test_a_session_started_again_goes_on_where_its_order_began(self):
        self.assertEqual(self.pick(self.first)[0], 0)
        old = self.order(self.first)["env"]
        self.asked("clock==2.0", "--why", "a")
        self.turn()
        self.assertEqual(os.path.basename(versions.env_for_start(self.config(), "builders")), old)
        self.assertNotEqual(os.path.basename(versions.env_for_start(self.config(), "readers")), old)
        self.board._order_change(self.vault, self.first, "kit", NOW, "t", lambda rec, o: o.update(status="done"))
        self.assertEqual(os.path.basename(versions.env_for_start(self.config(), "builders")), self.config().env_name("builders"))

    def test_an_environment_an_order_names_stays(self):
        self.assertEqual(self.pick(self.first)[0], 0)
        old = self.order(self.first)["env"]
        for v in ("2.0", "1.0"):
            self.asked("clock==" + v, "--why", "a")
            self.turn()
            self.on("builders")
        self.turn()
        self.assertTrue(os.path.isdir(versions.prefix(self.config(), old)))


if __name__ == "__main__":
    unittest.main()
