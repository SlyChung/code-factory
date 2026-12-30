"""v2.0.0 (part 6, K2): the whole of putting a factory together, stopped after each step and run again. What it runs in, and the
rest of its tests: test_v2_0_0_put_together.py."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_v2_0_0_put_together as P  # noqa: E402


class TheWholeOfIt(P.Made):
    def test_the_whole_of_it(self):
        with open(self.tabs, "w") as h:
            h.write("5 4 * * * true  # the owner's own\n")
        said = self.ok(self.put())
        self.assertIn("the millwright is at work", said)
        self.assertEqual(json.load(open(self.tmux)), ["toyworks-millwright"], "nobody else")
        with open(self.tabs) as h:
            tab = h.read().splitlines()
        self.assertEqual((tab[0], len(tab)), ("5 4 * * * true  # the owner's own", 2))
        self.assertIn("lookout.py --config %s" % self.toml, tab[1])
        self.assertTrue(os.path.isfile(os.path.join(self.root, "shop", "store", "README.md")), "cloned")
        self.assertTrue(os.path.isdir(os.path.join(self.root, "dock", "pier", ".git")), "a new one")
        # run again: gone on from there, nothing done twice
        self.ok(self.put())
        with open(self.tabs) as h:
            self.assertEqual(h.read().splitlines(), tab)
        import tomllib
        with open(self.toml, "rb") as h:
            self.assertEqual(tomllib.load(h)["project"]["kit_release"], "v2.9.0")
        # the list, stopped after each step and gone on with
        names = []
        for _ in range(12):
            if self.state().get("ended"):
                break
            self.step()
            st = self.state()
            names.append([n for n, s in st["steps"].items()][-1])
            self.assertFalse([s for s in st["steps"].values() if s.get("wrong")], st["steps"])
        self.assertTrue(self.state().get("ended"), self.state())
        self.assertEqual(json.load(open(self.tmux)), ["toyworks-millwright"], "and nobody else at the end")
        r = self.put()
        self.assertEqual(r.returncode, 2)
        self.assertIn("factory up starts it", r.stderr)


if __name__ == "__main__":
    unittest.main()
