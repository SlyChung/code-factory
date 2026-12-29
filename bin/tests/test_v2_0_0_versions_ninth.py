#!/usr/bin/env python3
"""v2.0.0 (part 2, K2): what the ninth review of the versions found.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_versions_ninth.py'
"""
import os
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v2_0_0_versions as V  # noqa: E402

versions, NOW, Made = V.versions, V.NOW, V.Made


class ReviewNine(Made):
    """The ninth review of K2."""

    def test_the_parts_recorded_are_those_it_was_built_with(self):
        self.files("store", {"requirements.txt": "clock[loud]\n"})
        self.start()
        suite, asked = versions.suite, []

        def meanwhile(*a):
            if not asked:
                asked.append(self.files("store", {"requirements.txt": "clock[loud,fine]\n"}))
            return suite(*a)
        with mock.patch.object(versions, "suite", meanwhile):
            self.asked("clock==2.0", "--why", "a")
            versions.work(self.config(), NOW)
        self.assertEqual(versions.read_state(self.config())["now"]["extras"]["builders"], {"clock": ["loud"]})
        self.assertIn("clock[fine]", " ".join(l for _, l in versions.check(self.config())))

    def test_an_agent_the_monitor_has_no_lane_of(self):
        import fleetfresh
        import theloop
        self.start()
        self.asked("clock==2.0", "--why", "a")
        versions.work(self.config(), NOW)
        os.makedirs(os.path.join(self.root, "_tools", "launch"), exist_ok=True)
        with open(os.path.join(self.root, "_tools", "launch", "builders.env"), "w") as h:
            h.write(versions.prefix(self.config(), self.config().naming["env_prefix"] + "builders__1") + "\n")
        begun, was = [], {"last_call": NOW - 9000, "pane": True}
        for lane, ended, want in ((dict(was, state="working"), NOW, []), (dict(was, state="working"), None, ["builders"])):
            with mock.patch.object(fleetfresh, "read_lanes", lambda config, now: {"readers": {"state": "idle"}}), mock.patch.object(
                    theloop, "pane_lanes", lambda *a, **k: {"builders": lane}), mock.patch.object(theloop, "turn_ended", lambda *a: ended):
                versions.versions_pass(self.config(), NOW, start=lambda c: None, running=lambda s: s == "builders", restart=begun.append)
            self.assertEqual(begun, want)

    def test_a_declaration_of_the_wrong_kind(self):
        self.files("store", {"pyproject.toml": '[project]\noptional-dependencies = ["x"]\n'})
        self.assertIn("pyproject.toml, which cannot be read", " ".join(l for _, l in versions.check(self.config())))
        self.start()
        oid = self.asked("clock==2.0", "--why", "a")
        self.assertEqual(versions.work(self.config(), NOW), [(oid, "done")])

    def test_the_watcher_s_own_start_stands_still_for_no_build(self):
        begun = []
        with mock.patch.dict(os.environ, FACTORY_START_WAIT="0"), mock.patch.object(versions, "start_work", begun.append):
            with self.assertRaisesRegex(versions.Waits, "is being built"):
                versions.env_for_start(self.config(), "builders")
        self.assertEqual(len(begun), 1)
        self.assertEqual(versions.work(self.config(), NOW), [])
        self.assertEqual(self.has("builders")["clock"], "1.0")

    def test_who_uses_an_environment_by_a_link_to_its_folder(self):
        self.start()
        env = versions.read_state(self.config())["now"]["rooms"]["builders"]
        os.symlink(self.envs, os.path.join(self.root, "by-a-link"))
        p = subprocess.Popen(["sleep", "60"], env=dict(os.environ, CONDA_PREFIX=os.path.join(self.root, "by-a-link", env)))
        self.addCleanup(lambda: (p.kill(), p.wait()))
        self.assertIn(p.pid, [pid for pid, _ in versions.used_by(self.config(), env)])


if __name__ == "__main__":
    unittest.main()
