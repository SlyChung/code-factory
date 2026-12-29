#!/usr/bin/env python3
"""v19.2 (K7): mail is for what has no status, and is read at housekeeping. A letter that has waited watch.mail_minutes
at the top of a list-working agent's mailbox becomes one mail order on that agent's list, ranked after its linked
orders and before its free ones, so no letter waits on a busy agent; the mail order is done when the letter is filed.
The owner's mailbox is never given one, nor a letter the kit wrote. At the first run, a letter already waiting counts
its minutes from then.

    python3 -m unittest discover -s bin/tests -p 'test_v19_2_mail_orders.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_v19_2_loop as L  # noqa: E402

NOW, MIN = L.NOW, L.MIN


class MailOrders(L.Loop):
    def letter(self, box, name, sender="readers", age_minutes=0, now=NOW):
        path = os.path.join(self.root, "mail", box, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            # v19.2's addendum (A3): a letter that asks nothing is never a mail order; these ask for a reply
            h.write("**From:** %s\n**To:** %s\n**Asking for:** a reply: does the parser move?\n\nThe parser.\n" % (sender, box))
        os.utime(path, (now - age_minutes * 60, now - age_minutes * 60))
        return path

    def mail_orders(self, stem="builders"):
        return [o for o in self.board.load(self.vault).orders.values() if o.get("kind") == "mail" and o["agent"] == stem]

    def test_a_letter_waiting_past_the_minutes_becomes_one_mail_order_once(self):
        self.run_pass(NOW - 3600)                                  # the loop's first run, an hour ago
        minutes = self.config().watch["mail_minutes"]
        self.letter("builders", "2026-11-30-readers-a-note.md", age_minutes=minutes - 1)
        self.run_pass()
        self.assertEqual(self.mail_orders(), [], "not yet")
        self.run_pass(NOW + 2 * MIN)
        self.assertEqual([o["letter"] for o in self.mail_orders()], ["builders/2026-11-30-readers-a-note.md"])
        self.run_pass(NOW + 3 * MIN)
        self.assertEqual(len(self.mail_orders()), 1, "once")

    def test_it_ranks_after_linked_orders_and_before_free_ones(self):
        self.run_pass(NOW - 3600)
        self.letter("builders", "2026-11-30-readers-a-note.md", age_minutes=600)
        first = self.board.add_order(self.vault, "p1-t2-builders", "builders", now=NOW, who="orchestrator")
        self.board.add_order(self.vault, "p1-t2-builders", "builders", now=NOW, who="orchestrator", after=[first])
        self.board.add_order(self.vault, "p1-t1301-builders", "builders", now=NOW, who="orchestrator")      # a free one
        self.board.settle(self.vault, NOW)
        self.run_pass()
        jobs = self.board.jobs(self.board.load(self.vault), "builders")
        kinds = [("mail" if self.board.load(self.vault).orders[j["order"]].get("kind") == "mail" else
                  "linked" if j["linked"] else "free") for j in jobs if j["status"] == "open"]
        self.assertIn("mail", kinds)
        self.assertIn("free", kinds)
        last_linked = max(i for i, k in enumerate(kinds) if k == "linked")
        self.assertLess(last_linked, kinds.index("mail"), kinds)
        self.assertLess(kinds.index("mail"), kinds.index("free"), kinds)

    def test_filed_the_mail_order_is_done(self):
        self.run_pass(NOW - 3600)
        path = self.letter("builders", "2026-11-30-readers-a-note.md", age_minutes=600)
        self.run_pass()
        os.makedirs(os.path.join(self.root, "mail", "builders", "handled"), exist_ok=True)
        os.rename(path, os.path.join(self.root, "mail", "builders", "handled", os.path.basename(path)))
        self.run_pass(NOW + MIN)
        self.assertEqual([o["status"] for o in self.mail_orders()], ["done"])

    def test_the_owner_s_mailbox_and_the_kit_s_own_letters_are_never_mail_orders(self):
        self.run_pass(NOW - 3600)
        self.letter("owner", "2026-11-30-keeper-digest.md", sender="keeper", age_minutes=600)
        self.letter("builders", "2026-11-30-factory-notice.md", sender="factory", age_minutes=600)
        self.run_pass()
        orders = [o for o in self.board.load(self.vault).orders.values() if o.get("kind") == "mail"]
        self.assertEqual(orders, [])

    def test_at_the_first_run_a_waiting_letter_counts_from_then(self):
        self.letter("builders", "2026-11-30-readers-a-note.md", age_minutes=6000)
        self.run_pass()                                            # the first run
        self.assertEqual(self.mail_orders(), [])
        self.run_pass(NOW + (self.config().watch["mail_minutes"] + 1) * 60)
        self.assertEqual(len(self.mail_orders()), 1)


if __name__ == "__main__":
    unittest.main()
