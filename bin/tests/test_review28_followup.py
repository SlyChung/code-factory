#!/usr/bin/env python3
"""The review of #28's follow-up (v17.8's first commits): a file outside any repository reads "installed: not asked"
and can still exit 0, but `install` refuses a destination outside a repository, so a file an order carried is never
rightly there. The method page says a carried file lives in a repository; the inspector fails a carried file whose
answer is "not asked". The kept-copy case in the channel test stays as it is.

    python3 -m unittest discover -s bin/tests -p 'test_review28_followup.py'
"""
import os
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def flat(*parts):
    return " ".join(open(os.path.join(KIT, *parts)).read().replace("**", "").split())


class NotAsked(unittest.TestCase):
    def test_the_method_page_says_a_carried_file_lives_in_a_repository(self):
        page = flat("method", "generated-files.md")
        checking = page.split("## Checking it", 1)[1]
        self.assertIn("a carried file lives in a repository", checking)
        self.assertIn('"installed: not asked"', checking)
        self.assertLess(len(page.split()), 2000)

    def test_the_inspector_fails_a_carried_file_not_asked(self):
        # v19.4 (K1): the code order's checklist moved from the charter to method/inspection.md, its own skill
        text = flat("method", "inspection.md")
        step = text.split("4. Run `factory table check`", 1)[1].split("5. Then rule", 1)[0]
        self.assertIn('"installed: not asked"', step)
        self.assertIn("fails the task", step)
        self.assertLess(len(open(os.path.join(KIT, "agents", "inspector", "charter.md")).read().split()), 1500)


if __name__ == "__main__":
    unittest.main()
