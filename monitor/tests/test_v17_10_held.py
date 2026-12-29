"""v17.10 (K6): the monitor's list of run requests marks a held request and what it is after, and counts held requests
apart from waiting ones. A request without `after:` reads exactly as before (its row has no new keys)."""
import json
import os
import unittest

import test_board_source as tb

FIRST = "2026-10-28-parcels-t5-load-test"
DONE = "2026-10-27-pipeworks-t2-reindex"
SECOND = "2026-10-29-pipeworks-t5-restart"


def request(after):
    return ("---\ntask: p1-t5-builders\nwo: none\nfrom: pipeworks\npurpose: restart the store after the load test\n"
            "cwd: @ROOT@\nuser: amelia\nchanges: restarts the store\nundo: none\nbatch: p1-clock2-close\n"
            "after: %s\n---\n\n```sh\necho restart\n```\n" % after)


class Held(tb.Board):
    def add(self, after, name=SECOND):
        self.write("correspondence/runs/%s.md" % name, request(after).replace("@ROOT@", self.root))

    def number(self):
        import runnumbers
        path = runnumbers.path(self.config)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as h:
            for n, rid in ((12, DONE), (57, FIRST), (58, SECOND)):
                h.write(json.dumps({"n": n, "id": rid, "seen": "x", "batch": "fix"}) + "\n")

    def row(self, doc, rid):
        return next(r for r in doc["queue"] if r["id"] == rid)

    def test_a_held_request_says_what_it_is_after_and_why(self):
        self.number()
        self.add("run57")
        row = self.row(self.board(), SECOND)
        self.assertEqual(row["after"], ["p1-t5-run57"])
        self.assertEqual(row["held"], [{"after": "p1-t5-run57", "why": "which is waiting"}])

    def test_by_name_without_numbers(self):
        self.add(FIRST)
        row = self.row(self.board(), SECOND)
        self.assertEqual(row["after"], [FIRST])
        self.assertEqual(row["held"], [{"after": FIRST, "why": "which is waiting"}])

    def test_after_one_that_ran_with_exit_0_is_free(self):
        self.number()
        # the verdict as the console writes it (bin/fleetruns.py), which state_of reads
        self.write("correspondence/runs/handled/%s.verdict.md" % DONE,
                   "**Verdict:** ran, exit 0\n**When:** 2026-10-27T15:02:00-04:00\n**By:** amelia\n")
        self.add("run12")
        row = self.row(self.board(), SECOND)
        self.assertEqual((row["after"], row["held"]), (["p1-t2-run12"], []))

    def test_held_counted_apart_from_waiting(self):
        self.number()
        self.add("run57")
        doc = self.board()
        self.assertEqual(doc["queue_counts"], {"waiting": 1, "held": 1})

    def test_nothing_held(self):
        self.assertEqual(self.board()["queue_counts"], {"waiting": 1, "held": 0})

    def test_a_request_without_after_has_no_new_keys(self):
        self.number()
        self.add("run57")
        row = self.row(self.board(), FIRST)
        self.assertNotIn("after", row)
        self.assertNotIn("held", row)


class HandledVerdict(tb.Board):
    """Found on the way (v17.10): the console writes a verdict file as `**Verdict:** ran, exit 0` (bin/fleetruns.py);
    the board read its first line whole, so every real handled request showed the label. The sample's bare line still
    reads as before."""

    def test_the_console_s_verdict_file_reads_as_its_verdict(self):
        self.write("correspondence/runs/handled/%s.verdict.md" % DONE,
                   "**Verdict:** ran, exit 0\n**When:** 2026-10-27T15:02:00-04:00\n**By:** amelia\n")
        self.assertEqual(self.board()["handled"][0]["verdict"], "ran, exit 0")

    def test_the_sample_s_bare_line_as_before(self):
        self.assertEqual(self.board()["handled"][0]["verdict"], "ran, exit 0")


if __name__ == "__main__":
    unittest.main()
