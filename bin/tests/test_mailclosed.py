#!/usr/bin/env python3
"""v17.1 (K4): bin/mailclosed.py, the one test of "a letter about a closed task" and "a notice", shared by the drain
hook, the monitor and `factory mail sweep`. On the toy vault: clock-t1 and clock-t2 done (orders job-1; job-7, job-8),
clock-t5 held (job-9), clock-t3 open, clock-g1 accomplished, clock-g2 working.

    python3 -m unittest discover -s bin/tests -p 'test_mailclosed.py'
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_fleetcheck as T  # noqa: E402

import mailclosed as M  # noqa: E402

DAY = 86400.0


def letter(task=None, subject="a subject", ask="a reply", extra=""):
    lines = ["**From:** orchestrator", "**To:** builders", "**Date:** 2026-11-10 09:00", "**Subject:** %s" % subject,
             "**Asking for:** %s" % ask]
    if task:
        lines.append("**Task:** %s" % task)
    return "\n".join(lines) + "\n" + extra + "\nThe body, never read.\n"


class Closed(T.Vault):
    def setUp(self):
        super().setUp()
        self.board = M.board(self.vault)
        self.box = os.path.join(self.root, "mail", "builders")
        os.makedirs(self.box, exist_ok=True)

    def put(self, name, text, age_days=0.0):
        path = os.path.join(self.box, name)
        with open(path, "w") as h:
            h.write(text)
        t = 1_800_000_000 - age_days * DAY
        os.utime(path, (t, t))
        return path

    def closed(self, name, text, prefix="job"):
        return M.closed(name, M.head(self.put(name, text)), self.board, prefix)

    def test_the_board_s_states_and_orders(self):
        self.assertEqual(self.board["states"]["clock-t2"], "done")
        self.assertEqual(self.board["states"]["clock-g1"], "accomplished")
        self.assertEqual(self.board["orders"]["job"], {1: "clock-t1", 7: "clock-t2", 8: "clock-t2", 9: "clock-t5"})

    def test_the_task_header(self):
        self.assertEqual(self.closed("2026-11-10-orchestrator-tests-stage.md", letter("clock-t2")), "clock-t2 done")
        self.assertIsNone(self.closed("2026-11-10-orchestrator-tests-stage-2.md", letter("clock-t3")), "clock-t3 is open")
        self.assertEqual(self.closed("2026-11-10-orchestrator-a-note.md", letter("`clock-g1`, the phase")),
                         "clock-g1 accomplished")

    def test_a_task_id_or_work_order_in_the_name(self):
        self.assertEqual(self.closed("2026-11-10-orchestrator-clock-t1-wo-%d-code-stage.md" % 1, letter()), "clock-t1 done")
        self.assertEqual(self.closed("2026-11-10-orchestrator-wo-%d-code-stage.md" % 8, letter()), "job-8 (clock-t2) done")
        self.assertIsNone(self.closed("2026-11-10-orchestrator-wo-%d-code-stage.md" % 9, letter()), "job-9's task is held")

    def test_a_task_id_or_work_order_in_the_subject(self):
        self.assertEqual(self.closed("2026-11-10-orchestrator-held.md", letter(subject="JOB-7 held on the ledger")),
                         "job-7 (clock-t2) done")
        self.assertEqual(self.closed("2026-11-10-orchestrator-released.md", letter(subject="clock-t1: released")),
                         "clock-t1 done")
        self.assertIsNone(self.closed("2026-11-10-orchestrator-reworded.md", letter(subject="job-9 reworded")))

    def test_every_task_it_names_must_be_closed(self):
        self.assertIsNone(self.closed("2026-11-10-orchestrator-clock-t2-both.md", letter(subject="and clock-t3")))

    def test_what_the_board_does_not_know_is_not_closed(self):
        self.assertIsNone(self.closed("2026-11-10-orchestrator-clock-t99-gone.md", letter()), "no such task")
        self.assertIsNone(self.closed("2026-11-10-orchestrator-wo-%d-gone.md" % 55, letter()), "no task lists job-55")
        self.assertIsNone(self.closed("2026-11-10-orchestrator-hello.md", letter()), "names nothing")
        self.assertIsNone(self.closed("notes.md", "not a letter\n"))

    def test_the_header_is_read_and_nothing_after_it(self):
        path = self.put("2026-11-10-orchestrator-x.md", letter(subject="x", extra="") + "**Task:** clock-t2\n")
        self.assertNotIn("task", M.head(path), "a header line after the blank line is the body's")

    def test_a_notice(self):
        for ask in ("awareness, no action", "**awareness**, no action", "nothing now", "`None`", "Nothing: FYI"):
            with self.subTest(ask=ask):
                self.assertTrue(M.is_notice(ask))
        for ask in ("a reply", "a decision", "a fix in your repo", "", None):
            with self.subTest(ask=ask):
                self.assertFalse(M.is_notice(ask))

    def test_v17_3_every_opening_with_and_without_markup(self):
        # v17.3 (K2): an ask is a notice when, case and markup ignored, it begins with one of the openings
        for ask in ("nothing", "None.", "awareness", "No action", "for the record", "For your information",
                    "FYI", "**fyi**", "`for the record`", "_No action_", "AWARENESS, no action", "nothing now, thanks"):
            with self.subTest(ask=ask):
                self.assertTrue(M.is_notice(ask))

    def test_v17_3_an_ask_that_continues_is_not_a_notice(self):
        # the first clause decides: one that goes on to ask for something is not a notice
        for ask in ("awareness; the owner's decision on the ledger's zone", "FYI: a decision on the retry count",
                    "for the record, and a reply by Friday", "no actionable fix yet", "nothingness", "a reply, fyi"):
            with self.subTest(ask=ask):
                self.assertFalse(M.is_notice(ask))

    def test_finished_a_closed_task_s_letter_at_any_age_a_notice_once_old(self):
        now = 1_800_000_000
        cases = [("2026-11-10-orchestrator-clock-t2-done.md", letter(), 0.0, ("closed task", "clock-t2 done")),
                 ("2026-11-10-orchestrator-a-notice.md", letter(ask="awareness, no action"), 1.5, ("notice", "awareness, no action")),
                 ("2026-11-10-orchestrator-new-notice.md", letter(ask="awareness, no action"), 0.5, None),
                 ("2026-11-10-orchestrator-clock-t3-open.md", letter(), 9.0, None)]
        for name, text, age, want in cases:
            with self.subTest(name=name):
                path = self.put(name, text, age)
                self.assertEqual(M.finished(path, self.board, "job", notice_seconds=DAY, now=now), want)

    def test_a_vault_that_cannot_be_read_closes_nothing(self):
        empty = M.board(os.path.join(self.tmp, "nowhere"))
        self.assertEqual(empty, {"states": {}, "orders": {}})
        self.assertIsNone(M.closed("2026-11-10-orchestrator-clock-t2-x.md", {}, empty, "job"))


if __name__ == "__main__":
    unittest.main()
