#!/usr/bin/env python3
"""v2.0.0 (part 2, K2): what the twentieth to twenty-third reviews of the versions found.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_versions_later.py'
"""
import os
import subprocess
import sys
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v2_0_0_versions_change as V  # noqa: E402

versions, NOW, Made = V.versions, V.NOW, V.Made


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


class ReviewTwentyTwo(Made):
    """The twenty-second review of K2."""

    def test_a_suite_that_fills_the_disk_waits(self):
        self.start()
        config, log = self.config(), os.path.join(self.root, "log")
        config.spaces["store"]["test"] = "pwd > %s; echo 'No space left on device' >&2; exit 1" % os.path.join(self.root, "copy")

        def usage(path):                                    # full while the copy is there
            with open(os.path.join(self.root, "copy")) as h:
                return mock.Mock(free=0 if os.path.exists(h.read().strip()) else 1 << 40)
        with mock.patch.object(versions.shutil, "disk_usage", usage), self.assertRaises(versions.Waits):
            versions.suite(config, "store", self.now()["rooms"]["builders"], log, 1)

    def test_a_submodule_whose_host_does_not_answer_waits(self):
        repo = self.files("store", {".gitmodules": '[submodule "more"]\n\tpath = more\n\turl = https://example.invalid/more\n'})
        self.assertTrue(repo)
        run = versions._run

        def silent(argv, log, timeout=None, **more):
            if argv[0] != "sh":
                return run(argv, log, timeout=timeout, **more)
            self.assertTrue(timeout)
            return 124
        with mock.patch.object(versions, "_run", silent), self.assertRaises(versions.Waits):
            versions.suite(self.config(), "store", "none", os.path.join(self.root, "log"), 1)

    def test_a_tag_where_the_owner_signs_every_one(self):
        repo = self.files("parts", {"more.txt": "x\n"})
        for key, value in (("tag.gpgSign", "true"), ("user.name", "t"), ("user.email", "t@example.invalid")):
            subprocess.run(["git", "-C", repo, "config", key, value], check=True)
        commit = V.git(repo, "rev-parse", "HEAD")
        versions.tag(self.config(), {"own": {"partslib": "parts"}, "libraries": {"partslib": "1.0"}}, {"partslib": commit})
        self.assertEqual(V.git(repo, "rev-parse", "refs/tags/partslib-1.0"), commit)


class ReviewTwentyThree(Made):
    """The twenty-third review of K2."""

    def test_what_the_kit_ran_ends_when_the_kit_is_stopped(self):
        at, log = os.path.join(self.root, "pid"), os.path.join(self.root, "log")
        kit = subprocess.Popen([sys.executable, "-c", "import sys; sys.path.insert(0, %r); import versions; versions._run(['sh', '-c', "
                                "'echo $$ > %s; sleep 60'], %r)" % (os.path.join(HERE, ".."), at, log)])
        end = time.monotonic() + 20
        while not (os.path.exists(at) and os.path.getsize(at)) and time.monotonic() < end:
            time.sleep(0.1)
        kit.kill()
        kit.wait()
        with open(at) as h:
            pid = int(h.read())
        while os.path.exists("/proc/%d" % pid) and time.monotonic() < end:
            time.sleep(0.1)
        with self.assertRaises(ProcessLookupError):
            os.kill(pid, 0)

    def test_what_the_owner_told_pip_for_themselves(self):
        with open(os.path.join(self.root, "pip.conf"), "w") as h:
            h.write("[global]\nrequire-virtualenv = true\n")
        with mock.patch.dict(os.environ, PIP_REQUIRE_VIRTUALENV="1", PIP_TARGET=os.path.join(self.root, "elsewhere"),
                             PIP_CONFIG_FILE=os.path.join(self.root, "pip.conf")):
            self.start()
        self.assertEqual(self.has("builders")["clock"], "1.0")


if __name__ == "__main__":
    unittest.main()
