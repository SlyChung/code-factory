"""v2.0.0 (part 3, K1 and K2): a space with a library of its own as a submodule: an order that comes back, and a repository that is no submodule."""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v2_0_0_copies import NOW, TESTED, git  # noqa: E402
from test_v2_0_0_submodules import WithOne  # noqa: E402


class SentBack(WithOne):
    def test_a_repository_committed_as_no_submodule(self):
        oid = self.picked()
        git(self.at(oid), "clone", "-q", self.lib, "helper")
        self.write(self.at(oid), {"notes.txt": "two\n"})
        sha = self.commit(self.at(oid))
        self.refused("helper is committed as a repository of its own", "done", oid, "--commit", sha)
        with mock.patch.object(self.copies, "no_submodule", return_value=None):
            self.do("done", oid, "--commit", sha)
        self.board.rule(self.vault, oid, "confirm", "", "inspector", NOW)
        self.assertIn("sent back: helper is committed", dict(self.merge())[oid])

    def test_a_stray_repository_of_the_branch_is_no_order_s(self):
        self.write(self.repo, {"vendor/x/a.txt": "1\n"})
        git(self.repo + "/vendor/x", "init", "-q")
        self.commit(self.repo + "/vendor/x")
        git(self.repo, "rm", "-q", "--cached", ".gitmodules", "lib")
        self.commit(self.repo, "a stray one, and no submodule")
        a, b = self.picked("one-thing"), self.picked("another-thing")
        git(self.repo, "rm", "-q", "--cached", "vendor/x")
        self.write(self.repo, {".gitignore": "vendor\nlib\n.gitmodules\n"})
        self.commit(self.repo, "it goes")
        self.confirmed(a, {"notes.txt": "two\n"})
        self.assertEqual(dict(self.merge())[a], "merged")
        git(self.at(b), "merge", "-q", "main")
        self.write(self.repo, {".gitignore": "lib\n.gitmodules\n"})
        self.commit(self.repo, "and is back")
        git(self.at(b), "merge", "-q", "main")
        self.confirmed(b, {"more.txt": "x\n"})
        self.assertEqual(dict(self.merge(NOW + 1))[b], "merged")

    def test_the_inspector_s_copy_has_it_where_the_order_has(self):
        oid = self.picked()
        two = self.bump(oid)
        self.write(self.at(oid), {"notes.txt": "two\n"})
        self.do("done", oid, "--commit", self.commit(self.at(oid)))
        with self.copies.throwaway(self.config(), self.o(oid)) as at:
            self.assertEqual(git(at + "/lib", "rev-parse", "HEAD"), two)

    def test_one_the_order_added_is_there_when_it_comes_back(self):
        oid = self.picked()
        new = self.at(oid) + "/new"
        git(self.at(oid), "clone", "-q", self.lib, "new")
        self.write(new, {"nowhere-else.txt": "1\n"})
        sha = self.commit(new)
        git(self.at(oid), "config", "-f", ".gitmodules", "submodule.new.path", "new")
        git(self.at(oid), "config", "-f", ".gitmodules", "submodule.new.url", self.lib)
        self.space("store", "builders", test="test ! -e bad.txt && " + TESTED)
        self.confirmed(oid, {"bad.txt": "x\n"})
        self.assertIn("sent back: the suite", dict(self.merge())[oid])
        self.assertEqual(git(new, "rev-parse", "HEAD"), sha)

    def test_an_order_sent_back_has_it_where_the_order_has(self):
        self.space("store", "builders", test="test ! -f lib/two.txt && " + TESTED)
        for what, files in (("one-thing", {"notes.txt": "two\n"}), ("another-thing", {"conf/.env": "A=1\n"})):
            with self.subTest(what=what):
                oid = self.picked(what)
                two = self.bump(oid)
                self.confirmed(oid, files)
                self.assertNotIn(dict(self.merge()).get(oid), (None, "merged"))
                self.assertEqual(git(self.at(oid) + "/lib", "rev-parse", "HEAD"), two)
                self.assertEqual(git(self.at(oid), "status", "--porcelain"), "")


if __name__ == "__main__":
    unittest.main()
