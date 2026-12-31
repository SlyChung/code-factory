#!/usr/bin/env python3
"""v2.0.0 (part 3, K1 and K2): the merge's suites run with the settings files of the space's own folder, as a new copy has them.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_merging_settings.py'
"""
import glob
import json
import os
import shutil
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v2_0_0_copies import NOW, TESTED, Space, git  # noqa: E402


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

    def test_one_git_does_not_ignore_is_in_neither(self):
        self.space("store", "builders", test="test -e .env && " + TESTED)
        a = self.picked()
        self.write(self.repo, {".env": "PORT=1\n"})
        self.confirmed(a, {"notes.txt": "two\n"})
        self.assertIn("without this order either", dict(self.merge())[a])

    def test_one_that_comes_back_with_no_suite_run_has_it(self):
        self.write(self.repo, {".gitignore": ".env\n"})
        self.commit(self.repo, "what is ignored")
        self.write(self.repo, {".env": "PORT=1\n"})
        a = self.picked()
        self.write(self.repo, {"notes.txt": "the owner's\n"})
        self.commit(self.repo, "another")
        self.confirmed(a, {"notes.txt": "two\n"})
        self.assertIn("sent back: it conflicts", dict(self.merge())[a])
        said = self.board.show(self.board.load(self.vault), a, self.config())
        self.assertIn("back from its merge: it conflicts with what main holds now, in notes.txt", said)
        self.assertIn("its copy: " + self.at(a), said)
        self.assertTrue(os.path.exists(self.at(a) + "/.env"))

    def test_one_the_branch_holds_is_no_secret(self):
        self.write(self.repo, {".env": "API_TOKEN=lamp-and-kettle\n"})
        self.commit(self.repo, "settings")
        a = self.picked()
        git(self.at(a), "rm", "-q", "--cached", ".env")
        self.confirmed(a, {".gitignore": ".env\n", "conf.py": "T = 'lamp-and-kettle'\n"})
        self.assertEqual(self.merge(), [(a, "merged")])

    def test_the_inspector_s_copy_has_it_where_the_room_s_is_gone(self):
        self.write(self.repo, {".gitignore": ".env\n"})
        self.commit(self.repo, "what is ignored")
        self.write(self.repo, {".env": "PORT=1\n"})
        a = self.picked()
        self.write(self.at(a), {"notes.txt": "two\n"})
        self.do("done", a, "--commit", self.commit(self.at(a)))
        shutil.rmtree(self.at(a))
        with self.copies.throwaway(self.config(), self.o(a)) as at:
            self.assertTrue(os.path.exists(at + "/.env"))

    def test_what_a_failing_test_prints_of_it_stays_off_the_board(self):
        self.write(self.repo, {".gitignore": ".env\n"})
        self.commit(self.repo, "what is ignored")
        self.write(self.repo, {".env": "STORE_DSN=postgres://app:kettle-and-lamp@db/store\n"})
        key = "ghp_" + "a1" * 18
        test = "if [ -e bad.txt ]; then echo no answer from $(cat .env) with %s; exit 1; fi; " % key + TESTED
        self.space("store", "builders", test=test)
        a = self.picked()
        self.confirmed(a, {"bad.txt": "x\n"})
        said = dict(self.merge())[a]
        self.assertIn("it failed (exit 1)", said)
        for x in ("kettle", key, "no answer"):
            self.assertNotIn(x, said + json.dumps(self.o(a)))
        config = self.config()
        import versions
        config.spaces["store"]["test"] = test.replace("[ -e bad.txt ]", "true").replace(".env", self.repo + "/.env")
        why = versions.suite(config, "store", "none", os.path.join(self.root, "log"), 1)
        self.assertEqual("store: its suite failed (exit 1)", why)

    def test_an_order_that_ignores_it_no_more(self):
        self.write(self.repo, {".gitignore": ".env\n"})
        self.commit(self.repo, "what is ignored")
        self.write(self.repo, {".env": "PORT=1\n"})
        self.space("store", "builders", test="test -e .env && " + TESTED)
        a = self.picked()
        os.remove(self.at(a) + "/.env")
        self.confirmed(a, {".gitignore": "x\n"})
        self.assertIn("sent back: ", dict(self.merge())[a])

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


class AnothersFiles(Space):
    """Files in a copy that git cannot take away, as they are another user's: a run as root, a container's."""

    def test_the_copy_is_set_aside_and_made_again(self):
        self.write(self.repo, {".gitignore": "built\n"})
        self.commit(self.repo, "what is ignored")
        a = self.picked()
        self.confirmed(a, {"notes.txt": "two\n"})
        self.write(self.at(a), {"built/x": "1\n", "report/x": "1\n"})
        for d in ("built", "report"):
            os.chmod(os.path.join(self.at(a), d), 0o500)
        with mock.patch.object(self.copies, "opened"):          # as where it is another user's
            self.assertEqual(self.merge(), [(a, "merged")])
        aside = glob.glob(self.at(a) + ".broken-*")
        self.assertEqual(len(aside), 1)
        self.assertFalse(os.path.exists(aside[0] + "/.git"), "git run there would change the copy made in its place")
        self.copies.opened(aside[0])

    def test_a_settings_file_among_them(self):
        self.write(self.repo, {".gitignore": "run\n"})
        self.commit(self.repo, "what is ignored")
        a = self.picked()
        self.confirmed(a, {"notes.txt": "two\n"})
        self.write(self.at(a), {"run/.env": "A=1\n"})
        os.chmod(self.at(a) + "/run", 0o500)
        with mock.patch.object(self.copies, "opened"):
            self.assertEqual(self.merge(), [(a, "merged")])
        self.copies.opened(os.path.dirname(self.at(a)))

    def test_a_repository_in_a_copy_is_no_stash_s(self):
        oid = self.picked()
        self.write(self.at(oid), {"tool/a.txt": "1\n", "b.txt": "1\n"})
        git(self.at(oid) + "/tool", "init", "-q")
        with self.assertRaisesRegex(self.copies.Refused, "tool/ in the copy"):
            self.copies.keep(self.at(oid), oid, self.repo)
        self.assertEqual(git(self.repo, "stash", "list"), "")
        os.remove(self.at(oid) + "/b.txt")
        self.commit(self.at(oid) + "/tool")
        git(self.at(oid), "add", "tool")
        for how in ("added", "committed"):
            with self.subTest(how=how), self.assertRaisesRegex(self.copies.Refused, "tool/ in the copy"):
                self.copies.keep(self.at(oid), oid, self.repo)
            git(self.at(oid), "commit", "-q", "--allow-empty", "-m", "x")

    def test_they_are_stashed_once(self):
        self.space("store", "builders", test="mkdir out && echo 1 >out/x && chmod 500 out && " + TESTED)
        a = self.picked()
        self.confirmed(a, {"notes.txt": "two\n"})
        with mock.patch.object(self.copies, "opened"):
            self.assertEqual(self.merge(), [(a, "merged")])
            for _ in range(3):
                self.copies.tidy(self.config(), self.board.load(self.vault))
        self.assertEqual(len(git(self.repo, "stash", "list").splitlines()), 1)
        self.assertFalse(os.path.exists(self.at(a)))
        self.copies.opened(os.path.dirname(self.at(a)))


if __name__ == "__main__":
    unittest.main()
