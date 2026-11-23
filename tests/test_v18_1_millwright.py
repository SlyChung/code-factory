"""v18.1 (K4): the millwright reads an install back before it reports, and a failed verify leaves its window open."""
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Charter(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "agents", "millwright", "charter.md"), encoding="utf-8") as h:
            self.text = h.read()
        self.flat = " ".join(self.text.split())

    def test_the_read_back_sentence(self):
        self.assertIn("**Before you report, run `factory window check`; your report is its lines.** Never call a change "
                      "in place or \"already as asked\" on your own reading.", self.flat)
        self.assertIn("A failed verify leaves the window open until it expires", self.flat)

    def test_under_the_cap(self):
        self.assertLess(len(self.text.split()), 1500)


if __name__ == "__main__":
    unittest.main()
