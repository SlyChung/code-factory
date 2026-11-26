#!/usr/bin/env python3
"""v18.4 (K5): operations are planned when a goal opens. A goal's readiness review lists what it will need run on the
machine (`## Operations`: each move, switchover and library release, its steps in order and who files each; a release
names its consumers) and the read-only questions its tasks depend on (`## Survey`, filed in the goal's opening batch).
The gap hunt asks for both; `factory check vault --ready` reports a review without either, while its goal is not
yet working, as it does `## Gap hunt`.

    python3 -m unittest discover -s bin/tests -p 'test_v18_4_operations.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetcheck_ready as R  # noqa: E402

KIT = os.path.dirname(os.path.dirname(HERE))


class Operations(R.Ready):
    def rules(self):
        return [f for f in self.ready() if f["rule"] == "ready.operations"]

    def test_the_fixture_review_has_both_and_is_ready(self):
        self.assertIn("## Operations", R.REVIEW)
        self.assertIn("## Survey", R.REVIEW)
        self.assertEqual(self.ready(), [])

    def test_a_review_with_neither_is_reported_twice(self):
        text = open(self.P(R.REVIEW_REL)).read()
        cut = text.split("## Operations")[0] + "## Misses\n"
        self.write(R.REVIEW_REL, cut)
        got = self.rules()
        self.assertEqual(len(got), 2, got)
        self.assertTrue(any("## Operations" in f["found"] for f in got))
        self.assertTrue(any("## Survey" in f["found"] for f in got))

    def test_a_review_without_a_survey_is_reported(self):
        text = open(self.P(R.REVIEW_REL)).read()
        start, rest = text.split("## Survey", 1)
        self.write(R.REVIEW_REL, start + "## Misses\n")
        self.assertNotReady("ready.operations", R.REVIEW_REL, "## Survey")

    def test_none_is_an_answer(self):
        text = open(self.P(R.REVIEW_REL)).read()
        head = text.split("## Operations")[0]
        self.write(R.REVIEW_REL, head + "## Operations\n\nNone.\n\n## Survey\n\nNone.\n\n## Misses\n")
        self.assertEqual(self.ready(), [])

    def test_a_working_goal_s_review_needs_neither(self):
        text = open(self.P(R.REVIEW_REL)).read()
        self.write(R.REVIEW_REL, text.split("## Operations")[0] + "## Misses\n")
        self.edit("Board/Goals/clock-g3.md", "state: planned", "state: working")
        self.assertEqual(self.rules(), [])


class Pages(unittest.TestCase):
    def read(self, *path):
        with open(os.path.join(KIT, *path)) as h:
            text = h.read()
        return len(text.split()), " ".join(text.replace("**", "").split())

    def test_the_gap_hunt_asks_for_both_within_its_cap(self):
        n, text = self.read("method", "gap-hunt.md")
        self.assertLess(n, 1200)
        for needle in ("`## Operations`", "`## Survey`", "who files each", "names its consumers",
                       "opening batch"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_the_skill_carries_it_as_rendered(self):
        _, text = self.read("agents", "vault", "skills", "gap-hunt", "SKILL.md")
        self.assertIn("`## Operations`", text)
        self.assertIn("`## Survey`", text)

    def test_the_review_page_names_both(self):
        n, text = self.read("method", "working-with-the-owner.md")
        self.assertLess(n, 2000)
        self.assertIn("`## Operations`", text)
        self.assertIn("`## Survey`", text)


if __name__ == "__main__":
    unittest.main()
