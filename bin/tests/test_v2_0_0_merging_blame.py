#!/usr/bin/env python3
"""v2.0.0 (part 3, K1 and K2): what is an order's own fault on a branch that is red, and the settings files its suites run with.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_merging_blame.py'
"""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v2_0_0_copies import NOW, TESTED, Space  # noqa: E402


class Blame(Space):
    def test_a_failing_test_of_the_order_s_own_is_not_hidden_by_the_branch_s(self):
        failing = "import unittest\nimport clock\n\n\nclass %s(unittest.TestCase):\n    def test_it(self):\n        self.assertEqual(clock.hour(), 9)\n"
        self.write(self.repo, {"tests/test_broken.py": failing % "Broken"})
        self.commit(self.repo, "the owner's own")
        for n, test in enumerate((TESTED, "python3 -m pytest -q -p factory_req")):
            with self.subTest(test=test):
                self.space("store", "builders", test=test)
                a, b = self.picked("test-one-%d" % n, kind="tests"), self.picked("test-two-%d" % n, kind="tests")
                self.confirmed(a, {"tests/test_own_%d.py" % n: failing % "Own"})
                self.confirmed(b, {"notes.txt": "%d\n" % n}, now=NOW + 1)
                said = dict(self.merge(NOW + 2))
                self.assertIn("The branch is red without it too, but not in ", said[a])
                self.assertIn("test_own_%d" % n, said[a].rsplit("but not in", 1)[1])
                self.assertEqual(said[b], "merged")
                self.board._order_change(self.vault, a, "kit", NOW, "withdraw", lambda rec, o: o.update(status="withdrawn"))

    def test_a_run_that_breaks_before_any_test_is_the_order_s_own(self):
        failing = "import unittest\n\n\nclass Broken(unittest.TestCase):\n    def test_it(self):\n        self.fail()\n"
        self.write(self.repo, {"tests/test_broken.py": failing})
        self.commit(self.repo, "the owner's own")
        self.space("store", "builders", test="python3 -m pytest -q")
        a = self.picked(kind="tests")
        self.confirmed(a, {"conftest.py": "raise ImportError('no')\n"})
        self.assertIn("not so: its run ends otherwise (exit 4, the branch's 1)", dict(self.merge())[a])

    def test_one_that_puts_part_of_it_right_is_not_blamed_for_the_rest(self):
        failing = "import unittest\n%s\n\nclass T(unittest.TestCase):\n    def test_it(self):\n        self.fail()\n"
        self.write(self.repo, {"tests/test_a.py": failing % "import gone\n", "tests/test_b.py": failing % ""})
        self.commit(self.repo, "the owner's own")
        self.space("store", "builders", test="python3 -m pytest -q")
        a, b = self.picked("one-thing"), self.picked("another-thing")
        self.confirmed(a, {"tests/test_a.py": "import clock\n"})
        self.confirmed(b, {"tests/test_a.py": "import clock\n", "tests/test_c.py": failing % ""}, now=NOW + 1)
        said = dict(self.merge(NOW + 2))
        self.assertIn("without this order either", said[a])
        self.assertIn("but not in tests/test_c.py::T::test_it", said[b])

    def test_a_failure_s_name_in_the_words_of_each_runner(self):
        for said, name in (("FAILED tests/test_a.py::T::test_x - boom", "tests/test_a.py::T::test_x"), ("ERROR: tests.test_own (unittest.loader._FailedTest.tests.test_own)", "tests.test_own (unittest.loader._FailedTest.tests.test_own)"),
                           ("not ok 3 - adds up", "adds up"), ("--- FAIL: TestAdds (0.00s)", "TestAdds"), ("  \u25cf sums \u203a adds up", "sums \u203a adds up"), ("\u2716 adds up (1.2ms)", "adds up")):
            self.assertEqual(self.merging._failing(said), {name})

    def test_a_settings_file_only_the_copy_has(self):
        self.write(self.repo, {".gitignore": ".env\n"})
        self.commit(self.repo, "what is ignored")
        self.space("store", "builders", test="test -e .env -o ! -e needs.txt && " + TESTED)
        a = self.picked()
        self.write(self.at(a), {".env": "PORT=1\n"})
        self.confirmed(a, {"needs.txt": "x\n"})
        said = dict(self.merge())[a]
        self.assertIn("sent back: ", said)
        self.assertIn("Its copy alone has .env, which git does not hold", said)
        self.assertTrue(os.path.exists(self.at(a) + "/.env"))

    def test_a_settings_file_put_aside_by_a_merge_that_was_killed(self):
        self.write(self.repo, {".gitignore": ".env\n"})
        self.commit(self.repo, "what is ignored")
        self.write(self.repo, {".env": "PORT=2\n"})
        a = self.picked()
        self.write(self.at(a), {".env": "PORT=1\n"})
        self.confirmed(a, {"notes.txt": "two\n"})
        with mock.patch.object(self.copies, "env_back"), mock.patch.object(self.merging, "_suites", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.merge()
        with open(self.at(a) + "/.env") as h:
            self.assertEqual(h.read(), "PORT=2\n")
        self.merging._copy_at(self.config(), self.o(a), "HEAD")
        with open(self.at(a) + "/.env") as h:
            self.assertEqual(h.read(), "PORT=1\n")

    def test_a_settings_file_the_owner_put_right_since(self):
        self.write(self.repo, {".gitignore": ".env\n"})
        self.commit(self.repo, "what is ignored")
        self.write(self.repo, {".env": "PORT=1\n"})
        self.space("store", "builders", test="grep -qx PORT=2 .env && " + TESTED)
        a = self.picked()
        self.confirmed(a, {"notes.txt": "two\n"})
        self.assertIn("without this order either", dict(self.merge())[a])
        self.write(self.repo, {".env": "PORT=2\n"})
        with mock.patch.object(self.copies, "take_away"):
            self.assertEqual(dict(self.merge(NOW + 1))[a], "merged")
        with open(self.at(a) + "/.env") as h:
            self.assertEqual(h.read(), "PORT=1\n", "its room's own is put back: the scan looks for what it holds")


if __name__ == "__main__":
    unittest.main()
