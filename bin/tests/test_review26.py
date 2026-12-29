#!/usr/bin/env python3
"""The review of #26 (v17.5), item 3, shown failing first (1 and 5 are monitor/tests/display_review26.test.js, 2 the
may-do page's test, 4 the sample server's).

  3  asks() read two real questions as notices: an answered word anywhere in the clause cancelled a `question` or a
     `ruling`. Now the answered word must come after the ask word ("question answered", "ruling settled"), and a clause
     with a question mark always asks

    python3 -m unittest discover -s bin/tests -p 'test_review26.py'
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import mailclosed  # noqa: E402


class Asks(unittest.TestCase):
    def test_two_real_questions_ask(self):
        for ask in ("nothing; a question on the closed task p1-t2-builders", "awareness, no action; is the ruling settled?",
                    "nothing; closed, one question remains", "nothing; your question answered?"):
            self.assertFalse(mailclosed.is_notice(ask), ask)

    def test_the_answered_ones_stay_notices(self):
        for ask in ("nothing; your question answered", "nothing; your placement question answered",
                    "nothing: the ruling settled", "none; your question closed", "nothing; the questions are answered"):
            self.assertTrue(mailclosed.is_notice(ask), ask)


if __name__ == "__main__":
    unittest.main()
