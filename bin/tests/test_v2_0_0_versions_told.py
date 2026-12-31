#!/usr/bin/env python3
"""v2.0.0 (part 2, K2): what the fourth and fifth reviews of the versions found.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_versions_told.py'
"""
import os
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v2_0_0_versions_change as V  # noqa: E402

versions, NOW, git, Made = V.versions, V.NOW, V.git, V.Made


class ReviewFour(Made):
    """The fourth review of K2."""

    def test_a_room_the_set_before_has_not_is_built_from_its_list(self):
        self.start()
        self.asked("clock==2.0", "--why", "a")
        versions.work(self.config(), NOW)
        state = versions.read_state(self.config())
        new = state["now"]["rooms"]["readers"]
        del state["before"]["rooms"]["readers"]
        versions.write_state(self.config(), state)
        versions.go_back(self.config(), NOW)
        self.assertFalse(os.path.lexists(versions.prefix(self.config(), self.config().naming["env_prefix"] + "readers")))
        at = versions.env_for_start(self.config(), "readers")
        self.assertNotIn(os.path.basename(at), (new, self.config().naming["env_prefix"] + "readers"))
        self.assertEqual(self.has("readers")["clock"], "1.0")

    def test_an_environment_of_the_old_kit_is_not_the_kit_s(self):
        old = versions.prefix(self.config(), self.config().naming["env_prefix"] + "builders")
        os.makedirs(self.envs)
        subprocess.run(["cp", "-a", os.path.join(self.kept, "template"), old], check=True)
        self.assertEqual(versions.env_for_start(self.config(), "builders"), old + "__1")

    def test_the_extras_a_space_declares_are_installed(self):
        self.files("store", {"requirements.txt": "clock[loud]>=1\n"})
        got = versions.read_list(versions.list_path(self.config()))
        self.assertEqual(versions._source(self.config(), got, "clock", {}, {"clock": {"loud"}}), "clock[loud]==1.0")
        self.files("store", {"requirements.txt": ""})
        self.start()
        self.assertEqual(versions.check(self.config()), [])
        self.files("store", {"requirements.txt": "clock[quiet]\n"})
        self.assertIn("clock[quiet]", " ".join(l for _, l in versions.check(self.config())))
        oid = self.asked("clock==1.0", "--why", "its quiet part")
        self.assertEqual(versions.work(self.config(), NOW), [(oid, "done")])
        self.assertEqual(versions.check(self.config()), [])

    def test_what_conda_alone_has_is_said_and_stops_no_change(self):
        self.start()
        self.files("store", {"environment.yml": "dependencies:\n  - ffmpeg\n  - pip:\n    - clock\n"})
        self.assertIn("ffmpeg", " ".join(l for _, l in versions.check(self.config())))
        oid = self.asked("clock==2.0", "--why", "a")
        self.assertEqual(versions.work(self.config(), NOW), [(oid, "done")])

    def test_a_package_that_names_itself(self):
        files = {"pyproject.toml": '[project]\nname = "Store"\n[project.optional-dependencies]\ndev = ["clock"]\nall = ["store[dev]"]\n',
                 "setup.cfg": "[metadata]\nname = store\n[options.extras_require]\nall =\n  store[dev]\n"}
        self.assertEqual({n for n, _, _ in versions.declared(files.get)}, {"clock"})

    def test_an_error_nobody_expected_is_told_and_tried_later(self):
        oid = self.asked("clock==2.0", "--why", "a")
        with open(versions.list_path(self.config()), "w") as h:
            h.write("[libraries\n")
        [(_, said)] = versions.work(self.config(), NOW)
        self.assertIn("waits:", said)
        begun = []
        versions.versions_pass(self.config(), NOW + 60, start=lambda c: begun.append(1), running=lambda s: False)
        self.assertEqual(begun, [], "after versions.retry_minutes")
        import floor
        self.assertTrue([f for f in floor.findings(self.config()) if oid in f["what"]])

    def test_the_planner_s_list_says_what_a_failed_change_is(self):
        self.start()
        self.asked("clock==9", "--why", "a")
        versions.work(self.config(), NOW)
        r = self.run_board("jobs", "planner", where="planner")
        self.assertIn("change of version: clock 9", r.stdout)
        self.assertNotIn("denials", r.stdout)

    def test_another_python_is_for_every_room_or_none(self):
        self.start()
        ours = self.config().naming["python"]
        self.write_config('\n[naming]\npython = "3.99"\n\n[ops]\nconda_envs_dir = "%s"\n\n[versions]\nfree_gb = 0\n' % self.envs)
        self.assertIn("version.python", [r for r, _ in versions.check(self.config())])
        self.asked("gears==1.0", "--room", "readers", "--why", "a")
        versions.work(self.config(), NOW)
        self.assertEqual({e[-3:] for e in self.now()["rooms"].values()}, {"__2"})
        self.assertEqual(self.now()["python"], "3.99")
        self.assertNotEqual(ours, "3.99")
        self.assertEqual(versions.check(self.config()), [])


