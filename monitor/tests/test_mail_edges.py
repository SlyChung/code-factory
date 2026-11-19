"""v17.5 (K3): the mail graph's data. The letters scan gains `mail_edges`: per (from, to), the letters open between two
agents, where open means at the top of the mailbox: not filed, not answered or superseded, and not about a closed task
(v17.1's function). Notices count: a link is mail between two agents, owed or not. Each edge carries the count, the
unread, read and owed counts, the oldest letter's time and the oldest unread's, and per letter only its time and two
flags (unread, owed), so the page can hide old letters behind "show all". `to` is the mailbox's agent (issues is the
millwright's). The kit's own `factory` letters and an agent's letters to itself are no link. Counts and times only: no
letter's name, subject or body.
"""
import json
import os
import unittest

from _collector_support import epoch  # noqa: F401  (puts collector/ on the path)

import factory_site  # noqa: E402
import letters_source  # noqa: E402
from test_collector_letters import Base, TZ, T0, letter
from test_mail_finished import board


class MailEdges(Base):
    def setUp(self):
        super().setUp()
        self.reads = os.path.join(self.tmp, "_tools", "watch", "reads.jsonl")
        os.makedirs(os.path.dirname(self.reads))
        self.vault = os.path.join(self.tmp, "vault")
        board(self.vault)

    def record(self, *rows):
        with open(self.reads, "w") as h:
            for agent, name in rows:
                h.write(json.dumps({"agent": agent, "letter": name, "first_read": "2026-10-09T13:00:00Z"}) + "\n")

    def scan(self, reads=True):
        return letters_source.LettersSource(self.root, TZ, reads=self.reads if reads else None, vault=self.vault).scan()

    def edges(self, res=None):
        return {(e["from"], e["to"]): e for e in (res or self.scan())["mail_edges"]}

    def test_counts_and_times_per_pair(self):
        self.put("pipeworks/2026-10-09-orchestrator-job-1.md", letter("orchestrator", ask="a fix in your repo"), T0)
        self.put("pipeworks/2026-10-09-orchestrator-job-2.md", letter("orchestrator", ask="a fix in your repo"), T0 + 600)
        self.put("pipeworks/2026-10-09-orchestrator-fyi.md", letter("orchestrator", ask="awareness, no action"), T0 + 1200)
        self.record(("pipeworks", "2026-10-09-orchestrator-job-1.md"))
        e = self.edges()[("orchestrator", "pipeworks")]
        self.assertEqual((e["count"], e["unread"], e["read"], e["owed"]), (3, 2, 1, 2), "a notice is open mail, owed nothing")
        self.assertEqual(e["oldest"], "2026-10-09T08:00:00-04:00")
        self.assertEqual(e["oldest_unread"], "2026-10-09T08:10:00-04:00")
        self.assertEqual([(x["unread"], x["owed"]) for x in e["letters"]], [(False, True), (True, True), (True, False)])
        self.assertEqual(sorted(e["letters"][0]), ["owed", "t", "unread"])

    def test_both_ways_are_two_edges(self):
        self.put("vault/2026-10-09-parcels-a-question.md", letter("parcels", ask="a reply: which"), T0)
        self.put("parcels/2026-10-09-vault-an-answer.md", letter("vault", ask="awareness, no action"), T0)
        self.assertEqual(sorted(self.edges()), [("parcels", "vault"), ("vault", "parcels")])

    def test_a_filed_letter_ends_its_link(self):
        self.put("vault/handled/2026-10-09-parcels-a-question.md", letter("parcels", ask="a reply: which"), T0)
        self.assertEqual(self.edges(), {})

    def test_an_answered_letter_ends_its_link(self):
        self.put("vault/2026-10-09-parcels-a-question.md", letter("parcels", ask="a reply: which"), T0)
        self.put("parcels/handled/2026-10-09-vault-re.md",
                 letter("vault", ask="awareness, no action", reply="vault/2026-10-09-parcels-a-question.md"), T0 + 60)
        self.assertEqual(list(self.edges()), [], "the reply is filed; the question answered")

    def test_a_closed_task_s_letters_are_left_out(self):
        self.put("vault/2026-10-09-parcels-clock-t2-a-question.md", letter("parcels", ask="a reply: which"), T0)
        self.put("vault/2026-10-09-parcels-clock-t3-another.md", letter("parcels", ask="a reply: when"), T0)
        self.assertEqual(self.edges()[("parcels", "vault")]["count"], 1)

    def test_the_owner_and_a_design_session(self):
        self.put("amelia/2026-10-09-vault-digest.md", letter("vault", ask="a decision: the zone"), T0)
        self.put("orchestrator/2026-10-09-claude_alpha-a-ruling.md", letter("claude_alpha", ask="awareness, no action"), T0)
        self.put("vault/2026-10-09-amelia-a-note.md", letter("amelia", ask="a vault update"), T0)
        self.assertEqual(sorted(self.edges()), [("amelia", "vault"), ("claude_alpha", "orchestrator"), ("vault", "amelia")])

    def test_issues_is_the_millwright_s(self):
        before = factory_site.SITE
        self.addCleanup(factory_site.use, before)
        import copy
        site = copy.copy(before)
        site.outside = [("millwright", "millwright", "issues")]
        factory_site.use(site)
        self.put("issues/2026-10-09-parcels-the-hook.md", letter("parcels", ask="a fix in the kit"), T0)
        self.record(("millwright", "2026-10-09-parcels-the-hook.md"))
        e = self.edges()[("parcels", "millwright")]
        self.assertEqual((e["unread"], e["read"]), (0, 1))

    def test_the_kit_s_letters_and_its_own_are_no_link(self):
        self.put("vault/2026-10-09-factory-pages-re-rendered.md", letter("factory", ask="a vault update: commit"), T0)
        self.put("vault/2026-10-09-vault-a-note-to-self.md", letter("vault", ask="a reply"), T0)
        self.assertEqual(self.edges(), {})

    def test_without_a_record_of_reads_unread_is_unknown(self):
        self.put("vault/2026-10-09-parcels-a-question.md", letter("parcels", ask="a reply: which"), T0)
        e = self.edges(self.scan(reads=False))[("parcels", "vault")]
        self.assertEqual((e["unread"], e["read"], e["oldest_unread"]), (None, None, None))
        self.assertIsNone(e["letters"][0]["unread"])

    def test_no_name_subject_or_body(self):
        self.put("vault/2026-10-09-parcels-secret-plan.md",
                 letter("parcels", ask="a reply: the zone", subject="SUBJECT-XYZ", body="BODY-XYZ"), T0)
        text = json.dumps(self.scan()["mail_edges"])
        for needle in ("secret-plan", "SUBJECT-XYZ", "BODY-XYZ", "the zone", ".md"):
            with self.subTest(needle=needle):
                self.assertNotIn(needle, text)


class Served(unittest.TestCase):
    def test_the_snapshot_carries_them_and_the_red_hours(self):
        site = factory_site.Site(owner="amelia")
        self.assertEqual(site.block()["mail_old_hours"], 24)
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                                        "hooks"))
        import factory_config
        self.assertEqual(factory_config.DEFAULTS["monitor"]["mail_old_hours"], 24)
        src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "collector",
                                "collector.py")).read()
        self.assertIn('"mail_edges"', src)


if __name__ == "__main__":
    unittest.main()
