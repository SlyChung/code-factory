#!/usr/bin/env python3
"""v2.0.0 (part 2, K2): what the sixth and seventh reviews of the versions found.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_versions_last.py'
"""
import os
import shutil
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v2_0_0_versions_change as V  # noqa: E402

versions, NOW, git, Made = V.versions, V.NOW, V.git, V.Made


BACKEND = """import zipfile
def build_wheel(folder, config_settings=None, metadata_directory=None):
    info = "gears-1.0.dist-info/"
    with zipfile.ZipFile(folder + "/gears-1.0-py3-none-any.whl", "w") as z:
        z.writestr("gears.py", "teeth = 8")
        z.writestr(info + "METADATA", "Metadata-Version: 2.1\\nName: gears\\nVersion: 1.0\\n")
        z.writestr(info + "WHEEL", "Wheel-Version: 1.0\\nGenerator: t\\nRoot-Is-Purelib: true\\nTag: py3-none-any\\n")
        z.writestr(info + "RECORD", "")
    return "gears-1.0-py3-none-any.whl"
"""


class ReviewSix(Made):
    """The sixth review of K2."""

    def test_a_library_of_the_project_s_own_where_the_path_has_a_blank(self):
        repo = self.files("gauge", {"back.py": BACKEND, "pyproject.toml": '[build-system]\nrequires = []\nbuild-backend = "back"\n'
                                    'backend-path = ["."]\n'})
        there = os.path.join(self.root, "my parts", "gears")
        shutil.copytree(repo, there)
        config = self.config()
        config.spaces["gauge"]["dir"] = there
        got = {"libraries": {"gears": "1.0"}, "own": {"gears": "gauge"}, "rooms": {"builders": ["gears"]}, "brought": {}}
        os.makedirs(self.envs, exist_ok=True)
        versions.build(config, "x__1", "builders", got, {}, {"gears": git(there, "rev-parse", "HEAD")},
                       os.path.join(self.root, "log"), config.naming["python"])
        self.assertEqual(versions.installed(config, "x__1")["gears"], "1.0")

    def test_a_disk_that_fills_up_while_a_space_is_copied(self):
        run = versions._run

        def full(argv, log, **more):
            if argv[:2] != ["git", "clone"]:
                return run(argv, log, **more)
            with open(log, "a") as h:
                h.write("fatal: No space left on device\n")
            return 128
        with mock.patch.object(versions, "_run", full), mock.patch.object(versions.shutil, "disk_usage", lambda w: mock.Mock(free=0)):
            with self.assertRaises(versions.Waits):
                versions.suite(self.config(), "store", "none", os.path.join(self.root, "log"), 1)

    def test_a_disk_the_suite_s_own_folder_filled(self):
        import glob
        import tempfile

        def left(p):
            return mock.Mock(free=0 if glob.glob(os.path.join(tempfile.gettempdir(), "copy-*-kit-*", "**", "big"), recursive=True) else 1 << 40)
        config = self.config()
        config.spaces["store"]["test"] = "touch $TMPDIR/big; echo No space left on device; exit 1"
        with mock.patch.object(versions.shutil, "disk_usage", left), self.assertRaises(versions.Waits):
            versions.suite(config, "store", "none", os.path.join(self.root, "log"), 1)

    def test_a_room_s_missing_environment_moves_no_other(self):
        self.start()
        config = self.config()
        before = versions.read_state(config)["now"]["rooms"]["readers"]
        env = versions.read_state(config)["now"]["rooms"]["builders"]
        versions.remove(config, env)
        wheels = os.path.join(self.root, "wheels")               # the version of cogs it had is no longer to be had
        shutil.copytree(os.path.join(self.kept, "wheels"), wheels)
        os.remove(os.path.join(wheels, "cogs-1.0-py3-none-any.whl"))
        os.environ["PIP_FIND_LINKS"] = wheels
        with self.assertRaises(versions.Red):
            versions.env_for_start(config, "builders")
        self.assertEqual(versions.read_state(config)["now"]["rooms"]["readers"], before)

    def test_a_list_whose_parts_are_no_tables(self):
        for text in ('libraries = ["clock==1.0"]\n', "rooms = 3\n"):
            with self.subTest(text):
                with open(versions.list_path(self.config()), "w") as h:
                    h.write(text)
                self.assertIn("is no table", " ".join(l for _, l in versions.check(self.config())))

    def test_a_rehearsal_is_not_removed_under_a_change(self):
        import rehearsal
        config = self.config()
        with versions.only_one(config), mock.patch.object(rehearsal, "read_marker", lambda root: {
                "config": os.path.join(self.root, "factory", "factory.toml"), "slug": "toy"}), mock.patch.object(
                    rehearsal, "machine", lambda *a: []), mock.patch("factory_config.load", lambda path: config):
            with self.assertRaisesRegex(rehearsal.Refused, "a change of version"):
                rehearsal.remove(self.root, apply=True)
        self.assertTrue(os.path.isdir(self.root))


