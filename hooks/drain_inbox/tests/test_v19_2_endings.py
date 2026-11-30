#!/usr/bin/env python3
"""v19.2 (K1, K7): the Stop hook and an order. An agent that stops with a picked order and nothing filed for it is told,
once, which of the three endings to file (done; a link that holds it: ask, run or wait; stuck); the next stop is let
through, so the line never answers itself. During an order the hook holds no session open for mail.

    python3 -m unittest discover -s hooks/drain_inbox/tests -p 'test_v19_2_endings.py'
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_drain_inbox as D  # noqa: E402

ORDER = "wo-%d" % 7


class Endings(D.DrainCase):
    def board(self, f, status, agent=D.AGENT):
        rec = os.path.join(f.root, "docs", "vault", "Board", "record")
        os.makedirs(os.path.join(rec, "orders"), exist_ok=True)
        with open(os.path.join(rec, "board.json"), "w") as h:
            json.dump({"schema": 1}, h)
        with open(os.path.join(rec, "orders", ORDER + ".json"), "w") as h:
            json.dump({"id": ORDER, "task": "clock-t2", "agent": agent, "status": status}, h)

    def test_a_picked_order_with_nothing_filed_is_told_the_three_endings_once(self):
        f = self.factory(mail=False)
        self.board(f, "picked")
        code, err = f.run("s1")
        self.assertEqual(code, 2, err)
        for word in ("factory board done %s" % ORDER, "ask", "run", "wait", "factory board stuck %s" % ORDER):
            self.assertIn(word, err)
        code, err = f.run("s1")
        self.assertEqual(code, 0, "the line never answers itself: " + err)

    def test_an_order_with_its_ending_filed_lets_the_session_stop(self):
        for status in ("reported", "held", "stuck", "done", "open"):
            f = self.factory(mail=False)
            self.board(f, status)
            code, err = f.run("s-" + status)
            self.assertEqual(code, 0, status + ": " + err)

    def test_another_agent_s_picked_order_is_not_this_one_s(self):
        f = self.factory(mail=False)
        self.board(f, "picked", agent="readers")
        self.assertEqual(f.run("s1")[0], 0)

    def test_mail_holds_no_session_open_during_an_order(self):
        f = self.factory(mail=True)
        self.board(f, "picked")
        f.run("s1")                                     # the endings, once
        code, err = f.run("s1")
        self.assertEqual(code, 0, "unread mail waits for housekeeping: " + err)
        self.assertNotIn("hello", err)


if __name__ == "__main__":
    unittest.main()
