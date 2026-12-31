#!/usr/bin/env python3
"""v17.10 (K5): the agents' rule. One sentence in the room's, the inspector's and the millwright's charters and in the
template: steps that must run in order are separate requests, each naming the one before it in `after:`; an order is
never left to a letter, and two purposes are never one request. The fence's note at filing (v17.9, K8) names the
sender's waiting requests for the task as candidates for `after:` too.

    python3 -m unittest discover -s bin/tests -p 'test_v17_10_rule.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import test_v17_9_replace as R  # noqa: E402
T = R.T

SENTENCE = ("Steps that must run in order are separate requests, each naming the one before it in after:; an order is "
            "never left to a letter, and two purposes are never one request.")


def flat(*parts):
    return " ".join(open(os.path.join(T.KIT, *parts)).read().replace("**", "").replace("`", "").split())


class Rule(unittest.TestCase):
    def test_each_charter_s_sentence_and_its_count(self):
        # v19.2 (K2): the run form's --after, and two purposes are never one request; v2.0.0 (part 4, K1): the room's words
        for kind, line in (("room", "one purpose each; steps in a row name the one before with --after"),
                           ("inspector", "--after orders steps, and two purposes are never one request"),
                           ("millwright", "--after orders steps, and two purposes are never one request")):
            with self.subTest(charter=kind):
                self.assertIn(line, flat("agents", kind, "charter.md"))
                self.assertLess(len(open(os.path.join(T.KIT, "agents", kind, "charter.md")).read().split()), 1500)

    def test_the_template_s_line(self):
        import board                       # v19.2 (K7): the template is retired; the form takes the field
        self.assertIn("--after", board.RUN_FORM_OPTIONAL)


class Note(R.Fixture):
    fence, note, NEW = R.FenceNote.fence, R.FenceNote.note, R.FenceNote.NEW

    def test_the_note_names_candidates_for_after(self):
        first, _ = self.req("first")
        self.numbered()
        code, out, err = self.fence(self.NEW, T.request(cwd=self.P("builders"), user=self.user))
        self.assertEqual(code, 0, err)
        note = self.note(out)
        self.assertIn("run1 %s" % first, note)
        self.assertIn("if it must run after one, add `after:` naming it", note)


if __name__ == "__main__":
    unittest.main()