class ReviewFive(Made):
    """The fifth review of K2."""

    def declares(self, **files):
        parts = {}
        files = {k.replace("_", "."): v for k, v in files.items()}
        got = versions.declared(files.get, "3.11", parts)
        return {(n, w) for n, w, where in got if where in files}, parts, {n for n, _, where in got if where not in files}

    def test_the_parts_a_setup_cfg_asks_for(self):
        got, parts, _ = self.declares(setup_cfg="[options]\ninstall_requires =\n  clock[loud]>=1\n")
        self.assertEqual((got, parts), ({("clock", ">=1")}, {"clock": {"loud"}}))

    def test_a_conda_program_after_pip_s_libraries(self):
        got, _, others = self.declares(
            environment_yml="dependencies:\n  - python=3.11\n  - pip:\n    - bells==1\n    - -r requirements.txt\n  - ffmpeg\n  - levers 1.4\n")
        self.assertEqual(got, {("bells", "==1"), ("python", "==3.11.*")})
        self.assertEqual(others, {"ffmpeg", "levers"})

    def test_what_names_no_library(self):
        got, _, others = self.declares(
            setup_cfg="[options]\ninstall_requires = file: more.txt\n", more_txt="gears\n",
            pyproject_toml='[tool.setuptools.dynamic]\ndependencies = {file = ["base.txt"]}\n', base_txt="cogs\n",
            requirements_txt="git+https://example.invalid/a.git\nvendor/foo.whl\n./more\n.[dev]\nclock\n")
        self.assertEqual(got, {("clock", ""), ("cogs", ""), ("gears", "")})
        self.assertEqual(others, {"git+https://example.invalid/a.git", "vendor/foo.whl", "./more"})
        self.start()
        self.files("store", {"requirements.txt": "clock\nvendor/foo.whl\n"})
        self.assertIn("vendor/foo.whl", " ".join(l for _, l in versions.check(self.config())))
        oid = self.asked("clock==2.0", "--why", "a")
        self.assertEqual(versions.work(self.config(), NOW), [(oid, "done")])

    def test_an_index_that_does_not_answer_is_waited_for(self):
        self.start()
        oid = self.asked("clock==2.0", "--why", "a")
        with mock.patch.dict(os.environ, PIP_INDEX_URL="http://127.0.0.1:1/simple", PIP_RETRIES="1", NO_PROXY="127.0.0.1"):
            del os.environ["PIP_NO_INDEX"], os.environ["PIP_FIND_LINKS"]
            [(_, said)] = versions.work(self.config(), NOW)
        self.assertIn("waits: the network", said)
        self.assertEqual(versions.work(self.config(), NOW), [(oid, "done")])

    def test_a_library_of_the_project_s_own_that_moves(self):
        self.files("gauge", {"more.py": "more = 1\n"})
        got = {"libraries": {"gears": "1.0"}, "own": {"gears": "store"}, "rooms": {}, "brought": {}}
        was = {"list": got, "commits": {"gears": versions.commit_of(self.config(), got, "gears")}}
        moved = dict(got, own={"gears": "gauge"})
        self.assertEqual(versions.commit_of(self.config(), got, "gears", was), was["commits"]["gears"])
        self.assertNotEqual(versions.commit_of(self.config(), moved, "gears", was), was["commits"]["gears"])

    def test_an_environment_is_no_setup_of_a_goal(self):
        import vaultnotes
        _, [(_, why)] = vaultnotes.parse_setup(["setup::", "  - environment: store"])
        self.assertIn("factory board add version", why)


if __name__ == "__main__":
    unittest.main()
