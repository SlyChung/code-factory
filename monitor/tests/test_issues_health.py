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


class Waiting(Base):
    """v17.4 (K3): issues/waiting/ holds the kit defects the millwright diagnosed and reported; Health counts them apart,
    with their own oldest age (the keys appear only when something waits on the kit)."""

    def doc(self):
        src = self.source()
        src.compute()
        return src.document()[1]["issues"]

    def test_the_top_and_waiting_on_the_kit_apart(self):
        self.put("issues/2026-10-10-readers-a-rules-edit.md")              # NOON is 2026-10-12: 2 days
        self.put("issues/waiting/2026-09-28-builders-the-hook-path.md")    # 14 days
        self.put("issues/waiting/2026-10-05-wright-the-drain-loops.md")    # 7 days
        self.put("issues/waiting/README.md")
        self.assertEqual(self.doc(), {"count": 1, "oldest_days": 2, "waiting": 2, "waiting_oldest_days": 14})

    def test_only_waiting(self):
        self.put("issues/waiting/2026-10-05-wright-the-drain-loops.md")
        self.assertEqual(self.doc(), {"count": 0, "oldest_days": 0, "waiting": 1, "waiting_oldest_days": 7})


class MillwrightDown(Base):
    """v17.3 (K3): the issues line says when nobody is there to read them: the millwright's tmux session (launcher's
    prefix + its stem, factory_site.SITE.outside_sessions), asked through the `sessions` callable the collector passes
    (tmux list-sessions). It cannot tell (no callable, tmux failing, no millwright): nothing is said."""

    def doc(self, sessions):
        self.settings(outside_sessions={"wright": "toyworks-wright"})
        src = self.source(sessions=sessions)
        src.compute()
        return src.document()[1]["issues"]

    def test_down(self):
        self.put("issues/2026-10-05-builders-the-hook-path.md")
        self.assertEqual(self.doc(lambda: {"toyworks-keeper"}),
                         {"count": 1, "oldest_days": 7, "millwright": "down"})

    def test_running(self):
        self.put("issues/2026-10-05-builders-the-hook-path.md")
        self.assertEqual(self.doc(lambda: {"toyworks-wright", "toyworks-keeper"})["millwright"], "running")

    def test_cannot_tell(self):
        self.put("issues/2026-10-05-builders-the-hook-path.md")
        self.assertNotIn("millwright", self.doc(lambda: None), "tmux could not be asked")
        self.assertNotIn("millwright", self.doc(None))

    def test_the_collector_s_tmux_question_fails_quietly(self):
        import health_source as hs
        self.assertIsNone(hs.tmux_sessions(command=["false"]))
        self.assertIsNone(hs.tmux_sessions(command=["/nonexistent/tmux"]))
        self.assertEqual(hs.tmux_sessions(command=["printf", "a\nb\n"]), {"a", "b"})


if __name__ == "__main__":
    unittest.main()
