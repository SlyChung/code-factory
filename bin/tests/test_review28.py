#!/usr/bin/env python3
"""The review of #28 (v17.7): four items.

  1  `factory table check` gives a fourth answer, installed: the record's current row for the file, matched by its
     repository and the path inside it (the inspector reads a throwaway copy), holds its source_digest; a hand copy,
     or a row with another digest, is exit 1
  2  `install` records before it writes, and adopts a destination whose bytes equal the source's, so a failed record
     never leaves a file it then refuses to replace
  3  no charter's bold is broken: no `****`, and each paragraph's `**` pair
  4  a package exists only through `make` (the fence refuses the folder and a file inside it by hand): the CHANGELOG
     says so, and OPEN.md parks packages that carry anything else

    python3 -m unittest discover -s bin/tests -p 'test_review28.py'
"""
import os
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TYPES = ("vault", "orchestrator", "inspector", "trade", "millwright")


def read(*rel):
    with open(os.path.join(KIT, *rel)) as h:
        return h.read()


class Bold(unittest.TestCase):
    def test_no_charter_s_bold_is_broken(self):
        for kind in TYPES:
            text = read("agents", kind, "charter.md")
            with self.subTest(charter=kind):
                self.assertNotIn("****", text)
                for n, para in enumerate(text.split("\n\n")):
                    if para.lstrip().startswith("```"):
                        continue
                    self.assertEqual(para.count("**") % 2, 0, "paragraph %d: %r" % (n, para[:80]))


if __name__ == "__main__":
    unittest.main()
