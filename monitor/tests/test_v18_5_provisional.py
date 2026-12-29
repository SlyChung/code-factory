"""v18.5 (K1): the Board marks a task built on a provisional decision; Health counts the unconfirmed ones and the age of
the oldest. Read through the kit's own reader (bin/provisional.py). Nothing else happens when nobody answers."""
import datetime
import os
import unittest

import _collector_support  # noqa: F401  (puts collector/ on the path)

import test_board_source as tb

QUESTION = """---
type: question
found: build
kind: silent
tags: [question]
---

# How far may the ledger lag?

[[p1-t4-builders]] needs a bound. default:: is below.

default:: one tick
undo:: change the bound

settled:: [[D-0007 Lag Is One Tick]]
"""


def decision(made):
    return ("---\ntype: decision\nby: vault\nby_default: true\nprovisional: true\nconfirm_by: claude_design\n"
            "made: %s\ntags: [decision]\n---\n\n# D-0007 Lag Is One Tick\n\nOne tick.\n" % made)


class OnTheBoard(tb.Board):
    def test_a_task_built_on_one_is_marked(self):
        self.write("vault/Questions/p1-clock2/How Far May the Ledger Lag.md", QUESTION)
        self.write("vault/Decisions/p1-clock2/D-0007 Lag Is One Tick.md", decision("2026-10-28T09:00"))
        doc = self.board()
        self.assertEqual(self.task(doc, "p1-t4-builders")["provisional"], ["D-0007 Lag Is One Tick"])
        self.assertEqual(self.task(doc, "p1-t5-builders")["provisional"], [])

    def test_confirmed_no_mark(self):
        self.write("vault/Questions/p1-clock2/How Far May the Ledger Lag.md", QUESTION)
        self.write("vault/Decisions/p1-clock2/D-0007 Lag Is One Tick.md", decision("2026-10-28T09:00").replace(
            "provisional: true", "provisional: confirmed\nanswered: 2026-10-29T09:00\nanswered_by: claude_design"))
        self.assertEqual(self.task(self.board(), "p1-t4-builders")["provisional"], [])


class OnHealth(unittest.TestCase):
    def test_the_count_and_the_oldest(self):
        import tempfile
        import shutil
        import sys
        import factory_site
        sys.path.insert(0, os.path.join(factory_site.KIT, "bin"))
        import provisional
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        os.makedirs(os.path.join(d, "Questions", "p1-clock2"))
        os.makedirs(os.path.join(d, "Decisions", "p1-clock2"))
        with open(os.path.join(d, "Questions", "p1-clock2", "Q.md"), "w") as h:
            h.write(QUESTION)
        with open(os.path.join(d, "Decisions", "p1-clock2", "D-0007 Lag Is One Tick.md"), "w") as h:
            h.write(decision("2026-11-22T09:00"))
        now = datetime.datetime(2026, 11, 25, 9, 0).timestamp()
        self.assertEqual(provisional.health_at(d, now), "provisional decisions: 1 unconfirmed, the oldest 3 d")
        os.remove(os.path.join(d, "Decisions", "p1-clock2", "D-0007 Lag Is One Tick.md"))
        self.assertIsNone(provisional.health_at(d, now))


if __name__ == "__main__":
    unittest.main()
