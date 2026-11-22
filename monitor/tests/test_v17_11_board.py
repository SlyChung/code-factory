"""v17.11 (K7): the Board's run requests in one line each. The collector gives each waiting request its batch and the
time it was filed (`t`, its file's), and each handled one the time of its verdict (`t`), so the panel can say how old
the oldest is, group a batch, and keep only the last day's failures on top."""
import os
import unittest

import test_board_source as tb

FIRST = "2026-10-28-parcels-clock-t5-load-test"
DONE = "2026-10-27-pipeworks-clock-t2-reindex"


class Times(tb.Board):
    def test_a_waiting_request_carries_its_batch_and_its_filed_time(self):
        path = self.P("correspondence", "runs", FIRST + ".md")
        os.utime(path, (tb.NOON - 3 * 3600, tb.NOON - 3 * 3600))
        row = self.board()["queue"][0]
        self.assertEqual((row["batch"], row["t"]), ("clock-g2-close", tb.NOON - 3 * 3600))

    def test_a_handled_request_carries_its_verdict_s_time(self):
        path = self.P("correspondence", "runs", "handled", DONE + ".verdict.md")
        os.utime(path, (tb.NOON - 5 * 3600, tb.NOON - 5 * 3600))
        self.assertEqual(self.board()["handled"][0]["t"], tb.NOON - 5 * 3600)


if __name__ == "__main__":
    unittest.main()
