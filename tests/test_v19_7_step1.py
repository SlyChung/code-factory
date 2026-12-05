#!/usr/bin/env python3
"""v19.7, step 1: the charter audit's report and the table of every rule change no agent's file. Every file under
agents/, method/ and mail/ is held to the hash it had when step 1 began (docs/build/v19.7/frozen.sha256), so a commit
of step 1 that touches one fails here. Step 2 begins only from the owner's signed table, and replaces this test with
the table's outcomes.

    python3 -m unittest tests.test_v19_7_step1
"""
import hashlib
import os
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FROZEN = os.path.join(KIT, "docs", "build", "v19.7", "frozen.sha256")
FOLDERS = ("agents", "method", "mail")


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


def frozen():
    out = {}
    with open(FROZEN, encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                digest, path = line.rstrip("\n").split("  ", 1)
                out[path] = digest
    return out


class StepOne(unittest.TestCase):
    def test_no_agent_s_file_changes_in_step_one(self):
        now, then = tree(), frozen()
        self.assertEqual(sorted(p for p in set(now) | set(then) if now.get(p) != then.get(p)), [],
                         "step 1 changes no file under agents/, method/ or mail/")

    def test_the_record_holds_every_file_of_the_three_folders(self):
        self.assertTrue(frozen())
        self.assertEqual({p.split("/", 1)[0] for p in frozen()}, set(FOLDERS))


if __name__ == "__main__":
    unittest.main()
