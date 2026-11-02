#!/usr/bin/env python3
"""Tests for short ids (v13, K3): `factory run` and `factory deny` take any part of an id that names one request in
the queue; `factory runs --list` prints row numbers, which are never ids. The throwaway factory is test_fleetruns.py's.

    python3 -m unittest discover -s bin/tests -p 'test_fleetruns_short.py'
"""
import glob
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_fleetruns import Console, request  # noqa: E402  (Console has no tests of its own)


class ShortIds(Console):
    def two(self):
        mine, _ = self.file(request(cwd=self.P("builders"), user=self.user), slug="list-the-folder")
        other, _ = self.file(request(cwd=self.P("builders"), user=self.user, purpose="install a tool"), slug="install-it")
        return mine, other

    def logs(self, rid):
        return glob.glob(self.P("data/primary/fleet-ops/runs/%s.*.log" % rid))

    def test_a_part_that_names_one_request_runs_it_and_shows_the_full_id(self):
        mine, other = self.two()
        code, out = self.factory("run", "the-folder", answers="y\n")
        self.assertEqual(code, 0, out)
        self.assertIn("run request %s, fingerprint" % mine, out, "the full id is shown before it asks")
        self.assertEqual(len(self.logs(mine)), 1)
        self.assertEqual(self.logs(other), [])

    def test_a_part_that_names_several_is_refused_with_the_matches(self):
        mine, other = self.two()
        code, out = self.factory("run", "clock-t2", answers="y\n")
        self.assertEqual(code, 2, out)
        self.assertIn(mine, out)
        self.assertIn(other, out)
        self.assertEqual(self.logs(mine) + self.logs(other), [])

    def test_a_part_that_names_none_is_refused(self):
        self.two()
        code, out = self.factory("run", "nowhere", answers="y\n")
        self.assertEqual(code, 2, out)
        self.assertIn("no run request", out)

    def test_a_number_is_never_an_id(self):
        # rows renumber as requests arrive, and a number would match dates and work orders
        self.two()
        for part in ("1", "29", "2026"):
            with self.subTest(part=part):
                code, out = self.factory("run", part, answers="y\n")
                self.assertEqual(code, 2, out)
                self.assertIn("a number is not an id", out)

    def test_deny_takes_a_part_too(self):
        mine, other = self.two()
        code, out = self.factory("deny", "install", "not on this machine")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isfile(self.P("correspondence/runs/handled/%s.md" % other)))
        self.assertTrue(os.path.isfile(self.P("correspondence/runs/%s.md" % mine)))

    def test_runs_list_prints_row_numbers_and_the_plain_list_does_not(self):
        mine, other = self.two()
        code, out = self.factory("runs", "--list")
        self.assertEqual(code, 0, out)
        rows = [line.split() for line in out.splitlines() if line.strip()]
        self.assertEqual([(r[0], r[1]) for r in rows], [("1", other), ("2", mine)])
        code, out = self.factory("runs")
        self.assertTrue(all(line.startswith("2026-") for line in out.splitlines() if line.strip()), out)


if __name__ == "__main__":
    unittest.main()
