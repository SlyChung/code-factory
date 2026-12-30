#!/usr/bin/env python3
"""v2.0.0 (part 2, K2): what the ninth and tenth reviews of the versions found.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_versions_ninth.py'
"""
import os
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v2_0_0_versions_change as V  # noqa: E402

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
        with open(os.path.join(self.root, "_tools", "launch", "builders.runs-on"), "w") as h:
            h.write(versions.prefix(self.config(), self.config().naming["env_prefix"] + "builders__1") + "\n")
        begun, was = [], {"last_call": NOW - 9000, "pane": True}
        for lane, ended, want in ((dict(was, state="working"), NOW, []), (dict(was, state="working"), None, ["builders"])):
            with mock.patch.object(fleetfresh, "read_lanes", lambda config, now: {"readers": {"state": "idle"}}), mock.patch.object(
                    theloop, "pane_lanes", lambda *a, **k: {"builders": lane}), mock.patch.object(theloop, "turn_ended", lambda *a: ended):
                versions.versions_pass(self.config(), NOW, start=lambda c: None, running=lambda s: s == "builders", restart=begun.append)
            self.assertEqual(begun, want)

    def test_a_session_that_imports_the_module_moves_no_version(self):
        import fleetlib
        self.start()
        self.asked("clock==2.0", "--why", "a")
        versions.work(self.config(), NOW)
        before = versions.read_state(self.config())
        to_three = {"libraries": {"clock": "3.0"}, "rooms": None, "space": None}
        with mock.patch.dict(os.environ, {"CLAUDECODE": "1"}):
            for way in (lambda: versions.go_back(self.config(), NOW), lambda: versions.change(self.config(), "x", to_three, now=NOW),
                        lambda: versions.work(self.config(), NOW)):
                with self.assertRaises(fleetlib.Refused):
                    way()
        self.assertEqual(versions.read_state(self.config()), before)

    def test_the_watcher_s_start_asks_who_its_parents_are_and_no_more(self):
        import fleetlib
        begun = []
        with mock.patch.dict(os.environ, {"CLAUDECODE": "1"}), mock.patch.object(versions.subprocess, "Popen", lambda argv, env, **k: begun.append(env)):
            versions.start_work(self.config())
            with mock.patch.object(fleetlib, "claude_ancestor", lambda *a, **k: "claude"), self.assertRaises(fleetlib.Refused):
                versions.start_work(self.config())
        versions.RUNNING.clear()
        self.assertEqual(["CLAUDECODE" in env for env in begun], [False])

    def test_a_declaration_of_the_wrong_kind(self):
        self.files("store", {"pyproject.toml": '[project]\noptional-dependencies = ["x"]\n'})
        self.assertIn("pyproject.toml, which cannot be read", " ".join(l for _, l in versions.check(self.config())))
        self.start()
        oid = self.asked("clock==2.0", "--why", "a")
        self.assertEqual(versions.work(self.config(), NOW), [(oid, "done")])

    def test_the_watcher_s_own_start_stands_still_for_no_build(self):
        begun = []
        with mock.patch.dict(os.environ, FACTORY_START_WAIT="0"), mock.patch.object(versions, "start_work", begun.append):
            with self.assertRaisesRegex(versions.Waits, "once it is there"):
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


class ReviewTen(Made):
    """The tenth review of K2."""

    def test_the_first_work_of_all(self):
        self.assertFalse(os.path.exists(versions.folder(self.config())))
        popen = mock.Mock()
        with mock.patch.object(versions.subprocess, "Popen", popen):
            versions.start_work(self.config())
        versions.RUNNING.clear()
        self.assertEqual(popen.call_count, 1)

    def test_a_suite_that_installs_changes_nothing(self):
        self.start()
        self.files("store", {"use.py": "import clock, os\nwith open(os.path.join(os.path.dirname(clock.__file__), 'more.py'), 'w') as h:\n    h.write('')\n"})
        self.asked("clock==2.0", "--why", "a")
        [(_, said)] = versions.work(self.config(), NOW)
        self.assertIn("stuck: store: its suite failed", said)
        self.assertIn("ermission", said)

    def test_a_first_environment_that_waited(self):
        with mock.patch.object(versions, "change", side_effect=versions.Waits("the index is away")):
            versions.work(self.config(), NOW)
        self.assertIn("version.waits", [r for r, _ in versions.check(self.config())])
        begun = []
        versions.versions_pass(self.config(), NOW + 9000, start=begun.append, running=lambda s: False)
        self.assertEqual(len(begun), 1, "tried again, with no order that waits")
        versions.env_for_start(self.config(), "builders")
        self.assertEqual(versions.check(self.config()), [])

    def test_going_back_is_not_undone_by_an_order_not_yet_closed(self):
        import board
        self.start()
        oid = self.asked("clock==2.0", "--why", "a")
        with mock.patch.object(board, "close_mail_order", side_effect=OSError("no room")):
            versions.work(self.config(), NOW)
        self.assertEqual(self.has("builders")["clock"], "2.0")
        versions.go_back(self.config(), NOW)
        self.assertEqual(versions.work(self.config(), NOW), [(oid, "done")])
        self.assertEqual(self.has("builders")["clock"], "1.0")

    def test_a_library_of_the_project_s_own_asked_for_again(self):
        self.start()
        oid = self.asked("dials==1.0", "--room", "builders", "--space", "store", "--why", "a")
        versions.work(self.config(), NOW)
        self.assertEqual(self.order(oid)["status"], "stuck")
        self.assertIn("dials 1.0 (built from store; for builders)", self.run_board("show", oid, where="planner").stdout)
        r = self.run_board("add", "version", "dials==1.0", "gears==1.0", "--room", "builders", "--why", "b", where="planner")
        self.assertIn("--space store", r.stderr)
        again = self.asked("dials==1.0", "--room", "builders", "--why", "mended")
        self.assertEqual(self.order(again)["change"]["space"], "store")


if __name__ == "__main__":
    unittest.main()
