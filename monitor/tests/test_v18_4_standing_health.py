"""v18.4 (K1, A2): standing approvals on Health and the Board. Health has a line for a suspended template and for one
run past runs.standing_watch times today; the Board lists each template, how often it ran today and in all, its last
result, suspended or not. Read through the kit's own reader (bin/standing.py) from <queue>/standing/ and
<tools_dir>/watch/standing-runs.jsonl. Names and counts only.
"""
import copy
import json
import os
import unittest

import _collector_support  # noqa: F401  (puts collector/ on the path)

import factory_site
from test_health_source import Base, NOON


class StandingHealth(Base):
    def setUp(self):
        super().setUp()
        self.dir = os.path.join(self.tmp, "correspondence", "runs", "standing")
        self.ran = os.path.join(self.tmp, "_tools", "watch", "standing-runs.jsonl")
        os.makedirs(self.dir)
        os.makedirs(os.path.dirname(self.ran))
        before = factory_site.SITE
        self.addCleanup(factory_site.use, before)
        site = copy.copy(before)
        site.standing = {"dir": self.dir, "ran": self.ran, "watch": 3}
        factory_site.use(site)

    def template(self, name, suspended=None):
        with open(os.path.join(self.dir, name + ".json"), "w") as h:
            json.dump({"name": name, "block": "ls {{b1}}", "cwd": "/x", "user": "u", "blanks": {}, "agents": ["builders"],
                       "cap": 10, "suspended": suspended}, h)

    def runs(self, name, n, code=0):
        with open(self.ran, "a") as h:
            for i in range(n):
                h.write(json.dumps({"t": NOON - 60 * i, "template": name, "id": "r%d" % i, "code": code}) + "\n")

    def lines(self):
        src = self.source()
        src.compute()
        return src.document()[1]["standing"]

    def test_a_suspended_template_and_one_past_the_watch(self):
        self.template("look", suspended={"t": NOON, "why": "r1 exited 2"})
        self.template("tag")
        self.runs("tag", 4)
        got = self.lines()
        self.assertTrue(any("look" in l and "suspended" in l and "r1 exited 2" in l for l in got), got)
        self.assertTrue(any("tag" in l and "4 runs today" in l for l in got), got)

    def test_nothing_to_say(self):
        self.template("tag")
        self.runs("tag", 2)
        self.assertEqual(self.lines(), [])


class StandingBoard(unittest.TestCase):
    """The Board's list comes from the kit's own reader too (bin/standing.listing_at)."""

    def test_the_listing(self):
        import tempfile
        import sys
        sys.path.insert(0, os.path.join(factory_site.KIT, "bin"))
        import standing
        d = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, d, True)
        os.makedirs(os.path.join(d, "s"))
        with open(os.path.join(d, "s", "look.json"), "w") as h:
            json.dump({"name": "look", "block": "ls {{b1}}", "cap": 10, "suspended": None}, h)
        with open(os.path.join(d, "ran.jsonl"), "w") as h:
            h.write(json.dumps({"t": NOON, "template": "look", "id": "r1", "code": 0}) + "\n")
        got = standing.listing_at(os.path.join(d, "s"), os.path.join(d, "ran.jsonl"), NOON)
        self.assertEqual([(r["name"], r["today"], r["total"], r["last"], r["suspended"], r["cap"]) for r in got],
                         [("look", 1, 1, "exit 0", None, 10)])


if __name__ == "__main__":
    unittest.main()
