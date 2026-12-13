#!/usr/bin/env python3
"""v20.1 (K5): v20's upgrading list names the tags as they stand. `v19.5` and `v19.6` were first made on another commit
and are moved; the list names the commits, gives the owner's commands, and says the factory's own checkout needs
`git fetch --tags --force`, because a plain fetch rejects a moved tag and keeps the old one.

    python3 -m unittest tests.test_v20_1_release
"""
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def section(text, start, stop):
    i = text.index(start)
    j = text.index(stop, i + len(start))
    return text[i:j]


class TheTagsInStepThree(unittest.TestCase):

    def setUp(self):
        with open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8") as h:
            text = h.read()
        v20 = section(text, "\n## v20\n", "\n## v19.7\n")
        upgrading = v20[v20.index("### Upgrading, for a factory on v18 or on v19.0"):]
        self.step3 = " ".join(section(upgrading, "3. **Read the plan.**", "\n4. ").split())

    def test_the_moved_tags_and_their_commits(self):
        for tag, commit in (("v19.5", "0b1c99d"), ("v19.6", "028e20f"), ("v19.7", "0778d3f"), ("v20", "6f2b1e4")):
            with self.subTest(tag=tag):
                self.assertIn("`%s` on `%s`" % (tag, commit), self.step3)
        self.assertIn("5c726d2", self.step3)             # where the two moved tags first stood
        self.assertNotIn("made once", self.step3)

    def test_the_owners_commands(self):
        for command in ("git tag -f v19.5 0b1c99d", "git tag -f v19.6 028e20f", "git tag -f v19.7 0778d3f",
                        "git push --force origin v19.5 v19.6 v19.7 v20"):
            with self.subTest(command=command):
                self.assertIn(command, self.step3)

    def test_the_factory_checkout_fetches_with_force(self):
        self.assertIn("git -C <kit> fetch --tags --force", self.step3)
        self.assertIn("would clobber existing tag", self.step3)       # what a plain fetch says, and keeps the old tag


if __name__ == "__main__":
    unittest.main()
