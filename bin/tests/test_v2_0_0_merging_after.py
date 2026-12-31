#!/usr/bin/env python3
"""v2.0.0 (part 3, K1 and K2): what a merge says and leaves, and when it is over.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_merging_after.py'
"""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v2_0_0_copies import NOW, TESTED, Space, git  # noqa: E402


class After(Space):
    def test_the_log_is_of_the_last_merge(self):
        self.space("store", "builders", test="echo new; test ! -e bad.txt && " + TESTED)
        a = self.picked()
        self.confirmed(a, {"bad.txt": "x\n"})
        log = self.copies.merge_log(self.config(), self.o(a))
        self.write(os.path.dirname(log), {os.path.basename(log): "old\n" * 99})
        self.assertIn("it failed (exit 1), as %s says" % log, dict(self.merge())[a])
        with open(log) as h:
            said = h.read()
        self.assertIn("new", said)
        self.assertNotIn("old", said)
        self.do("pick", a)
        os.remove(self.at(a) + "/bad.txt")
        self.confirmed(a, {"more.txt": "x\n"}, now=NOW + 9)
        self.assertEqual(self.merge(NOW + 10), [(a, "merged")])
        self.assertFalse(os.path.exists(log))

    def test_a_letter_of_the_scan_s_that_could_not_be_written_is_written_later(self):
        import floor
        a = self.picked()
        self.confirmed(a, {"conf/.env": "A=1\n"})
        box = os.path.join(self.config().correspondence, "keeper")
        letters = lambda: [n for n in (os.listdir(box) if os.path.isdir(box) else ()) if "scan-found" in n]  # noqa: E731
        with mock.patch.object(floor, "send", side_effect=OSError("no room")):
            self.assertIn("stuck", self.merge()[0][1])
        self.assertEqual(letters(), [])
        for _ in range(2):
            self.merging.merging_pass(self.config(), NOW + 60, start=lambda *w: None)
            self.assertEqual(len(letters()), 1)
        with open(os.path.join(box, letters()[0])) as h:
            self.assertIn("- conf/.env (commit ", h.read())
        self.assertNotIn("untold", self.o(a)["merge"])

    def test_two_at_once_send_one_letter_of_the_scan_s(self):
        import threading
        import time
        import floor
        a = self.picked()
        self.confirmed(a, {"conf/.env": "A=1\n"})
        with mock.patch.object(floor, "send", side_effect=OSError("no room")):
            self.merge()
        sent = []

        def slow(*args, **kw):
            sent.append(args)
            time.sleep(0.5)
            return "/none"
        with mock.patch.object(floor, "send", slow):
            both = [threading.Thread(target=self.merging.tell_found, args=(self.config(), NOW)) for _ in range(2)]
            for t in both:
                t.start()
            for t in both:
                t.join()
        self.assertEqual(len(sent), 1)

    def test_two_orders_that_change_the_pending_list(self):
        def listed(*orders):
            """Two orders at once, each with its own list. -> (what became of the second, the list on the branch)"""
            both = [(self.picked("change-%s" % "abcdefgh"[len(self.seen) + n]), text) for n, text in enumerate(orders)]
            self.seen += both
            for n, (oid, text) in enumerate(both):
                self.confirmed(oid, {"pending-requirements.txt": text}, now=NOW + n)
            said = dict(self.merge(NOW + 5))
            self.assertEqual(said[both[0][0]], "merged")
            return said[both[1][0]], git(self.repo, "show", "main:pending-requirements.txt")
        self.seen = []
        self.assertEqual(listed("t1-r1\n", "t2-r1\nt3-r1\n"), ("merged", "t1-r1\nt2-r1\nt3-r1"))
        self.assertEqual(listed("t2-r1\nt3-r1\n", "# later\nt1-r1\nt3-r1\n"), ("merged", "t3-r1\n# later"))
        said, now = listed("t3-r1 tests/a.py\n", "t3-r1 tests/b.py\n")
        self.assertIn("it conflicts with what main holds now, in pending-requirements.txt", said)
        self.assertEqual(now, "t3-r1 tests/a.py")

    def test_a_copy_is_on_its_branch_before_the_board_says_what_was_found(self):
        a = self.picked()
        self.confirmed(a, {"notes.txt": "two\n"})
        git(self.at(a), "checkout", "-q", "--detach")
        with mock.patch.object(self.board, "_order_change", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.merging._found(self.config(), self.o(a), [("a.py:1", "a key")], NOW)
        self.assertEqual(git(self.at(a), "rev-parse", "--abbrev-ref", "HEAD"), self.o(a)["copy"]["name"])

    def test_a_reason_holds_nothing_a_terminal_acts_on(self):
        self.space("store", "builders", test="printf '\\033[31mred\\033[0m \\033]0;t\\007end\\b\\n'; grep -qx one notes.txt")
        a = self.picked()
        self.confirmed(a, {"notes.txt": "two\n"})
        self.merge()
        why = self.o(a)["merge"]["why"]
        self.assertNotIn("red end", why, "nothing a program printed is quoted")
        self.assertTrue(why.isprintable(), repr(why))

    def test_a_denial_since_is_what_the_brief_says(self):
        import inspections
        self.space("store", "builders", test="grep -qx one notes.txt")
        a = self.picked()
        self.confirmed(a, {"notes.txt": "two\n"})
        self.merge(NOW + 1)
        self.do("pick", a, now=NOW + 2)
        self.assertIn("came back from its merge", "\n".join(inspections.brief(self.config(), a)))
        self.do("done", a, "--commit", self.o(a)["report"]["commit"], now=NOW + 3)
        self.board.rule(self.vault, a, "deny", "another fault", "inspector", NOW + 4)
        self.assertNotIn("came back from its merge", "\n".join(inspections.brief(self.config(), a)))


if __name__ == "__main__":
    unittest.main()
