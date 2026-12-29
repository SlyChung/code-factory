#!/usr/bin/env python3
"""v2.0.0 (part 2, K2): what the seventeenth to twenty-first reviews of the versions found.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_versions_end.py'
"""
import os
import sys
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v2_0_0_versions as V  # noqa: E402
import test_v2_0_0_versions_first as First  # noqa: E402

versions, NOW, Made = V.versions, V.NOW, V.Made


class ReviewSeventeen(Made):
    """The seventeenth review of K2."""

    def test_the_room_built_meanwhile_starts_though_another_cannot_be(self):
        First.ReviewThirteen.wrong(self)
        versions.env_for_start(self.config(), "builders")
        self.assertIsNone(versions.first(self.config(), "builders"))       # it waited while another process built it
        with self.assertRaisesRegex(versions.Red, "readers"):
            versions.first(self.config(), "readers")

    def test_a_build_named_with_a_version_is_that_build(self):
        for has, asked, want in (("2.1.0+cpu", "2.1.0+cu121", False), ("2.1.0+cu121", "2.1+CU121", True), ("2.1.0", "2.1.0+cu121", False),
                                 ("2.1.0+cu121", "2.1.0", True), ("2.1", "2.1.0", True), ("2.2", "2.1", False), ("1+a.b", "1.0+a-b", True)):
            with self.subTest(has=has, asked=asked):
                self.assertIs(versions.is_it(has, asked), want)

    def test_an_environment_of_before_in_the_link_s_place_is_named(self):
        self.start()
        env = self.now()["rooms"]["readers"]
        link = versions.prefix(self.config(), env.rpartition("__")[0])
        os.remove(link)
        os.makedirs(link)
        self.assertEqual([line.split(" ")[0] for rule, line in versions.check(self.config()) if rule == "version.link"], [link])

    def test_an_agent_builds_no_environment_itself(self):
        with mock.patch.dict(os.environ, CLAUDECODE="1"):
            with mock.patch.object(versions, "first", lambda *a: self.fail("built")), self.assertRaisesRegex(versions.Red, "CLAUDECODE is set"):
                versions.env_for_start(self.config(), "builders")
        self.start()
        with mock.patch.dict(os.environ, CLAUDECODE="1"):                 # one that is there is said: a restart asks for it
            self.assertTrue(os.path.isdir(versions.env_for_start(self.config(), "builders")))


class ReviewEighteen(Made):
    """The eighteenth review of K2."""

    def test_what_another_room_waits_for_keeps_no_room_from_starting(self):
        change = versions.change

        def full(config, order, what, *rest, only=None, **more):
            if only != "builders":
                raise versions.Waits("no room on the disk for readers")
            return change(config, order, what, *rest, only=only, **more)
        with mock.patch.object(versions, "change", full):
            self.assertTrue(os.path.isdir(versions.env_for_start(self.config(), "builders")))
            self.assertIsNone(versions.first(self.config(), "builders"))
            with self.assertRaisesRegex(versions.Waits, "no room on the disk"):
                versions.first(self.config(), "readers")

    def test_an_environment_that_cannot_be_made_is_no_fault_of_the_versions(self):
        self.start()
        oid = self.asked("clock==2.0", "--why", "a")
        open(os.path.join(self.kept, "broken"), "w").close()
        [(_, said)] = versions.work(self.config(), NOW)
        self.assertRegex(said, "^waits: no environment could be made")
        os.remove(os.path.join(self.kept, "broken"))
        self.assertEqual(versions.work(self.config(), NOW + 1), [(oid, "done")])

    def test_conda_s_brackets_are_no_parts(self):
        parts = {}
        files = {"environment.yml": "dependencies:\n  - clock[version='>=1.2,<3']\n  - pip:\n    - gears[fast]==1\n"}
        versions.declared(files.get, "3.11", parts)
        self.assertEqual(parts, {"gears": {"fast"}})

    def test_an_order_picked_again_forgets_the_environment_of_before(self):
        self.start()
        tid = self.new_task("Keep the store", component="store")
        oid = self.board.add_order(self.vault, tid, "builders", NOW, "planner", what="keep-it")
        self.board.settle(self.vault, NOW)
        self.board.pick(self.vault, oid, "builders", NOW, "toy_builders__1")
        self.board._order_change(self.vault, oid, "builders", NOW, "put down", lambda rec, o: o.update(status="open"))
        self.board.pick(self.vault, oid, "builders", NOW)
        self.assertNotIn("env", self.order(oid))


