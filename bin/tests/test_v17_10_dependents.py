#!/usr/bin/env python3
"""v17.10 (K4): the agents that waited are told. When a request fails (runs with an exit other than 0, or its check
refuses it) or is denied, each waiting request after it gets one letter to its sender, naming both requests and the
verdict, and asking in the protocol's stem for the next step: wait for the replacement, or withdraw. Sent with the
verdict, once, never in a pass; the failed request's own sender is not written to twice; none to a withdrawn one.

    python3 -m unittest discover -s bin/tests -p 'test_v17_10_dependents.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import test_v17_10_after as A  # noqa: E402

sys.path[:0] = [p for p in (A.T.BIN, os.path.join(os.path.dirname(A.T.BIN), "hooks")) if p not in sys.path]


class Told(A.Fixture):
    def letters(self, stem):
        box = self.P("correspondence/" + stem)
        os.makedirs(box, exist_ok=True)
        return sorted(n for n in os.listdir(box) if n.endswith(".md") and "-owner-" in n)

    def text(self, stem, name):
        with open(self.P("correspondence/%s/%s" % (stem, name))) as h:
            return h.read()

    def test_another_agent_s_dependent_is_told_once_and_asked(self):
        first, _ = self.req("first")
        self.numbered()
        second, _ = self.req("second", sender="readers", after="run1")
        self.numbered()
        self.assertEqual(self.factory("deny", first, "not now")[0], 0)
        told = self.letters("readers")
        self.assertEqual(len(told), 1, told)
        text = self.text("readers", told[0])
        for needle in ("run2", "run1", "denied: not now"):
            self.assertIn(needle, text)
        ask = next(l for l in text.splitlines() if l.startswith("**Asking for:**"))[len("**Asking for:**"):].strip()
        # #30's follow-up 2: the reply's reader named
        self.assertEqual(ask, "a reply to the orchestrator: whether run2 waits for run1's replacement or is withdrawn")
        import mailclosed
        self.assertFalse(mailclosed.is_notice(ask))
        self.factory("runs", "--list")                         # a second pass sends nothing
        self.assertEqual(self.letters("readers"), told)

    def test_a_failed_run_tells_them_too_and_the_failed_sender_is_not_written_to_twice(self):
        failing, _ = self.req("failing", block="exit 1\n")
        mine, _ = self.req("mine", after=failing)
        theirs, _ = self.req("theirs", sender="readers", after=failing)
        self.assertIn("exit 1", self.run_it(failing)[1])
        self.assertEqual(len(self.letters("builders")), 1, "the result letter only")
        self.assertEqual(len(self.letters("readers")), 1)
        self.assertIn("ran, exit 1", self.text("readers", self.letters("readers")[0]))

    def test_nothing_when_the_dependent_was_withdrawn_or_the_run_passed(self):
        first, _ = self.req("first")
        second, path = self.req("second", sender="readers", after=first)
        os.rename(path, self.P("correspondence/runs/withdrawn/%s.md" % second))
        self.assertEqual(self.factory("deny", first, "no")[0], 0)
        self.assertEqual(self.letters("readers"), [])
        passing, _ = self.req("passing")
        self.req("after-it", sender="readers", after=passing)
        self.assertEqual(self.run_it(passing)[0], 0)
        self.assertEqual(self.letters("readers"), [], "exit 0 frees it: nothing to tell")


if __name__ == "__main__":
    unittest.main()
