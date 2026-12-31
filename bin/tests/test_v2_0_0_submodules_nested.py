"""v2.0.0 (part 3, K1 and K2): a space with a library of its own as a submodule, which has one of its own."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v2_0_0_copies import git  # noqa: E402
from test_v2_0_0_copies_reviews import folder  # noqa: E402
from test_v2_0_0_submodules import WithOne  # noqa: E402


class Nested(WithOne):
    def nested(self):
        """The library has one of its own, and the space has both."""
        nest = folder(self, "nest-remote")
        git(nest, "init", "-q", "-b", "main")
        self.write(nest, {"n.txt": "1\n"})
        self.commit(nest)
        git(self.lib, "-c", "protocol.file.allow=always", "submodule", "add", "-q", nest, "nest")
        self.commit(self.lib, "nest")
        git(self.repo + "/lib", "-c", "protocol.file.allow=always", "pull", "-q")
        git(self.repo + "/lib", "-c", "protocol.file.allow=always", "submodule", "update", "-q", "--init")
        self.commit(self.repo, "the library, with one of its own")

    def test_a_library_s_own_library_moves_too(self):
        self.nested()
        a = self.picked("one-thing")
        self.write(self.at(a) + "/lib/nest", {"two.txt": "2\n"})
        two = self.commit(self.at(a) + "/lib/nest")
        self.commit(self.at(a) + "/lib")
        self.confirmed(a, {"notes.txt": "two\n"})
        self.assertEqual(dict(self.merge())[a], "merged")
        self.assertEqual(git(self.repo + "/lib/nest", "rev-parse", "HEAD"), two)
        self.assertTrue(os.path.isfile(self.at(self.picked("another-thing")) + "/lib/nest/two.txt"))

    def test_work_in_a_library_s_own_library_is_kept(self):
        self.nested()
        a = self.picked()
        self.write(self.at(a) + "/lib/nest", {"two.txt": "2\n"})
        two = self.commit(self.at(a) + "/lib/nest")
        self.commit(self.at(a) + "/lib")
        self.commit(self.at(a))
        self.copies.keep(self.at(a), a, self.repo)
        self.assertEqual(git(self.repo + "/lib/nest", "rev-parse", "refs/copies/%s/%s" % (a, two)), two)

    def test_it_is_where_the_commit_has_it_whatever_the_settings_say(self):
        first = git(self.lib, "rev-parse", "HEAD")
        self.write(self.lib, {"two.txt": "2\n"})
        self.commit(self.lib)
        git(self.repo + "/lib", "-c", "protocol.file.allow=always", "pull", "-q")
        for how in ("none", "merge"):
            with self.subTest(how=how):
                git(self.repo, "config", "--file", ".gitmodules", "submodule.lib.update", how)
                self.commit(self.repo, "it is " + how)
                oid = self.picked("back-with-" + how)
                git(self.repo, "update-index", "--cacheinfo", "160000,%s,lib" % first)
                git(self.repo, "commit", "-q", "-m", "back")
                git(self.at(oid), "merge", "-q", "main")
                self.assertIsNone(self.copies.submodules(self.at(oid), self.repo))
                self.assertEqual(git(self.at(oid) + "/lib", "rev-parse", "HEAD"), first)
                self.commit(self.repo, "on again")

    def test_a_submodule_with_a_space_in_its_name(self):
        git(self.repo, "-c", "protocol.file.allow=always", "submodule", "add", "-q", self.lib, "my lib")
        self.commit(self.repo, "another")
        oid = self.picked()
        self.write(self.at(oid) + "/my lib", {"two.txt": "2\n"})
        self.commit(self.at(oid) + "/my lib")
        self.confirmed(oid, {"notes.txt": "two\n"})
        self.assertEqual(dict(self.merge())[oid], "merged")

    def test_a_library_that_holds_a_stray_repository(self):
        other = folder(self, "other-remote")
        git(other, "init", "-q", "-b", "main")
        self.write(other, {"deps/foo/a.txt": "1\n"})
        git(other + "/deps/foo", "init", "-q")
        self.commit(other + "/deps/foo")
        self.commit(other)
        oid = self.picked()
        git(self.at(oid), "-c", "protocol.file.allow=always", "submodule", "add", "-q", other, "other")
        self.confirmed(oid, {"notes.txt": "two\n"})
        self.assertEqual(dict(self.merge())[oid], "merged")


if __name__ == "__main__":
    unittest.main()
