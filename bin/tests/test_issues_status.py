#!/usr/bin/env python3
"""v17.3 (K3): `factory status` says, under the agents' table, how many letters wait in `issues` and that the
millwright is not running when its session is down, as Health's line does. Nothing when nothing waits, or when tmux
cannot be asked.

    python3 -m unittest discover -s bin/tests -p 'test_issues_status.py'
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetwatch as W  # noqa: E402

import fleetagent  # noqa: E402


class IssuesStatus(W.Watch):
    def setUp(self):
        super().setUp()
        self.write_config('\n[agents.wright]\ntype = "millwright"\ndir = "kit"\n')
        os.makedirs(os.path.join(self.root, "mail", "issues", "handled"), exist_ok=True)

    def test_letters_waiting_and_the_millwright_down(self):
        self.letter("issues", "the-hook-path", 60, sender="builders")
        self.letter("issues", "a-rules-edit", 60, sender="readers")
        self.letter("issues/handled", "filed", 60, sender="readers")
        self.assertEqual(fleetagent.issues_status(self.config(), sessions={"toyworks-keeper"}),
                         "issues: 2 letters waiting · the millwright is not running")
        self.assertEqual(fleetagent.issues_status(self.config(), sessions={"toyworks-wright"}), "issues: 2 letters waiting")

    def test_nothing_waiting_or_no_answer_from_tmux(self):
        self.assertIsNone(fleetagent.issues_status(self.config(), sessions=set()))
        self.letter("issues", "the-hook-path", 60, sender="builders")
        self.assertEqual(fleetagent.issues_status(self.config(), sessions=None), "issues: 1 letter waiting")


if __name__ == "__main__":
    unittest.main()
