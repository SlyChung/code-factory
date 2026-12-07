#!/usr/bin/env python3
"""v19.7, step 1: the charter audit's report and the table of every rule change no agent's file. Every file under
agents/, method/ and mail/ is held to the hash it had when step 1 began (docs/build/v19.7/frozen.sha256), so a commit
of step 1 that touches one fails here. Step 2 begins only from the owner's signed table, and replaces this test with
the table's outcomes.

The hashes alone can be retaken by any commit, so the record is also tied to a base (package 10, finding 3):
docs/build/v19.7/base names the commit of v19.6's branch last merged in. Where the history is here (CI's history job,
a full clone), the record must be that commit's tree, and that commit must have come in by a merge, not been made on
this branch. A shallow checkout has no history: those two tests skip there, and the history job runs them. CI checks
out a pull request as its merge into the target branch, whose first parent is the target's tip; STEP1_HEAD names the
branch's own head there (the history job sets it), and HEAD is judged otherwise.

A later release that changes one of those files after the freeze (v20's rollup, which merges v19.7 in) lists it in
docs/build/v19.7/later.sha256, with its hash then or "-" for a file it took away; the record and its base stay
v19.7's. On v19.7's own branch the list does not exist.

    python3 -m unittest tests.test_v19_7_step1
"""
import hashlib
import os
import subprocess
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FROZEN = os.path.join(KIT, "docs", "build", "v19.7", "frozen.sha256")
FOLDERS = ("agents", "method", "mail")
BASE = os.path.join(KIT, "docs", "build", "v19.7", "base")
LATER = os.path.join(KIT, "docs", "build", "v19.7", "later.sha256")


def git(*args):
    return subprocess.run(["git", "-C", KIT] + list(args), capture_output=True, text=True)


def tree():
    """{path: sha256} of every file under the three folders, paths relative to the kit, '/'-separated."""
    out = {}
    for folder in FOLDERS:
        for root, dirs, files in os.walk(os.path.join(KIT, folder)):
            dirs[:] = sorted(d for d in dirs if d != "__pycache__")
            for name in files:
                path = os.path.join(root, name)
                with open(path, "rb") as fh:
                    out[os.path.relpath(path, KIT).replace(os.sep, "/")] = hashlib.sha256(fh.read()).hexdigest()
    return out


def frozen(path=FROZEN):
    out = {}
    if path == LATER and not os.path.exists(LATER):
        return out
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                digest, path = line.rstrip("\n").split("  ", 1)
                out[path] = digest
    return out


class StepOne(unittest.TestCase):
    def test_no_agent_s_file_changes_in_step_one(self):
        now, then = tree(), frozen()
        for path, digest in frozen(LATER).items():          # a later release's own change, listed
            if digest == "-":
                then.pop(path, None)
            else:
                then[path] = digest
        self.assertEqual(sorted(p for p in set(now) | set(then) if now.get(p) != then.get(p)), [],
                         "step 1 changes no file under agents/, method/ or mail/")

    def test_a_later_change_is_to_a_file_of_the_record(self):
        self.assertEqual(sorted(set(frozen(LATER)) - set(frozen())), [], "later.sha256 lists files the record has")

    def test_the_record_holds_every_file_of_the_three_folders(self):
        self.assertTrue(frozen())
        self.assertEqual({p.split("/", 1)[0] for p in frozen()}, set(FOLDERS))



class TheBase(unittest.TestCase):
    def setUp(self):
        with open(BASE, encoding="utf-8") as fh:
            self.base = fh.read().strip()
        self.assertRegex(self.base, r"^[0-9a-f]{40}$")
        if git("cat-file", "-e", self.base + "^{commit}").returncode != 0:
            self.skipTest("no history in this checkout (shallow): CI's history job runs this")

    def test_the_record_is_the_base_s_tree(self):
        listed = git("ls-tree", "-r", "--name-only", self.base, "--", *FOLDERS).stdout.split()
        self.assertEqual(sorted(listed), sorted(frozen()), "the record lists the base's files")
        for path, digest in frozen().items():
            blob = subprocess.run(["git", "-C", KIT, "cat-file", "blob", "%s:%s" % (self.base, path)],
                                  capture_output=True).stdout
            self.assertEqual(hashlib.sha256(blob).hexdigest(), digest, "%s differs from the base's" % path)

    def test_the_base_came_in_by_a_merge(self):
        head = os.environ.get("STEP1_HEAD") or "HEAD"
        self.assertEqual(git("merge-base", "--is-ancestor", self.base, head).returncode, 0, "the base is in " + head)
        own = git("rev-list", "--first-parent", head).stdout.split()
        self.assertNotIn(self.base, own, "the base is a commit merged in, never one made on this branch")


if __name__ == "__main__":
    unittest.main()
