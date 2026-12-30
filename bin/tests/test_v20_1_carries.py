#!/usr/bin/env python3
"""v20.1 (K5): the plan's "carries" line prints the carrying manifest's whole list, and the vault's one letter names
every release the install brought, so a walk without the `v19.7` tag (the owner's checkout before tagging) still says
v19.7 was carried, and the record of the install is true.

    python3 -m unittest discover -s bin/tests -p 'test_v20_1_carries.py'
"""
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v20_install import NoV19_7Tag, walked  # noqa: E402

WHOLE = "upgrades/v2.20.0.toml carries v2.19.1, v2.19.2, v2.19.3, v2.19.4, v2.19.7: their changes are read from it, as one list"


class WithoutTheTag(NoV19_7Tag):

    def test_the_carries_line_and_the_letter_name_v19_7(self):
        code, out = self.kit_cmd("v2.20.0", "--yes")
        self.assertEqual(code, 0, out[-3000:])
        self.assertNotIn("v2.19.7", walked(out))              # no tag names it: the walk leaves it out
        self.assertIn(WHOLE, out)
        letter_line = [l for l in out.splitlines() if "one letter for the walk" in l]
        self.assertEqual(len(letter_line), 1, out[-3000:])
        self.assertIn("v2.19.7", letter_line[0])
        box = self.P("correspondence/keeper")
        letters = sorted(n for n in os.listdir(box) if "-factory-upgrade-" in n)
        self.assertEqual(len(letters), 1, letters)
        with open(os.path.join(box, letters[0])) as h:
            body = h.read()
        for r in self.walk + ["v2.19.7"]:
            self.assertRegex(body, r"factory: %s \|" % re.escape(r), r)
        self.assertIn("v2.19.7 (carried by v2.20.0)", body)


if __name__ == "__main__":
    unittest.main()
