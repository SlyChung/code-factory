#!/usr/bin/env python3
"""v18.5 (K8): a rule for every producer names the producers. When a rule is switched on for every producer of a
record, the review lists the producers and each one's builder is checked against the rule. A page's rule only: no
check sees it, and the page says so.

    python3 -m unittest discover -s tests -p 'test_v18_5_gap_hunt.py'
"""
import pathlib
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent


class GapHunt(unittest.TestCase):
    def test_the_page_and_the_skill(self):
        for path in (REPO / "method" / "gap-hunt.md", REPO / "agents" / "vault" / "skills" / "gap-hunt" / "SKILL.md"):
            text = " ".join(path.read_text().replace("**", "").split())
            with self.subTest(path=path.name):
                self.assertIn("When a rule is switched on for every producer of a record, the review lists the "
                              "producers, and each one's builder is checked against the rule", text)
                self.assertIn("a page's rule: no check sees it", text)
        self.assertLess(len((REPO / "method" / "gap-hunt.md").read_text().split()), 2000)


if __name__ == "__main__":
    unittest.main()
