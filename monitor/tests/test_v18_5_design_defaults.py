"""v18.5 (K2): the Design screen carries the record of defaults against rulings, per goal and kind (bin/provisional.py
record): made, confirmed, overturned, the median hours to an answer. Counts and times only."""
import json
import unittest

import _collector_support  # noqa: F401  (puts collector/ on the path)

import test_board_source as tb

QUESTION = "---\ntype: question\nfound: build\nkind: silent\ntags: [question]\n---\n\n# Q\n\n[[p1-t4-builders]]\n\ndefault:: a\nundo:: b\n\nsettled:: [[D-0007 Lag Is One Tick]]\n"
DECISION = ("---\ntype: decision\nby: vault\nby_default: true\nprovisional: confirmed\nconfirm_by: claude_design\n"
            "made: 2026-10-28T09:00\nanswered: 2026-10-28T13:00\nanswered_by: claude_design\ntags: [decision]\n---\n\n"
            "# D-0007 Lag Is One Tick\n\nOne tick.\n")


class Defaults(tb.Board):
    def test_the_record_on_the_design_document(self):
        self.write("vault/Questions/p1-clock2/Q.md", QUESTION)
        self.write("vault/Decisions/p1-clock2/D-0007 Lag Is One Tick.md", DECISION)
        code, doc = self.source().design_doc()
        self.assertEqual(code, 200, doc)
        self.assertEqual(doc["defaults"], {"p1-clock2": {"silent": {"made": 1, "confirmed": 1, "overturned": 0,
                                                                   "median_hours": 4.0}}})
        self.assertNotIn("Lag Is One Tick", json.dumps(doc["defaults"]))

    def test_none_yet(self):
        code, doc = self.source().design_doc()
        self.assertEqual(doc["defaults"], {})


if __name__ == "__main__":
    unittest.main()
