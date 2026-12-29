#!/usr/bin/env python3
"""v17.7 (K6): a changed table means a new task.

  stale     `factory check vault` compares each marked table with the kit's record of installed copies: a table whose
            digest today differs from a copy's is a failure naming the page, the mark and each stale copy's repository
  cleared   while a task that is not done names the mark (`tables:`): the vault opens it in the change that edits the
            table; back when that task is done and a copy is still stale
  quiet     no record, or no marks: nothing reported
  the vault its charter's line: a change to a marked table opens a task for every repository holding its file

    python3 -m unittest discover -s bin/tests -p 'test_v17_7_stale.py'
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetcheck as F  # noqa: E402
from test_v17_7_tables import SPEC, TABLE  # noqa: E402

T3 = "Board/Tasks/p1-t3-builders.md"


class Stale(F.Vault):
    def setUp(self):
        super().setUp()
        self.edit(SPEC, "\n## The ledger posts each tick", TABLE + "\n## The ledger posts each tick")

    def digest_today(self):
        import spectables
        lines = open(self.P(SPEC)).read().split("\n")
        mark = spectables.find(lines, "names-table")
        return spectables.digest(spectables.canonical(*spectables.table_above(lines, mark)))

    def installed(self, *copies):
        """copies: (repository, digest) each."""
        rec = os.path.join(self.root, "_tools", "fleet", "generated-files.jsonl")
        os.makedirs(os.path.dirname(rec), exist_ok=True)
        with open(rec, "a") as h:
            for repo, digest in copies:
                path = os.path.join(self.root, repo, "data", "names.json")
                h.write(json.dumps({"at": "2026-11-20T10:00:00Z", "repository": os.path.join(self.root, repo),
                                    "path": path, "file": "names.json", "source_page": "The Tick Clock",
                                    "source_version": "a" * 40, "source_digest": digest}) + "\n")

    def stale(self):
        return [f for f in self.failures() if f["rule"] == "spec.stale"]

    def test_quiet_with_no_record_or_no_marks(self):
        self.assertEqual(self.failures(), [])
        self.installed(("store", self.digest_today()))
        self.assertEqual(self.failures(), [], "a copy that is current")

    def test_one_stale_copy(self):
        self.installed(("store", "0" * 64))
        got = self.stale()
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["path"], SPEC)
        for needle in ("names.json", "^names-table", "store"):
            self.assertIn(needle, got[0]["found"])

    def test_two_in_different_repositories(self):
        self.installed(("store", "0" * 64), ("ledger", "1" * 64), ("clock", self.digest_today()))
        got = self.stale()
        self.assertEqual(len(got), 1)
        self.assertIn("ledger", got[0]["found"])
        self.assertIn("store", got[0]["found"])
        self.assertNotIn("clock", got[0]["found"].split("stale")[-1])

    def test_cleared_by_an_open_task_and_back_when_it_is_done(self):
        self.installed(("store", "0" * 64))
        self.edit(T3, "rank:", 'tables: ["[[The Tick Clock#^names-table]]"]\nrank:')
        self.assertEqual(self.stale(), [], "a task that is not done names the mark")
        state = [l for l in open(self.P(T3)).read().split("\n") if l.startswith("state:")][0]
        self.edit(T3, state, "state: done")
        self.assertEqual(len(self.stale()), 1, "done, with a copy still stale")

    def test_an_unreadable_record_is_a_failure(self):
        rec = os.path.join(self.root, "_tools", "fleet", "generated-files.jsonl")
        os.makedirs(os.path.dirname(rec))
        with open(rec, "w") as h:
            h.write("not json\n")
        got = self.stale()
        self.assertEqual(len(got), 1)
        self.assertIn("cannot be read", got[0]["found"])


class TheVaultCharter(unittest.TestCase):
    def test_the_vault_s_line(self):
        text = open(os.path.join(F.KIT, "agents", "vault", "charter.md")).read()
        flat = " ".join(text.replace("**", "").split())
        self.assertIn("a change to a marked table opens a task for every repository that holds its file", flat.lower())
        self.assertIn("never edited in place", flat)
        self.assertLess(len(text.split()), 1500)


if __name__ == "__main__":
    unittest.main()
