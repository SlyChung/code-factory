#!/usr/bin/env python3
"""v16.5 (K2): a request's number wherever a request is named. `factory run 57` (or run57), `factory deny run57 "..."`,
`factory runs show 57` (the request, its state, its verdict, its result letter's name), `factory runs list` (one line
a request, `run57  waiting|running|run|denied|refused  <batch>  <id>`, newest first, --state and --batch), an unknown
number refused, the full id still taken; the result letter's subject and first line, and the verdict file, lead with it.

    python3 -m unittest discover -s bin/tests -p 'test_run_numbers_commands.py'
"""
import os
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_fleetruns as T  # noqa: E402

BLOCK = "echo hello from the run\n"


class Commands(T.Console):
    def two(self):
        a, pa = self.file(T.request(cwd=self.P("builders"), user=self.user, block=BLOCK), slug="first-one")
        b, pb = self.file(T.request(cwd=self.P("builders"), user=self.user, block=BLOCK, batch="p1-clock3-close"),
                          slug="second-one")
        t = time.time()
        os.utime(pa, (t - 60, t - 60))
        os.utime(pb, (t - 30, t - 30))
        return a, b

    def letters(self, stem="builders"):
        box = self.P("correspondence/" + stem)
        return {n: open(os.path.join(box, n)).read() for n in os.listdir(box) if n.endswith(".md")}

    def test_run_takes_a_number_and_its_letter_leads_with_it(self):
        a, b = self.two()
        before = set(self.letters())
        code, out = self.factory("run", "1", answers="y\n")
        self.assertEqual(code, 0, out)
        self.assertIn("run1", out)
        new = [v for n, v in self.letters().items() if n not in before]
        self.assertEqual(len(new), 1)
        self.assertIn("**Subject:** run1 run: exit 0", new[0])
        self.assertTrue(new[0].split("\n\n", 1)[1].startswith("**Request:** run1 "), new[0])
        with open(self.P("correspondence/runs/handled/%s.verdict.md" % a)) as h:
            self.assertIn("**Number:** run1", h.read())

    def test_deny_takes_r_n_and_the_letter_says_it(self):
        a, b = self.two()
        code, out = self.factory("deny", "run2", "not on this machine")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isfile(self.P("correspondence/runs/handled/%s.md" % b)))
        self.assertTrue(any("**Subject:** run2 denied: not on this machine" in v for v in self.letters().values()))

    def test_an_unknown_number_is_refused_and_the_full_id_still_works(self):
        a, b = self.two()
        code, out = self.factory("deny", "57", "x")
        self.assertEqual(code, 2, out)
        self.assertIn("no request run57", out)
        code, out = self.factory("deny", a, "by its id")
        self.assertEqual(code, 0, out)

    def test_a_number_already_decided_is_said_so(self):
        a, b = self.two()
        self.factory("deny", "1", "no")
        code, out = self.factory("run", "run1", answers="y\n")
        self.assertEqual(code, 2, out)
        self.assertIn("run1 is denied", out)

    def test_runs_show(self):
        a, b = self.two()
        self.factory("deny", "1", "not now")
        code, out = self.factory("runs", "show", "1")
        self.assertEqual(code, 0, out)
        for needle in ("run1", a, "state: denied", "verdict: denied: not now", "letter: 2026-"):
            self.assertIn(needle, out)
        self.assertIn("task: p1-t2-builders", out, "the request itself")
        code, out = self.factory("runs", "show", "run2")
        self.assertIn("state: waiting", out)
        self.assertEqual(self.factory("runs", "show", "9")[0], 2)

    def test_runs_list_with_its_filters(self):
        a, b = self.two()
        self.factory("deny", "1", "not now")
        code, out = self.factory("runs", "list")
        self.assertEqual(code, 0, out)
        rows = [l.split() for l in out.splitlines() if l.strip()]
        self.assertEqual(rows, [["run2", "waiting", "p1-clock3-close", b], ["run1", "denied", "fix", a]], "newest first")
        code, out = self.factory("runs", "list", "--state", "denied")
        self.assertEqual([l.split()[0] for l in out.splitlines() if l.strip()], ["run1"])
        code, out = self.factory("runs", "list", "--batch", "p1-clock3-close")
        self.assertEqual([l.split()[0] for l in out.splitlines() if l.strip()], ["run2"])
        self.assertEqual(self.factory("runs", "list", "--state", "sideways")[0], 2)


if __name__ == "__main__":
    unittest.main()
