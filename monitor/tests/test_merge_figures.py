"""v2.0.0 (part 3, K4): Efficiency's merges by space, from the record bin/merging.py keeps."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "collector"))
import merge_figures as M  # noqa: E402

T, H = 1_800_000_000.0, 3600.0
LINES = [{"t": T, "what": "full", "space": "store", "on": True}, {"t": T + H, "what": "merged", "space": "store", "took": 600, "back": 0},
         {"t": T + 2 * H, "what": "back", "space": "store", "kind": "conflict", "stuck": False},
         {"t": T + 2 * H, "what": "back", "space": "store", "kind": "submodule"},
         {"t": T + 2 * H, "what": "back", "space": "store", "kind": "suite", "stuck": True},
         {"t": T + 3 * H, "what": "full", "space": "store", "on": False}, {"t": T + 3 * H, "what": "merged", "space": "store", "took": 1800, "back": 2},
         {"t": T + 4 * H, "what": "merged", "space": "parts"}, {"t": T + 5 * H, "what": "full", "space": "parts", "on": True}]


class ByTheSpace(unittest.TestCase):
    def rows(self, *a, **kw):
        return {r["space"]: r for r in M.figures(LINES, *a, **kw)["spaces"]}

    def test_each_space(self):
        got = self.rows(T + 10 * H)
        self.assertEqual(got["store"], {"space": "store", "merged": 2, "conflicts": 1, "red": 1, "other": 1, "stuck": 1, "took": 20.0, "full": 3.0, "share": 0.3})
        self.assertEqual(got["parts"], {"space": "parts", "merged": 1, "conflicts": 0, "red": 0, "other": 0, "stuck": 0, "took": None, "full": 5.0, "share": 0.5},
                         "one that is full still")

    def test_a_window_that_begins_while_it_is_full(self):
        got = self.rows(T + 10 * H, frm=T + 2 * H, to=T + 4 * H)
        self.assertEqual((got["store"]["full"], got["store"]["share"], got["store"]["merged"]), (1.0, 0.5, 1))
        self.assertEqual((got["parts"]["merged"], got["parts"]["full"]), (0, 0))

    def test_none(self):
        self.assertEqual(M.figures([], T), {"since": None, "spaces": []})


if __name__ == "__main__":
    unittest.main()