class ReviewNineteen(Made):
    """The nineteenth review of K2."""

    @unittest.skipUnless(sys.platform.startswith("linux"), "another system adopts no process")
    def test_what_a_suite_detaches_ends_with_it(self):
        log, at = os.path.join(self.root, "log"), os.path.join(self.root, "pid")
        away = ("import os, sys, time\nif not os.fork():\n    os.setsid()\n    if not os.fork():\n        open(%r, 'w').write(str(os.getpid()))\n"
                "        time.sleep(60)\n    os._exit(0)\nwhile not os.path.exists(%r): time.sleep(.01)\ntime.sleep(%%d)" % (at, at))
        for stays, limit, want in ((0, 30, 0), (60, 2, 124)):
            with self.subTest(stays=stays):
                self.assertEqual(versions._run([sys.executable, "-c", away % stays], log, timeout=limit), want)
                with open(at) as h:
                    pid = int(h.read())
                os.remove(at)
                with self.assertRaises(ProcessLookupError):
                    os.kill(pid, 0)

    def test_a_session_just_typed_into_is_not_started_again(self):
        import fleetfresh
        import typist
        self.start()
        os.makedirs(os.path.join(self.root, "_tools", "launch"), exist_ok=True)
        with open(os.path.join(self.root, "_tools", "launch", "builders.env"), "w") as h:
            h.write(versions.prefix(self.config(), self.config().env_name("builders")) + "\n")
        self.asked("clock==2.0", "--why", "a")
        versions.work(self.config(), NOW)
        with mock.patch.multiple(typist, running=lambda s: True, has_claude=lambda s: True, gate_open=lambda *a: True,
                                 line=lambda *a, **k: (typist.SUBMITTED, "")):
            self.assertEqual(typist.send(self.config(), "builders", "a question for you", now=NOW)[0], typist.SUBMITTED)
        begun = []
        for now, want in ((NOW + 5, []), (NOW + 90, ["builders"])):
            with mock.patch.object(fleetfresh, "read_lanes", lambda config, now: {"builders": {"state": "idle"}}):
                versions.versions_pass(self.config(), now, start=lambda c: None, running=lambda s: s == "builders", restart=begun.append)
            self.assertEqual(begun, want)


class ReviewTwenty(Made):
    """The twentieth review of K2."""

    def test_a_process_of_another_user_s_ends_no_suite_red(self):
        import signal
        import spacecode
        self.addCleanup(signal.signal, signal.SIGTERM, signal.getsignal(signal.SIGTERM))
        asked = []

        def kill(pid, sig):
            asked.append(pid)
            if len(asked) > 3:
                self.fail("asked again and again")
            raise PermissionError(1, "not yours")
        with mock.patch.object(spacecode, "left_running", lambda: [7]), mock.patch.object(spacecode.os, "kill", kill):
            spacecode.clear()
        self.assertEqual(asked, [7])

    def test_a_change_that_is_stuck_is_no_line_of_the_owner_s(self):
        self.start()
        oid = self.asked("dials==9", "--room", "builders", "--why", "a")
        versions.work(self.config(), NOW)
        self.assertEqual(self.order(oid)["status"], "stuck")
        self.assertEqual(self.board.for_owner(self.board.load(self.vault), NOW), [])


class ReviewTwentyOne(Made):
    """The twenty-first review of K2."""

    def test_a_library_with_no_commit_stops_only_the_rooms_that_have_it(self):
        with open(versions.list_path(self.config()), "w") as h:
            h.write(versions.list_text({"libraries": {"clock": "1.0", "partslib": "1.0"}, "own": {"partslib": "parts"}, "brought": {},
                                        "rooms": {"builders": ["clock", "partslib"], "readers": ["clock"]}}))
        config = self.config()
        config.spaces["parts"]["branch"] = "nowhere"
        self.assertTrue(os.path.isdir(versions.env_for_start(config, "readers")))
        with self.assertRaisesRegex(versions.Red, "partslib"):
            versions.env_for_start(config, "builders")

    def test_a_suite_closes_no_session(self):
        log = os.path.join(self.root, "log")
        code = versions._run([sys.executable, os.path.join(HERE, "..", "factory"), "down", "builders"], log, cwd=self.root,
                             env=dict(os.environ))
        with open(log) as h:
            self.assertIn("nobody in the factory", h.read())
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
