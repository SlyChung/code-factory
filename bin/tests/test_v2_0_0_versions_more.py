#!/usr/bin/env python3
"""v2.0.0 (part 2, K2): what the eighth review of the versions found.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_versions_more.py'
"""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v2_0_0_versions as V  # noqa: E402

versions, NOW, git, Made = V.versions, V.NOW, V.git, V.Made


class ReviewEight(Made):
    """The eighth review of K2."""

    def test_what_is_declared_for_others_is_not_for_this_one(self):
        files = {"pyproject.toml": '[tool.poetry.dependencies]\nclock = [{version = "^1.24", python = "<3.11"}, {version = "^2.0", python = ">=3.11"}]\n'
                                   'cogs = {version = "*", platform = "none-such"}\n',
                 "requirements.txt": "dials==1; platform_python_implementation == 'none-such'\ngears; implementation_name != 'none-such'\n"}
        self.assertEqual({(n, w) for n, w, _ in versions.declared(files.get, "3.10")}, {("clock", ">=1.24,<2"), ("gears", "")})

    def test_a_declaration_stops_no_change(self):
        self.start()
        self.files("store", {"requirements.txt": "clock<2\nnone-such\n"})
        self.assertEqual({r for r, _ in versions.check(self.config())}, {"version.declared"})
        oid = self.asked("clock==2.0", "--why", "a")
        self.assertEqual(versions.work(self.config(), NOW), [(oid, "done")])

    def test_a_list_that_names_what_an_environment_is_made_with(self):
        with open(versions.list_path(self.config()), "w") as h:
            h.write('[libraries]\nsetuptools = "70.0"\n[rooms]\nbuilders = ["setuptools"]\n')
        self.assertIn("is on no list", " ".join(l for _, l in versions.check(self.config())))

    def test_who_uses_an_environment_where_there_is_no_proc(self):
        at = versions.prefix(self.config(), "x__1")
        said = mock.Mock(stdout="  12 %s/bin/python -m feed\n  13 /bin/sh\n" % os.path.realpath(at))
        isdir = os.path.isdir
        with mock.patch.object(versions.os.path, "isdir", lambda p: p != "/proc/self" and isdir(p)), mock.patch.object(
                versions.subprocess, "run", lambda *a, **k: said):
            self.assertEqual([pid for pid, _ in versions.used_by(self.config(), "x__1")], [12])

    def test_half_a_line_of_news(self):
        self.start()
        with open(versions.news_path(self.config()), "a") as h:
            h.write('{"t": 1, "libr')
        oid = self.asked("gears==1.0", "--room", "builders", "--why", "its teeth")
        self.assertEqual(versions.work(self.config(), NOW), [(oid, "done")])
        self.assertEqual([n["library"] for n in versions.news(self.config())], ["gears"])

    def test_news_that_cannot_be_written(self):
        self.start()
        oid = self.asked("gears==1.0", "--room", "builders", "--why", "its teeth")
        with mock.patch.object(versions, "news", side_effect=OSError("no room")):
            [(_, said)] = versions.work(self.config(), NOW)
        self.assertIn("waits: OSError", said)
        self.assertEqual(versions.work(self.config(), NOW), [(oid, "done")])
        self.assertEqual([n["library"] for n in versions.news(self.config())], ["gears"])

    def test_the_submodules_of_a_space_are_in_the_copy(self):
        more = os.path.join(self.root, "more")
        os.makedirs(more)
        git(more, "init", "-q", "-b", "main")
        with open(os.path.join(more, "vendored.py"), "w") as h:
            h.write("teeth = 8\n")
        git(more, "add", "vendored.py")
        git(more, "commit", "-q", "-m", "it")
        repo = self.files("store", {"use.py": "import sys\nsys.path.insert(0, 'vendor')\nimport vendored\n"})
        git(repo, "-c", "protocol.file.allow=always", "submodule", "add", "-q", more, "vendor")
        git(repo, "config", "--file", ".gitmodules", "submodule.vendor.url", "https://example.invalid/more")
        git(repo, "add", ".gitmodules")
        git(repo, "commit", "-q", "-m", "vendor")
        self.start()
        env = versions.read_state(self.config())["now"]["rooms"]["builders"]
        self.assertIsNone(versions.suite(self.config(), "store", env, os.path.join(self.root, "log"), 1))

    def test_with_no_monitor_a_session_s_pane_says_it_is_at_rest(self):
        import fleetfresh
        import theloop
        self.start()
        self.asked("clock==2.0", "--why", "a")
        versions.work(self.config(), NOW)
        os.makedirs(os.path.join(self.root, "_tools", "launch"), exist_ok=True)
        with open(os.path.join(self.root, "_tools", "launch", "builders.env"), "w") as h:
            h.write(versions.prefix(self.config(), self.config().naming["env_prefix"] + "builders__1") + "\n")
        begun = []
        for state, want in (("working", []), ("idle", ["builders"])):
            with mock.patch.object(fleetfresh, "read_lanes", lambda config, now: {}), mock.patch.object(
                    theloop, "pane_lanes", lambda *a, **k: {"builders": {"state": state}}):
                versions.versions_pass(self.config(), NOW, start=lambda c: None, running=lambda s: True, restart=begun.append)
            self.assertEqual(begun, want)


if __name__ == "__main__":
    unittest.main()
