#!/usr/bin/env python3
"""v18.4 (K11, with the addendum's A4): the numbers that say whether it worked. Per week and per goal: requests filed;
how many ran clean, failed, were denied, were refused at filing; the hours waited; the owner's sittings and requests
per sitting; runs by standing approval and by rerun window. Per template (A4): its runs, its suspensions, and the
requests refused by A3, by which boundary. Counts and times only: no request's name, task or purpose.

    python3 -m unittest discover -s bin/tests -p 'test_v18_4_numbers.py'
"""
import calendar
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetruns as T  # noqa: E402

SECRET = "rotate-the-secret-store"


def at(day, hh, mm=0):
    return calendar.timegm((2026, 11, day, hh, mm, 0))


def iso(t):
    import time
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


class Numbers(T.Console):
    def setUp(self):
        super().setUp()
        sys.path[:0] = [p for p in (T.BIN, os.path.join(T.KIT, "hooks")) if p not in sys.path]
        self.handled = self.P("correspondence/runs/handled")
        os.makedirs(self.handled, exist_ok=True)
        self.n = 0
        self.numbers = []

    def config(self):
        import factory_config
        return factory_config.load(self.toml)

    def handle(self, filed, decided, verdict, by="owner", batch="p1-clock3-open", task="p1-t2-builders"):
        """One request, numbered when first seen at filed, its verdict written at decided."""
        self.n += 1
        rid = "2026-11-%02d-builders-%s-%s-%s-%d" % (9, task, T.WO, SECRET, self.n)
        with open(os.path.join(self.handled, rid + ".md"), "w") as h:
            h.write(T.request(cwd=self.P("builders"), user=self.user, batch=batch, task=task, purpose=SECRET))
        with open(os.path.join(self.handled, rid + ".verdict.md"), "w") as h:
            h.write("**Verdict:** %s\n**When:** %s\n**By:** %s\n**Fingerprint:** -\n" % (verdict, iso(decided), by))
        self.numbers.append({"n": self.n, "id": rid, "seen": iso(filed), "batch": batch})
        return rid

    def write_numbers(self):
        import runnumbers
        path = runnumbers.path(self.config())
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            for e in self.numbers:
                h.write(json.dumps(e) + "\n")

    def week(self):
        """Monday 2026-11-09: two sittings of the owner's (09:00 and 15:00), one standing run, one rerun run."""
        self.handle(at(9, 8), at(9, 9, 0), "ran, exit 0")
        self.handle(at(9, 8), at(9, 9, 5), "ran, exit 1")
        self.handle(at(9, 7), at(9, 9, 10), "denied: not this one")
        self.handle(at(9, 13), at(9, 15, 0), "ran, exit 0", batch="fix")
        self.handle(at(9, 14), at(9, 14, 30), "ran, exit 0", by="standing approval look")
        self.handle(at(9, 14), at(9, 14, 40), "ran, exit 0", by="rerun window W-1")
        self.write_numbers()
        refused = self.config().at_root(os.path.join(self.config().layout["tools_dir"], "watch", "runs-refused.jsonl"))
        os.makedirs(os.path.dirname(refused), exist_ok=True)
        with open(refused, "w") as h:
            for boundary, template in (("roots", "peek"), ("list", "look"), ("preflight", None)):
                h.write(json.dumps({"t": at(9, 10), "from": "builders", "template": template, "boundary": boundary}) + "\n")
        ran = self.config().at_root(os.path.join(self.config().layout["tools_dir"], "watch", "standing-runs.jsonl"))
        with open(ran, "w") as h:
            h.write(json.dumps({"t": at(9, 14, 30), "template": "look", "id": "x", "code": 0}) + "\n")
            h.write(json.dumps({"t": at(9, 16), "template": "look", "id": "y", "code": 2, "suspended": True}) + "\n")

    def test_each_figure_from_a_sample_week(self):
        import runstats
        self.week()
        got = runstats.numbers(self.config())
        w = got["weeks"]["2026-W46"]
        self.assertEqual((w["filed"], w["clean"], w["failed"], w["denied"], w["refused"]), (6, 4, 1, 1, 3))
        self.assertEqual((w["standing"], w["rerun"]), (1, 1))
        # every request, from first seen to its verdict
        self.assertEqual(w["hours_waited"], round((1 + 65 / 60 + 130 / 60 + 2 + 0.5 + 40 / 60), 1))
        self.assertEqual((w["sittings"], w["per_sitting"]), (2, 2.0))
        g = got["goals"]
        self.assertEqual(g["p1-clock3"]["filed"], 5)
        self.assertEqual(g["fix"]["filed"], 1)

    def test_per_template(self):
        import runstats
        self.week()
        t = runstats.numbers(self.config())["templates"]
        self.assertEqual((t["look"]["runs"], t["look"]["suspensions"]), (2, 1))
        self.assertEqual(t["look"]["refused"], {"list": 1})
        self.assertEqual(t["peek"]["refused"], {"roots": 1})

    def test_counts_and_times_only(self):
        import runstats
        self.week()
        text = json.dumps(runstats.numbers(self.config()))
        self.assertNotIn(SECRET, text)
        self.assertNotIn("builders", text)
        self.assertNotIn("p1-t2-builders", text)

    def test_the_fence_notes_a_refusal_at_filing_with_its_boundary(self):
        import fleetruns
        fleetruns.note_refused(self.config(), "builders", "look", "b1: d.txt is not one of its values (a.txt)", 100.0)
        refused = self.config().at_root(os.path.join(self.config().layout["tools_dir"], "watch", "runs-refused.jsonl"))
        with open(refused) as h:
            got = [json.loads(l) for l in h]
        self.assertEqual(got, [{"t": 100.0, "from": "builders", "template": "look", "boundary": "list"}])


if __name__ == "__main__":
    unittest.main()
