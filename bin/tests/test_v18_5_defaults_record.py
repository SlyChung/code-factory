#!/usr/bin/env python3
"""v18.5 (K2): the record of defaults against rulings. Per goal, counted from the decision notes: provisional decisions
made, confirmed, overturned, the median hours to an answer, each by the question's `kind:`. Counts and times only. The
evidence for whether a decision model could later sort questions; nothing here decides anything.

    python3 -m unittest discover -s bin/tests -p 'test_v18_5_defaults_record.py'
"""
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

QUESTION = "---\ntype: question\nfound: build\nkind: %s\ntags: [question]\n---\n\n# Q\n\ndefault:: a\nundo:: b\n\nsettled:: [[%s]]\n"


def decision(title, state, made, answered=None):
    extra = "" if state == "true" else "answered: %s\nanswered_by: claude_design\n" % answered
    if state == "overturned":
        extra += 'overturned_by: "[[D-0099 Instead]]"\n'
    return ("---\ntype: decision\nby: vault\nby_default: true\nprovisional: %s\nconfirm_by: claude_design\nmade: %s\n%s"
            "tags: [decision]\n---\n\n# %s\n\nx\n" % (state, made, extra, title))


class Record(unittest.TestCase):
    def setUp(self):
        self.vault = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.vault, True)
        n = 0
        for goal, kind, state, made, answered in (
                ("p1-clock2", "silent", "confirmed", "2026-11-20T09:00", "2026-11-20T11:00"),     # 2 h
                ("p1-clock2", "silent", "confirmed", "2026-11-20T09:00", "2026-11-20T15:00"),     # 6 h
                ("p1-clock2", "silent", "overturned", "2026-11-20T09:00", "2026-11-21T09:00"),    # 24 h
                ("p1-clock2", "interface", "true", "2026-11-22T09:00", None),
                ("p1-clock3", "ruling", "confirmed", "2026-11-23T09:00", "2026-11-23T10:00")):     # 1 h
            n += 1
            title = "D-%04d Default %d" % (n, n)
            for folder, text in (("Questions", QUESTION % (kind, title)), ("Decisions", decision(title, state, made, answered))):
                d = os.path.join(self.vault, folder, goal)
                os.makedirs(d, exist_ok=True)
                with open(os.path.join(d, ("Q%d.md" % n) if folder == "Questions" else title + ".md"), "w") as h:
                    h.write(text)
        # an ordinary decision is not counted
        with open(os.path.join(self.vault, "Decisions", "p1-clock2", "D-0099 Instead.md"), "w") as h:
            h.write("---\ntype: decision\nby: claude_design\ntags: [decision]\n---\n\n# D-0099 Instead\n")

    def test_each_figure_from_a_sample_vault(self):
        import provisional
        got = provisional.record(self.vault)
        self.assertEqual(got["p1-clock2"]["silent"], {"made": 3, "confirmed": 2, "overturned": 1, "median_hours": 6.0})
        self.assertEqual(got["p1-clock2"]["interface"], {"made": 1, "confirmed": 0, "overturned": 0, "median_hours": None})
        self.assertEqual(got["p1-clock3"]["ruling"], {"made": 1, "confirmed": 1, "overturned": 0, "median_hours": 1.0})
        self.assertEqual(sorted(got), ["p1-clock2", "p1-clock3"])

    def test_counts_and_times_only(self):
        import json
        import provisional
        text = json.dumps(provisional.record(self.vault))
        self.assertNotIn("Default", text)
        self.assertNotIn("claude_design", text)


if __name__ == "__main__":
    unittest.main()
