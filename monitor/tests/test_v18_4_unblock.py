"""v18.4 (K9): the Board's run requests are led by what unblocks the most, as the console's are: each says what it
holds up (the tasks held on it and the requests waiting after: it), and they come in that order, then by age. A request
that holds up nothing but its own task reads as before (its row has no new key)."""
import unittest

import test_board_source as tb

OLD = "2026-10-27-pipeworks-t1-reindex"
HEAD = "2026-10-28-pipeworks-t5-load-test"
BEHIND = "2026-10-29-pipeworks-t6-restart"


def request(task, after=None):
    return ("---\ntask: %s\nwo: none\nfrom: pipeworks\npurpose: a step of the test\n"
            "cwd: @ROOT@\nuser: amelia\nchanges: nothing\nundo: none\nbatch: fix\n%s---\n\n```sh\necho step\n```\n"
            % (task, "after: %s\n" % after if after else ""))


class Unblock(tb.Board):
    def add(self, name, task, after=None):
        self.write("correspondence/runs/%s.md" % name, request(task, after).replace("@ROOT@", self.root))

    def test_what_holds_most_leads_and_says_so(self):
        self.add(OLD, "p1-t1-builders")
        self.add(HEAD, "p1-t5-builders")
        self.add(BEHIND, "p1-t6-builders", after=HEAD)
        queue = self.board()["queue"]
        ids = [r["id"] for r in queue]
        self.assertLess(ids.index(HEAD), ids.index(OLD))
        self.assertEqual(queue[ids.index(HEAD)]["holds"], {"tasks": 2, "requests": 1})
        self.assertNotIn("holds", queue[ids.index(OLD)])
        self.assertNotIn("holds", queue[ids.index(BEHIND)])


class Badge(tb.Board):
    """v18.4 (K10): the Board's badge says the queue needs the owner at the same crossing the notice command is run at:
    runs.notice_waiting requests waiting, or one waiting past runs.notice_hours. Shown whether the command is set or not."""

    def add(self, n, age_h=0):
        import os
        import time
        name = "2026-10-28-pipeworks-t5-step-%d" % n
        self.write("correspondence/runs/%s.md" % name, request("p1-t5-builders").replace("@ROOT@", self.root))
        t = tb.NOON - age_h * 3600                     # the sample's clock
        os.utime(self.P("correspondence/runs/%s.md" % name), (t, t))

    def test_due_at_five_waiting(self):
        there = len(self.board()["queue"])            # the fixture's own waiting requests count too
        for n in range(1, 5 - there):
            self.add(n)
        got = self.board()["queue_notice"]
        self.assertEqual((got["due"], got["waiting"]), (got["over"] > 0, 4), got)   # below five: only an old one
        self.config.runs["notice_hours"] = 24 * 3650   # none is old by that: below five, no badge
        got = self.board()["queue_notice"]
        self.assertEqual((got["due"], got["waiting"]), (False, 4), got)
        self.add(5)
        got = self.board()["queue_notice"]
        self.assertEqual((got["due"], got["waiting"]), (True, 5))

    def test_due_when_one_waits_past_the_hours(self):
        before = self.board()["queue_notice"]
        self.add(1, age_h=24 * 365)
        got = self.board()["queue_notice"]
        self.assertEqual((got["due"], got["over"] - before["over"], got["hours"]), (True, 1, 4))


class Numbers(tb.Board):
    """v18.4 (K11): the Board's doc carries the run numbers, through the kit's own reader (bin/runstats.numbers)."""

    def test_the_doc_has_them(self):
        self.write("correspondence/runs/%s.md" % OLD, request("p1-t1-builders").replace("@ROOT@", self.root))
        got = self.board()["run_numbers"]
        self.assertEqual(sorted(got), ["goals", "templates", "weeks"])


if __name__ == "__main__":
    unittest.main()
