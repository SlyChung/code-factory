"""v2.0.0 (part 3, K1 and K2): a space with a library of its own as a submodule: what a merge scans of it, and what is seen of work in it."""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v2_0_0_copies import TESTED, git  # noqa: E402
from test_v2_0_0_submodules import WithOne  # noqa: E402


class Scanned(WithOne):
    def test_what_a_submodule_brings_is_scanned_too(self):
        oid = self.picked()
        self.write(self.at(oid) + "/lib", {"conf.py": "key = '%s'\n" % ("AKIA" + "ABCDEFGHIJKLMNOP")})
        self.bump(oid)
        self.confirmed(oid, {"notes.txt": "two\n"})
        self.assertIn("lib/conf.py:1 (commit ", dict(self.merge())[oid])
        self.assertFalse(os.path.exists(self.repo + "/lib/conf.py"))
        self.space("store", "builders", test=TESTED, scan_allows=["lib/conf.py"])
        self.do("free", oid)
        self.do("pick", oid)
        self.confirmed(oid, {"more.txt": "x\n"})
        self.assertEqual(dict(self.merge())[oid], "merged")

    def test_a_submodule_git_is_told_to_ignore_is_seen_all_the_same(self):
        git(self.repo, "config", "--file", ".gitmodules", "submodule.lib.ignore", "all")
        self.commit(self.repo, "quiet")
        oid = self.picked()
        self.write(self.at(oid) + "/lib", {"conf.py": "key = '%s'\n" % ("AKIA" + "ABCDEFGHIJKLMNOP")})
        self.bump(oid)
        self.assertIn("lib", self.copies.dirty(self.at(oid)))
        git(self.at(oid), "update-index", "--cacheinfo", "160000,%s,lib" % git(self.at(oid) + "/lib", "rev-parse", "HEAD"))
        self.confirmed(oid, {"notes.txt": "two\n"})
        self.assertIn("lib/conf.py:1 (commit ", dict(self.merge())[oid])

    def test_work_in_a_submodule_git_is_told_to_ignore_is_not_lost(self):
        git(self.repo, "config", "--file", ".gitmodules", "submodule.lib.ignore", "all")
        self.commit(self.repo, "quiet")
        oid = self.picked()
        self.write(self.at(oid), {"notes.txt": "two\n"})
        sha = self.commit(self.at(oid))
        for name in ("new.txt", "one.txt"):
            self.write(self.at(oid) + "/lib", {name: "2\n"})
            self.refused("holds what is not committed", "done", oid, "--commit", sha)
            os.remove(self.at(oid) + "/lib/" + name)

    def test_why_an_order_came_back_holds_no_key(self):
        oid = self.picked()
        self.confirmed(oid, {"notes.txt": "two\n"})
        with mock.patch.object(self.copies, "no_submodule", return_value="a\x1b\x03b\nc"):
            self.merge()
        self.assertEqual(self.o(oid)["merge"]["why"], "a??b / c")

    def test_what_a_submodule_s_own_remote_has_is_not_the_order_s(self):
        oid = self.picked()
        self.write(self.lib, {"conf.py": "key = '%s'\n" % ("AKIA" + "ABCDEFGHIJKLMNOP")})
        self.commit(self.lib)
        lib = self.at(oid) + "/lib"
        git(lib, "-c", "protocol.file.allow=always", "fetch", "-q", self.lib, "main:refs/remotes/origin/main")
        git(lib, "checkout", "-q", "origin/main")
        self.confirmed(oid, {"notes.txt": "two\n"})
        self.assertEqual(dict(self.merge())[oid], "merged")


if __name__ == "__main__":
    unittest.main()
