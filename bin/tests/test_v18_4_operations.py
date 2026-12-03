#!/usr/bin/env python3
"""v18.4 (K5): operations are planned when a goal opens. A goal's readiness review lists what it will need run on the
machine (`## Operations`: each move, switchover and library release, its steps in order and who files each; a release
names its consumers) and the read-only questions its tasks depend on (`## Survey`, filed in the goal's opening batch).
The gap hunt asks for both. v19.3 (K9): the readiness review and `factory check vault --ready` retired, and the
check's five cases with them; the goal's note carries both sections.

    python3 -m unittest discover -s bin/tests -p 'test_v18_4_operations.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))

KIT = os.path.dirname(os.path.dirname(HERE))


class Pages(unittest.TestCase):
    def read(self, *path):
        with open(os.path.join(KIT, *path)) as h:
            text = h.read()
        return len(text.split()), " ".join(text.replace("**", "").split())

    def test_the_gap_hunt_asks_for_both_within_its_cap(self):
        n, text = self.read("method", "gap-hunt.md")
        self.assertLess(n, 1200)
        for needle in ("`## Operations`", "`## Survey`", "who files each", "names its consumers",
                       "opening batch"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_the_skill_carries_it_as_rendered(self):
        _, text = self.read("agents", "vault", "skills", "gap-hunt", "SKILL.md")
        self.assertIn("`## Operations`", text)
        self.assertIn("`## Survey`", text)

    def test_the_review_page_names_both(self):
        n, text = self.read("method", "working-with-the-owner.md")
        self.assertLess(n, 2000)
        self.assertIn("`## Operations`", text)
        self.assertIn("`## Survey`", text)


if __name__ == "__main__":
    unittest.main()
