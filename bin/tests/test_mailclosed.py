#!/usr/bin/env python3
"""v17.1 (K4): bin/mailclosed.py, the one test of "a letter about a closed task" and "a notice", shared by the drain
hook, the monitor and `factory mail sweep`. On the toy vault: p1-t1-builders and p1-t2-builders done (orders job-1; job-7, job-8),
p1-t5-builders held (job-9), p1-t3-builders open, p1-clock1 accomplished, p1-clock2 working.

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

    def closed(self, name, text):
        return M.closed(name, M.head(self.put(name, text)), self.board)

    def test_the_board_s_states_and_orders(self):
        self.assertEqual(self.board["states"]["p1-t2-builders"], "done")
        self.assertEqual(self.board["states"]["p1-clock1"], "accomplished")
        self.assertEqual({n: t for n, (_, t) in self.board["orders"].items()}, {1: "p1-t1-builders", 7: "p1-t2-builders", 8: "p1-t2-builders", 9: "p1-t5-builders"})

    def test_the_task_header(self):
        self.assertEqual(self.closed("2026-11-10-orchestrator-tests-stage.md", letter("p1-t2-builders")), "p1-t2-builders done")
        self.assertIsNone(self.closed("2026-11-10-orchestrator-tests-stage-2.md", letter("p1-t3-builders")), "p1-t3-builders is open")
        self.assertEqual(self.closed("2026-11-10-orchestrator-a-note.md", letter("`p1-clock1`, the phase")),
                         "p1-clock1 accomplished")

    def test_a_requirement_of_the_spec_s_keeps_a_letter_while_a_task_that_lists_it_is_open(self):
        """v2.0.0 (K4), the fifty-third review of part 1: it closes none by itself."""
        said = letter("p1-t2-builders", "clock-store-commits-r2 fails since the merge")
        for lists, why in ((["p1-t3-builders"], None), (["p1-t2-builders", "p1-t3-builders"], None), ([], None), (["p1-t2-builders"], "p1-t2-builders done")):
            self.board["requirements"] = {"clock-store-commits-r2": lists}
            self.assertEqual(self.closed("2026-11-10-orchestrator-a-fault.md", said), why, lists)
        self.assertIsNone(self.closed("2026-11-10-orchestrator-a-fault-2.md", letter(None, "clock-store-commits-r2 fails")))
        for own in ("p1-t2-r1", "t2-r1"):                 # the fifty-fourth: a task's own, with its phase in front or not, is none of the spec's
            self.assertEqual(self.closed("2026-11-10-orchestrator-a-fault-3.md", letter("p1-t2-builders", own + " fails again")), "p1-t2-builders done", own)

    def test_a_task_id_or_work_order_in_the_name(self):
        self.assertEqual(self.closed("2026-11-10-orchestrator-wo%d-code-stage.md" % 1, letter()), "p1-t1-wo1-work done")
        self.assertEqual(self.closed("2026-11-10-orchestrator-wo%d-code-stage.md" % 8, letter()), "p1-t2-wo8-work done")
        self.assertIsNone(self.closed("2026-11-10-orchestrator-wo%d-code-stage.md" % 9, letter()), "wo9's task is held")

    def test_a_task_id_or_work_order_in_the_subject(self):
        self.assertEqual(self.closed("2026-11-10-orchestrator-held.md", letter(subject="WO7 held on the ledger")),
                         "p1-t2-wo7-work done")
        self.assertEqual(self.closed("2026-11-10-orchestrator-released.md", letter(subject="p1-t1-builders: released")),
                         "p1-t1-builders done")
        self.assertIsNone(self.closed("2026-11-10-orchestrator-reworded.md", letter(subject="wo9 reworded")))

    def test_every_task_it_names_must_be_closed(self):
        self.assertIsNone(self.closed("2026-11-10-orchestrator-t2-both.md", letter(subject="and p1-t3-builders")))

    def test_what_the_board_does_not_know_is_not_closed(self):
        self.assertIsNone(self.closed("2026-11-10-orchestrator-t99-gone.md", letter()), "no such task")
        self.assertIsNone(self.closed("2026-11-10-orchestrator-wo%d-gone.md" % 55, letter()), "no task lists it")
        self.assertIsNone(self.closed("2026-11-10-orchestrator-hello.md", letter()), "names nothing")
        self.assertIsNone(self.closed("notes.md", "not a letter\n"))

    def test_the_header_is_read_and_nothing_after_it(self):
        path = self.put("2026-11-10-orchestrator-x.md", letter(subject="x", extra="") + "**Task:** p1-t2-builders\n")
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
        cases = [("2026-11-10-orchestrator-t2-done.md", letter(), 0.0, ("closed task", "p1-t2-builders done")),
                 ("2026-11-10-orchestrator-a-notice.md", letter(ask="awareness, no action"), 1.5, ("notice", "awareness, no action")),
                 ("2026-11-10-orchestrator-new-notice.md", letter(ask="awareness, no action"), 0.5, None),
                 ("2026-11-10-orchestrator-t3-open.md", letter(), 9.0, None)]
        for name, text, age, want in cases:
            with self.subTest(name=name):
                path = self.put(name, text, age)
                self.assertEqual(M.finished(path, self.board, notice_seconds=DAY, now=now), want)

    def test_a_vault_that_cannot_be_read_closes_nothing(self):
        empty = M.board(os.path.join(self.tmp, "nowhere"))
        self.assertEqual(empty, {"states": {}, "orders": {}, "goals": {}, "requirements": {}})
        self.assertIsNone(M.closed("2026-11-10-orchestrator-t2-x.md", {}, empty))


if __name__ == "__main__":
    unittest.main()
