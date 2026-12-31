#!/usr/bin/env python3
"""v2.0.0 (part 3, K1 and K2): the merge's suites run with the settings files of the space's own folder, as a new copy has them.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_merging_settings.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v2_0_0_copies import NOW, TESTED, Space  # noqa: E402


class Settings(Space):
    def test_a_settings_file_only_the_copy_has(self):
        self.write(self.repo, {".gitignore": ".env\n"})
        self.commit(self.repo, "what is ignored")
        self.space("store", "builders", test="test -e .env -o ! -e needs.txt && " + TESTED)
        a = self.picked()
        self.write(self.at(a), {".env": "PORT=1\n"})
        self.confirmed(a, {"needs.txt": "x\n"})
        self.assertIn("sent back: ", dict(self.merge())[a], "no other copy has it")

    def test_a_settings_file_the_owner_put_right_since(self):
        self.write(self.repo, {".gitignore": ".env\n"})
        self.commit(self.repo, "what is ignored")
        self.write(self.repo, {".env": "PORT=1\n"})
        self.space("store", "builders", test="grep -qx PORT=2 .env && " + TESTED)
        a = self.picked()
        self.confirmed(a, {"notes.txt": "two\n"})
        self.assertIn("without this order either", dict(self.merge())[a])
        self.write(self.repo, {".env": "PORT=2\n"})
        self.assertEqual(dict(self.merge(NOW + 1))[a], "merged")

    def test_a_link_to_nothing_and_an_environment_of_that_name(self):
        self.write(self.repo, {".gitignore": ".env\n"})
        self.commit(self.repo, "what is ignored")
        self.space("store", "builders", test="test ! -e .env/bin/tool && " + TESTED)
        a, b = self.picked("one-thing"), self.picked("another-thing")
        os.symlink("/nowhere/at/all", self.at(a) + "/.env")
        self.confirmed(a, {"one.txt": "1\n"})
        self.write(self.at(b), {".env/bin/tool": "built\n"})
        self.confirmed(b, {"two.txt": "2\n"})
        self.write(self.repo, {".env": "PORT=2\n"})
        self.assertEqual(self.merge(), [(a, "merged"), (b, "merged")])

    def test_one_in_a_folder_git_holds_nothing_of(self):
        self.write(self.repo, {".gitignore": "local/\n"})
        self.commit(self.repo, "what is ignored")
        self.write(self.repo, {"config/local/.env": "PORT=1\n"})
        self.space("store", "builders", test="test -e config/local/.env && " + TESTED)
        a = self.picked()
        self.assertTrue(os.path.exists(self.at(a) + "/config/local/.env"))
        self.confirmed(a, {"notes.txt": "two\n"})
        self.assertEqual(self.merge(), [(a, "merged")])

    def test_a_test_s_own_is_no_secret_the_second_time_either(self):
        self.write(self.repo, {".gitignore": ".env\n"})
        self.commit(self.repo, "what is ignored")
        self.write(self.repo, {"tests/.env": "API_TOKEN=lamp-and-kettle\n"})
        self.space("store", "builders", test="test ! -e bad.txt && " + TESTED)
        a = self.picked()
        self.write(self.at(a), {"tests/.env": "API_TOKEN=lamp-and-kettle\n"})
        self.confirmed(a, {"bad.txt": "x\n"})
        self.assertIn("sent back: ", dict(self.merge())[a])
        self.do("pick", a)
        os.remove(self.at(a) + "/bad.txt")
        self.confirmed(a, {"other.py": "p = 'lamp-and-kettle'\n"}, now=NOW + 9)
        self.assertEqual(self.merge(NOW + 10), [(a, "merged")])

    def test_a_red_branch_blames_no_order(self):
        """One rule: where the branch fails without the order, it waits, whatever either run says."""
        self.space("store", "builders", test="echo FAILED $(ls broken own 2>/dev/null); test ! -e broken -a ! -e own && " + TESTED)
        self.write(self.repo, {"broken": "x\n"})
        self.commit(self.repo, "the owner's own")
        a = self.picked()
        self.confirmed(a, {"own": "x\n"})
        self.assertIn("without this order either", dict(self.merge())[a])
        os.remove(self.repo + "/broken")
        self.commit(self.repo, "put right")
        self.assertIn("sent back: ", dict(self.merge(NOW + 1))[a], "and then its own fault is told")


if __name__ == "__main__":
    unittest.main()
