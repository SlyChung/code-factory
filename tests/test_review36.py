#!/usr/bin/env python3
"""The review of #36 (item 2): the mail clerk's page told it to do two things its lane refuses ("move back what you
filed, remove what you placed"): the fence refuses its move out of handled/ and its rm of a letter. A clerk that cannot
finish reports what it filed and what it placed, and the vault puts them back.

    python3 -m unittest discover -s tests -p 'test_review36.py'
"""
import pathlib
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent


def words(*path):
    return " ".join((REPO.joinpath(*path)).read_text().replace("**", "").split())


class TheClerk(unittest.TestCase):
    def test_the_page_asks_nothing_its_lane_refuses(self):
        text = words("agents", "vault", "mail-clerk.md")
        self.assertNotIn("move back what you filed", text)
        self.assertNotIn("remove what you placed", text)
        self.assertIn("report what you filed and what you placed; the vault puts them back", text)

    def test_the_vault_s_page_says_the_same(self):
        text = words("method", "vault-workers.md")
        self.assertIn("A mail clerk that could not finish reports what it filed and what it placed; you put them back",
                      text)


if __name__ == "__main__":
    unittest.main()
