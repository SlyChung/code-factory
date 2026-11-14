"""v16.8 (K2): a letter's first read, recorded by the read hook in <tools_dir>/watch/reads.jsonl, tells the waiting graph
an unread letter from one read and not answered. Each owed group (a waiter's letters in one mailbox) carries, beside its
count and since, `unread` and `read` (counts) and `unread_since` and `read_since` (the oldest of each, or null). The
mailbox is read as its agent's (the millwright's is `issues`). With no record configured, the keys are left out and the
page words an edge as before.
"""
import json
import os
import unittest

from _collector_support import epoch

import factory_site  # noqa: E402
import letters_source  # noqa: E402
from test_collector_letters import Base, TZ, T0, letter


class FirstReads(Base):
    def setUp(self):
        super().setUp()
        self.reads = os.path.join(self.tmp, "_tools", "watch", "reads.jsonl")
        os.makedirs(os.path.dirname(self.reads))

    def record(self, *rows):
        with open(self.reads, "w") as h:
            for agent, name in rows:
                h.write(json.dumps({"agent": agent, "letter": name, "first_read": "2026-10-09T13:00:00Z"}) + "\n")

    def scan_with(self, reads):
        return letters_source.LettersSource(self.root, TZ, reads=reads).scan()

    def test_unread_and_read_apart(self):
        self.put("vault/2026-10-09-parcels-first.md", letter("parcels", ask="a reply: which"), T0)
        self.put("vault/2026-10-09-parcels-second.md", letter("parcels", ask="a reply: when"), T0 + 3600)
        self.put("vault/2026-10-09-parcels-third.md", letter("parcels", ask="a reply: who"), T0 + 7200)
        self.record(("vault", "2026-10-09-parcels-second.md"), ("parcels", "2026-10-09-parcels-third.md"))
        res = self.scan_with(self.reads)
        row = res["awaiting"]["parcels"][0]
        self.assertEqual((row["count"], row["unread"], row["read"]), (3, 2, 1), "a read by another agent is no read")
        self.assertEqual(row["unread_since"], row["since"])
        self.assertEqual(row["read_since"], "2026-10-09T09:00:00-04:00")
        edge = res["edges"][0]
        self.assertEqual((edge["unread"], edge["read"], edge["read_since"]), (2, 1, "2026-10-09T09:00:00-04:00"))
        fleet = res["fleet"]["parcels"][0]
        self.assertEqual((fleet["unread"], fleet["read"]), (2, 1))

    def test_none_read_yet(self):
        self.put("vault/2026-10-09-parcels-first.md", letter("parcels", ask="a reply: which"), T0)
        row = self.scan_with(self.reads)["awaiting"]["parcels"][0]
        self.assertEqual((row["unread"], row["read"], row["read_since"]), (1, 0, None))

    def test_the_millwright_reads_issues(self):
        before = factory_site.SITE
        self.addCleanup(factory_site.use, before)
        import copy
        site = copy.copy(before)
        site.outside = [("millwright", "millwright", "issues")]
        factory_site.use(site)
        self.put("issues/2026-10-09-parcels-the-hook.md", letter("parcels", ask="a reply: is it the kit"), T0)
        self.record(("millwright", "2026-10-09-parcels-the-hook.md"))
        row = self.scan_with(self.reads)["awaiting"]["parcels"][0]
        self.assertEqual((row["unread"], row["read"]), (0, 1))

    def test_without_a_record_the_keys_are_left_out(self):
        self.put("vault/2026-10-09-parcels-first.md", letter("parcels", ask="a reply: which"), T0)
        row = self.scan_with(None)["awaiting"]["parcels"][0]
        self.assertNotIn("unread", row)


if __name__ == "__main__":
    unittest.main()
