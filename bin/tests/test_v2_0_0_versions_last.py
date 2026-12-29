#!/usr/bin/env python3
"""v2.0.0 (part 2, K2): what the sixth review of the versions found.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_versions_last.py'
"""
import os
import shutil
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v2_0_0_versions as V  # noqa: E402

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


if __name__ == "__main__":
    unittest.main()
