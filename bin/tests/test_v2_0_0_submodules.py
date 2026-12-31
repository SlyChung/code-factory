"""v2.0.0 (part 3, K1 and K2): a space with a library of its own as a submodule."""
import contextlib
import io
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v2_0_0_copies import NOW, Space, git  # noqa: E402
from test_v2_0_0_copies_reviews import folder  # noqa: E402


class WithOne(Space):
    """A space with a library of its own as a submodule."""

    def setUp(self):
        super().setUp()
        self.lib = folder(self, "lib-remote")
        git(self.lib, "init", "-q", "-b", "main")
        self.write(self.lib, {"one.txt": "1\n"})
        self.commit(self.lib)
        git(self.repo, "-c", "protocol.file.allow=always", "submodule", "add", "-q", self.lib, "lib")
        self.commit(self.repo, "the library")

    def bump(self, oid):
        """The order moves the library on, in its copy. -> the library's new commit"""
        lib = os.path.join(self.at(oid), "lib")
        self.write(lib, {"two.txt": "2\n"})
        return self.commit(lib)


class Submodules(WithOne):
    def test_the_space_s_own_address_of_it_stays(self):
        self.assertTrue(os.path.isfile(self.at(self.picked()) + "/lib/one.txt"))
        self.assertEqual(git(self.repo, "config", "submodule.lib.url"), self.lib)

    def test_a_merge_that_moves_it_and_the_next(self):
        a, b = self.picked("one-thing"), self.picked("another-thing")
        two = self.bump(a)
        self.confirmed(a, {"notes.txt": "two\n"})
        self.confirmed(b, {"more.txt": "x\n"}, now=NOW + 1)
        self.assertEqual(self.merge(NOW + 2), [(a, "merged"), (b, "merged")])
        self.assertEqual(git(self.repo + "/lib", "rev-parse", "HEAD"), two)
        c = self.picked("a-third-thing")
        self.assertTrue(os.path.isfile(self.at(c) + "/lib/two.txt"))

    def test_a_merge_killed_before_it_brought_the_submodule_in(self):
        a = self.picked()
        two = self.bump(a)
        git(self.lib, "fetch", "-q", self.at(a) + "/lib", "HEAD:refs/heads/two")
        git(self.at(a) + "/lib", "fetch", "-q", "origin")            # on its own remote already: nothing keeps it for the copy
        self.confirmed(a, {})
        with mock.patch.object(self.merging, "_submodules_too", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.merge()
        self.assertEqual(self.merge(NOW + 1), [(a, "merged")])
        self.assertEqual(git(self.repo + "/lib", "rev-parse", "HEAD"), two)

    def test_a_room_that_merges_the_branch_is_told_how_to_have_it(self):
        a, b = self.picked("one-thing"), self.picked("another-thing")
        self.bump(a)
        self.confirmed(a, {"notes.txt": "two\n"})
        self.merge()
        git(self.at(b), "merge", "-q", "main")
        sha = git(self.at(b), "rev-parse", "HEAD")
        self.refused("`factory copy submodules %s`" % b, "done", b, "--commit", sha)
        with mock.patch.dict(os.environ, {"FACTORY_TOML": self.config().path}), contextlib.redirect_stdout(io.StringIO()), \
                mock.patch.object(self.board, "caller", return_value=("builders", None)):
            self.copies.body(["submodules", b], None)
        self.do("done", b, "--commit", sha)
        self.assertTrue(os.path.isfile(self.at(b) + "/lib/two.txt"))


if __name__ == "__main__":
    unittest.main()
