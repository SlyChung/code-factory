"""v2.0.0 (part 3, K1 and K2): what a copy's submodule holds is kept, and a merge's suite finds it clean."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v2_0_0_copies import NOW, git  # noqa: E402
from test_v2_0_0_submodules import WithOne  # noqa: E402


class Kept(WithOne):
    def test_work_in_it_that_was_never_merged_is_kept(self):
        oid = self.picked()
        two = self.bump(oid)
        self.write(self.at(oid) + "/lib", {"three.txt": "3\n"})
        self.commit(self.at(oid))
        at = self.at(oid)
        self.board._order_change(self.vault, oid, "kit", NOW, "withdraw", lambda rec, o: o.update(status="withdrawn"))
        self.assertIn("holds what is not committed, so the folder stays", self.copies.tidy(self.config(), self.board.load(self.vault))[0][1])
        os.remove(at + "/lib/three.txt")
        self.copies.tidy(self.config(), self.board.load(self.vault))
        self.assertFalse(os.path.exists(at))
        self.assertEqual(git(self.repo + "/lib", "rev-parse", "refs/copies/%s/%s" % (oid, two)), two)

    def test_a_commit_of_it_kept_before_and_made_again(self):
        oid = self.picked()
        lib = os.path.join(self.at(oid), "lib")
        kept = [self.bump(oid)]
        self.copies.keep_commits(self.at(oid), oid, self.repo)
        git(lib, "commit", "-q", "--amend", "-m", "another")
        kept.append(git(lib, "rev-parse", "HEAD"))
        self.copies.keep_commits(self.at(oid), oid, self.repo)
        for sha in kept:
            self.assertEqual(git(self.repo + "/lib", "rev-parse", "refs/copies/%s/%s" % (oid, sha)), sha)

    def test_what_git_was_told_to_say_nothing_of_in_it(self):
        oid = self.picked()
        git(self.at(oid) + "/lib", "update-index", "--skip-worktree", "one.txt")
        self.write(self.at(oid), {"lib/one.txt": "mine\n", "notes.txt": "two\n"})
        git(self.at(oid), "commit", "-qm", "x", "notes.txt")
        self.refused("lib", "done", oid, "--commit", git(self.at(oid), "rev-parse", "HEAD"))
        with self.assertRaises(self.copies.Refused):
            self.copies.keep(self.at(oid), oid, self.repo)

    def test_it_is_clean_too_before_the_suite_and_after(self):
        self.space("store", "builders", test="test ! -e lib/built && echo x > lib/left && grep -qx one notes.txt")
        self.write(self.lib, {".gitignore": "built\n"})
        self.commit(self.lib)
        git(self.repo + "/lib", "-c", "protocol.file.allow=always", "pull", "-q", self.lib, "main")
        self.commit(self.repo, "a newer one")
        oid = self.picked()
        self.write(self.at(oid), {"lib/built": "x\n"})
        self.confirmed(oid, {"notes.txt": "two\n"})
        self.assertIn("exit 1", self.merge()[0][1])
        self.assertEqual([os.path.exists(self.at(oid) + "/lib/" + n) for n in ("built", "left")], [False, False])


if __name__ == "__main__":
    unittest.main()
