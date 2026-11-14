"""v16.8 (K4): `issues` is a mailbox someone sees (claude_code_dev's V16.8-BRIEF). The factory's `issues` mailbox, the
millwright's, held six letters at once, the oldest eleven days, and nothing showed it. Health now carries its count
and its oldest letter's age in days (from the letter's name, as the owner's open letters are aged), read at each
request; the page colours it amber from 2 days and red from 5 (health.test.js).
"""
import unittest

import _collector_support  # noqa: F401  (puts collector/ on the path)

from test_health_source import Base


class Issues(Base):
    def doc(self):
        src = self.source()
        src.compute()
        status, doc = src.document()
        self.assertEqual(status, 200)
        return doc["issues"]

    def test_the_count_and_the_oldest_age(self):
        self.put("issues/2026-10-05-builders-the-hook-path.md")         # NOON is 2026-10-12: 7 days
        self.put("issues/2026-10-10-readers-a-rules-edit.md")
        self.put("issues/handled/2026-09-01-builders-filed.md")         # handled: not waiting
        self.put("issues/README.md")
        self.assertEqual(self.doc(), {"count": 2, "oldest_days": 7})

    def test_none_waiting(self):
        self.put("vault/2026-10-10-orchestrator-x.md")
        self.assertEqual(self.doc(), {"count": 0, "oldest_days": 0})

    def test_a_letter_that_arrives_shows_without_a_recompute(self):
        src = self.source()
        src.compute()
        self.put("issues/2026-10-09-builders-late.md")
        self.assertEqual(src.document()[1]["issues"], {"count": 1, "oldest_days": 3})


if __name__ == "__main__":
    unittest.main()