class ReviewSeven(Made):
    """The seventh review of K2."""

    def test_a_suite_is_nobody_in_the_factory(self):
        log = os.path.join(self.root, "log")
        ask = "import os, sys; sys.path.insert(0, %r); import board; os.environ.pop('CLAUDECODE', 0); print('is', board.caller(None))" % os.path.join(
            HERE, "..")
        self.assertNotEqual(versions._run([sys.executable, "-c", ask], log, env=dict(os.environ, FACTORY_TOML="x")), 0)
        self.assertIn("a space's own code", open(log).read())
        self.assertEqual(versions._run(["sh", "-c", "echo toml=$FACTORY_TOML.; exit 3"], log, env=dict(os.environ, FACTORY_TOML="x")), 3)
        self.assertIn("toml=.", open(log).read())
        import fleetlib
        with mock.patch.object(fleetlib, "_proc_entry", lambda pid, proc: (7, "python3", ["python3", "/k/bin/spacecode.py"], 0)), \
                mock.patch.object(fleetlib, "claude_ancestor", self.real_ancestor):
            self.assertIn("own code", fleetlib.owner_shell_refusal())
        text = "case \"$2\" in ppid=,uid=,comm=) echo 7 0 python3;; ppid=,comm=) echo 7 python3;; *) echo python3 -I /k/bin/spacecode.py bash;; esac"
        with open(os.path.join(self.root, "ps"), "w") as h:                      # a Mac's: the words come from ps
            h.write("#!/bin/sh\n%s\n" % text)
        os.chmod(h.name, 0o755)
        import wayback
        self.assertRaisesRegex(fleetlib.AncestryUnknown, "own code", self.real_ancestor, proc="/none", ps=h.name)
        self.assertIn("spacecode.py", wayback.claude_caller(proc="/none", ps=h.name) or "")

    def test_what_a_stopped_change_left_and_cannot_be_cleared(self):
        oid = self.asked("clock==2.0", "--why", "a")
        with mock.patch.object(versions, "recover", side_effect=PermissionError("not yours")):
            [(at, said)] = versions.work(self.config(), NOW)
        self.assertEqual(at, oid)
        self.assertIn("waits: PermissionError", said)

    def test_what_a_failing_build_prints_stays_off_the_board(self):
        key = "ghp_" + "a1" * 18
        there = self.files("gauge", {"back.py": "raise SystemExit('no answer with %s from https://a:lamp-and-kettle@index.test')\n" % key,
                                     "pyproject.toml": '[build-system]\nrequires = []\nbuild-backend = "back"\nbackend-path = ["."]\n'})
        got = {"libraries": {"gears": "1.0"}, "own": {"gears": "gauge"}, "rooms": {"builders": ["gears"]}, "brought": {}}
        os.makedirs(self.envs, exist_ok=True)
        config, log = self.config(), os.path.join(self.root, "log")
        with self.assertRaises(versions.Red) as why:
            versions.build(config, "x__1", "builders", got, {}, {"gears": git(there, "rev-parse", "HEAD")}, log, config.naming["python"])
        with open(log) as h:
            self.assertIn(key, h.read(), "the log says it")
        for x in (key, "kettle"):
            self.assertNotIn(x, str(why.exception))
        self.assertIn(log, str(why.exception))

    def test_why_an_environment_s_python_does_not_start_is_in_the_log(self):
        log = os.path.join(self.root, "log")
        with mock.patch.object(versions, "what_is_in", return_value=("", "it is gears' fault")), self.assertRaises(versions.Red):
            versions.installed(self.config(), "x__1", log)
        with open(log) as h:
            self.assertIn("it is gears' fault", h.read())

    def test_a_build_that_hangs(self):
        with mock.patch.object(versions, "BUILD_SECONDS", 1):
            with open(os.path.join(self.kept, "bin", "conda")) as h:
                was = h.read()
            self.addCleanup(lambda: open(os.path.join(self.kept, "bin", "conda"), "w").write(was))
            with open(os.path.join(self.kept, "bin", "conda"), "w") as h:
                h.write("#!/bin/sh\nsleep 60\n")
            self.asked("clock==2.0", "--why", "a")
            [(_, said)] = versions.work(self.config(), NOW)
        self.assertIn("waits: building an environment was stopped", said)

    def test_each_wait_is_a_line_of_its_own_on_health(self):
        import fleetfresh
        import floor
        self.start()
        oid = self.asked("clock==2.0", "--why", "a")
        versions.work(self.config(), NOW)
        state = versions.read_state(self.config())
        state["waits"] = {"order": oid, "at": NOW, "why": "the disk is full"}
        versions.write_state(self.config(), state)
        os.makedirs(os.path.join(self.root, "_tools", "launch"), exist_ok=True)
        for stem in ("builders", "readers"):
            with open(os.path.join(self.root, "_tools", "launch", stem + ".runs-on"), "w") as h:
                h.write(versions.prefix(self.config(), self.config().naming["env_prefix"] + stem + "__1") + "\n")
        with mock.patch.object(fleetfresh, "read_lanes", lambda config, now: {}):
            versions.versions_pass(self.config(), NOW, start=lambda c: None, running=lambda s: True)
        said = floor.findings(self.config())
        self.assertEqual(len(said), 3, said)
        self.assertTrue(all(floor.cause_stands(self.config(), f, NOW) for f in said))
        state.pop("waits")
        versions.write_state(self.config(), state)
        self.assertEqual([floor.cause_stands(self.config(), f, NOW) for f in said].count(True), 2)

    def test_more_places_a_repository_declares_in(self):
        files = {"setup.cfg": "[options]\npython_requires = >=3.12\n",
                 "pyproject.toml": '[tool.poetry]\nname = "store"\n[tool.poetry.dependencies]\npython = "^3.10"\nclock = "^2.1"\n'
                                   'cogs = {version = "~1.4", extras = ["fine"]}\ndials = "*"\ngears = "1.2"\nhands = {git = "x"}\n'
                                   'levers = "^0.3"\n[tool.poetry.group.dev.dependencies]\nbells = ">=1,<3"\n'
                                   '[dependency-groups]\ntest = ["springs>=4", {include-group = "dev"}]\n'}
        parts = {}
        got = {(n, w) for n, w, _ in versions.declared(files.get, "3.12", parts)}
        self.assertEqual(got, {("python", ">=3.12"), ("python", ">=3.10,<4"), ("clock", ">=2.1,<3"), ("cogs", ">=1.4,<1.5"), ("dials", ""),
                               ("gears", "==1.2"), ("hands", None), ("levers", ">=0.3,<0.4"), ("bells", ">=1,<3"), ("springs", ">=4")})
        self.assertEqual(parts, {"cogs": {"fine"}})

    def test_the_environment_of_a_report_the_inspector_is_stuck_on_stays(self):
        self.start()
        tid = self.new_task("Keep the store", component="store")
        o = self.board.add_order(self.vault, tid, "builders", NOW, "planner", what="keep-it")
        env = versions.read_state(self.config())["now"]["rooms"]["builders"]
        self.board._order_change(self.vault, o, "kit", NOW, "t", lambda rec, x: x.update(status="stuck", stuck_from="reported", env=env))
        for v in ("2.0", "1.0"):
            self.asked("clock==" + v, "--why", "a")
            versions.work(self.config(), NOW)
        versions.versions_pass(self.config(), NOW, start=lambda c: None, running=lambda s: False)
        self.assertTrue(os.path.isdir(versions.prefix(self.config(), env)))


if __name__ == "__main__":
    unittest.main()
