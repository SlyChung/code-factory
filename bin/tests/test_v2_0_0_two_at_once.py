#!/usr/bin/env python3
"""v2.0.0 (part 3, K4): two orders at once in a space, from the pick to the merge, and two reports of one space ruled on at once.

    python3 -m unittest discover -s bin/tests -p 'test_v2_0_0_two_at_once.py'
"""
import contextlib
import io
import json
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_v2_0_0_copies import CLOCK, NOW, TEST, Space, git  # noqa: E402

HOUR = 3600


class TwoAtOnce(Space):
    def reported(self, oid, files, now=NOW):
        self.write(self.at(oid), files)
        sha = self.commit(self.at(oid))
        self.do("done", oid, "--commit", sha, now=now)
        return sha

    def figures(self):
        with open(os.path.join(self.merging.folder(self.config()), "figures.jsonl")) as h:
            return [json.loads(line) for line in h]

    def test_two_reports_of_one_space_are_ruled_on_at_once(self):
        import places
        a, b = self.picked("one-thing"), self.picked("another-thing")
        self.reported(a, {"notes.txt": "two\n"})
        self.reported(b, {"more.txt": "x\n"}, now=NOW + 1)
        rec = self.board.load(self.vault)
        with mock.patch.object(places, "rulings_limit", return_value=5):
            first, queued, rest = places.to_rule_now(self.config(), rec, now=NOW + 2)
        self.assertEqual(([o["id"] for o in first], queued, rest), ([a, b], 0, []))
        self.assertEqual(places.at_once(rec, first), 2)
        with mock.patch.object(places, "rulings_limit", return_value=1):
            self.assertEqual(places.to_rule_now(self.config(), rec, now=NOW + 2)[1], 1, "the second is queued, not hidden")

    def test_the_inspector_s_run_is_in_a_throwaway_copy_at_the_commit_reported(self):
        oid = self.picked()
        self.reported(oid, {"src/clock/__init__.py": CLOCK % 2, "tests/test_clock.py": TEST % 2})
        self.write(self.at(oid), {"src/clock/__init__.py": CLOCK % 7})             # since, by its room
        out = io.StringIO()
        with mock.patch.dict(os.environ, FACTORY_TOML=self.toml), mock.patch.object(self.board, "caller", return_value=(self.config().inspector, None)), \
                mock.patch("sys.stdout", out), contextlib.suppress(SystemExit):
            tests, seen = self.copies.tests, []

            def ran(config, c, folder, *a, **kw):
                seen.append((c["slot"], folder, git(folder, "rev-parse", "HEAD")))
                return tests(config, c, folder, *a[:2], open(os.devnull, "w"), **kw)
            with mock.patch.object(self.copies, "tests", ran):
                self.copies.body(["test", oid], None)
        self.assertIn("exit 0; it counts", out.getvalue())
        slot, folder, at = seen[0]
        self.assertEqual((slot, at, os.path.exists(folder)), (self.o(oid)["copy"]["slot"], self.o(oid)["report"]["commit"], False))
        self.assertNotEqual(folder, self.at(oid))
        self.assertEqual(len(git(self.repo, "worktree", "list").splitlines()), 2)

    def test_what_efficiency_shows_is_written_down(self):
        a, b = self.picked("one-thing"), self.picked("another-thing")
        quiet = lambda *x: None  # noqa: E731
        self.merging.merging_pass(self.config(), NOW + 1, start=quiet)
        self.merging.merging_pass(self.config(), NOW + 2, start=quiet)
        self.confirmed(a, {"notes.txt": "two\n"}, now=NOW + 10)
        self.confirmed(b, {"notes.txt": "three\n"}, now=NOW + 20)
        self.merging.merging_pass(self.config(), NOW + 21, start=quiet)
        self.merge(NOW + 70)
        self.merging.merging_pass(self.config(), NOW + 71, start=quiet)
        self.assertEqual(self.figures(), [
            {"t": NOW + 1, "what": "full", "space": "store", "on": True},
            {"t": NOW + 70, "what": "merged", "space": "store", "order": a, "took": 60, "back": 0},
            {"t": NOW + 70, "what": "back", "space": "store", "order": b, "kind": "conflict", "stuck": False},
            {"t": NOW + 71, "what": "full", "space": "store", "on": False}])

    def test_full_is_as_the_orders_there_say_and_not_the_setting_since(self):
        self.picked("one-thing"), self.picked("another-thing")
        for n in (2, 3, 1):
            self.space("store", "builders", **dict(self.more, orders_at_once=n))
            self.merging.merging_pass(self.config(), NOW + n, start=lambda *x: None)
        self.assertEqual([f["on"] for f in self.figures()], [True], "two were its most when they were picked, and it takes no third")

    def test_a_space_named_full_keeps_its_own_state(self):
        self.picked("one-thing"), self.picked("another-thing")
        self.space("full", "builders", **self.more)
        self.merging.write_state(self.config(), "full", {"before": "x", "order": "y"})
        self.merging.merging_pass(self.config(), NOW + 1, start=lambda *x: None)
        self.assertEqual(self.merging.read_state(self.config(), "full")["order"], "y")
        self.assertEqual([(f["space"], f["on"]) for f in self.figures()], [("store", True)])

    def test_what_the_scan_stops_counts_and_a_halt_does_not(self):
        import halt
        a, b = self.picked("one-thing"), self.picked("another-thing")
        self.confirmed(a, {"notes.txt": "two\n"}, now=NOW + 10)
        self.confirmed(b, {"conf.py": "TOKEN = 'ghp_%s'\n" % ("a1B2" * 9)}, now=NOW + 20)
        with mock.patch.object(halt, "elapsed", lambda config, a, b: 7):
            self.merge(NOW + 70)
        self.assertEqual([(f["order"], f.get("took"), f.get("kind"), f.get("stuck")) for f in self.figures() if "order" in f],
                         [(a, 7, None, None), (b, None, "scan", True)])


if __name__ == "__main__":
    unittest.main()
