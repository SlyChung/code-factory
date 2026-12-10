#!/usr/bin/env python3
"""v19.7, step 2: the charters, method pages and protocol rewritten from the owner's signed table only.

The owner signed on pull request 50, 2026-12-10: "signed as defaulted, table.md at fc8fca9, sha256 c2d61bf0...". The
commit and the hash are recorded in docs/build/v19.7/signed.sha256 (rulings of 2026-12-10, ruling 3), and this test
reads table.md at that commit, so a row reworded afterwards fails here, at the same length or not. The one edit step 2
makes to table.md is ruling 2's sentence in its header, made after the hash was recorded: the working table less that
sentence must hash to the signed value. Where the history is not here (a shallow checkout), the test that reads the
signed commit skips and says so; CI's history job runs it.

    python3 -m unittest discover -s tests -p test_v19_7_step2.py
"""
import hashlib
import os
import re
import subprocess
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V197 = os.path.join(KIT, "docs", "build", "v19.7")
TABLE = os.path.join(V197, "table.md")
SIGNED = os.path.join(V197, "signed.sha256")

# The owner's signing comment, word for word in its two values; a reviewer checks these against the comment.
OWNER_SIGNED = ("fc8fca9", "c2d61bf054e5231df02c705ae36e688c418a364a6aeaf8fa544792ec150cbad8")

# Ruling 2: the one sentence step 2 adds to table.md's header, after the hash is recorded.
RULING_2 = ("\n\nA cap row signed A overrides the A of each reason row it refuses: the 18 reasons K1-K4 refuse (R0286, "
            "R0533 and R0592 among them) are read as not added (rulings of 2026-12-10, ruling 2; written after the "
            "signed hash was recorded in `signed.sha256`).")


def git(*args):
    return subprocess.run(["git", "-C", KIT] + list(args), capture_output=True)


def signed():
    """(commit, sha256) from docs/build/v19.7/signed.sha256."""
    commit = digest = None
    with open(SIGNED, encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("commit "):
                commit = line.split()[1]
            m = re.fullmatch(r"([0-9a-f]{64})  docs/build/v19\.7/table\.md\n?", line)
            if m:
                digest = m.group(1)
    return commit, digest


def signed_table():
    """table.md's bytes at the signed commit, or None where the history is not here."""
    commit, _ = signed()
    if git("cat-file", "-e", commit + "^{commit}").returncode != 0:
        return None
    return git("show", "%s:docs/build/v19.7/table.md" % commit).stdout


class TheSignedTable(unittest.TestCase):
    def test_the_record_names_the_owner_s_commit_and_hash(self):
        commit, digest = signed()
        self.assertRegex(commit or "", r"^[0-9a-f]{40}$")
        self.assertTrue(commit.startswith(OWNER_SIGNED[0]), commit)
        self.assertEqual(digest, OWNER_SIGNED[1])

    def test_the_working_table_is_the_signed_one_and_ruling_2_s_sentence(self):
        with open(TABLE, "rb") as fh:
            text = fh.read().decode("utf-8")
        self.assertEqual(text.count(RULING_2), 1, "ruling 2's sentence, once, in the header")
        self.assertLess(text.index(RULING_2), text.index("\n## Counts"))
        self.assertEqual(hashlib.sha256(text.replace(RULING_2, "").encode("utf-8")).hexdigest(), signed()[1])

    def test_the_signed_commit_holds_that_table(self):
        blob = signed_table()
        if blob is None:
            self.skipTest("no history in this checkout (shallow): CI's history job runs this")
        self.assertEqual(hashlib.sha256(blob).hexdigest(), signed()[1])
        head = os.environ.get("V19_7_HEAD") or "HEAD"
        self.assertEqual(git("merge-base", "--is-ancestor", signed()[0], head).returncode, 0,
                         "the signed commit is in " + head)


if __name__ == "__main__":
    unittest.main()
