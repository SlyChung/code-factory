#!/usr/bin/env python3
"""v17.8 (K4): a letter that asks nothing is not poked.

  rule 2      the protocol: a letter is followed by a poke unless it is a notice; the protocol names the openings
  not one     a letter that releases, opens, unblocks or permits anything is not a notice, whatever it opens with
  batch       the watcher's mail pass pokes an idle agent once, naming the count, when its oldest unread notice is older
              than watch.notice_minutes (60); none before, none for a busy agent, one however many; the usage gate's
              pass, the stuck report and the alarm never count it
  unchanged   the owner's mailbox, issues and the design sessions' mailboxes are not poked this way

    python3 -m unittest discover -s bin/tests -p 'test_v17_8_notices.py'
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetwatch as W  # noqa: E402

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NOW = W.NOW


class WhatIsANotice(unittest.TestCase):
    def test_a_letter_that_releases_opens_unblocks_or_permits_is_not_a_notice(self):
        import mailclosed
        for ask in ("nothing; release the hold when the tests are rewritten", "nothing; you may open p1-clock2",
                    "awareness: this unblocks p1-t4-builders", "for the record, permission to merge is given",
                    "nothing, you are permitted to start", "no action: the task is released", "fyi: p1-t3-builders is unblocked",
                    "nothing; the hold is lifted"):
            with self.subTest(ask=ask):
                self.assertFalse(mailclosed.is_notice(ask))
        for ask in ("nothing; your question answered", "awareness, no action: the release is out",
                    "for your information: v17.7 is installed"):
            with self.subTest(ask=ask):
                self.assertTrue(mailclosed.is_notice(ask))


class TheBatch(W.Watch):
    def notices(self, n, minutes_old, box="builders"):
        return [self.letter(box, "note-%d" % i, minutes_old, ask="awareness, no action") for i in range(n)]

    def test_one_poke_for_three_notices_past_the_hour(self):
        self.notices(3, 61)
        out = self.mail({"builders": self.lane()})
        self.assertEqual(self.poked, [("builders", "3 notices waiting: read each, then file it")])
        self.assertIn(("builders", "notices: 3"), out)
        self.assertEqual([e["kind"] for e in self.log()], ["notice_batch"])
        self.mail({"builders": self.lane()}, now=NOW + 300)
        self.assertEqual(len(self.poked), 1, "once in watch.notice_minutes")

    def test_none_before_the_hour(self):
        self.notices(3, 59)
        self.mail({"builders": self.lane()})
        self.assertEqual(self.poked, [])

    def test_none_for_a_busy_agent(self):
        self.notices(2, 90)
        self.mail({"builders": dict(self.lane(idle_minutes=10), state="working")})   # V20 (K3): a turn running
        self.assertEqual(self.poked, [])

    def test_never_stuck_and_never_a_poke_on_a_letter(self):
        self.notices(2, 600)
        for k in range(8):
            self.mail({"builders": self.lane()}, now=NOW + k * 3600)
        kinds = {e["kind"] for e in self.log()}
        self.assertEqual(kinds, {"notice_batch"})
        self.assertNotIn("stuck", kinds)

    def test_the_setting(self):
        self.write_config('\n[watch]\nnotice_minutes = 30\n')
        self.notices(1, 31)
        self.mail({"builders": self.lane()})
        self.assertEqual(self.poked, [("builders", "1 notice waiting: read it, then file it")])


class TheProtocol(unittest.TestCase):
    def test_rule_2_and_its_cap(self):
        text = open(os.path.join(KIT, "mail", "PROTOCOL.md")).read()
        flat = " ".join(text.replace("**", "").split())
        self.assertIn("unless it is a notice", flat)
        for opening in ("nothing", "awareness", "no action", "for the record", "for your information"):
            self.assertIn(opening, flat)
        self.assertIn("releases, opens, unblocks or permits", flat)
        self.assertLess(len(text.split()), 2000)


if __name__ == "__main__":
    unittest.main()
