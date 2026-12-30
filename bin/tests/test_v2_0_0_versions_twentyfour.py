#!/usr/bin/env python3
"""v2.0.0 (part 2, K2): what the twenty-fourth to twenty-seventh reviews of the versions found.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_versions_twentyfour.py'
"""
import os
import sys
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v2_0_0_versions_change as V  # noqa: E402
import test_v2_0_0_versions_held as Held  # noqa: E402

versions, NOW, Made = V.versions, V.NOW, V.Made


class ASession(Held.Session):
    """A session on the versions of before."""

    def test_a_session_somebody_writes_in_is_not_started_again(self):
        import typist
        self.asked("clock==2.0", "--why", "a")
        with mock.patch.object(typist, "typing", lambda tmux, session: True):
            self.turn()
        with mock.patch.object(typist, "capture", lambda *a: ""), mock.patch.object(typist, "box", lambda pane: "and then we"):
            self.turn()
        self.assertEqual(self.restarted, [])
        self.turn()
        self.assertEqual(self.restarted, ["builders"])

    def test_the_change_just_begun_finds_the_lock_free(self):
        self.asked("clock==2.0", "--why", "a")
        with mock.patch.object(versions, "tidy", lambda *a: self.fail("it holds the lock")):
            versions.versions_pass(self.config(), NOW, start=lambda c: None, running=lambda s: False)

    def test_a_line_that_did_not_go_in_keeps_no_session_on_the_versions_of_before(self):
        import typist
        self.asked("clock==2.0", "--why", "a")
        for got, want in ((typist.SUBMITTED, []), (typist.UNREAD, ["builders"])):
            with mock.patch.multiple(typist, running=lambda s: True, has_claude=lambda s: True, gate_open=lambda *a: True,
                                     line=lambda *a, **k: (got, "")):
                typist.write_ledger(self.config(), "builders", {})
                self.assertEqual(typist.send(self.config(), "builders", "a line", now=NOW)[0], got)
            self.turn()
            self.assertEqual(self.restarted, want)


class ReviewTwentyFour(Made):
    """The twenty-fourth review of K2."""

    def test_libraries_that_conflict_are_named(self):
        self.start()
        config = self.config()
        got = versions.changed_list(self.now()["list"], {"libraries": {"clock": "3.0"}, "rooms": None, "space": None})[0]
        log = os.path.join(self.root, "log")
        with self.assertRaisesRegex(versions.Red, "clock 3.0 depends on cogs>=2; .*cogs==1.0.*whole of it: ") as red:
            versions.build(config, "x__9", "builders", got, {"cogs": "1.0"}, {}, log, config.naming["python"])
        self.assertIn(log, str(red.exception))

    def test_an_environment_whose_python_hangs(self):
        self.start()
        with mock.patch.object(versions, "ANSWER_SECONDS", 1), mock.patch.object(versions, "HOLDS", "import time; time.sleep(60)"):
            with self.assertRaisesRegex(versions.Red, "hangs as it starts"):
                versions.installed(self.config(), self.now()["rooms"]["builders"])

    def test_one_that_hangs_where_no_process_is_adopted(self):
        # macOS: what spacecode.py leaves is ended with its session
        self.start()
        env, was = self.now()["rooms"]["builders"], versions.SPACECODE
        there = os.path.join(self.root, "spacecode.py")
        with open(was) as h, open(there, "w") as to:
            to.write(h.read().replace('proc="/proc"', 'proc="/nowhere"').replace("    adopt()\n", ""))
        begun = time.monotonic()
        with mock.patch.object(versions, "ANSWER_SECONDS", 1), mock.patch.object(versions, "HOLDS", "import time; time.sleep(30)"), mock.patch.object(
                versions, "SPACECODE", there), self.assertRaisesRegex(versions.Red, "hangs as it starts"):
            versions.installed(self.config(), env)
        self.assertLess(time.monotonic() - begun, 20)


class ReviewTwentySeven(Made):
    def test_a_library_with_a_spaces_name_is_not_asked_of_an_index(self):
        r = self.ask("gauge==1.0", "--why", "a", "--room", "builders")
        self.assertIn("gauge is new to the list and has the name of the space gauge", r.stderr)
        self.asked("gauge==1.0", "--why", "a", "--room", "builders", "--space", "gauge")

    def test_a_library_whose_rooms_are_gone_is_asked_for_with_a_room(self):
        got = {"libraries": {"clock": "1.0", "cogs": "1.0"}, "own": {}, "rooms": {"masons": ["clock"], "builders": ["cogs"]}, "brought": {}}
        with open(os.path.join(self.root, "versions.toml"), "w") as h:
            h.write(versions.list_text(got))
        self.assertIn("clock is in no room there is any more (masons)", self.ask("clock==2.0", "--why", "a").stderr)
        self.asked("clock==2.0", "--why", "a", "--room", "readers")


if __name__ == "__main__":
    unittest.main()
